@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
echo osuChitsu - Starting React edition...
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" (
  "%PY%" -c "import fastapi,uvicorn,requests" >nul 2>&1 && goto launch
)
echo 初回セットアップ中です。完了までお待ちください。
where uv >nul 2>&1
if not errorlevel 1 (
  if exist "%PY%" (
    uv pip install --python "%PY%" -r requirements.txt || goto failed
  ) else (
    uv sync --locked || goto failed
  )
) else (
  if not exist "%PY%" (
    py -3.11 -m venv .venv || python -m venv .venv || goto failed
  )
  "%PY%" -m pip install -r requirements.txt || goto failed
)
:launch
set "OPTION="
if /i "%~1"=="--no-browser" set "OPTION=--no-browser"
"%PY%" react_main.py %OPTION%
if errorlevel 1 goto failed
popd
exit /b 0
:failed
echo 起動できませんでした。Python 3.11 以上または uv とネット接続を確認してください。
pause
popd
exit /b 1
