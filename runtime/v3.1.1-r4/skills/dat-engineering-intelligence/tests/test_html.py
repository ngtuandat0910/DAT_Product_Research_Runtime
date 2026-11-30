"""Actual canonical report runtime + HTML review test, synthetic engineering data only."""
import sys,pathlib,tempfile,unittest,json,shutil
HERE=pathlib.Path(__file__).resolve();ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parents[1]/'scripts'));sys.path.insert(0,str(ROOT/'skills/dat-report-runtime/tests'))
import dat_report_html as h
import test_runtime as fixture
class HtmlIntegration(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  fixture.RuntimeTests.setUpClass();cls.f=fixture.RuntimeTests;cls.t=tempfile.TemporaryDirectory();cls.p=pathlib.Path(cls.t.name);cls.data=cls.p/'report.json';d=cls.f.report.copy();d['title']='SYNTHETIC <script>TEST</script>';h.rt.dump(cls.data,d);shutil.copyfile(cls.f.drawing,cls.p/cls.f.drawing.name);cls.report_run=cls.p/'run';h.rt.prepare(ROOT,cls.data,cls.report_run,True)
 @classmethod
 def tearDownClass(cls):cls.t.cleanup();cls.f.tearDownClass()
 def test_same_input_html_with_real_logo(self):
  o=self.p/'review.html';r=h.render(ROOT,self.data,self.report_run,o);s=o.read_text();self.assertEqual(r['status'],'HTML_REVIEW_WRITTEN');self.assertIn('&lt;script&gt;TEST&lt;/script&gt;',s);self.assertNotIn('<script>',s);self.assertIn('data:image/png;base64,',s);self.assertEqual(s.count('<section>'),20);self.assertIn('CHƯA PHÊ DUYỆT SITE',s);self.assertFalse(r['technical_approval'])
 def test_changed_input_rejected(self):
  bad=self.p/'changed.json';d=json.loads(self.data.read_text());d['revision']='changed';h.rt.dump(bad,d)
  with self.assertRaises(h.rt.Blocked):h.render(ROOT,bad,self.report_run,self.p/'bad.html')
 def test_no_overwrite(self):
  o=self.p/'old.html';o.write_text('old')
  with self.assertRaises(h.rt.Blocked):h.render(ROOT,self.data,self.report_run,o)
  self.assertEqual(o.read_text(),'old')
if __name__=='__main__':unittest.main(verbosity=2)
