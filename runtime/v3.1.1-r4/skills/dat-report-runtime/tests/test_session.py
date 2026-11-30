import copy,json,pathlib,sys,tempfile,unittest,zipfile
from unittest.mock import patch
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'skills/dat-report-runtime/scripts'))
import dat_session as s

def fixture():
    r={'products':[{'id':'A','scope':'SERIES'}],'sources':[{'id':'S','checked':True}],'branches':[{'id':'B','product_id':'A','status':'READ','expected_ids':['V1','V2']}],'variants':[{'id':x,'product_id':'A','branch_id':'B'} for x in ('V1','V2')]}
    e={'source_id':'S','locator':'table 2 p.5'}
    l={'products':[{'product_id':'A','source_search_complete':True,'scope_evidence':e,'branches':[{'branch_id':'B','published_variant_ids':['V1','V2'],'table_read_complete':True,'evidence':e}]}]}
    return r,l
class Tests(unittest.TestCase):
    def test_inventory_pass(self):self.assertEqual(s.inventory(*fixture())['status'],'PASS_DECLARED_COVERAGE')
    def test_sku_only_not_applicable(self):
        r,l=fixture();r['products'][0]['scope']='SKU';self.assertEqual(s.inventory(r,l)['status'],'NOT_APPLICABLE')
    def test_missing_variant(self):
        r,l=fixture();r['variants'].pop();self.assertEqual(s.inventory(r,l)['branches'][0]['missing'],['V2'])
    def test_missing_ledger(self):self.assertEqual(s.inventory(fixture()[0],{})['status'],'PARTIAL')
    def test_incomplete_scope(self):
        r,l=fixture();l['products'][0]['source_search_complete']=False;self.assertEqual(s.inventory(r,l)['status'],'PARTIAL')
    def test_unchecked_source(self):
        r,l=fixture();r['sources'][0]['checked']=False;self.assertEqual(s.inventory(r,l)['status'],'PARTIAL')
    def test_duplicate_ids(self):
        r,l=fixture();l['products'][0]['branches'][0]['published_variant_ids'].append('V1');self.assertRaises(ValueError,s.inventory,r,l)
    def test_missing_branch(self):
        r,l=fixture();l['products'][0]['branches']=[];self.assertEqual(s.inventory(r,l)['status'],'PARTIAL')
    def test_zip_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/'bad.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('../escape','bad')
            with self.assertRaises(ValueError):
                with s.package(p):pass
    def test_integrity(self):self.assertGreater(s.integrity(ROOT),8)
    def test_hash_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);(p/'a').write_text('bad');s.dump(p/'session-manifest.json',{'format':1,'files':{'a':'0'*64}})
            self.assertRaises(ValueError,s.integrity,p)
    def test_engineering_independent_of_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);jobs=p/'jobs.json';s.dump(jobs,{'jobs':[{'mode':'normalize','request':{'value':'22','unit':'kW','field_id':'rated_power'}}]})
            out=p/'run';out.mkdir();original=s.invoke
            def mocked(root,script,args,log,timeout=180):
                if script.endswith('dat_runtime.py'):return {'status':'BLOCKED','reason':'synthetic missing PDF dependency'}
                return original(root,script,args,log,timeout)
            with patch.object(s,'invoke',side_effect=mocked):r=s.execute(ROOT,out,jobs_path=jobs)
            self.assertEqual(r['runtime']['status'],'BLOCKED');self.assertEqual(r['engineering']['status'],'EXECUTED_NOT_APPROVED');self.assertEqual(s.load(out/'engineering-001/result.json')['value'],'22000')
    def test_complete_blocked_on_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);report=p/'r.json';r,_=fixture();r['state']='COMPLETE';s.dump(report,r);out=p/'out';out.mkdir()
            with patch.object(s,'invoke',return_value={'status':'EXECUTED','exit_code':0,'result':{'status':'PASS'}}) as proc:res=s.execute(ROOT,out,report_path=report)
            self.assertEqual(proc.call_count,1);self.assertEqual(res['report']['status'],'BLOCKED')
if __name__=='__main__':unittest.main(verbosity=2)
