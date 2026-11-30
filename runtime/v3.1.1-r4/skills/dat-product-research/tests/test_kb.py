import copy, datetime as dt, pathlib, sys, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import dat_kb as kb
TODAY=dt.date(2026,11,29)
def fixture():
    # Synthetic test only; never publish or use as product facts.
    d=kb.read(kb.BASE/'catalog.json')
    d['sources']=[dict(id='S1',manufacturer='TEST',title='Test manual',revision='1',url='https://example.invalid/manual.pdf',sha256=None,accessed_on='2026-11-01',kind='OFFICIAL',public_metadata_allowed=True)]
    d['records']=[dict(id='R1',manufacturer='TEST',category='VFD',series='TEST200',sku='TEST200-A',scope='SKU',revision_context='1',region='TEST',field_id='output_current',raw_value='5',unit='A',condition='test only',evidence=[dict(source_id='S1',locator='PDF p. 3')],review_state='REVIEWED',reviewed_on='2026-11-02')]
    return d
class Tests(unittest.TestCase):
    def setUp(self):self.d=fixture();self.r=self.d['records'][0];self.s=self.d['sources'][0]
    def valid(self):return not kb.validate(self.d,TODAY)
    def lookup(self,**kw):return kb.lookup(self.d,'TEST','TEST200',today=TODAY,**kw)
    def test_empty(self):self.assertEqual(kb.validate(kb.read(kb.BASE/'catalog.json'),TODAY),[])
    def test_valid(self):self.assertTrue(self.valid())
    def test_no_hit(self):self.assertEqual(kb.lookup(self.d,'TEST','TEST200 Plus',today=TODAY)['count'],0)
    def test_wrong_sku(self):self.assertEqual(self.lookup(sku='TEST200-B')['count'],0)
    def test_wrong_region(self):self.assertEqual(self.lookup(region='OTHER')['count'],0)
    def test_wrong_revision(self):self.assertEqual(self.lookup(revision='2')['count'],0)
    def test_exact(self):
        a=self.lookup(sku='TEST200-A',region='TEST',revision='1')['results'][0];self.assertEqual(a['status'],'REVIEWED_CANDIDATE');self.assertFalse(a['live_verified'])
    def test_series_not_sku(self):
        self.r.update(scope='SERIES',sku=None);self.assertIn('SERIES_NOT_SKU',self.lookup(sku='TEST200-A')['results'][0]['flags'])
    def test_scope_mismatch(self):self.r['scope']='SERIES';self.assertFalse(self.valid())
    def test_unknown_source(self):self.r['evidence'][0]['source_id']='S2';self.assertFalse(self.valid())
    def test_wrong_manufacturer(self):self.s['manufacturer']='OTHER';self.assertFalse(self.valid())
    def test_secondary(self):self.s['kind']='SECONDARY';self.assertFalse(self.valid())
    def test_public_permission(self):self.s['public_metadata_allowed']=False;self.assertFalse(self.valid())
    def test_unsafe_url(self):self.s['url']='https://example.invalid/manual?token=secret';self.assertFalse(self.valid())
    def test_unknown_revision(self):self.s['revision']='unknown';self.assertFalse(self.valid())
    def test_invalid_locator(self):self.r['evidence'][0]['locator']='?';self.assertFalse(self.valid())
    def test_missing_review(self):self.r['reviewed_on']=None;self.assertFalse(self.valid())
    def test_future_review(self):self.r['reviewed_on']='2027-01-01';self.assertFalse(self.valid())
    def test_invalid_date(self):self.s['accessed_on']='2026-02-31';self.assertFalse(self.valid())
    def test_review_before_access(self):self.r['reviewed_on']='2026-10-01';self.assertFalse(self.valid())
    def test_stale(self):
        self.s['accessed_on']='2025-01-01';self.r['reviewed_on']='2025-01-02';self.assertIn('STALE_REVIEW',self.lookup()['results'][0]['flags'])
    def test_candidate(self):self.r['review_state']='CANDIDATE';self.assertIn('CANDIDATE',self.lookup()['results'][0]['flags'])
    def test_superseded(self):self.r['review_state']='SUPERSEDED';self.assertEqual(self.lookup()['count'],0)
    def test_conflict(self):
        other=copy.deepcopy(self.r);other.update(id='R2',raw_value='6',review_state='CONFLICT');self.d['records'].append(other);self.assertFalse(self.valid())
    def test_duplicate(self):self.d['records'].append(copy.deepcopy(self.r));self.assertFalse(self.valid())
    def test_logo_wrong(self):
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t)/'fake.png';p.write_bytes(b'not original');self.assertFalse(kb.check_logo(p)['valid'])
if __name__=='__main__':unittest.main(verbosity=2)
