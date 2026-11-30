#!/usr/bin/env python3
"""DAT 2.5: local PDF evidence extraction + SKU candidate store. No network/write-back."""
import argparse, hashlib, json, pathlib, re, sqlite3, sys, tempfile, os, unicodedata, datetime
import fitz

VERSION='2.5.0'
MAX_BYTES=100*1024*1024
MAX_PAGES=2000
FIELDS=('manufacturer','category','series','sku','revision_context','region','duty','voltage_class','frame','field_id','raw_value','unit','condition','page','evidence_text')
KEY=FIELDS[:10]+('unit','condition')

def norm(x): return ' '.join(unicodedata.normalize('NFC',x).split())
def digest(b): return hashlib.sha256(b).hexdigest()
def read_json(p): return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))
def write_json(p, obj):
    p=pathlib.Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=p.parent,delete=False) as f:
        tmp=f.name
        try: json.dump(obj,f,ensure_ascii=False,indent=2)
        except BaseException: os.unlink(tmp); raise
    try: os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def extract(pdf, start=1, end=None):
    p=pathlib.Path(pdf)
    if p.stat().st_size>MAX_BYTES: raise ValueError('PDF exceeds size limit')
    raw=p.read_bytes()
    if len(raw)>MAX_BYTES or not raw.startswith(b'%PDF-'): raise ValueError('Invalid PDF or size limit')
    with fitz.open(stream=raw,filetype='pdf') as doc:
        if doc.needs_pass or not 1<=len(doc)<=MAX_PAGES: raise ValueError('Encrypted/empty/oversized PDF')
        end=len(doc) if end is None else end
        if not 1<=start<=end<=len(doc): raise ValueError('Invalid page range')
        pages=[]
        for i in range(start-1,end):
            pg=doc[i]; text=pg.get_text(sort=True); tables=[]; warning=None
            if not hasattr(pg,'find_tables'): warning='TABLE_API_UNAVAILABLE'
            elif text.strip():
                try:
                    for t in pg.find_tables().tables:
                        tables.append({'bbox':list(t.bbox),'rows':t.extract()})
                except Exception: warning='TABLE_EXTRACTION_FAILED'
            pages.append({'page':i+1,'printed_label':pg.get_label() or None,'width':pg.rect.width,'height':pg.rect.height,'rotation':pg.rotation,'text':text,'tables':tables,'status':'TEXT_EXTRACTED' if text.strip() else 'NO_TEXT_VISUAL_REVIEW_REQUIRED','warning':warning})
        return {'version':VERSION,'sha256':digest(raw),'page_count':len(doc),'range':[start,end],'pages':pages,'status':'UNREVIEWED_EXTRACTION','note':'Physical PDF pages are 1-based; tables may be wrong; inspect original visually. No OCR or automatic SKU inference.'}

def connect(path):
    c=sqlite3.connect(path); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''CREATE TABLE IF NOT EXISTS documents(sha256 TEXT PRIMARY KEY, title TEXT NOT NULL, revision TEXT NOT NULL, source_url TEXT NOT NULL, page_count INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS facts(id TEXT PRIMARY KEY, document_sha TEXT NOT NULL REFERENCES documents(sha256), identity_key TEXT NOT NULL, value_json TEXT NOT NULL, payload TEXT NOT NULL, review_state TEXT NOT NULL CHECK(review_state IN ('CANDIDATE','REVIEWED')), reviewer TEXT, reviewed_on TEXT);
    CREATE INDEX IF NOT EXISTS fact_identity ON facts(identity_key);
    CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, fact_id TEXT NOT NULL REFERENCES facts(id), reviewer TEXT NOT NULL, reviewed_on TEXT NOT NULL, note TEXT NOT NULL);''')
    return c

def objkey(row): return json.dumps([norm(row[k]) for k in KEY],ensure_ascii=False,separators=(',',':'))
def verify_candidate(row, pages, metadata):
    if set(row)!=set(FIELDS): raise ValueError('Candidate fields mismatch')
    for k in FIELDS:
        if k=='page': continue
        if not isinstance(row[k],str) or (k!='unit' and not norm(row[k])): raise ValueError('Empty/invalid '+k)
    if row['category'] not in ('VFD','PLC','HMI','SERVO') or not re.fullmatch('[a-z][a-z0-9_]*',row['field_id']): raise ValueError('Invalid category/field')
    if any(norm(row[k]).casefold() in ('unknown','n/a','?','-','not found','chưa rõ') for k in ('manufacturer','series','sku','revision_context','region')): raise ValueError('Unresolved SKU identity')
    if row['manufacturer']!=metadata['manufacturer'] or row['series']!=metadata['series'] or row['category']!=metadata['category']: raise ValueError('Wrong document applicability')
    if type(row['page']) is not int or row['page'] not in pages: raise ValueError('Invalid physical PDF page')
    page=pages[row['page']]; quote=norm(row['evidence_text']); sku=norm(row['sku']); value=norm(row['raw_value'])
    # Candidate must be tied to a single contiguous quote or a single extracted table row.
    contexts=[norm(page['text'])]+[norm(' '.join(str(x or '') for x in r)) for t in page['tables'] for r in t['rows']]
    if not any(quote in ctx for ctx in contexts): raise ValueError('Evidence not present on page')
    def token(x): return re.search(r'(?<![\w.\-])'+re.escape(x)+r'(?![\w.\-])',quote) is not None
    if not token(sku) or not token(value): raise ValueError('Exact SKU and value must occur in evidence; no inferred rows')
    return row

def ingest(db,pdf,batch):
    m=batch['document']; rows=batch['candidates']
    if set(m)!={'sha256','title','revision','source_url','manufacturer','series','category'}: raise ValueError('Document metadata mismatch')
    if any(not isinstance(v,str) or not norm(v) for v in m.values()): raise ValueError('Missing document metadata')
    if not isinstance(rows,list) or not rows: raise ValueError('Empty candidate batch')
    # Re-read original bytes, never trust externally supplied extraction JSON.
    ext=extract(pdf,min(r['page'] for r in rows),max(r['page'] for r in rows))
    if ext['sha256']!=m['sha256']: raise ValueError('Document SHA-256 mismatch')
    pages={p['page']:p for p in ext['pages']}; valid=[verify_candidate(r,pages,m) for r in rows]
    c=connect(db); inserted=0
    try:
        with c:
            old=c.execute('SELECT title,revision,source_url,page_count FROM documents WHERE sha256=?',(m['sha256'],)).fetchone()
            meta=(m['title'],m['revision'],m['source_url'],ext['page_count'])
            if old and tuple(old)!=meta: raise ValueError('Conflicting metadata for identical document hash')
            c.execute('INSERT OR IGNORE INTO documents VALUES(?,?,?,?,?)',(m['sha256'],*meta))
            for r in valid:
                payload=json.dumps(r,ensure_ascii=False,sort_keys=True); fid=digest((m['sha256']+payload).encode()); val=json.dumps(norm(r['raw_value']),ensure_ascii=False)
                inserted+=c.execute('INSERT OR IGNORE INTO facts(id,document_sha,identity_key,value_json,payload,review_state) VALUES(?,?,?,?,?,?)',(fid,m['sha256'],objkey(r),val,payload,'CANDIDATE')).rowcount
        return {'inserted':inserted,'duplicates':len(valid)-inserted,'status':'CANDIDATE_ONLY'}
    finally:c.close()

def lookup(db,manufacturer,series,sku=None):
    c=connect(db)
    try:
        out=[]
        for f in c.execute('SELECT f.*,d.title,d.revision,d.source_url FROM facts f JOIN documents d ON d.sha256=f.document_sha ORDER BY f.id'):
            r=json.loads(f['payload'])
            if (r['manufacturer'],r['series'])!=(manufacturer,series) or (sku is not None and r['sku']!=sku):continue
            conflict=c.execute('SELECT COUNT(DISTINCT value_json) FROM facts WHERE identity_key=?',(f['identity_key'],)).fetchone()[0]>1
            out.append({**r,'id':f['id'],'source_sha256':f['document_sha'],'source_title':f['title'],'source_revision':f['revision'],'source_url':f['source_url'],'review_state':'CONFLICT' if conflict else f['review_state'],'reviewer':f['reviewer'],'reviewed_on':f['reviewed_on']})
        return {'records':out,'coverage':'PARTIAL_OR_UNKNOWN','note':'Exact match only. No claim of full series coverage; recheck source before engineering use.'}
    finally:c.close()

def review(db,fid,pdf,reviewer,note):
    if not norm(reviewer) or not norm(note): raise ValueError('Reviewer and visual-review note required')
    c=connect(db)
    try:
        with c:
            f=c.execute('SELECT * FROM facts WHERE id=?',(fid,)).fetchone()
            if not f:raise ValueError('Unknown fact')
            r=json.loads(f['payload']); ext=extract(pdf,r['page'],r['page'])
            if ext['sha256']!=f['document_sha']:raise ValueError('Original PDF mismatch')
            if c.execute('SELECT COUNT(DISTINCT value_json) FROM facts WHERE identity_key=?',(f['identity_key'],)).fetchone()[0]>1:raise ValueError('Conflict: manual reconciliation required; no automatic override')
            verify_candidate(r,{p['page']:p for p in ext['pages']},r)
            date=datetime.datetime.now(datetime.timezone.utc).isoformat()
            c.execute('UPDATE facts SET review_state=?,reviewer=?,reviewed_on=? WHERE id=?',('REVIEWED',reviewer,date,fid))
            c.execute('INSERT INTO reviews(fact_id,reviewer,reviewed_on,note) VALUES(?,?,?,?)',(fid,reviewer,date,note))
        return {'id':fid,'status':'REVIEWED','note':'Human attestation recorded; not independent engineering approval.'}
    finally:c.close()

def main():
    p=argparse.ArgumentParser(); s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('extract');a.add_argument('pdf');a.add_argument('--start',type=int,default=1);a.add_argument('--end',type=int);a.add_argument('--out',required=True)
    a=s.add_parser('init');a.add_argument('db')
    a=s.add_parser('ingest');a.add_argument('db');a.add_argument('pdf');a.add_argument('batch')
    a=s.add_parser('lookup');a.add_argument('db');a.add_argument('--manufacturer',required=True);a.add_argument('--series',required=True);a.add_argument('--sku');a.add_argument('--out')
    a=s.add_parser('review');a.add_argument('db');a.add_argument('id');a.add_argument('pdf');a.add_argument('--reviewer',required=True);a.add_argument('--note',required=True);a.add_argument('--visual-confirmed',action='store_true')
    x=p.parse_args()
    try:
        if x.cmd=='extract':write_json(x.out,extract(x.pdf,x.start,x.end));r={'output':x.out,'status':'UNREVIEWED_EXTRACTION'}
        elif x.cmd=='init':connect(x.db).close();r={'status':'INITIALIZED'}
        elif x.cmd=='ingest':r=ingest(x.db,x.pdf,read_json(x.batch))
        elif x.cmd=='lookup':
            r=lookup(x.db,x.manufacturer,x.series,x.sku)
            if x.out:write_json(x.out,r)
        else:
            if not x.visual_confirmed:raise ValueError('Human visual confirmation required')
            r=review(x.db,x.id,x.pdf,x.reviewer,x.note)
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0
    except Exception as e:print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
