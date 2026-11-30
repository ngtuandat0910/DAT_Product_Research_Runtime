#!/usr/bin/env python3
"""DAT acceptance runner: local deterministic tests, frozen benchmark, fail-closed release gate."""
import argparse, hashlib, json, pathlib, subprocess, sys, time, re, datetime, os, concurrent.futures
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
REF=P(__file__).resolve().parents[1]/'references'
SUITES={
 'legacy':('dat-product-research','test_engine.py',30),
 'stability':('dat-product-research','test_stability.py',38),
 'knowledge':('dat-product-research','test_kb.py',26),
 'crawler':('dat-invt-ingestion','test_crawler.py',21),
 'sku':('dat-pdf-sku','test_pdf_sku.py',16),
 'runtime':('dat-report-runtime','test_*.py',32),
 'engineering':('dat-engineering-intelligence','test_*.py',45),
 'acceptance':('dat-acceptance-testing','test_acceptance.py',14),
}
# No arbitrary code/commands from benchmark inputs. The caller supplies a trusted package.

def sha(path):return hashlib.sha256(P(path).read_bytes()).hexdigest()
def load(path):return json.loads(P(path).read_text(encoding='utf-8'))
def dump(path,obj):
 with P(path).open('x',encoding='utf-8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)
def timestamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def safe(root,rel):
 if not isinstance(rel,str) or not rel or P(rel).is_absolute():raise ValueError('Relative path required')
 root=P(root).resolve();p=(root/rel).resolve()
 if not p.is_relative_to(root) or not p.is_file():raise ValueError('Missing/unsafe file: '+rel)
 return p

def invoke(args,cwd,log,timeout=240):
 start=time.monotonic()
 try:
  r=subprocess.run([sys.executable,*map(str,args)],cwd=cwd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONIOENCODING':'utf-8'})
  text=r.stdout+'\n'+r.stderr; code=r.returncode
 except subprocess.TimeoutExpired:
  text='TIMEOUT';code=124
 P(log).write_text(text,encoding='utf-8');return code,text,round(time.monotonic()-start,3)

def suite(root,name,out):
 skill,pattern,expected=SUITES[name];folder=root/'skills'/skill/'tests';files=sorted(folder.glob(pattern))
 if not files:return dict(id=name,status='BLOCKED',reason='Test source missing',planned=expected,executed=0,passed=0)
 log=out/(name+'.txt');code,txt,sec=invoke(['-m','unittest','discover','-s',folder,'-p',pattern,'-v'],root,log)
 m=re.search(r'Ran (\d+) tests? in ',txt);n=int(m.group(1)) if m else 0
 counts={k:0 for k in ('failures','errors','skipped','expected failures','unexpected successes')}
 for k in counts:
  hit=re.search(re.escape(k)+r'=(\d+)',txt);counts[k]=int(hit.group(1)) if hit else 0
 passed=max(0,n-sum(counts.values()));planned=max(expected,n)
 status='PASS' if code==0 and n>0 and n>=expected and passed==n else 'BLOCKED' if code==124 or (code!=0 and (n==0 or 'Failed to import test module:' in txt)) else 'FAIL' if code!=0 else 'BLOCKED'
 return dict(id=name,status=status,planned=planned,executed=n,passed=passed,counts=counts,exit_code=code,seconds=sec,log=log.name,log_sha256=sha(log),test_sources={str(p.relative_to(root)):sha(p) for p in files})

def pointer(obj,path):
 if path=='':return obj
 if not isinstance(path,str) or not path.startswith('/'):raise ValueError('JSON pointer required')
 for key in path[1:].split('/'):
  key=key.replace('~1','/').replace('~0','~')
  if isinstance(obj,list):
   if not re.fullmatch(r'0|[1-9][0-9]*',key):raise ValueError('Invalid index')
   obj=obj[int(key)]
  else:obj=obj[key]
 return obj

def checks(actual,expected):
 if not isinstance(expected,list) or not expected:raise ValueError('At least one independent expectation required')
 rows=[];seen=set()
 for e in expected:
  if set(e)!={'pointer','equals'} or e['pointer'] in seen:raise ValueError('Invalid or duplicate expectation')
  seen.add(e['pointer'])
  try:
   v=pointer(actual,e['pointer']);ok=json.dumps(v,sort_keys=True,ensure_ascii=False)==json.dumps(e['equals'],sort_keys=True,ensure_ascii=False);rows.append(dict(pointer=e['pointer'],expected=e['equals'],actual=v,pass_=ok))
  except (ValueError,KeyError,TypeError,IndexError):rows.append(dict(pointer=e['pointer'],expected=e['equals'],pass_=False,reason='Missing value'))
 return rows

def golden_case(root,case,base,out,real=False):
 cid=case['id']
 if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}',cid):raise ValueError('Unsafe case ID')
 dest=out/cid;dest.mkdir()
 try:
  mode=case['mode'];assert mode in ('normalize','compare','screen','match')
  rq=safe(base,case['request']); rec=safe(base,case['records']) if mode!='normalize' else None
  inputs={'request':sha(rq)}
  if rec:inputs['records']=sha(rec)
  if real:
   if mode=='normalize' or case.get('expected_exit',0)!=0:raise ValueError('Real product benchmark requires successful SKU computation')
   if len(case.get('expected',[]))<3 or not any(x.get('pointer','').startswith('/results/') for x in case['expected']):raise ValueError('Real benchmark needs explicit result-level expectations')
   # Reviewed golden bundle must have independent named reviewer and actual original PDFs. Attestation is not identity authentication.
   review=case.get('review',{});author=case.get('expected_author','')
   if not all(isinstance(x,str) and x.strip() for x in (author,review.get('reviewer',''),review.get('note',''),review.get('date',''))) or review['reviewer'].strip().casefold()==author.strip().casefold() or review.get('approved') is not True:raise ValueError('Independent golden review missing')
   if case.get('input_sha256')!=inputs:raise ValueError('Frozen input hash mismatch')
   canonical=json.dumps(case['expected'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();
   if review.get('expected_sha256')!=hashlib.sha256(canonical).hexdigest():raise ValueError('Frozen expected hash mismatch')
   import fitz
   docs={}
   for doc in case.get('documents',[]):
    pdf=safe(base,doc['path']);h=sha(pdf)
    if h!=doc['sha256']:raise ValueError('Source checksum mismatch')
    with fitz.open(pdf) as d:docs[h]=len(d)
   records=load(rec)['records']
   if not records or not docs:raise ValueError('No original document/records')
   for r in records:
    if r.get('review_state')!='REVIEWED' or r.get('source_sha256') not in docs or type(r.get('page')) is not int or not 1<=r['page']<=docs[r['source_sha256']]:raise ValueError('Unreviewed record or source/page absent')
    if any('TEST' in str(r.get(k,'')).upper() for k in ('manufacturer','sku','source_title')):raise ValueError('Synthetic data is not real benchmark evidence')
  script=safe(root,'skills/dat-engineering-intelligence/scripts/dat_intelligence.py');actual=dest/'actual.json'
  args=[script,mode,rq,'--out',actual]+(['--records',rec] if rec else [])
  code,txt,sec=invoke(args,root,dest/'engine.txt')
  want_exit=case.get('expected_exit',0); results=checks(load(actual),case['expected']) if actual.is_file() and code==0 else []
  if want_exit!=0:ok=code==want_exit and not actual.exists() and not case['expected']
  else:ok=code==0 and bool(results) and all(x['pass_'] for x in results)
  return dict(id=cid,status='PASS' if ok else 'FAIL',scope='REAL_ENGINE_BENCHMARK' if real else 'SYNTHETIC_CLI_BENCHMARK',input_sha256=inputs,exit_code=code,expected_exit=want_exit,checks=results,actual_sha256=sha(actual) if actual.is_file() else None,log_sha256=sha(dest/'engine.txt'),seconds=sec)
 except (ValueError,KeyError,TypeError,AssertionError,OSError,ImportError,RuntimeError) as e:return dict(id=cid,status='BLOCKED',reason=str(e),scope='REAL_ENGINE_BENCHMARK' if real else 'SYNTHETIC_CLI_BENCHMARK')

def stress_status(code,details):
 if code==124 or (code==2 and details.get('status')=='BLOCKED'):return 'BLOCKED'
 if code==0 and details.get('status')=='PASS' and details.get('pages',0)>50:return 'PASS'
 return 'FAIL'

def stress_case(root,out,pre):
 if pre.get('status')!='PASS':return dict(id='S05-PDF-LOAD',status='BLOCKED',scope='SYNTHETIC_LOAD_TEST',reason='Runtime preflight blocked; inspect preflight.txt')
 try:
  safe(root,'skills/dat-report-runtime/tests/test_runtime.py')
  script=safe(root,'skills/dat-acceptance-testing/scripts/stress_report.py')
 except ValueError as e:return dict(id='S05-PDF-LOAD',status='BLOCKED',scope='SYNTHETIC_LOAD_TEST',reason=str(e))
 code,txt,sec=invoke([script,'--package',root,'--out',out/'stress'],root,out/'stress.txt',timeout=300)
 summary=out/'stress'/'stress-summary.json';details=load(summary) if summary.is_file() else {}
 status=stress_status(code,details)
 row=dict(id='S05-PDF-LOAD',status=status,scope='SYNTHETIC_LOAD_TEST',exit_code=code,seconds=sec,log='stress.txt',log_sha256=sha(out/'stress.txt'),details=details)
 if status=='BLOCKED':row['reason']=details.get('reason','Stress execution timed out')
 return row

def release_gate(results):
 return 'FAIL' if any(r['status']=='FAIL' for r in results) else 'BLOCKED' if any(r['status']!='PASS' for r in results) else 'PASS'

def correction(row):
 if row['status']=='FAIL':
  subsystem={'legacy':'legacy renderer/validator','stability':'replacement gates and evidence','knowledge':'catalog/revision filters','crawler':'URL and access policy','sku':'PDF evidence and SQLite','runtime':'resource lock, PDF/Excel and output isolation','engineering':'normalization and exact SKU comparison','acceptance':'test harness'}.get(row['id'],'benchmark output')
  return 'Inspect '+subsystem+' assertions and logs; propose minimal patch with a targeted regression; rerun all affected suites. Do not change expected answers just to pass.'
 return 'Resolve blocker: '+row.get('reason','check missing dependencies, source files or assets')+'. Rerun without weakening checks.'

def run(root,out,real_bundle=None,stress=False):
 root=P(root).resolve();out=P(out).resolve();out.mkdir(parents=False,exist_ok=False)
 manifest=load(REF/'benchmark-plan.json')
 # Separate processes, bounded concurrency; no network or shared output.
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:unit=list(pool.map(lambda k:suite(root,k,out),SUITES))
 prelog=out/'preflight.txt'
 try:
  runtime=safe(root,'skills/dat-report-runtime/scripts/dat_runtime.py');code,txt,sec=invoke([runtime,'diagnose','--package',root],root,prelog);pre=dict(id='branded-preflight',status='PASS' if code==0 else 'BLOCKED',exit_code=code,log=prelog.name,log_sha256=sha(prelog))
 except ValueError as e:pre=dict(id='branded-preflight',status='BLOCKED',reason=str(e))
 syn=[golden_case(root,c,REF,out) for c in manifest['synthetic']]
 if stress:syn.append(stress_case(root,out,pre))
 else:syn.append(dict(id='S05-PDF-LOAD',status='BLOCKED',scope='SYNTHETIC_LOAD_TEST',reason='Stress not requested; run with --stress for software acceptance'))
 actual={}
 if real_bundle:
  real_bundle=P(real_bundle).resolve();bundle=load(real_bundle)
  for c in bundle['cases']:
   if c['id'] in actual or c['id'] not in {x['id'] for x in manifest['real'] if x['kind']=='engine'}:raise ValueError('Unknown/duplicate real benchmark ID')
   actual[c['id']]=golden_case(root,c,real_bundle.parent,out,True)
 real=[actual.get(c['id'],dict(id=c['id'],status='BLOCKED',reason=c['required'],scope=c['kind'])) for c in manifest['real']]
 # Host and engineering approval cannot be simulated by offline software tests.
 allrows=unit+[pre]+syn+real; n=sum(x['executed'] for x in unit);p=sum(x['passed'] for x in unit);planned=sum(x['planned'] for x in unit)
 software=release_gate(unit+[pre]+syn); production=release_gate(allrows)
 report=dict(version='3.1.1',created_at=timestamp(),software_gate=software,production_gate=production,unit_counts=dict(planned=planned,executed=n,passed=p),suites=unit,preflight=pre,synthetic=syn,real_acceptance=real,notes=['Offline runner cannot initiate independent ChatGPT conversations.','A reviewed golden bundle is an attestation, not verification of semantic accuracy or identity.','Never auto-edit or release plugin.'])
 dump(out/'acceptance.json',report)
 actions=[]
 for x in allrows:
  if x['status']!='PASS':actions.append(dict(id=x['id'],status=x['status'],evidence=x.get('log',x.get('reason','See acceptance.json')),action=correction(x),auto_modified=False))
 dump(out/'correction-plan.json',actions)
 lines=['# DAT Acceptance V3.1.1',f'Software gate: **{software}** | Production gate: **{production}**',f'Unit tests: {p}/{n} passed; planned minimum {planned}.','', '| ID | Status | Scope / detail |','|---|---|---|']
 for r in allrows:lines.append('| '+r['id']+' | '+r['status']+' | '+str(r.get('reason',r.get('scope',r.get('log','')))).replace('|','/').replace('\n',' ')+' |')
 (out/'acceptance.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');return report

def main():
 p=argparse.ArgumentParser();p.add_argument('--package',default=str(ROOT));p.add_argument('--out',required=True);p.add_argument('--real-bundle');p.add_argument('--stress',action='store_true');a=p.parse_args()
 try:r=run(a.package,a.out,a.real_bundle,a.stress);print(json.dumps({k:r[k] for k in ('software_gate','production_gate','unit_counts')},ensure_ascii=False));return {'PASS':0,'FAIL':1,'BLOCKED':2}[r['production_gate']]
 except Exception as e:print(json.dumps({'status':'BLOCKED','error':str(e)},ensure_ascii=False),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
