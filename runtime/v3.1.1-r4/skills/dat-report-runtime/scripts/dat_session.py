#!/usr/bin/env python3
"""DAT manual ZIP session gateway. No network, installation or fabricated verification."""
import argparse, contextlib, hashlib, json, os, pathlib, stat, subprocess, sys, tempfile, zipfile
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
BASE='skills/dat-report-runtime/scripts/'
INT='skills/dat-engineering-intelligence/scripts/dat_intelligence.py'
MAX=32*1024*1024

def load(p):
    p=P(p)
    if p.stat().st_size>MAX:raise ValueError('Input exceeds 32 MiB')
    return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def dump(p,obj):
    with P(p).open('x',encoding='utf-8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)
def safe_name(n):
    return bool(n) and not any(c in n for c in ('\\',':','\x00')) and not n.startswith('/') and all(x not in ('','.','..') for x in n.split('/'))
@contextlib.contextmanager
def package(src):
    src=P(src).resolve()
    if src.is_dir():
        yield src;return
    if not src.is_file() or src.stat().st_size>MAX:raise ValueError('PACKAGE_MISSING_OR_TOO_LARGE')
    with tempfile.TemporaryDirectory(prefix='dat-session-') as d,zipfile.ZipFile(src) as z:
        root=P(d);seen=set();total=0
        for item in z.infolist():
            n=item.filename.rstrip('/') if item.is_dir() else item.filename
            total+=item.file_size
            if len(seen)>=2000 or total>MAX or not safe_name(n) or n in seen or stat.S_ISLNK(item.external_attr>>16):raise ValueError('UNSAFE_PACKAGE_MEMBER: '+n)
            seen.add(n)
            if item.is_dir():continue
            p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(item))
        yield root

def integrity(root):
    m=load(root/'session-manifest.json' if (root/'session-manifest.json').is_file() else root/'skills/dat-report-runtime/references/session-manifest.json')
    if m.get('format')!=1 or not isinstance(m.get('files'),dict):raise ValueError('Invalid session manifest')
    for n,h in m['files'].items():
        if not safe_name(n):raise ValueError('Unsafe manifest entry')
        p=root/n
        if not p.resolve().is_relative_to(root.resolve()) or not p.is_file() or p.is_symlink() or sha(p)!=h:raise ValueError('RESOURCE_MISSING_OR_HASH_MISMATCH: '+n)
    return len(m['files'])
def invoke(root,script,args,log,timeout=180):
    p=root/script
    if not p.is_file():return {'status':'BLOCKED','reason':'RESOURCE_MISSING: '+script}
    try:
        r=subprocess.run([sys.executable,'-E','-X','utf8',str(p),*map(str,args)],cwd=root,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
        P(log).write_text(r.stdout+'\n'+r.stderr,encoding='utf-8')
        try: obj=json.loads(r.stdout)
        except ValueError:
            try:obj=json.loads(r.stderr)
            except ValueError:obj={}
        return {'status':'EXECUTED' if r.returncode==0 else 'BLOCKED','exit_code':r.returncode,'result':obj,'log':P(log).name,'reason':obj.get('reason') or obj.get('error') or (None if r.returncode==0 else 'ENGINE_REJECTED_SEE_LOG')}
    except subprocess.TimeoutExpired:return {'status':'BLOCKED','reason':'ENGINE_TIMEOUT'}

def inventory(report,ledger):
    """Compare an independently transcribed inventory against report IDs; no semantic approval."""
    sources={x['id']:x for x in report['sources']};products={x['id']:x for x in report['products']};branches={x['id']:x for x in report['branches']}
    variants=report['variants'];issues=[];rows=[]
    def evidence(e):return isinstance(e,dict) and sources.get(e.get('source_id'),{}).get('checked') is True and isinstance(e.get('locator'),str) and bool(e['locator'].strip())
    items=ledger.get('products',[])
    if not isinstance(items,list):raise ValueError('Invalid inventory products')
    indexed={}
    for item in items:
        pid=item['product_id']
        if pid in indexed or pid not in products:raise ValueError('Duplicate or unknown product: '+pid)
        indexed[pid]=item
    if not any(p['scope']=='SERIES' for p in products.values()):return {'status':'NOT_APPLICABLE','issues':[],'branches':[],'semantic_review':'NOT_ATTESTED'}
    for pid,p in products.items():
        if p['scope']!='SERIES':continue
        item=indexed.get(pid,{})
        actual={b['id']:b for b in branches.values() if b['product_id']==pid}
        declared=item.get('branches',[]);seen=set()
        if item.get('source_search_complete') is not True or not evidence(item.get('scope_evidence')):issues.append({'product_id':pid,'reason':'SERIES_SCOPE_NOT_VERIFIED'})
        for b in declared:
            bid=b['branch_id']
            if bid in seen:raise ValueError('Duplicate branch '+bid)
            seen.add(bid);raw=b.get('published_variant_ids',[])
            if not isinstance(raw,list) or not all(isinstance(x,str) and x for x in raw) or len(set(raw))!=len(raw):raise ValueError('Invalid independent inventory '+bid)
            expected=set(raw);found={v['id'] for v in variants if v['product_id']==pid and v['branch_id']==bid};claimed=set(actual.get(bid,{}).get('expected_ids',[]))
            reasons=[]
            if not expected or not evidence(b.get('evidence')) or b.get('table_read_complete') is not True:reasons.append('SOURCE_TABLE_NOT_VERIFIED')
            if bid not in actual or actual[bid].get('status')!='READ':reasons.append('BRANCH_NOT_READ')
            if expected!=claimed:reasons.append('REPORT_EXPECTED_IDS_DIFFER')
            if expected!=found:reasons.append('VARIANT_COVERAGE_GAP')
            row={'product_id':pid,'branch_id':bid,'expected':len(expected),'found':len(found),'missing':sorted(expected-found),'unexpected':sorted(found-expected),'reasons':reasons};rows.append(row)
            if reasons:issues.append(row)
        if set(actual)!=seen or not seen:issues.append({'product_id':pid,'reason':'BRANCH_INVENTORY_GAP','missing_from_report':sorted(seen-set(actual)),'missing_from_ledger':sorted(set(actual)-seen)})
    return {'status':'PARTIAL' if issues else 'PASS_DECLARED_COVERAGE','issues':issues,'branches':rows,'semantic_review':'NOT_ATTESTED','note':'Independent transcription must come from actual manufacturer tables; this check cannot discover unpublished or omitted source tables.'}

def execute(root,out,report_path=None,ledger_path=None,jobs_path=None):
    result={'version':'3.1.1','edition':'manual-session-r2','integrity':'BLOCKED','runtime':{'status':'NOT_RUN'},'engineering':{'status':'NOT_RUN'},'coverage':{'status':'NOT_RUN'},'report':{'status':'NOT_RUN'}}
    try:result['integrity']={'status':'PASS','files':integrity(root)}
    except (ValueError,OSError,KeyError) as e:result['integrity']={'status':'BLOCKED','reason':str(e)};return result
    pre=invoke(root,BASE+'dat_runtime.py',['diagnose','--package',root],out/'preflight.log');result['runtime']={**pre,'status':'PASS' if pre.get('result',{}).get('status')=='PASS' and pre.get('exit_code')==0 else 'BLOCKED'}
    if jobs_path:
        try:
            jobs=load(jobs_path)['jobs'];assert isinstance(jobs,list) and 0<len(jobs)<=100
            outputs=[]
            for i,j in enumerate(jobs):
                mode=j['mode'];assert mode in ('normalize','compare','screen','match')
                d=out/f'engineering-{i+1:03d}';d.mkdir();rq=d/'request.json';dump(rq,j['request']);res=d/'result.json';args=[mode,rq,'--out',res]
                if mode!='normalize':
                    rec=d/'records.json';dump(rec,{'records':j.get('records',[])});args+=['--records',rec]
                r=invoke(root,INT,args,d/'engine.log');r['mode']=mode;r['job_dir']=d.name
                if r['status']=='EXECUTED' and res.is_file():r['output']=str(res.relative_to(out));r['sha256']=sha(res);r['status']='EXECUTED_NOT_APPROVED'
                else:r['status']='BLOCKED'
                outputs.append(r)
            result['engineering']={'status':'EXECUTED_NOT_APPROVED' if all(r['status']=='EXECUTED_NOT_APPROVED' for r in outputs) else 'PARTIAL' if any(r['status']=='EXECUTED_NOT_APPROVED' for r in outputs) else 'BLOCKED','jobs':outputs}
        except (ValueError,KeyError,TypeError,AssertionError,OSError) as e:result['engineering']={'status':'BLOCKED','reason':'INVALID_ENGINEERING_JOBS: '+str(e)}
    if report_path:
        try:
            report=load(report_path);result['coverage']=inventory(report,load(ledger_path) if ledger_path else {})
            if result['runtime']['status']!='PASS':result['report']={'status':'BLOCKED','reason':'PREFLIGHT_BLOCKED'}
            elif report['state']=='COMPLETE' and result['coverage']['status'] not in ('PASS_DECLARED_COVERAGE','NOT_APPLICABLE'):result['report']={'status':'BLOCKED','reason':'COMPLETE_REQUIRES_SERIES_COVERAGE; submit a clearly labeled DRAFT or resolve gaps'}
            else:
                r=invoke(root,BASE+'dat_runtime.py',['prepare','--package',root,'--data',P(report_path).resolve(),'--out',out/'report-run','--excel'],out/'report.log',timeout=900)
                result['report']={**r,'status':'PENDING_VISUAL_REVIEW' if r.get('result',{}).get('status')=='PENDING_VISUAL_REVIEW' and r.get('exit_code')==0 and (out/'report-run/DAT_report_REVIEW.pdf').is_file() else 'BLOCKED'}
        except (ValueError,KeyError,TypeError,OSError) as e:result['report']={'status':'BLOCKED','reason':'INVALID_REPORT_OR_INVENTORY: '+str(e)}
    return result

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--package',default=str(ROOT));p.add_argument('--out',required=True);p.add_argument('--report');p.add_argument('--inventory');p.add_argument('--jobs');a=p.parse_args(argv)
    out=P(a.out).resolve();out.mkdir(exist_ok=False,parents=False)
    try:
        with package(a.package) as root:r=execute(root,out,a.report,a.inventory,a.jobs)
    except (ValueError,OSError,zipfile.BadZipFile) as e:r={'integrity':{'status':'BLOCKED','reason':str(e)}}
    dump(out/'session-result.json',r);print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0 if r.get('runtime',{}).get('status')=='PASS' and (not a.report or r.get('report',{}).get('status')=='PENDING_VISUAL_REVIEW') and (not a.jobs or r.get('engineering',{}).get('status')=='EXECUTED_NOT_APPROVED') else 2
if __name__=='__main__':raise SystemExit(main())
