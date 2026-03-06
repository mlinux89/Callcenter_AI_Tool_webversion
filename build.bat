@echo off
cd /d "%~dp0"

echo ============================================
echo  Step 1: Setup clean venv
echo ============================================
if not exist ".venv" (
    echo Creating venv...
    python -m venv .venv
    if errorlevel 1 ( echo [ERROR] Failed to create venv & pause & exit /b 1 )
)
call .venv\Scripts\activate.bat

echo Installing required packages...
python -m pip install --upgrade pip --quiet
python -m pip install --quiet ^
    polars fastexcel openpyxl xlsxwriter ^
    fastapi "uvicorn[standard]" python-multipart ^
    pyinstaller
if errorlevel 1 ( echo [ERROR] pip install failed & pause & exit /b 1 )

echo.
echo ============================================
echo  Step 2: Embedding static files into bundle
echo ============================================
python build_bundle.py
if errorlevel 1 ( echo [ERROR] build_bundle.py failed & pause & exit /b 1 )

echo.
echo ============================================
echo  Step 3: Compiling with PyInstaller
echo ============================================
python -m PyInstaller ^
  -y --clean -D -w ^
  -n "MLinux WFM Tool" ^
  -i "icons\joke.ico" ^
  --distpath dist ^
  --optimize 2 ^
  --noupx ^
  --hidden-import polars ^
  --hidden-import fastexcel ^
  --hidden-import openpyxl ^
  --hidden-import xlsxwriter ^
  --hidden-import uvicorn ^
  --hidden-import uvicorn.lifespan.on ^
  --hidden-import uvicorn.lifespan.off ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.http.h11_impl ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.loops.asyncio ^
  --hidden-import anyio ^
  --hidden-import anyio._backends._asyncio ^
  --hidden-import h11 ^
  --hidden-import python_multipart ^
  --hidden-import starlette ^
  --collect-all fastexcel ^
  --collect-all polars ^
  --exclude-module pyinstaller ^
  --exclude-module pip ^
  --exclude-module setuptools ^
  --exclude-module altgraph ^
  --exclude-module tkinter ^
  --exclude-module unittest ^
  --exclude-module pydoc ^
  --exclude-module pdb ^
  --exclude-module PyQt6 ^
  --exclude-module pydantic.v1 ^
  server.py

if errorlevel 1 ( echo [ERROR] PyInstaller compilation failed & pause & exit /b 1 )

echo.
echo ============================================
echo  Step 4: Copying required runtime files
echo ============================================
copy cgywin.dll "dist\MLinux WFM Tool\_internal\cgywin.dll" >nul 2>&1
echo cgywin.dll copied to dist\MLinux WFM Tool\_internal\MLinux WFM Tool\

echo.
echo [DONE] Output: dist\MLinux WFM Tool\MLinux WFM Tool.exe
echo Place cgywin.dll and DB\ folder alongside the exe on target PC.
pause
