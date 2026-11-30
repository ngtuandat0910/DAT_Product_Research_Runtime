import sys, pathlib, tempfile, unittest, json
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import dat_acceptance as a
class TestAcceptance(unittest.TestCase):
 def test_pointer(self):self.assertEqual(a.pointer({'a/b':[{'~':4}]},'/a~1b/0/~0'),4)
 def test_missing(self):self.assertFalse(a.checks({},[{'pointer':'/x','equals':None}])[0]['pass_'])
 def test_strict_type(self):self.assertFalse(a.checks({'x':True},[{'pointer':'/x','equals':1}])[0]['pass_'])
 def test_duplicate(self):
  with self.assertRaises(ValueError):a.checks({},[{'pointer':'/x','equals':0}]*2)
 def test_empty_expectations(self):
  with self.assertRaises(ValueError):a.checks({},[])
 def test_gate(self):
  self.assertEqual(a.release_gate([{'status':'PASS'},{'status':'BLOCKED'}]),'BLOCKED')
  self.assertEqual(a.release_gate([{'status':'FAIL'},{'status':'BLOCKED'}]),'FAIL')
 def test_path_escape(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):a.safe(d,'../x')
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'result';a.dump(p,{})
   with self.assertRaises(FileExistsError):a.dump(p,{'new':True})
 def test_missing_suite(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(a.suite(pathlib.Path(d),'legacy',pathlib.Path(d))['status'],'BLOCKED')
 def test_missing_review(self):
  with tempfile.TemporaryDirectory() as d:
   base=pathlib.Path(d);(base/'q.json').write_text('{}');(base/'r.json').write_text('{}')
   result=a.golden_case(base,{'id':'TC01','mode':'match','request':'q.json','records':'r.json'},base,base,True);self.assertEqual(result['status'],'BLOCKED')
 def test_stress_missing_fixture(self):
  with tempfile.TemporaryDirectory() as d:
   self.assertEqual(a.stress_case(pathlib.Path(d),pathlib.Path(d),{'status':'PASS'})['status'],'BLOCKED')
 def test_stress_preflight_blocked(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(a.stress_case(pathlib.Path(d),pathlib.Path(d),{'status':'BLOCKED'})['status'],'BLOCKED')
 def test_stress_assertion_fail(self):self.assertEqual(a.stress_status(1,{}),'FAIL')
 def test_stress_status(self):
  self.assertEqual(a.stress_status(2,{'status':'BLOCKED'}),'BLOCKED');self.assertEqual(a.stress_status(124,{}),'BLOCKED');self.assertEqual(a.stress_status(0,{'status':'PASS','pages':51}),'PASS')
if __name__=='__main__':unittest.main(verbosity=2)
