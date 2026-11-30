"""Runtime integration with real locked V2.2 code and explicitly synthetic assets/data.
Never ships a synthetic logo or uses it outside a temporary test lock override.
"""
import copy, hashlib, json, pathlib, shutil, sys, tarfile, tempfile, unittest, warnings, zipfile
from unittest.mock import patch
from PIL import Image,ImageDraw
ROOT=pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import dat_runtime as r
P=pathlib.Path

class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t=tempfile.TemporaryDirectory(); cls.work=P(cls.t.name);cls.pkg=cls.work/'recovered';cls.pkg.mkdir()
        for rel,(size,sha) in r.LOCK['files'].items():
            if rel==r.LOGO: continue
            src=ROOT/rel;assert src.is_file(),f'Missing canonical source: {rel}'
            assert src.stat().st_size==size and r.hashfile(src)==sha,rel
            dest=cls.pkg/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
        cls.logo=cls.work/'synthetic-test-logo.png';im=Image.new('RGB',(320,110),'white');d=ImageDraw.Draw(im);d.rectangle((4,4,316,106),outline='black',width=3);d.text((15,40),'TEST ONLY - NOT DAT LOGO',fill='black');im.save(cls.logo)
        cls.logo_lock=[cls.logo.stat().st_size,r.hashfile(cls.logo)]
        cls.data=cls.work/'report.json';cls.drawing=cls.work/'test-drawing.png';im=Image.new('RGB',(650,360),'white');d=ImageDraw.Draw(im);d.rectangle((35,45,615,315),outline='black',width=3);d.text((80,160),'SYNTHETIC DRAWING - NOT A REAL DEVICE',fill='black');im.save(cls.drawing)
        products=[{'id':x,'manufacturer':'TEST '+x,'model':'FIXTURE-'+x,'scope':'SKU','category':'VFD'} for x in 'AB']
        ev=lambda x:[{'source_id':x,'locator':'Synthetic test page 1'}]
        sources=[{'id':x,'manufacturer':'TEST '+x,'title':'Synthetic source '+x,'revision':'TEST','location':'fixture:'+x,'type':'USER_SUPPLIED','checked':True} for x in 'AB']
        branches=[{'id':x+'1','product_id':x,'label':'Fixture branch','status':'READ','evidence':ev(x),'expected_ids':[x+'v'],'note':'Synthetic data only'} for x in 'AB']
        variants=[{'id':x+'v','product_id':x,'branch_id':x+'1','sku':'TEST-SKU-'+x,'voltage':'test','duty':'test','current':'test','power':'test','frame':'F1','evidence':ev(x)} for x in 'AB']
        details=json.loads((cls.pkg/r.BASE/'references/detail-fields.json').read_text())['VFD']
        sections=[]
        for sid in range(1,21):
            rows=[]
            for fid in details.get(str(sid),['fixture_note']):
                rows.append({'field_id':fid,'parameter':fid,'cells':[{'product_id':x,'variant_ids':[x+'v'],'value':'TEST-SKU-'+x if fid=='sku_equivalence' else 'Dữ liệu giả lập — không dùng để chọn thiết bị','unit':'','condition':'Chỉ kiểm thử phần mềm','status':'VERIFIED','evidence':ev(x)} for x in 'AB'],'impact':'Không có kết luận kỹ thuật thực tế'})
            sections.append({'id':sid,'status':'PARTIAL','note':'Nội dung kiểm thử tổng hợp; không phải hồ sơ kỹ thuật.','rows':rows})
        cls.report={'report_id':'DAT-TEST-RUNTIME','revision':'1.1','title':'KIỂM THỬ PHẦN MỀM — KHÔNG SỬ DỤNG KỸ THUẬT','date':'2026-11-29','mode':'COMPARE','state':'DRAFT','conclusion':'Chỉ kiểm tra xuất PDF, không kết luận sản phẩm thật.','products':products,'sources':sources,'branches':branches,'variants':variants,'sections':sections,'drawings':[{'product_id':x,'frame_ids':['F1'],'source_id':x,'locator':'Synthetic test page 2','caption':'Bản vẽ giả lập, không phải thiết bị thật','path':cls.drawing.name} for x in 'AB'],'gates':[],'decisions':[{'direction':a+' -> '+b,'classification':'INSUFFICIENT','scope':'SKU','reason':'Chỉ kiểm thử phần mềm'} for a,b in [('A','B'),('B','A')]],'limitations':['Logo, thông số và hình vẽ đều là fixture kiểm thử; không được sử dụng kỹ thuật.']}
        r.dump(cls.data,cls.report)
    @classmethod
    def tearDownClass(cls):cls.t.cleanup()
    def setUp(self):self.s=tempfile.TemporaryDirectory(dir=self.work);self.d=P(self.s.name)
    def tearDown(self):self.s.cleanup()
    def fixture_lock(self):return patch.dict(r.LOCK['files'],{r.LOGO:self.logo_lock})
    def archive(self,kind='zip',nested=False,extra=None):
        pre='plugin/' if nested else ''; path=self.d/('package.zip' if kind=='zip' else 'package.tar.gz')
        if kind=='zip':
            with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
                for f in self.pkg.rglob('*'):
                    if f.is_file():z.write(f,pre+f.relative_to(self.pkg).as_posix())
                if extra:extra(z)
        else:
            with tarfile.open(path,'w:gz') as z:
                for f in self.pkg.rglob('*'):
                    if f.is_file():z.add(f,arcname=pre+f.relative_to(self.pkg).as_posix(),recursive=False)
        return path
    def test_canonical_text_lock(self):
        self.assertEqual(sum((self.pkg/x).is_file() for x in r.LOCK['files']),7)
        for rel,(size,sha) in r.LOCK['files'].items():
            if rel!=r.LOGO:self.assertEqual(r.hashfile(self.pkg/rel),sha)
    def test_original_logo_missing_blocks(self):
        with self.assertRaises(r.Blocked):r.preflight(self.pkg)
    def test_wrong_logo_blocks(self):
        with self.assertRaises(r.Blocked):r.preflight(self.pkg,self.logo)
    def test_directory_recovery(self):
        with self.fixture_lock(),r.stage_package(self.pkg,self.logo) as (root,info):
            self.assertEqual(len(info['locked_resources']),8);self.assertTrue((root/r.LOGO).is_file());self.assertTrue(info['reference_warnings'])
    def test_zip_recovery(self):
        with self.fixture_lock(),r.stage_package(self.archive(),self.logo) as (root,info):self.assertEqual(len(info['locked_resources']),8)
    def test_tar_recovery_nested(self):
        with self.fixture_lock(),r.stage_package(self.archive('tar',True),self.logo) as (root,info):self.assertEqual(len(info['locked_resources']),8)
    def test_zip_traversal_blocked(self):
        with self.fixture_lock(),self.assertRaises(r.Blocked):
            with r.stage_package(self.archive(extra=lambda z:z.writestr('../outside.py','bad')),self.logo):pass
    def test_duplicate_archive_blocked(self):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore');a=self.archive(extra=lambda z:z.writestr(r.CLI,'duplicate'))
        with self.fixture_lock(),self.assertRaises(r.Blocked):
            with r.stage_package(a,self.logo):pass
    def test_symlink_blocked(self):
        if sys.platform=='win32':self.skipTest('symlink permissions platform-specific')
        with self.fixture_lock():
            target=self.d/'copy';shutil.copytree(self.pkg,target);p=target/r.CLI;p.unlink();p.symlink_to(self.pkg/r.CLI)
            with self.assertRaises(r.Blocked):
                with r.stage_package(target,self.logo):pass
    def test_tamper_blocks(self):
        target=self.d/'copy';shutil.copytree(self.pkg,target);p=target/r.CLI;raw=p.read_bytes();p.write_bytes(b'X'+raw[1:])
        with self.fixture_lock(),self.assertRaises(r.Blocked):r.preflight(target,self.logo)
    def test_update_only_archive_blocks(self):
        p=self.d/'update.zip'
        with zipfile.ZipFile(p,'w') as z:z.writestr('manifest.json','{}')
        with self.fixture_lock(),self.assertRaises(r.Blocked):r.preflight(p,self.logo)
    def test_real_engine_preflight_fixture(self):
        with self.fixture_lock():
            x=r.preflight(self.pkg,self.logo);self.assertEqual(x['status'],'PASS');self.assertEqual(x['engine']['logo_sha256'],self.logo_lock[1])
    def test_real_engine_pdf_excel_and_review(self):
        out=self.d/'run'
        with self.fixture_lock():
            result=r.prepare(self.pkg,self.data,out,True,self.logo);self.assertGreater(result['pages'],4);self.assertEqual(result['status'],'PENDING_VISUAL_REVIEW');self.assertTrue((out/'DAT_data.xlsx').is_file());self.assertTrue((out/'DAT_report_REVIEW.pdf').is_file());self.assertGreaterEqual(len(result['previews']),3)
            self.assertEqual(r.attest(out,'TEST REVIEWER','Synthetic attestation plumbing test, not visual inspection',True)['status'],'VISUAL_REVIEW_ATTESTED')
            with self.assertRaises(FileExistsError):r.attest(out,'TEST REVIEWER','Duplicate',True)
    def test_schema_error_no_output(self):
        doc=copy.deepcopy(self.report);doc.pop('products');p=self.d/'invalid.json';r.dump(p,doc);shutil.copyfile(self.drawing,self.d/self.drawing.name);out=self.d/'run'
        with self.fixture_lock(),self.assertRaises(r.Blocked):r.prepare(self.pkg,p,out,False,self.logo)
        self.assertFalse(out.exists())
    def test_existing_output_untouched(self):
        out=self.d/'run';out.mkdir();old=out/'DAT_report_REVIEW.pdf';old.write_bytes(b'old')
        with self.fixture_lock(),self.assertRaises(r.Blocked):r.prepare(self.pkg,self.data,out,False,self.logo)
        self.assertEqual(old.read_bytes(),b'old')
    def test_modified_pdf_rejects_attestation(self):
        out=self.d/'run'
        with self.fixture_lock():
            r.prepare(self.pkg,self.data,out,False,self.logo);p=out/'DAT_report_REVIEW.pdf';p.write_bytes(p.read_bytes()+b'tamper')
            with self.assertRaises(r.Blocked):r.attest(out,'TEST','note',True)
    def test_visual_ack_required(self):
        with self.assertRaises(r.Blocked):r.attest(self.d,'TEST','note',False)
    def test_path_traversal_drawing_blocks(self):
        doc=copy.deepcopy(self.report);doc['drawings'][0]['path']='../x.png';p=self.d/'bad.json';r.dump(p,doc)
        with self.assertRaises(r.Blocked):r.snapshot_input(p,self.d/'input')
    def test_missing_drawing_blocks(self):
        doc=copy.deepcopy(self.report);doc['drawings'][0]['path']='missing.png';p=self.d/'bad.json';r.dump(p,doc)
        with self.assertRaises(r.Blocked):r.snapshot_input(p,self.d/'input')
if __name__=='__main__':unittest.main(verbosity=2)
