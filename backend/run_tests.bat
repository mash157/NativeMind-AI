@echo off
echo ============================================
echo  NativeMind — Start Server + Run Tests
echo ============================================
echo.

echo Starting backend server on port 8000...
start "NativeMind Backend" cmd /c "cd /d %~dp0 && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

echo Waiting 5 seconds for server to start...
timeout /t 5 /nobreak >nul

echo.
echo Running test suite...
echo.
if "%~1"=="" (
    node "%~dp0test_pdf_fix.js"
) else (
    node "%~dp0test_pdf_fix.js" "%~1"
)

echo.
echo Done. Press any key to stop the server.
pause >nul
taskkill /FI "WINDOWTITLE eq NativeMind Backend*" /F 2>nul
