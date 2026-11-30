#!/usr/bin/env python3
"""Canonical DAT V2.2 entrypoint; legacy dat_engine is the retained rendering backend."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from stability import combine

ROOT = Path(__file__).resolve().parent.parent
DEPS = ('jsonschema', 'reportlab', 'fitz', 'PIL', 'openpyxl')
REQUIRED = ('scripts/dat_engine.py','scripts/stability.py','references/report-schema.json',
            'references/detail-fields.json','references/sections.json')


def font_paths(font=None, bold=None):
    if bool(font) != bool(bold):
        raise ValueError('Supply both --font and --bold-font')
    if font:
        candidates = [(Path(font), Path(bold))]
    else:
        windir = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
        candidates = [(Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')),
                      (Path('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'),Path('/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf')),
                      (windir/'arial.ttf',windir/'arialbd.ttf'), (windir/'segoeui.ttf',windir/'segoeuib.ttf'),
                      (Path('/System/Library/Fonts/Supplemental/Arial.ttf'),Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf'))]
        fc = shutil.which('fc-match')
        if fc:
            try:
                candidates.append(tuple(Path(subprocess.check_output([fc,'-f','%{file}',family],text=True,timeout=3).strip()) for family in ('Noto Sans:style=Regular','Noto Sans:style=Bold')))
            except (OSError,subprocess.SubprocessError):
                pass
    from reportlab.pdfbase.ttfonts import TTFont
    vietnamese = "ăâđêôơưẮằẵặấầẩẫậếềểễệốồổỗộớờởỡợứừửữự"
    for regular,heavy in candidates:
        if regular.is_file() and heavy.is_file():
            try:
                faces = [TTFont("DATPreflight"+str(i),str(path)).face for i,path in enumerate((regular,heavy))]
                if all(all(face.charToGlyph.get(ord(ch),0) for ch in vietnamese) for face in faces):
                    return regular,heavy
            except Exception:
                continue
    raise ValueError('Unicode font pair unavailable; specify --font and --bold-font')


def preflight(root=ROOT):
    missing = [f for f in REQUIRED if not (root/f).is_file()]
    deps = [x for x in DEPS if importlib.util.find_spec(x) is None]
    logo = root/'assets/dat-logo.png'
    logo_ok = False; logo_hash = None
    if logo.is_file() and 'PIL' not in deps:
        try:
            from PIL import Image
            with Image.open(logo) as im:
                im.verify()
            logo_hash = hashlib.sha256(logo.read_bytes()).hexdigest()
            logo_ok = True
        except (OSError,ValueError):
            pass
    try:
        f,b = font_paths(); fonts = [str(f),str(b)]
    except (ValueError, ImportError):
        fonts = []
    return {'valid': not missing and not deps and bool(fonts) and logo_ok,
            'missing_files': missing,'missing_dependencies':deps,'fonts':fonts,
            'logo_readable':logo_ok,'logo_sha256':logo_hash,
            'note':'Preflight verifies accessible assets, not source semantics or host end-to-end behavior.'}


def canonical_logo(logo=None):
    original = ROOT/'assets/dat-logo.png'
    if logo is None:
        return original
    other = Path(logo)
    if other.resolve() == original.resolve():
        return original
    if not original.is_file() or not other.is_file() or hashlib.sha256(original.read_bytes()).digest()!=hashlib.sha256(other.read_bytes()).digest():
        raise ValueError('Logo override must byte-match the original packaged DAT logo')
    return other


def norm(value):
    return ''.join(unicodedata.normalize('NFKC',str(value)).split()).casefold()


def artifact_coverage(path,data,sections):
    import fitz
    with fitz.open(path) as doc:
        text = norm(''.join(p.get_text() for p in doc))
    expected = [f'{s["id"]:02d}. {sections[s["id"]-1]}' for s in data['sections']]
    expected += [v['id'] for v in data['variants']]
    expected += [v['sku'] for v in data['variants']]
    missing = [str(x) for x in dict.fromkeys(expected) if norm(x) not in text]
    return {'valid': not missing,'missing_report_markers':missing,
            'note':'Marker coverage only; visual and source-semantic review still required.'}


def atomic_output(destination, writer):
    dest = Path(destination).resolve()
    if not dest.parent.is_dir():
        raise ValueError('Output directory does not exist')
    with tempfile.TemporaryDirectory(prefix='.dat22-',dir=dest.parent) as folder:
        stage=Path(folder)/dest.name
        result=writer(stage)
        if not stage.is_file() or stage.stat().st_size==0:
            raise ValueError('No nonempty output produced')
        if isinstance(result,dict) and not result.get('valid',True):
            raise ValueError('Artifact failed validation: '+json.dumps(result,ensure_ascii=False))
        os.replace(stage,dest)
    return result


def configure_backend(engine):
    """Apply stronger gates to every backend validate/report/excel invocation in this process."""
    base_verify=engine.verify
    base_report=engine.report
    base_check_pdf=engine.check_pdf
    base_excel=engine.excel
    def verify(data,folder=Path('.')):
        return combine(base_verify(data,folder),data,engine.DETAIL_FIELDS)
    def check_pdf(path,data=None,logo=None):
        if logo is not None:
            logo=canonical_logo(logo)
        check=base_check_pdf(path,data,logo)
        if data is not None:
            cov=artifact_coverage(path,data,engine.SECTIONS)
            check['marker_coverage']=cov
            if not cov['valid']:
                check['valid']=False
                check['errors'].append('V22 missing report markers: '+', '.join(cov['missing_report_markers']))
        return check
    def report(data,path,folder,logo=None,font=None,bold=None,allow_unbranded=False):
        logo=canonical_logo(logo)
        return atomic_output(path,lambda stage:base_report(data,stage,folder,logo,font,bold,allow_unbranded))
    def excel(data,path,folder):
        return atomic_output(path,lambda stage:base_excel(data,stage,folder))
    engine.verify=verify
    engine.font_paths=font_paths
    engine.check_pdf=check_pdf
    engine.report=report
    engine.excel=excel
    engine.LOGO=ROOT/'assets/dat-logo.png'
    return engine


def main():
    if len(sys.argv)>1 and sys.argv[1]=='preflight':
        result=preflight(); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0 if result['valid'] else 1
    if len(sys.argv)>1 and sys.argv[1]=='test':
        runs=[subprocess.call([sys.executable,str(ROOT/'tests'/name)]) for name in ('test_engine.py','test_stability.py')]
        return 0 if runs==[0,0] else 1
    try:
        import dat_engine as backend
        configure_backend(backend)
        return backend.main()
    except Exception as exc:
        print(json.dumps({'valid':False,'error':str(exc),'note':'No V2.2 success claimed. Inspect preflight and previous output separately.'},ensure_ascii=False),file=sys.stderr)
        return 1

if __name__=='__main__':
    sys.exit(main())
