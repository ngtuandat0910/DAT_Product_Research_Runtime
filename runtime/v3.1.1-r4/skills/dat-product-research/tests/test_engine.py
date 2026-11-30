import sys, pathlib, tempfile, unittest, copy, json, hashlib
from PIL import Image, ImageDraw
ROOT=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'scripts'))
import dat_engine as e
# Synthetic fixtures solely for software tests; not DAT logo or real industrial data.
def fixture():
    sources=[{'id':i,'manufacturer':'Hãng mẫu '+i,'title':'Tài liệu thử nghiệm '+i,'revision':'test','location':'fixture:'+i,'type':'OFFICIAL','checked':True} for i in ['A','B']]
    evidence=lambda i:[{'source_id':i,'locator':'trang mẫu 1'}]
    products=[{'id':i,'manufacturer':'Hãng mẫu','model':'TEST-'+i,'scope':'SERIES','category':'VFD'} for i in ['A','B']]
    branches=[{'id':i+'1','product_id':i,'label':'Nhánh kiểm thử','status':'READ','evidence':evidence(i),'expected_ids':[i+'v'],'note':'Dữ liệu giả lập'} for i in ['A','B']]
    variants=[{'id':i+'v','product_id':i,'branch_id':i+'1','sku':'TEST-'+i,'voltage':'mẫu','duty':'mẫu','current':'mẫu','power':'mẫu','frame':'F1','evidence':evidence(i)} for i in ['A','B']]
    row={'field_id':'test_field','parameter':'Thông số thử nghiệm','cells':[{'product_id':i,'variant_ids':[i+'v'],'value':'Dữ liệu thử nghiệm — tiếng Việt','unit':'','condition':'Điều kiện giả lập','status':'VERIFIED','evidence':evidence(i)} for i in ['A','B']],'impact':'Chỉ kiểm tra bố cục, không sử dụng để chọn thiết bị'}
    sections=[{'id':j,'status':'COMPLETE','note':'Nội dung kiểm thử tổng hợp. Không dùng trong hồ sơ thực tế.','rows':[copy.deepcopy(row) for _ in range(3)]} for j in range(1,21)]
    for sec in sections:
        for fid in e.DETAIL_FIELDS['VFD'].get(str(sec['id']),[]):
            rr=copy.deepcopy(row);rr['field_id']=fid;rr['parameter']=fid;sec['rows'].append(rr)
    drawings=[{'product_id':i,'frame_ids':['F1'],'source_id':i,'locator':'trang mẫu 2','caption':'Hình giả lập kiểm thử','path':'drawing.png'} for i in ['A','B']]
    return {'report_id':'R&D-CMP-001-TEST','revision':'1.0','title':'KIỂM THỬ — Không sử dụng kỹ thuật','date':'2026-11-28','mode':'COMPARE','state':'COMPLETE','conclusion':'Chỉ kiểm thử phần mềm, không có kết luận sản phẩm thực tế.','products':products,'sources':sources,'branches':branches,'variants':variants,'sections':sections,'drawings':drawings,'gates':[{'direction':'A sang B','requirement':'Kiểm tra mẫu','status':'PASS','evidence':evidence('A'),'action':'Không áp dụng thực tế'},{'direction':'B sang A','requirement':'Kiểm tra mẫu','status':'PASS','evidence':evidence('B'),'action':'Không áp dụng thực tế'}],'decisions':[{'direction':d,'classification':'DIRECT','scope':'SERIES','reason':'Dữ liệu thử nghiệm'} for d in ['A sang B','B sang A']],'limitations':[]}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=pathlib.Path(self.tmp.name);self.d=fixture()
        for name,size in [('drawing.png',(500,320)),('test-logo.png',(300,110))]:
            im=Image.new('RGB',size,'white');dr=ImageDraw.Draw(im);dr.rectangle((5,5,size[0]-5,size[1]-5),outline='black',width=3);dr.text((20,30),'TEST FIXTURE - NOT DAT',fill='black');im.save(self.p/name)
    def tearDown(self):self.tmp.cleanup()
    def valid(self):return e.verify(self.d,self.p)['valid']
    def test_valid(self):self.assertTrue(self.valid())
    def test_unknown_source(self):self.d['sections'][0]['rows'][0]['cells'][0]['evidence'][0]['source_id']='missing';self.assertFalse(self.valid())
    def test_unchecked_source(self):self.d['sources'][0]['checked']=False;self.assertFalse(self.valid())
    def test_missing_evidence(self):self.d['sections'][0]['rows'][0]['cells'][0]['evidence']=[];self.assertFalse(self.valid())
    def test_unknown_not_unsupported(self):c=self.d['sections'][0]['rows'][0]['cells'][0];c.update(status='NOT_FOUND',value='Không hỗ trợ',evidence=[]);self.assertFalse(self.valid())
    def test_conflict(self):self.d['sections'][0]['rows'][0]['cells'][0]['status']='CONFLICT';self.assertFalse(self.valid())
    def test_partial_series(self):self.d['branches'][0]['expected_ids'].append('unread');self.assertFalse(self.valid())
    def test_wrong_duty_branch(self):self.d['variants'][0]['branch_id']='B1';self.assertFalse(self.valid())
    def test_missing_section(self):self.d['sections'].pop();self.assertFalse(self.valid())
    def test_wrong_order(self):self.d['sections'][0]['rows'][0]['cells'].reverse();self.assertFalse(self.valid())
    def test_missing_drawing(self):self.d['drawings'].pop();self.assertTrue(self.valid()) # V3.1.1: optional
    def test_no_drawings(self):self.d['drawings']=[];self.assertTrue(self.valid())
    def test_missing_width_without_drawings(self):
        self.d['drawings']=[];self.d['sections'][9]['rows']=[r for r in self.d['sections'][9]['rows'] if r['field_id']!='width'];self.assertFalse(self.valid())
    def test_missing_dimension_evidence_without_drawings(self):
        self.d['drawings']=[];row=next(r for r in self.d['sections'][9]['rows'] if r['field_id']=='height');row['cells'][0]['evidence']=[];self.assertFalse(self.valid())
    def test_unreadable_drawing(self):self.d['drawings'][0]['path']='missing.png';self.assertFalse(self.valid())
    def test_draft(self):self.d['branches'][0]['expected_ids'].append('unread');self.d.update(state='DRAFT',limitations=['Thiếu nhánh SKU']);self.assertTrue(self.valid())
    def test_direct_with_fail(self):self.d['gates'][0]['status']='FAIL';self.assertFalse(self.valid())
    def test_drawing_escape(self):self.d['drawings'][0]['path']='../outside.png';self.assertFalse(self.valid())
    def test_missing_reverse_decision(self):self.d['decisions'].pop();self.assertFalse(self.valid())
    def test_no_logo_complete(self):
        with self.assertRaises(ValueError):e.report(self.d,self.p/'bad.pdf',self.p,self.p/'missing.png')
    def test_draft_no_logo(self):
        self.d.update(state='DRAFT',limitations=['Thiếu logo gốc']);r=e.report(self.d,self.p/'draft.pdf',self.p,self.p/'missing.png',allow_unbranded=True);self.assertTrue(r['valid'])
    def test_pdf_and_extract(self):
        pdf=self.p/'good.pdf';r=e.report(self.d,pdf,self.p,self.p/'test-logo.png');self.assertTrue(r['valid']);self.assertGreater(r['pages'],2)
        e.extract(pdf,self.p/'pages.json');self.assertEqual(len(e.load(self.p/'pages.json')['pages']),r['pages'])
        e.drawing(pdf,1,self.p/'crop',[0,0,200,100]);self.assertTrue((self.p/'crop.pdf').is_file());self.assertTrue((self.p/'crop.png').is_file())
    def test_missing_control_detail(self):
        self.d['sections'][6]['rows']=[r for r in self.d['sections'][6]['rows'] if r['field_id']!='pid'];self.assertFalse(self.valid())
    def test_missing_installation_detail(self):
        self.d['sections'][9]['rows']=[r for r in self.d['sections'][9]['rows'] if r['field_id']!='mounting_centers'];self.assertFalse(self.valid())
    def test_missing_technical_detail(self):
        self.d['sections'][5]['rows']=[r for r in self.d['sections'][5]['rows'] if r['field_id']!='output_current'];self.assertFalse(self.valid())
    def test_wrong_variant(self):self.d['sections'][5]['rows'][0]['cells'][0]['variant_ids']=['Bv'];self.assertFalse(self.valid())
    def test_missing_model_comparison(self):
        self.d['sections'][4]['rows']=[r for r in self.d['sections'][4]['rows'] if r['field_id']!='sku_equivalence'];self.assertFalse(self.valid())
    def test_real_logo(self):
        # Approved V2.6.1 asset, not an invented replacement or an alias of the old logo.
        logo=ROOT/'assets/dat-logo-user-20261129.png'
        self.assertTrue(logo.is_file());self.assertEqual(hashlib.sha256(logo.read_bytes()).hexdigest(),'0837f3d51e6d695337558b608ef53ff1193f723aa4a02959e70b62bb0dba4fa5')
        self.d['drawings']=[];pdf=self.p/'branded.pdf';result=e.report(self.d,pdf,self.p,logo);self.assertTrue(result['valid'])
    def test_blank_pdf(self):
        import fitz
        pdf=self.p/'blank.pdf';d=fitz.open();d.new_page();d.save(pdf);self.assertFalse(e.check_pdf(pdf)['valid'])
    def test_excel(self):
        from openpyxl import load_workbook
        self.d['sections'][0]['rows'][0]['cells'][0]['value']='=1+1';f=self.p/'data.xlsx';e.excel(self.d,f,self.p);wb=load_workbook(f);self.assertEqual(len(wb.sheetnames),9);self.assertEqual(wb['Thông số']['D2'].data_type,'s');self.assertEqual(wb['Thông số']['D2'].value,'=1+1')
if __name__=='__main__':unittest.main(verbosity=2)
