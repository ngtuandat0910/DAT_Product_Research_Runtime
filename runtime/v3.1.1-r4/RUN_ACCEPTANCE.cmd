@echo off
cd /d "%~dp0"
python -c "import sys; assert sys.version_info >= (3,10)" || (echo Python 3.10+ required & pause & exit /b 2)
for /f %%i in ('python -c "import datetime;print(datetime.datetime.now().strftime('%%Y%%m%%d-%%H%%M%%S-%%f'))"') do set RUN=acceptance-%%i
python skills\dat-acceptance-testing\scripts\dat_acceptance.py --package . --out "%RUN%" --stress
set RC=%ERRORLEVEL%
echo Exit code: %RC% ^(0 PASS, 1 FAIL, 2 BLOCKED^)
echo Read %RUN%\acceptance.md
pause
exit /b %RC%
