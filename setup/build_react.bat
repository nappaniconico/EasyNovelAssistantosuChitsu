@echo off
setlocal
pushd "%~dp0.." || exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --name osuChitsu --specpath build --add-data "../frontend/public:frontend/public" --add-data "../models/llm.json:models" --add-data "../gscript.json:." --exclude-module gradio --exclude-module numpy --exclude-module pandas --exclude-module matplotlib --exclude-module IPython --exclude-module tkinter --exclude-module pytest react_main.py
set "RESULT=%errorlevel%"
popd
exit /b %RESULT%
