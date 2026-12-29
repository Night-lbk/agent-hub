@echo off
where py >nul 2>&1
if %ERRORLEVEL%==0 (
  py -3 -B "%~dp0scripts\hub.py" %*
) else (
  python -B "%~dp0scripts\hub.py" %*
)
