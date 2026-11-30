#!/usr/bin/env python3
"""Render an offline HTML review copy of the SAME validated V2.6.1 report input."""
import argparse, base64, html, json, pathlib, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'dat-report-runtime/scripts'))
import dat_runtime as rt
from PIL import Image

def e(x):return html.escape(str(x),quote=True)
def evidence(items):return '; '.join(f"{x['source_id']} — {x['locator']}" for x in items)
def table(headers,rows):
    if not rows:return '<p class="muted">Không có dữ liệu.</p>'
    return '<table><thead><tr>'+''.join('<th>'+e(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'
def image_uri(p):
    with Image.open(p) as im:
        fmt=im.format;im.verify()
    if fmt not in ('PNG','JPEG'):raise rt.Blocked('Only source PNG/JPEG drawings allowed')
    return 'data:image/'+('png' if fmt=='PNG' else 'jpeg')+';base64,'+base64.b64encode(p.read_bytes()).decode('ascii')

def render(package,data,run,out,logo=None):
    # Run output must be original, intact and produced by the canonical engine.
    run,m=rt.verify_run(run);out=pathlib.Path(out).resolve()
    if out.exists() or not out.parent.is_dir():raise rt.Blocked('Choose new HTML output path')
    with rt.stage_package(package,logo) as (root,resources),tempfile.TemporaryDirectory(prefix='dat30-html-') as t:
        if resources['locked_resources']!=m['package']['locked_resources']:raise rt.Blocked('Runtime resources differ from validated PDF run')
        snap,d,hashes=rt.snapshot_input(data,pathlib.Path(t)/'input')
        if hashes!=m['input_sha256'] or d['report_id']!=m['report_id'] or d['state']!=m['data_state']:raise rt.Blocked('Report input differs from validated PDF run')
        rt.run_engine(root,'validate',snap)
        titles=json.loads((root/rt.BASE/'references/sections.json').read_text(encoding='utf-8'))
        product_names=[p['manufacturer']+' '+p['model'] for p in d['products']]
        content=[f'<header><img alt="DAT" src="{image_uri(root/rt.LOGO)}"><p>R&D-CMP-001 · HTML REVIEW</p></header>',f'<h1>{e(d["title"])}</h1><p>{e(d["report_id"])} · Rev {e(d["revision"])} · {e(d["date"])}</p>',f'<p class="status">BẢN KIỂM TRA HTML — {e(d["state"])} — CHƯA PHÊ DUYỆT SITE</p><p>{e(d["conclusion"])}</p>', '<h2>Giới hạn</h2>'+''.join('<p>'+e(x)+'</p>' for x in d['limitations'])]
        for s in d['sections']:
            sid=s['id'];content += [f'<section><h2>{sid:02d}. {e(titles[sid-1])}</h2><p>{e(s["status"])} — {e(s["note"])}</p>']
            content.append(table(['Thông số / chức năng',*product_names,'Khác biệt / ảnh hưởng'],[[r['parameter'],*['\n'.join([c['value']+' '+c['unit'],c['condition'],c['status'],', '.join(c['variant_ids']),evidence(c['evidence'])]) for c in r['cells']],r['impact']] for r in s['rows']]))
            if sid==5:
                content += [table(['Nhánh','Sản phẩm','Phạm vi','Trạng thái','SKU dự kiến','Nguồn','Ghi chú'],[[x['id'],x['product_id'],x['label'],x['status'],', '.join(x['expected_ids']),evidence(x['evidence']),x['note']] for x in d['branches']]),table(['ID','Sản phẩm','SKU','Điện áp','Duty','Dòng','Công suất','Frame','Nguồn'],[[x[k] for k in ('id','product_id','sku','voltage','duty','current','power','frame')]+[evidence(x['evidence'])] for x in d['variants']])]
            if sid==15:
                content += [table(['Chiều','Kết luận','Phạm vi','Căn cứ'],[[x[k] for k in ('direction','classification','scope','reason')] for x in d['decisions']]),table(['Chiều','Điều kiện','Trạng thái','Việc cần làm','Nguồn'],[[x[k] for k in ('direction','requirement','status','action')]+[evidence(x['evidence'])] for x in d['gates']])]
            if sid==20:
                content.append(table(['Mã','Hãng','Tài liệu','Revision','Loại','Đã đọc','Đường dẫn'],[[x[k] for k in ('id','manufacturer','title','revision','type','checked','location')] for x in d['sources']]))
                for x in d['drawings']:
                    content.append(f'<figure><img alt="Bản vẽ nguồn" src="{image_uri(rt.safe_local(snap.parent,x["path"]))}"><figcaption>{e(x["caption"])} — {e(x["source_id"])} — {e(x["locator"])} — {e(", ".join(x["frame_ids"]))} — Hình không theo tỷ lệ.</figcaption></figure>')
            content.append('</section>')
        content.append('<footer>Input SHA-256: '+e(hashes['report-input.json'])+' · PDF SHA-256: '+e(m['files_sha256']['DAT_report_REVIEW.pdf'])+' · Không thay thế kiểm tra trực quan và nghiệm thu kỹ thuật.</footer>')
        doc='<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; img-src data:; style-src &apos;unsafe-inline&apos;"><title>'+e(d['title'])+'</title><style>body{font:15px/1.55 Arial,sans-serif;color:#123a60;background:#fff;max-width:1320px;margin:32px auto;padding:0 24px}header{display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #e87922}header img{width:150px;height:auto}h1{font-size:28px}h2{font-size:19px;border-bottom:1px solid #dbe3e9;padding-bottom:6px;margin-top:26px}.status{font-weight:bold;color:#9a440d}table{border-collapse:collapse;width:100%;margin:16px 0;table-layout:fixed}th{background:#123a60;color:#fff;text-align:left}th,td{padding:9px;border:1px solid #d9e2ea;vertical-align:top;overflow-wrap:anywhere;white-space:pre-wrap}tr:nth-child(even){background:#f2f6f8}figure{margin:24px 0}figure img{max-width:100%;max-height:850px}footer,.muted{color:#64748b;overflow-wrap:anywhere} @media print{body{margin:0;padding:0}thead{display:table-header-group}figure{break-inside:avoid}}</style></head><body>'+''.join(content)+'</body></html>'
        with out.open('x',encoding='utf-8') as f:f.write(doc)
        return {'status':'HTML_REVIEW_WRITTEN','sha256':rt.hashfile(out),'input_sha256':hashes['report-input.json'],'file':str(out),'technical_approval':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--package');p.add_argument('--logo');p.add_argument('--data',required=True);p.add_argument('--run',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    try:print(json.dumps(render(a.package,a.data,a.run,a.out,a.logo),ensure_ascii=False));return 0
    except Exception as exc:print(json.dumps({'status':'BLOCKED','error':str(exc)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
