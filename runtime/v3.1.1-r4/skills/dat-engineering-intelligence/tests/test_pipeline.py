"""Integration using actual V2.5 SQLite ingest + review; synthetic fixture, never real SKU evidence."""
import pathlib,sys,tempfile,unittest,json
import fitz
here=pathlib.Path(__file__).resolve();sys.path.insert(0,str(here.parents[1]/'scripts'));sys.path.insert(0,str(here.parents[2]/'dat-pdf-sku/scripts'))
import dat_intelligence as e
import dat_pdf_sku as db
from test_intelligence import ident,VFD,COND,req
class Pipeline(unittest.TestCase):
 def test_actual_sqlite_lookup_to_screen(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);pdf=p/'synthetic.pdf';sqlite=p/'sku.sqlite';a=ident();rows=[]
   with fitz.open() as doc:
    pg=doc.new_page();y=60
    for f,(v,u) in VFD.items():
     evidence=a['sku']+' '+f+' '+v+' '+u
     pg.insert_text((50,y),evidence);y+=24
     rows.append({**a,'field_id':f,'raw_value':v,'unit':u,'condition':COND,'page':1,'evidence_text':evidence.strip()})
    doc.save(pdf)
   batch={'document':{'sha256':db.digest(pdf.read_bytes()),'title':'SYNTHETIC TEST ONLY','revision':'R1','source_url':'local synthetic fixture','manufacturer':a['manufacturer'],'series':a['series'],'category':'VFD'},'candidates':rows}
   self.assertEqual(db.ingest(sqlite,pdf,batch)['inserted'],len(rows))
   lookup=lambda:db.lookup(sqlite,a['manufacturer'],a['series'],a['sku'])['records']
   self.assertEqual(e.screen(e.Store(lookup()),req(a,VFD))['results'][0]['status'],'INSUFFICIENT')
   for row in lookup():db.review(sqlite,row['id'],pdf,'synthetic fixture test','Verified synthetic page layout and field; not product facts')
   result=e.screen(e.Store(lookup()),req(a,VFD));self.assertEqual(result['results'][0]['status'],'SCREEN_PASS');self.assertEqual(result['decision'],'NOT_A_REPLACEMENT_APPROVAL')
if __name__=='__main__':unittest.main(verbosity=2)
