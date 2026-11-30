import pathlib,sys,tempfile,unittest,copy
import fitz
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import dat_pdf_sku as d
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name);self.pdf=self.root/'fixture.pdf';self.db=self.root/'sku.sqlite'
  with fitz.open() as doc:
   p=doc.new_page();p.insert_text((50,50),'TEST-X1 45 A HD');p.insert_text((50,80),'TEST-X1 50 A HD');p.insert_text((50,110),'TEST-X10 100 A HD');doc.new_page();doc.save(self.pdf)
  self.batch={'document':dict(sha256=d.digest(self.pdf.read_bytes()),title='SYNTHETIC TEST',revision='T1',source_url='local fixture',manufacturer='TEST',series='TEST-X',category='VFD'),'candidates':[dict(manufacturer='TEST',category='VFD',series='TEST-X',sku='TEST-X1',revision_context='R1',region='Test region',duty='HD',voltage_class='400 V',frame='F1',field_id='output_current',raw_value='45',unit='A',condition='HD',page=1,evidence_text='TEST-X1 45 A HD')]}
 def tearDown(self):self.tmp.cleanup()
 def ingest(self,b=None):return d.ingest(self.db,self.pdf,self.batch if b is None else b)
 def lookup(self):return d.lookup(self.db,'TEST','TEST-X','TEST-X1')['records']
 def test_extract(self):self.assertEqual(d.extract(self.pdf)['page_count'],2)
 def test_no_text(self):self.assertEqual(d.extract(self.pdf)['pages'][1]['status'],'NO_TEXT_VISUAL_REVIEW_REQUIRED')
 def test_range(self):
  with self.assertRaises(ValueError):d.extract(self.pdf,2,1)
 def test_candidate(self):self.assertEqual(self.ingest()['inserted'],1);self.assertEqual(self.lookup()[0]['review_state'],'CANDIDATE')
 def test_duplicate(self):self.ingest();self.assertEqual(self.ingest()['duplicates'],1)
 def test_sha(self):
  self.batch['document']['sha256']='bad'
  with self.assertRaises(ValueError):self.ingest()
 def test_wrong_page(self):
  self.batch['candidates'][0]['page']=2
  with self.assertRaises(ValueError):self.ingest()
 def test_wrong_series(self):
  self.batch['candidates'][0]['series']='OTHER'
  with self.assertRaises(ValueError):self.ingest()
 def test_fake_value(self):
  self.batch['candidates'][0]['raw_value']='999'
  with self.assertRaises(ValueError):self.ingest()
 def test_near_sku(self):
  self.batch['candidates'][0].update(raw_value='100',evidence_text='TEST-X10 100 A HD')
  with self.assertRaises(ValueError):self.ingest()
 def test_exact_lookup(self):self.ingest();self.assertEqual(d.lookup(self.db,'TEST','TEST-X','TEST-X10')['records'],[])
 def test_conflict(self):
  self.ingest();self.batch['candidates'][0].update(raw_value='50',evidence_text='TEST-X1 50 A HD');self.ingest();self.assertEqual({r['review_state'] for r in self.lookup()},{'CONFLICT'})
  with self.assertRaises(ValueError):d.review(self.db,self.lookup()[0]['id'],self.pdf,'Tester','Synthetic review')
 def test_review(self):self.ingest();d.review(self.db,self.lookup()[0]['id'],self.pdf,'Tester','Synthetic page checked');self.assertEqual(self.lookup()[0]['review_state'],'REVIEWED')
 def test_unknown_revision(self):
  self.batch['candidates'][0]['revision_context']='unknown'
  with self.assertRaises(ValueError):self.ingest()
 def test_batch_atomic(self):
  b=copy.deepcopy(self.batch['candidates'][0]);b['raw_value']='999';self.batch['candidates'].append(b)
  with self.assertRaises(ValueError):self.ingest()
  self.assertEqual(self.lookup(),[])
 def test_duty_separate(self):
  self.ingest();self.batch['candidates'][0].update(raw_value='50',evidence_text='TEST-X1 50 A HD',duty='ND');self.ingest();self.assertEqual({r['review_state'] for r in self.lookup()},{'CANDIDATE'})
if __name__=='__main__':unittest.main(verbosity=2)
