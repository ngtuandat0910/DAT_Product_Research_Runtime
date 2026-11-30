#!/usr/bin/env python3
"""Synthetic >50-page report load test, never technical or visual approval."""
import argparse, copy, json, pathlib, sys
P=pathlib.Path

def run(package, out):
 package=P(package).resolve();out=P(out).resolve();out.mkdir(exist_ok=False)
 sys.path.insert(0,str(package/'skills/dat-report-runtime/tests'))
 def blocked(reason):
  summary={'status':'BLOCKED','scope':'SYNTHETIC_LOAD_TEST','reason':reason,'visual_review':'NOT_ATTESTED','technical_approval':False}
  (out/'stress-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary));return 2
 if not (package/'skills/dat-report-runtime/tests/test_runtime.py').is_file():return blocked('Missing test_runtime.py fixture')
 try:
  import test_runtime as t
  import dat_runtime as runtime
 except ImportError as exc:return blocked('Missing runtime dependency/fixture: '+str(exc))
 try:runtime.preflight(package)
 except (runtime.Blocked,ImportError,OSError) as exc:return blocked(str(exc))
 t.RuntimeTests.setUpClass()
 try:
  data=copy.deepcopy(t.RuntimeTests.report)
  data['drawings']=[];data['report_id']='DAT-STRESS-SYNTHETIC';data['title']='KIỂM THỬ TẢI PDF — DỮ LIỆU GIẢ LẬP';data['limitations']=['Chỉ kiểm thử tải phần mềm. Logo DAT thật; thông số giả lập; bản vẽ không bắt buộc. Không dùng trong kỹ thuật.']
  row=data['sections'][5]['rows'][0]
  for i in range(650):
   r=copy.deepcopy(row);r['field_id']='stress_field_'+str(i);r['parameter']='Dòng kiểm thử '+str(i+1);data['sections'][5]['rows'].append(r)
  runtime.dump(t.RuntimeTests.data,data)
  result=runtime.prepare(package,t.RuntimeTests.data,out/'report-run',excel=True)
  assert result['pages']>50, 'Stress fixture did not reach target page count'
  runtime.verify_run(out/'report-run')
  summary={'status':'PASS','scope':'SYNTHETIC_LOAD_TEST','pages':result['pages'],'drawings':0,'visual_review':'NOT_ATTESTED','technical_approval':False,'result_manifest':'report-run/run-manifest.json'}
  runtime.dump(out/'stress-summary.json',summary);print(json.dumps(summary));return 0
 finally:t.RuntimeTests.tearDownClass()

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--package',required=True);p.add_argument('--out',required=True);a=p.parse_args();raise SystemExit(run(a.package,a.out))
