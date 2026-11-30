#!/usr/bin/env python3
"""DAT V2.6 local report runner. No network, no auto-install, no legacy gate bypass."""
from __future__ import annotations
import argparse, contextlib, datetime as dt, hashlib, json, os, pathlib as pl
import shutil, stat, subprocess, sys, tarfile, tempfile, zipfile
P = pl.Path
HERE = P(__file__).resolve()
LOCK = json.loads((HERE.parent.parent/'references/runtime-lock.json').read_text(encoding='utf-8'))
BASE = 'skills/dat-product-research/'
CLI = BASE+'scripts/dat_engine_v22.py'
LOGO = BASE+'assets/dat-logo.png'
USER_LOGO = BASE+'assets/dat-logo-user-20261129.png'
MAX_ARCHIVE = 64*1024*1024
MAX_INPUT = 128*1024*1024
MAX_MEMBERS = 3000
RUNTIME_VERSION = LOCK['runtime_version']

class Blocked(Exception): pass

def digest(data): return hashlib.sha256(data).hexdigest()
def hashfile(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else digest(f.read())
def timestamp(): return dt.datetime.now(dt.timezone.utc).isoformat()
def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def member_name(name):
    while name.startswith('./'): name=name[2:]
    if not name or name=='.': return ''
    if '\\' in name or '\x00' in name or ':' in name or name.startswith('/') or '..' in pl.PurePosixPath(name).parts: raise Blocked('Unsafe archive path')
    return pl.PurePosixPath(name).as_posix()

def approved_logo_pairs(lock):
    return [tuple(lock['files'][LOGO])]+[(v['size_bytes'],v['sha256']) for v in lock.get('approved_logo_variants',{}).values()]

def verified_bytes(rel, data, lock):
    allowed=approved_logo_pairs(lock) if rel==LOGO else [tuple(lock['files'][rel])]
    if (len(data),digest(data)) not in allowed: raise Blocked('Size/SHA-256 mismatch: '+rel)
    return data

def safe_local(root,rel):
    root=root.resolve()
    if not isinstance(rel,str) or not rel or member_name(rel)!=rel: raise Blocked('Unsafe relative path')
    p=root/rel
    try: p.resolve().relative_to(root)
    except ValueError: raise Blocked('Path escapes input root: '+rel)
    if not p.is_file() or any(x.is_symlink() for x in [p,*p.parents] if x!=root and root in x.parents): raise Blocked('Missing or unsafe file: '+rel)
    return p

def detect_package():
    for p in HERE.parents:
        if (p/CLI).is_file(): return p
    raise Blocked('No accessible full package. Specify --package with authorized original ZIP/TAR.GZ or extracted directory; update-only ZIP is insufficient.')

@contextlib.contextmanager
def stage_package(package,logo_override=None,lock=LOCK):
    src=P(package).expanduser().resolve() if package else detect_package()
    required=lock['files']; refs=lock.get('reference_only',{})
    override=None
    if logo_override:
        candidate=P(logo_override).expanduser().resolve()
        if not candidate.is_file() or candidate.stat().st_size not in {size for size,_ in approved_logo_pairs(lock)}: raise Blocked('Original logo file missing or wrong size')
        override=verified_bytes(LOGO,candidate.read_bytes(),lock)
    with tempfile.TemporaryDirectory(prefix='dat26-runtime-') as folder:
        root=P(folder); resources={}; warnings=[]
        def save(rel,data):
            verified_bytes(rel,data,lock); target=root/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data);resources[rel]=digest(data)
        if src.is_dir():
            for rel,(size,_) in required.items():
                if rel==LOGO and override is not None: save(rel,override);continue
                selected=USER_LOGO if rel==LOGO and (src/USER_LOGO).exists() else rel
                f=safe_local(src,selected)
                sizes={n for n,_ in approved_logo_pairs(lock)} if rel==LOGO else {size}
                if f.stat().st_size not in sizes: raise Blocked('Size mismatch: '+rel)
                save(rel,f.read_bytes())
            for rel,size in refs.items():
                try: p=safe_local(src,rel); ok=p.stat().st_size==size and zipfile.is_zipfile(p)
                except Blocked: ok=False
                if not ok: warnings.append('Reference DOCX unavailable or size mismatch: '+rel)
        elif src.is_file():
            if src.stat().st_size>MAX_ARCHIVE: raise Blocked('Archive exceeds size limit')
            if zipfile.is_zipfile(src):
                archive=zipfile.ZipFile(src); entries=archive.infolist()
                def info(m):
                    mode=(m.external_attr>>16)&0xffff
                    if stat.S_ISLNK(mode): raise Blocked('Archive contains symlink')
                    return m.filename,m.file_size,m.is_dir()
                def read(m,n):
                    with archive.open(m) as f: return f.read(n+1)
            elif tarfile.is_tarfile(src):
                archive=tarfile.open(src,'r:*'); entries=archive
                def info(m):
                    if not (m.isfile() or m.isdir()): raise Blocked('Archive contains nonregular member')
                    return m.name,m.size,m.isdir()
                def read(m,n):
                    with archive.extractfile(m) as f: return f.read(n+1)
            else: raise Blocked('Expected ZIP, TAR.GZ, or extracted package directory')
            with archive:
                index={}; total=0
                for i,m in enumerate(entries):
                    if i>=MAX_MEMBERS: raise Blocked('Too many archive members')
                    name,size,isdir=info(m);name=member_name(name);total+=size
                    if total>MAX_ARCHIVE: raise Blocked('Expanded archive exceeds limit')
                    if not name or isdir: continue
                    if name in index: raise Blocked('Duplicate archive member: '+name)
                    index[name]=(m,size)
                prefixes=[n[:-len(CLI)] for n in index if n==CLI or (n.endswith('/'+CLI) and len(pl.PurePosixPath(n[:-len(CLI)]).parts)==1)]
                if len(prefixes)!=1: raise Blocked('Expected exactly one full package; engine entrypoint missing or ambiguous')
                prefix=prefixes[0]
                for rel,(size,_) in required.items():
                    if rel==LOGO and override is not None: save(rel,override);continue
                    selected=USER_LOGO if rel==LOGO and prefix+USER_LOGO in index else rel
                    entry=index.get(prefix+selected)
                    if not entry: raise Blocked('Missing package resource: '+rel)
                    m,n=entry
                    sizes={n for n,_ in approved_logo_pairs(lock)} if rel==LOGO else {size}
                    if n not in sizes: raise Blocked('Size mismatch: '+rel)
                    save(rel,read(m,n))
                for rel,size in refs.items():
                    entry=index.get(prefix+rel)
                    if not entry or entry[1]!=size: warnings.append('Reference DOCX unavailable or size mismatch: '+rel)
                    else:
                        import io
                        if not zipfile.is_zipfile(io.BytesIO(read(entry[0],size))): warnings.append('Reference DOCX is not a ZIP container: '+rel)
        else: raise Blocked('Package not found')
        # The reference template is not executed; the canonical backend renders from the schema.
        yield root,{'source':str(src),'locked_resources':resources,'reference_warnings':warnings,'baseline_release':lock['baseline_release']}

def run_engine(root,*args):
    proc=subprocess.run([sys.executable,'-E','-X','utf8',str(root/CLI),*map(str,args)],cwd=root/BASE,capture_output=True,encoding='utf-8',errors='replace',timeout=900,env={**os.environ,'PYTHONIOENCODING':'utf-8'})
    try: result=json.loads(proc.stdout)
    except json.JSONDecodeError: raise Blocked(f'Engine {args[0]} returned no valid JSON (exit {proc.returncode}); inspect dependencies and runtime')
    if proc.returncode or not isinstance(result,dict) or result.get('valid') is not True:
        raise Blocked(f'Engine {args[0]} failed (exit {proc.returncode}): '+json.dumps(result,ensure_ascii=False)[:10000])
    return result

def preflight(package=None,logo=None):
    with stage_package(package,logo) as (root,resources):
        result=run_engine(root,'preflight')
        if result.get('logo_sha256')!=resources['locked_resources'][LOGO]: raise Blocked('Engine logo hash differs from locked asset')
        return {'status':'PASS','runtime':RUNTIME_VERSION,'checked_at':timestamp(),'resources':resources,'engine':result,'technical_verification':'NOT_RUN'}

def diagnose(package=None, logo=None):
    """Report observed resource availability; only successful preflight means runnable."""
    import importlib.util
    result={'status':'BLOCKED','runtime':RUNTIME_VERSION,'python':sys.version.split()[0],
            'dependencies':{m:importlib.util.find_spec(m) is not None for m in ('jsonschema','reportlab','fitz','PIL','openpyxl')},'resources':[]}
    try:
        src=P(package).expanduser().resolve() if package else detect_package()
        result['package']=str(src)
        if src.is_dir():
            for rel in LOCK['files']:
                name=rel
                try:
                    f=P(logo).expanduser().resolve() if rel==LOGO and logo else safe_local(src,USER_LOGO if rel==LOGO and (src/USER_LOGO).exists() else rel)
                    if rel==LOGO: name=f.name
                    sizes={n for n,_ in approved_logo_pairs(LOCK)} if rel==LOGO else {LOCK['files'][rel][0]}
                    if f.stat().st_size not in sizes: raise Blocked('Size mismatch')
                    verified_bytes(rel,f.read_bytes(),LOCK)
                    result['resources'].append({'path':rel,'selected':name,'status':'PASS'})
                except (OSError,Blocked) as exc:
                    result['resources'].append({'path':rel,'selected':name,'status':'BLOCKED','reason':str(exc)})
        result['preflight']=preflight(src,logo)
        result['status']='PASS'
    except Exception as exc:
        result['reason']=str(exc)
        result['action']='Use the complete authorized DAT_Acceptance_Runtime_v3.1.1.zip, not an update-only ZIP. Extract or mount in the permitted executor, rerun diagnose; do not weaken resource hashes.'
    return result

def snapshot_input(source,target):
    source=P(source).expanduser().resolve()
    if not source.is_file() or source.stat().st_size>MAX_INPUT: raise Blocked('Report JSON missing or too large')
    raw=source.read_bytes(); data=json.loads(raw.decode('utf-8')); target.mkdir(parents=True)
    path=target/'report-input.json';path.write_bytes(raw); files={'report-input.json':digest(raw)}; total=len(raw)
    for drawing in data.get('drawings',[]):
        rel=drawing.get('path')
        if not isinstance(rel,str) or not rel or rel!=member_name(rel) or rel=='report-input.json': raise Blocked('Unsafe drawing path')
        if rel in files: continue
        p=safe_local(source.parent,rel);total+=p.stat().st_size
        if total>MAX_INPUT: raise Blocked('Input snapshot exceeds size limit')
        dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);files[rel]=hashfile(dest)
    return path,data,files

def make_previews(pdf,out):
    import fitz
    out.mkdir(); images=[]
    with fitz.open(pdf) as d:
        if len(d)==0: raise Blocked('Empty PDF')
        chosen=sorted({0,len(d)//2,len(d)-1}|{i for i,p in enumerate(d) if len(p.get_images(full=True))>1})
        # Cap automatic renders. Reviewer must inspect all pages including omitted pages in the PDF.
        if len(chosen)>24: chosen=sorted({0,len(d)//2,len(d)-1}|set(chosen[:21]))
        for i in chosen:
            p=d[i]; pix=p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False);name=f'page-{i+1:04d}.png';pix.save(out/name);images.append({'page':i+1,'file':'previews/'+name,'sha256':hashfile(out/name)})
        return len(d),images

def prepare(package,data,out,excel=False,logo=None):
    out=P(out).expanduser().resolve()
    if out.exists() or not out.parent.is_dir(): raise Blocked('Choose a new output directory inside an existing parent')
    with stage_package(package,logo) as (root,resources), tempfile.TemporaryDirectory(prefix='.dat26-',dir=out.parent) as temp:
        temp=P(temp); stage=temp/'output';stage.mkdir(); logs={}
        logs['preflight']=run_engine(root,'preflight')
        if logs['preflight'].get('logo_sha256')!=resources['locked_resources'][LOGO]: raise Blocked('Engine logo mismatch')
        snap,doc,input_hashes=snapshot_input(data,temp/'input')
        logs['validate']=run_engine(root,'validate',snap)
        pdf=stage/'DAT_report_REVIEW.pdf'
        logs['report']=run_engine(root,'report',snap,'--out',pdf)
        logs['check_pdf']=run_engine(root,'check-pdf',pdf,'--data',snap)
        if not pdf.is_file() or pdf.stat().st_size==0: raise Blocked('No new PDF produced')
        pages,previews=make_previews(pdf,stage/'previews')
        outputs={pdf.name:hashfile(pdf)}
        if excel:
            x=stage/'DAT_data.xlsx'; logs['excel']=run_engine(root,'excel',snap,'--out',x)
            if not x.is_file() or not x.stat().st_size: raise Blocked('Excel output missing')
            outputs[x.name]=hashfile(x)
        dump(stage/'engine-log.json',logs);outputs['engine-log.json']=hashfile(stage/'engine-log.json')
        m={'runtime_version':RUNTIME_VERSION,'status':'PENDING_VISUAL_REVIEW','created_at':timestamp(),'report_id':doc['report_id'],'data_state':doc['state'],'source_semantic_verification':'REQUIRES_INDEPENDENT_REVIEW','site_approval':False,'package':resources,'input_sha256':input_hashes,'files_sha256':outputs,'pages':pages,'previews':previews}
        dump(stage/'run-manifest.json',m)
        if out.exists(): raise Blocked('Output appeared during run; will not overwrite')
        stage.rename(out)
        return m

def verify_run(out):
    out=P(out).expanduser().resolve();m=json.loads((out/'run-manifest.json').read_text(encoding='utf-8'))
    if m.get('runtime_version')!=RUNTIME_VERSION or m.get('status')!='PENDING_VISUAL_REVIEW': raise Blocked('Not a pending V2.6 run')
    for rel,sha in m['files_sha256'].items():
        if hashfile(safe_local(out,rel))!=sha: raise Blocked('Artifact changed: '+rel)
    for p in m['previews']:
        if hashfile(safe_local(out,p['file']))!=p['sha256']: raise Blocked('Preview changed')
    logs=json.loads((out/'engine-log.json').read_text(encoding='utf-8'))
    for key in ('preflight','validate','report','check_pdf'):
        if logs.get(key,{}).get('valid') is not True: raise Blocked('Missing successful stage: '+key)
    if logs['preflight'].get('logo_sha256') not in {sha for _,sha in approved_logo_pairs(LOCK)} or logs['preflight'].get('logo_sha256')!=m['package']['locked_resources'][LOGO]: raise Blocked('Logo proof absent')
    return out,m

def attest(out,reviewer,note,confirm):
    if not confirm or not reviewer.strip() or not note.strip(): raise Blocked('Explicit visual review attestation, reviewer and note required')
    out,m=verify_run(out)
    # Keep review PDF unchanged; create immutable-by-convention receipt, not technical/site approval.
    receipt=out/'visual-review.json'
    review={'status':'VISUAL_REVIEW_ATTESTED','reviewed_at':timestamp(),'reviewer':reviewer,'note':note,'run_manifest_sha256':hashfile(out/'run-manifest.json'),'pdf_sha256':m['files_sha256']['DAT_report_REVIEW.pdf'],'data_state':m['data_state'],'site_approval':False,'note_scope':'Human/agent attestation of visual inspection; not independent technical certification.'}
    with receipt.open('x',encoding='utf-8') as f:json.dump(review,f,ensure_ascii=False,indent=2)
    return review

def main():
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest='command',required=True)
    a=sp.add_parser('preflight');a.add_argument('--package');a.add_argument('--logo')
    a=sp.add_parser('diagnose');a.add_argument('--package');a.add_argument('--logo')
    a=sp.add_parser('prepare');a.add_argument('--package');a.add_argument('--logo');a.add_argument('--data',required=True);a.add_argument('--out',required=True);a.add_argument('--excel',action='store_true')
    a=sp.add_parser('attest');a.add_argument('--out',required=True);a.add_argument('--reviewer',required=True);a.add_argument('--note',required=True);a.add_argument('--confirm-visual',action='store_true')
    args=p.parse_args()
    try:
        r=diagnose(args.package,args.logo) if args.command=='diagnose' else preflight(args.package,args.logo) if args.command=='preflight' else prepare(args.package,args.data,args.out,args.excel,args.logo) if args.command=='prepare' else attest(args.out,args.reviewer,args.note,args.confirm_visual)
        print(json.dumps(r,ensure_ascii=False,indent=2));return 1 if r.get('status')=='BLOCKED' else 0
    except Exception as exc:
        print(json.dumps({'status':'BLOCKED','error':str(exc),'note':'No report released. Use a new run; never reuse a previous PDF as this run.'},ensure_ascii=False,indent=2));return 1
if __name__=='__main__': raise SystemExit(main())
