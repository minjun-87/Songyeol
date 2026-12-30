@echo off
setlocal
chcp 65001 >nul
title Sorigyeol
pushd "%~dp0"
if not exist "runtime\python.exe" goto source
"runtime\python.exe" -X utf8 -B app.py
if errorlevel 1 goto failed
goto finish

:source
if exist ".venv\Scripts\python.exe" goto deps
py -3.13 -m venv .venv
if errorlevel 1 goto failed
:deps
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -X utf8 -B app.py
if errorlevel 1 goto failed
goto finish

:failed
echo.
echo 소리결을 시작하지 못했어요. ZIP 파일 전체를 풀었는지 확인해 주세요.
echo DLL 오류가 보이면 Microsoft Visual C++ x64를 설치하고 다시 실행해 주세요.
echo https://aka.ms/vs/17/release/vc_redist.x64.exe
if not exist "runtime\python.exe" echo 소스 코드로 실행하려면 Python 3.13 x64와 Python Launcher가 필요합니다.
pause
popd
exit /b 1

:finish
popd
exit /b 0
