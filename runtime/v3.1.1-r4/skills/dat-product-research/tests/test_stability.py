"""Synthetic regression of new V2.2 controls; not evidence of real product compatibility."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from stability import audit, combine, gate_ids
import dat_engine_v22 as cli

DETAILS={'VFD':{'5':['sku_equivalence'],'6':['output_current']}}
BASE={'valid':True,'errors':[],'missing':[],'warnings':[]}

def fixture():
    products=[{'id':x,'manufacturer':'Brand '+x,'category':'VFD','scope':'SKU'} for x in 'AB']
    sources=[{'id':x,'manufacturer':'Brand '+x,'checked':True,'type':'OFFICIAL'} for x in 'AB']
    e=lambda x:[{'source_id':x,'locator':'PDF p. 10'}]
    variants=[{'id':x+'v','product_id':x,'sku':'SKU-'+x,'voltage':'400V','duty':'HD','frame':'F1','evidence':e(x)} for x in 'AB']
    sections=[{'id':sid,'rows':[{'field_id':f,'cells':[{'product_id':x,'variant_ids':[x+'v'],'status':'VERIFIED','condition':'Heavy Duty 400V','value':'value-'+x,'unit':'A','evidence':e(x)} for x in 'AB']}]} for sid,f in ((5,'sku_equivalence'),(6,'output_current'))]
    gates=[]; decisions=[]
    for direction in ('A -> B','B -> A'):
        decisions.append({'direction':direction,'classification':'DIRECT','scope':'SKU','reason':'Synthetic fixture only'})
        for gid in sorted(gate_ids('VFD','VFD')):
            gates.append({'direction':direction,'requirement':'['+gid+'] verified fixture','status':'PASS','evidence':e('A')+e('B'),'action':'Fixture only'})
    return dict(products=products,sources=sources,variants=variants,sections=sections,gates=gates,decisions=decisions,mode='COMPARE',state='COMPLETE')

class StabilityTests(unittest.TestCase):
    def setUp(self): self.d=fixture()
    def result(self): return combine(BASE,self.d,DETAILS)
    def test_complete(self): self.assertTrue(self.result()['valid'])
    def test_single_pass_rejected_even_draft(self):
        self.d['state']='DRAFT'; self.d['gates']=self.d['gates'][:1]; self.assertFalse(self.result()['valid'])
    def test_missing_safety_gate(self):
        self.d['gates']=[g for g in self.d['gates'] if not g['requirement'].startswith('[SAFETY]')]; self.assertFalse(self.result()['valid'])
    def test_na_safety_rejected(self):
        for g in self.d['gates']:
            if g['requirement'].startswith('[SAFETY]'):g.update(status='NOT_APPLICABLE',action='Synthetic rationale')
        self.assertFalse(self.result()['valid'])
    def test_wrong_direction(self):
        self.d['decisions'][0]['direction']='X -> B'; self.assertFalse(self.result()['valid'])
    def test_missing_reverse(self):
        self.d['decisions'].pop(); self.d['gates']=[g for g in self.d['gates'] if g['direction']=='A -> B']; self.assertFalse(self.result()['valid'])
    def test_duplicate_gate(self): self.d['gates'].append(copy.deepcopy(self.d['gates'][0])); self.assertFalse(self.result()['valid'])
    def test_unknown_gate(self): self.d['gates'][0]['requirement']='[FAKE] fake'; self.assertFalse(self.result()['valid'])
    def test_unknown_condition(self): self.d['gates'][0]['status']='UNKNOWN'; self.assertFalse(self.result()['valid'])
    def test_direct_series(self): self.d['decisions'][0]['scope']='SERIES'; self.assertFalse(self.result()['valid'])
    def test_direct_site(self): self.d['decisions'][0]['scope']='SITE';self.assertFalse(self.result()['valid'])
    def test_same_manufacturer_wrong_product_source(self):
        self.d['products'][1]['manufacturer']='Brand A';self.d['sources'][1]['manufacturer']='Brand A';self.d['gates'][0]['evidence'].pop();self.assertFalse(self.result()['valid'])
    def test_direct_series_product(self): self.d['products'][0]['scope']='SERIES'; self.assertFalse(self.result()['valid'])
    def test_direct_multivariant(self):
        v=copy.deepcopy(self.d['variants'][0]);v.update(id='Av2',sku='SKU-A2');self.d['variants'].append(v);self.assertFalse(self.result()['valid'])
    def test_gate_both_sources(self): self.d['gates'][0]['evidence'].pop(); self.assertFalse(self.result()['valid'])
    def test_unchecked_source(self): self.d['sources'][0]['checked']=False; self.assertFalse(self.result()['valid'])
    def test_secondary_only(self): self.d['sources'][0]['type']='SECONDARY'; self.assertFalse(self.result()['valid'])
    def test_missing_field(self): self.d['sections'].pop(); self.assertFalse(self.result()['valid'])
    def test_unverified_field(self): self.d['sections'][1]['rows'][0]['cells'][0]['status']='USER_SUPPLIED'; self.assertFalse(self.result()['valid'])
    def test_false_na(self):
        self.d['sections'][1]['rows'][0]['cells'][0].update(status='NOT_APPLICABLE',evidence=[],condition='NA');self.assertFalse(self.result()['valid'])
    def test_conflicting_claims(self):
        r=copy.deepcopy(self.d['sections'][1]['rows'][0]);r['cells'][0]['value']='another';self.d['sections'][1]['rows'].append(r);self.assertFalse(self.result()['valid'])
    def test_duplicate_variant(self):
        v=copy.deepcopy(self.d['variants'][0]);v['id']='Av2';self.d['variants'].append(v);self.assertFalse(self.result()['valid'])
    def test_honest_draft(self):
        self.d['state']='DRAFT';self.d['gates']=[]
        for d in self.d['decisions']:d['classification']='INSUFFICIENT'
        result=self.result();self.assertTrue(result['valid']);self.assertTrue(result['missing'])
    def test_baseline_failure(self):
        self.assertFalse(combine({'valid':False,'errors':['schema fail']}, {}, DETAILS)['valid'])
    def test_baseline_gap_direct(self):
        self.assertFalse(combine(dict(BASE,missing=['missing drawing']),self.d,DETAILS)['valid'])
    def test_other_category_rules(self):
        self.assertIn('PROGRAM_MIGRATION',gate_ids('PLC','PLC'));self.assertIn('CABLE_PINOUT',gate_ids('SERVO','SERVO'));self.assertIn('DISPLAY_CUTOUT',gate_ids('HMI','HMI'))
    def test_no_fake_conditional(self): self.d['decisions'][0]['classification']='CONDITIONAL';self.assertFalse(self.result()['valid'])
    def test_incompatible_requires_fail(self): self.d['decisions'][0]['classification']='INCOMPATIBLE';self.assertFalse(self.result()['valid'])
    def test_retrofit_requires_change(self): self.d['decisions'][0]['classification']='RETROFIT';self.assertFalse(self.result()['valid'])
    def test_wrapper_validation(self):
        backend=SimpleNamespace(verify=lambda *a: BASE, report=lambda *a:None, check_pdf=lambda *a:dict(valid=True,errors=[]), excel=lambda *a:None, DETAIL_FIELDS=DETAILS,SECTIONS=['a','b'])
        cli.configure_backend(backend);self.d['gates']=[];self.assertFalse(backend.verify(self.d)['valid'])
    def test_atomic_output_preserves_old_on_failure(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'report.pdf';p.write_bytes(b'old')
            def bad(stage): stage.write_bytes(b'bad');return {'valid':False}
            with self.assertRaises(ValueError):cli.atomic_output(p,bad)
            self.assertEqual(p.read_bytes(),b'old')
    def test_atomic_output_success(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'report.pdf'
            def good(stage):stage.write_bytes(b'new');return {'valid':True}
            cli.atomic_output(p,good);self.assertEqual(p.read_bytes(),b'new')
    def test_atomic_output_no_artifact(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):cli.atomic_output(Path(td)/'report.pdf',lambda _:None)
    def test_preflight_missing_assets(self):
        with tempfile.TemporaryDirectory() as td:
            r=cli.preflight(Path(td));self.assertFalse(r['valid']);self.assertFalse(r['logo_readable']);self.assertIn('scripts/dat_engine.py',r['missing_files'])
    def test_fonts(self):
        a,b=cli.font_paths();self.assertTrue(a.is_file() and b.is_file())
    def test_font_pair_required(self):
        with self.assertRaises(ValueError):cli.font_paths('abc',None)
    def test_logo_override_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);(r/'assets').mkdir();(r/'assets/dat-logo.png').write_bytes(b'original');(r/'other.png').write_bytes(b'wrong')
            with patch.object(cli,'ROOT',r):
                with self.assertRaises(ValueError):cli.canonical_logo(r/'other.png')
    def test_pdf_marker_coverage(self):
        import fitz
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'r.pdf';d=fitz.open();page=d.new_page();page.insert_text((40,50),'05. Section five\n06. Section six\nAv Bv SKU-A SKU-B');d.save(p);d.close()
            sections=['dummy']*4+['Section five','Section six'];self.assertTrue(cli.artifact_coverage(p,self.d,sections)['valid'])
            self.d['variants'][0]['sku']='not in pdf';self.assertFalse(cli.artifact_coverage(p,self.d,sections)['valid'])

if __name__=='__main__':unittest.main(verbosity=2)
