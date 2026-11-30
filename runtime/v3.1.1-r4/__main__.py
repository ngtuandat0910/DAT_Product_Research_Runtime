"""Run this trusted DAT install ZIP directly with Python."""
import sys, zipfile, types
from pathlib import Path
archive=Path(sys.argv[0]).resolve()
name='skills/dat-report-runtime/scripts/dat_session.py'
with zipfile.ZipFile(archive) as z:source=z.read(name)
module=types.ModuleType('dat_session');module.__file__=str(archive/name)
exec(compile(source,module.__file__,'exec'),module.__dict__)
raise SystemExit(module.main(['--package',str(archive),*sys.argv[1:]]))
