#!/usr/bin/env python3
"""DAT research report CLI. Local deterministic checks; source semantics require human/AI verification."""
import argparse, json, sys, pathlib, re, hashlib, tempfile
from collections import Counter
ROOT=pathlib.Path(__file__).resolve().parent.parent
SCHEMA=ROOT/'references/report-schema.json'
DETAIL_FIELDS=json.loads((ROOT/'references/detail-fields.json').read_text(encoding='utf8'))
SECTIONS=json.loads((ROOT/'references/sections.json').read_text(encoding='utf8'))
LOGO=ROOT/'assets/dat-logo.png'
PROVEN={'VERIFIED','FAMILY_LEVEL','CONDITIONAL','CONFLICT','NOT_SUPPORTED'}
LABELS={'VERIFIED':'Đã xác minh','FAMILY_LEVEL':'Cấp dòng','CONDITIONAL':'Có điều kiện','CONFLICT':'Mâu thuẫn nguồn','NOT_FOUND':'Chưa có dữ liệu xác minh','NOT_APPLICABLE':'Không áp dụng','USER_SUPPLIED':'Người dùng cung cấp','UNVERIFIED_EXTRACTION':'Chưa xác minh trích xuất','NOT_SUPPORTED':'Không hỗ trợ (có căn cứ)','COMPLETE':'Đủ dữ liệu','PARTIAL':'Còn thiếu','PASS':'Đạt điều kiện','FAIL':'Không đạt','UNKNOWN':'Chưa xác minh'}
def load(path): return json.loads(pathlib.Path(path).read_text(encoding='utf8'))
def dump(x,path): pathlib.Path(path).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def drawing_path(folder,path):
    root=pathlib.Path(folder).resolve(); f=(root/path).resolve()
    if not f.is_relative_to(root):raise ValueError('Bản vẽ phải nằm trong thư mục dữ liệu báo cáo')
    return f

def verify(data,folder=pathlib.Path('.')):
    import jsonschema
    errors=[]; missing=[]; warnings=[]
    def err(msg):errors.append(msg)
    def gap(msg):missing.append(msg)
    for e in sorted(jsonschema.Draft202012Validator(load(SCHEMA)).iter_errors(data),key=lambda e:str(list(e.path))):err(f"{list(e.path)}: {e.message}")
    if errors:return {'errors':errors,'missing':missing,'warnings':warnings,'valid':False}
    def uniq(items,label):
        d={}
        for x in items:
            if x['id'] in d:err(f"Trùng ID {label}: {x['id']}")
            d[x['id']]=x
        return d
    ps=uniq(data['products'],'product'); ss=uniq(data['sources'],'source'); bs=uniq(data['branches'],'branch'); vs=uniq(data['variants'],'variant')
    if not ss:gap('Chưa có nguồn tài liệu')
    if data['mode'] in ('COMPARE','REPLACE') and len(ps)<2:err('So sánh/thay thế cần ít nhất hai sản phẩm')
    def ev(lst,label,required=False,checked=True):
        if required and not lst:err(f'{label}: thiếu căn cứ')
        for e in lst:
            source=ss.get(e['source_id'])
            if source is None:err(f"{label}: ID nguồn không tồn tại {e['source_id']}")
            elif checked and not source['checked']:err(f"{label}: nguồn chưa đọc {e['source_id']}")
            if e['locator'].strip() in ('','-','?'):err(f'{label}: locator không hợp lệ')
    for b in bs.values():
        if b['product_id'] not in ps:err(f"{b['id']}: product không tồn tại")
        ev(b['evidence'],b['id'],b['status']=='READ',b['status']=='READ')
        if b['status'] not in ('READ','NOT_APPLICABLE'):gap(f"Nhánh chưa đủ: {b['id']} {b['note']}")
        if b['status']=='READ' and not b['expected_ids']:gap(f"Nhánh chưa có danh sách SKU: {b['id']}")
        if len(set(b['expected_ids']))!=len(b['expected_ids']):err(f"Nhánh trùng SKU: {b['id']}")
        for vid in b['expected_ids']:
            v=vs.get(vid)
            if not v:gap(f"SKU chưa trích: {vid}")
            elif v['branch_id']!=b['id'] or v['product_id']!=b['product_id']:err(f'{vid}: sai nhánh/sản phẩm')
    for v in vs.values():
        b=bs.get(v['branch_id']); pid=v['product_id']
        if not b or pid not in ps or b['product_id']!=pid:err(f"{v['id']}: tham chiếu sản phẩm/nhánh lỗi")
        elif v['id'] not in b['expected_ids']:err(f"{v['id']}: SKU ngoài danh sách đã công bố")
        ev(v['evidence'],v['id'],True)
    for pid in ps:
        if not any(b['product_id']==pid for b in bs.values()):gap(f'{pid}: chưa lập phân cấp')
        if not any(v['product_id']==pid for v in vs.values()):gap(f'{pid}: chưa có SKU đã trích')
    secids=[s['id'] for s in data['sections']]
    if secids!=list(range(1,21)):err('Cần đủ 20 mục theo đúng thứ tự, không trùng')
    for sec in data['sections']:
        sid=sec['id']
        if sec['status']=='PARTIAL':gap(f"Mục {sid}: {sec['note']}")
        if sec['status']=='COMPLETE' and sid in (4,5,6,7,8,9,10,11,12,13,14,15,16) and not sec['rows']:gap(f'Mục {sid}: thiếu bảng kỹ thuật')
        for row in sec['rows']:
            if [c['product_id'] for c in row['cells']]!=list(ps):err(f"Mục {sid}/{row['parameter']}: thiếu/sai thứ tự cột sản phẩm")
            for c in row['cells']:
                label=f"Mục {sid}/{row['parameter']}/{c['product_id']}"; st=c['status']
                ev(c['evidence'],label,st in PROVEN,st in PROVEN)
                if st=='CONFLICT' and len({e['source_id'] for e in c['evidence']})<2:err(f'{label}: mâu thuẫn cần ít nhất hai nguồn')
                if st=='NOT_FOUND' and re.search(r'không hỗ trợ|not supported|^no$|^không$',c['value'].lower()):err(f'{label}: đánh đồng thiếu nguồn với không hỗ trợ')
                if st in ('NOT_FOUND','CONFLICT','UNVERIFIED_EXTRACTION'):gap(f'{label}: {LABELS[st]}')
    # Mandatory coverage by product, variant and field; gaps block COMPLETE, not honest DRAFT.
    coverage=set()
    for sec in data['sections']:
        for row in sec['rows']:
            for c in row['cells']:
                pid=c['product_id']; ids=c['variant_ids']; label=f"Mục {sec['id']}/{row['field_id']}/{pid}"
                if not ids and c['status']!='NOT_APPLICABLE':gap(f'{label}: chưa chỉ rõ biến thể áp dụng')
                for vid in ids:
                    if vid not in vs or vs[vid]['product_id']!=pid:err(f'{label}: biến thể không thuộc sản phẩm {vid}');continue
                    if c['status'] in ('NOT_APPLICABLE','NOT_SUPPORTED') and c['condition'].strip().lower() in ('','-','n/a','không áp dụng'):gap(f'{label}: thiếu lý do không áp dụng/hỗ trợ')
                    coverage.add((vid,sec['id'],row['field_id']))
                if c['status']=='FAMILY_LEVEL' and ids and not c['evidence']:err(f'{label}: thiếu căn cứ áp dụng toàn dòng')
    for vid,v in vs.items():
        for sid,fields in DETAIL_FIELDS[ps[v['product_id']]['category']].items():
            for fid in fields:
                if (vid,int(sid),fid) not in coverage:gap(f'{vid}: thiếu mục {sid}/{fid}')
    covered=set()
    for d in data['drawings']:
        ev([{'source_id':d['source_id'],'locator':d['locator']}],d['caption'],True)
        if d['product_id'] not in ps:err(f"Bản vẽ: product không tồn tại {d['product_id']}")
        for frame in d['frame_ids']:
            pair=(d['product_id'],frame)
            if not any((v['product_id'],v['frame'])==pair for v in vs.values()):err(f'Bản vẽ: frame không có trong danh sách {pair}')
            covered.add(pair)
        try:
            f=drawing_path(folder,d['path'])
            from PIL import Image
            with Image.open(f) as im:
                im.verify()
            if f.suffix.lower() not in ('.png','.jpg','.jpeg'):err(f'Ảnh bản vẽ sai định dạng: {f.name}')
        except ValueError as exc:err(str(exc))
        except Exception:gap(f'Không đọc được ảnh bản vẽ: {d["path"]}')
    # V3.1.1: drawings are optional; mandatory dimension rows remain validated above.
    for g in data['gates']:
        ev(g['evidence'],g['requirement'],g['status'] in ('PASS','FAIL','CONDITIONAL'),g['status'] in ('PASS','FAIL','CONDITIONAL'))
        if g['status']=='UNKNOWN':gap(f"Điều kiện chưa xác minh: {g['direction']} / {g['requirement']}")
    if data['mode'] in ('COMPARE','REPLACE') and not data['gates']:gap('Thiếu bảng điều kiện thay thế')
    ds={d['direction']:d for d in data['decisions']}
    if len(ds)!=len(data['decisions']):err('Trùng chiều kết luận')
    if data['mode']=='COMPARE' and len(ps)==2 and len(ds)<2:gap('So sánh hai sản phẩm cần đánh giá hai chiều')
    if data['mode']=='REPLACE' and not ds:gap('Thiếu kết luận thay thế có cấu trúc')
    for direction,d in ds.items():
        gs=[g for g in data['gates'] if g['direction']==direction]
        if not gs:gap(f'{direction}: thiếu điều kiện bắt buộc tương ứng kết luận')
        if d['classification']=='DIRECT' and (not gs or any(g['status'] not in ('PASS','NOT_APPLICABLE') for g in gs)):
            err(f'{direction}: thay thế trực tiếp mâu thuẫn điều kiện chưa đạt')
        if d['classification'] in ('DIRECT','CONDITIONAL') and any(g['status']=='FAIL' for g in gs):err(f'{direction}: kết luận mâu thuẫn điều kiện không đạt')
        if d['classification']!='INSUFFICIENT' and d['scope'] in ('SKU','SITE') and any(g['status']=='UNKNOWN' for g in gs):err(f'{direction}: thiếu dữ liệu quyết định cấp SKU/site')
    for g in data['gates']:
        if g['direction'] not in ds:gap(f"Thiếu kết luận theo chiều: {g['direction']}")
    if data['state']=='COMPLETE' and missing:errors.append('Không đủ căn cứ phát hành trạng thái hoàn chỉnh')
    if data['state']=='DRAFT' and not data['limitations']:err('Dự thảo cần ghi giới hạn')
    if any(s['type']=='SECONDARY' for s in ss.values()):warnings.append('Có nguồn thứ cấp; cần phân biệt với tài liệu chính hãng')
    return {'errors':errors,'missing':list(dict.fromkeys(missing)),'warnings':warnings,'valid':not errors}
def require(data,folder):
    r=verify(data,folder)
    if not r['valid']:raise ValueError(json.dumps(r,ensure_ascii=False))
    return r

def font_paths(font=None,bold=None):
    root=pathlib.Path('/usr/share/fonts/truetype/dejavu')
    normal=pathlib.Path(font) if font else root/'DejaVuSans.ttf'; b=pathlib.Path(bold) if bold else root/'DejaVuSans-Bold.ttf'
    if not normal.is_file() or not b.is_file():raise ValueError('Thiếu font Unicode; chỉ định --font và --bold-font')
    return normal,b

def report(data,path,folder,logo=LOGO,font=None,bold=None,allow_unbranded=False):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle, Image, KeepTogether
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4,landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from xml.sax.saxutils import escape
    from PIL import Image as PILImage
    r=require(data,folder); logo=pathlib.Path(logo); branded=logo.is_file()
    if not branded and not (data['state']=='DRAFT' and allow_unbranded):raise ValueError('Thiếu logo DAT gốc; không được phát hành PDF hoàn chỉnh')
    if branded:
        with PILImage.open(logo) as im:im.verify()
    n,b=font_paths(font,bold);pdfmetrics.registerFont(TTFont('DAT',str(n)));pdfmetrics.registerFont(TTFont('DATB',str(b)))
    navy=colors.HexColor('#123A60'); gray=colors.HexColor('#526273'); orange=colors.HexColor('#DA681D')
    pagesize=landscape(A4); doc=SimpleDocTemplate(str(path),pagesize=pagesize,rightMargin=34,leftMargin=34,topMargin=76,bottomMargin=39,title=data['title'],author='DAT')
    st=ParagraphStyle('body',fontName='DAT',fontSize=9,leading=13,textColor=navy,spaceAfter=4,splitLongWords=1)
    small=ParagraphStyle('cell',parent=st,fontSize=8,leading=11,spaceAfter=0)
    head=ParagraphStyle('head',parent=st,fontName='DATB',fontSize=11,leading=16,spaceBefore=12,spaceAfter=6,keepWithNext=True)
    big=ParagraphStyle('title',parent=head,fontSize=20,leading=25,spaceBefore=0)
    white=ParagraphStyle('thead',parent=small,fontName='DATB',textColor=colors.white)
    def para(x,style=small):return Paragraph(escape(str(x)).replace('\n','<br/>'),style)
    def evidence(e):return '; '.join(f"{i['source_id']} — {i['locator']}" for i in e)
    def cell(c):return '\n'.join(x for x in [c['value']+(' '+c['unit'] if c['unit'] else ''),c['condition'],('Biến thể: '+', '.join(c['variant_ids'])) if c['variant_ids'] else 'Không có đối ứng',LABELS.get(c['status'],c['status']),evidence(c['evidence'])] if x)
    story=[para(data['title'],big),para(f"{data['report_id']} | Rev {data['revision']} | {data['date']} | "+('DỰ THẢO — CHƯA PHÊ DUYỆT' if data['state']=='DRAFT' else 'ĐỦ DỮ LIỆU — CHƯA PHÊ DUYỆT SITE'),st),para(data['conclusion'],st)]
    if not branded:story.append(para('DỰ THẢO — chưa truy xuất được logo DAT gốc.',st))
    if data['limitations']:story.extend([para('Giới hạn báo cáo',head),para('\n'.join(data['limitations']),st)])
    def table(headers,rows,weights=None):
        if not rows:return
        widths=[doc.width*w/sum(weights or [1]*len(headers)) for w in (weights or [1]*len(headers))]
        t=LongTable([[para(h,white) for h in headers]]+[[para(v) for v in row] for row in rows],colWidths=widths,repeatRows=1,splitByRow=1,splitInRow=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F1F5F8')]),('LINEBELOW',(0,0),(-1,0),1,orange),('GRID',(0,1),(-1,-1),.3,colors.HexColor('#CED7DF')),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));story.extend([t,Spacer(1,5)])
    names=[p['manufacturer']+' '+p['model'] for p in data['products']]
    for s in data['sections']:
        sid=s['id'];story.append(para(f'{sid:02d}. {SECTIONS[sid-1]}',head));story.append(para(f"{LABELS.get(s['status'],s['status'])} — {s['note']}",st))
        # At most 3 products across a page, repeat parameter and impact for every group.
        for start in range(0,len(names),3):
            group=names[start:start+3];table(['Thông số / chức năng',*group,'Khác biệt / ảnh hưởng'],[[r0['parameter'],*[cell(c) for c in r0['cells'][start:start+3]],r0['impact']] for r0 in s['rows']],[1.1]+[1.5]*len(group)+[1.3])
        if sid==5:
            table(['Nhánh / sản phẩm','Phạm vi','Trạng thái','SKU dự kiến / nguồn'],[[b0['id']+' / '+b0['product_id'],b0['label'],b0['status']+' — '+b0['note'],', '.join(b0['expected_ids'])+'\n'+evidence(b0['evidence'])] for b0 in data['branches']])
            table(['ID / sản phẩm','SKU','Điện áp','Duty','Dòng','Công suất','Frame / nguồn'],[[v['id']+' / '+v['product_id'],v['sku'],v['voltage'],v['duty'],v['current'],v['power'],v['frame']+'\n'+evidence(v['evidence'])] for v in data['variants']],[1,1.4,.8,.7,.7,.7,1.7])
        if sid==15:
            classes={'DIRECT':'THAY THẾ TRỰC TIẾP','CONDITIONAL':'THAY THẾ CÓ ĐIỀU KIỆN','RETROFIT':'CẦN CẢI TẠO','INCOMPATIBLE':'KHÔNG TƯƠNG THÍCH','INSUFFICIENT':'CHƯA ĐỦ CƠ SỞ KẾT LUẬN'}
            table(['Chiều','Kết luận','Phạm vi','Căn cứ'],[[d['direction'],classes[d['classification']],d['scope'],d['reason']] for d in data['decisions']])
            table(['Chiều thay thế','Yêu cầu','Kết quả','Việc cần làm / nguồn'],[[g['direction'],g['requirement'],LABELS.get(g['status'],g['status']),g['action']+'\n'+evidence(g['evidence'])] for g in data['gates']],[1,1.5,1,2])
        if sid==20:
            table(['Mã','Hãng / tài liệu','Revision','Loại / đã đọc','Đường dẫn'],[[v['id'],v['manufacturer']+' / '+v['title'],v['revision'],v['type']+' / '+('Có' if v['checked'] else 'Chưa'),v['location']] for v in data['sources']],[.5,1.5,.7,.9,2])
            for d in data['drawings']:
                f=drawing_path(folder,d['path'])
                if f.is_file():
                    try:
                        im=Image(str(f));scale=min(doc.width/im.imageWidth,(doc.height-75)/im.imageHeight);im.drawWidth=im.imageWidth*scale;im.drawHeight=im.imageHeight*scale
                        story.append(KeepTogether([para(d['caption']+' | '+d['source_id']+' — '+d['locator']+' | Frame: '+', '.join(d['frame_ids'])+' | Hình không theo tỷ lệ.',st),im,Spacer(1,7)]))
                    except Exception:story.append(para('Không đọc được bản vẽ: '+d['path'],st))
            if r['missing']:story.extend([para('Nội dung chưa đủ căn cứ',head),para('\n'.join(r['missing']),st)])
    def page(c,doc):
        w,h=pagesize;c.setFillColor(navy);c.setStrokeColor(orange);c.setLineWidth(1);c.line(34,h-65,w-34,h-65)
        if branded:
            from reportlab.lib.utils import ImageReader
            c.drawImage(ImageReader(str(logo)),34,h-55,width=102,height=39,preserveAspectRatio=True,anchor='sw',mask='auto')
        else:c.setFont('DATB',8);c.drawString(34,h-34,'DỰ THẢO — THIẾU LOGO GỐC')
        c.setFont('DATB',9);c.drawRightString(w-34,h-30,data['report_id']+' | Rev '+data['revision']);c.setFont('DAT',8);c.drawRightString(w-34,h-45,'BÁO CÁO SO SÁNH SẢN PHẨM CÔNG NGHIỆP');c.line(34,32,w-34,32);c.drawString(34,19,'DAT | '+('DỰ THẢO' if data['state']=='DRAFT' else 'CHƯA PHÊ DUYỆT SITE'));c.drawRightString(w-34,19,f'Trang {doc.page}')
    doc.build(story,onFirstPage=page,onLaterPages=page)
    checked=check_pdf(path,data,logo if branded else None)
    if not checked['valid']:raise ValueError('PDF chưa đạt: '+json.dumps(checked,ensure_ascii=False))
    return checked

def check_pdf(path,data=None,logo=None):
    import fitz
    from PIL import Image
    errors=[]; details=[]; doc=fitz.open(path);expected=None
    if logo and pathlib.Path(logo).is_file():
        with Image.open(logo) as im:expected=im.size; expected_pixels=hashlib.sha256(im.convert('RGB').tobytes()).digest()
    if data and data['state']=='COMPLETE' and not expected:errors.append('Không có logo gốc để kiểm tra')
    for i,p in enumerate(doc,1):
        w,h=p.rect.width,p.rect.height;text=p.get_text();body=p.get_text(clip=fitz.Rect(0,76,w,h-39)).strip(); pics=p.get_images(full=True)
        body_images=[r for im in pics for r in p.get_image_rects(im[0]) if r.y0>=65 and r.y1<=h-32]
        if len(body)<20 and not body_images:errors.append(f'Trang {i}: trống hoặc quá ít nội dung')
        if '\ufffd' in text:errors.append(f'Trang {i}: ký tự thay thế')
        if f'Trang {i}' not in text:errors.append(f'Trang {i}: thiếu số trang')
        if data and (data['report_id'] not in text or ('Rev '+data['revision']) not in text):errors.append(f'Trang {i}: thiếu mã/revision')
        if expected:
            matched=False
            for im in pics:
                if (im[2],im[3])==expected and any(r.y0<65 for r in p.get_image_rects(im[0])):
                    import io
                    with Image.open(io.BytesIO(doc.extract_image(im[0])['image'])) as found:
                        if hashlib.sha256(found.convert('RGB').tobytes()).digest()==expected_pixels:matched=True
            if not matched:errors.append(f'Trang {i}: thiếu ảnh logo ở header')
        for block in p.get_text('blocks'):
            if block[0]<-1 or block[1]<-1 or block[2]>w+1 or block[3]>h+1:errors.append(f'Trang {i}: nội dung vượt biên');break
        details.append({'page':i,'body_chars':len(body),'images':len(pics)})
    if not len(doc):errors.append('PDF không có trang')
    return {'valid':not errors,'errors':errors,'pages':len(doc),'details':details,'visual_review_required':True,'logo_check':'So khớp pixel RGB và vị trí header; cần kiểm tra nhận diện trực quan' if expected else 'Không có logo nguồn để kiểm tra'}

def extract(path,out):
    import fitz
    doc=fitz.open(path);dump({'file':str(path),'pages':[{'page':i+1,'text':p.get_text(sort=True),'image_count':len(p.get_images()),'width':p.rect.width,'height':p.rect.height} for i,p in enumerate(doc)]},out)

def drawing(path,page,out,clip=None):
    import fitz
    doc=fitz.open(path);p=doc[page-1] if 1<=page<=len(doc) else None
    if p is None:raise ValueError('Trang ngoài phạm vi')
    rect=p.rect if not clip else fitz.Rect(*clip)&p.rect
    if rect.is_empty:raise ValueError('Vùng cắt không hợp lệ')
    result=fitz.open();new=result.new_page(width=rect.width,height=rect.height);new.show_pdf_page(new.rect,doc,page-1,clip=rect);result.save(str(out)+'.pdf');new.get_pixmap(dpi=300,alpha=False).save(str(out)+'.png')

def excel(data,path,folder):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    require(data,folder);wb=Workbook();wb.remove(wb.active)
    def sheet(name,head,rows):
        s=wb.create_sheet(name);s.append(head)
        for row in rows:s.append([str(v) if v is not None else '' for v in row]);
        for c in s[1]:c.data_type='s';c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='123A60')
        for row in s.iter_rows(min_row=2):
            for c in row:
                c.data_type='s';c.alignment=Alignment(wrap_text=True,vertical='top')
        for i in range(1,len(head)+1):s.column_dimensions[get_column_letter(i)].width=32
        s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
    sheet('Tổng quan',['Mục','Nội dung'],[['Mã',data['report_id']],['Trạng thái',data['state']],['Kết luận',data['conclusion']],['Giới hạn','\n'.join(data['limitations'])]])
    sheet('Thông số',['Mục','Thông số','Sản phẩm','Giá trị','Đơn vị','Điều kiện','Trạng thái','Nguồn','Ảnh hưởng'],[[s['id'],r['parameter'],c['product_id'],c['value'],c['unit'],c['condition'],c['status'],'; '.join(e['source_id']+' '+e['locator'] for e in c['evidence']),r['impact']] for s in data['sections'] for r in s['rows'] for c in r['cells']])
    sheet('So sánh',['Mục','Thông số',*[p['manufacturer']+' '+p['model'] for p in data['products']],'Ảnh hưởng'],[[s['id'],r['parameter'],*[' | '.join([c['value'],c['unit'],c['condition'],c['status'],'; '.join(e['source_id']+' '+e['locator'] for e in c['evidence'])]) for c in r['cells']],r['impact']] for s in data['sections'] for r in s['rows']])
    for name,key in [('Nguồn','sources'),('Phân cấp','branches'),('SKU','variants'),('Bản vẽ','drawings'),('Thay thế','gates'),('Kết luận','decisions')]:
        vals=data[key];sheet(name,list(vals[0]) if vals else ['Trạng thái'],[[json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for v in x.values()] for x in vals] if vals else [['Chưa có dữ liệu']])
    wb.save(path)

def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest='cmd',required=True)
    v=sp.add_parser('validate');v.add_argument('data')
    v=sp.add_parser('report');v.add_argument('data');v.add_argument('--out',required=True);v.add_argument('--logo',default=str(LOGO));v.add_argument('--font');v.add_argument('--bold-font');v.add_argument('--allow-unbranded-draft',action='store_true')
    v=sp.add_parser('check-pdf');v.add_argument('pdf');v.add_argument('--data');v.add_argument('--logo',default=str(LOGO))
    v=sp.add_parser('extract');v.add_argument('pdf');v.add_argument('--out',required=True)
    v=sp.add_parser('drawing');v.add_argument('pdf');v.add_argument('--page',type=int,required=True);v.add_argument('--out',required=True);v.add_argument('--clip',type=float,nargs=4)
    v=sp.add_parser('excel');v.add_argument('data');v.add_argument('--out',required=True)
    sp.add_parser('test');a=p.parse_args()
    try:
        data=load(a.data) if getattr(a,'data',None) else None;folder=pathlib.Path(a.data).resolve().parent if getattr(a,'data',None) else pathlib.Path('.')
        if a.cmd=='validate':r=verify(data,folder)
        elif a.cmd=='report':r=report(data,a.out,folder,a.logo,a.font,a.bold_font,a.allow_unbranded_draft)
        elif a.cmd=='check-pdf':r=check_pdf(a.pdf,data,a.logo)
        elif a.cmd=='extract':extract(a.pdf,a.out);r={'valid':True,'file':a.out}
        elif a.cmd=='drawing':drawing(a.pdf,a.page,a.out,a.clip);r={'valid':True,'files':[a.out+'.pdf',a.out+'.png']}
        elif a.cmd=='excel':excel(data,a.out,folder);r={'valid':True,'file':a.out}
        else:
            import subprocess
            return subprocess.call([sys.executable,str(ROOT/'tests/test_engine.py')])
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if r.get('valid') else 1
    except Exception as e:print(json.dumps({'valid':False,'error':str(e)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
