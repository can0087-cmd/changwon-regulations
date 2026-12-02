@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 -c "import pdfplumber,pypdf" 2>nul
if errorlevel 1 (
 echo Python 또는 필수 도구가 없습니다. guide.html의 관리자 준비 절차를 확인하세요.
 pause
 exit /b 1
)
py -3 tools\admin_server.py
pause
