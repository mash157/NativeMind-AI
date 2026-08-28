@echo off
setlocal EnableDelayedExpansion

REM ============================================================
REM   NativeMind - One-Click Desktop Launcher
REM ============================================================
REM
REM  Starts or reuses Ollama, Backend, and Frontend services.
REM  Never creates duplicate instances. Tracks processes it starts.
REM
REM ============================================================

REM ── Configuration ───────────────────────────────────────────
set "FRONTEND_PORT=5173"
set "BACKEND_PORT=8000"
set "OLLAMA_PORT=11434"

REM Override with environment variables if set
if defined NATIVEMIND_FRONTEND_PORT set "FRONTEND_PORT=%NATIVEMIND_FRONTEND_PORT%"
if defined NATIVEMIND_BACKEND_PORT set "BACKEND_PORT=%NATIVEMIND_BACKEND_PORT%"
if defined OLLAMA_HOST (
    REM Extract port from OLLAMA_HOST if it contains a port
    for /f "tokens=2 delims=:" %%a in ("%OLLAMA_HOST%") do set "OLLAMA_PORT=%%a"
)

REM ── Paths ────────────────────────────────────────────────────
set "NM_DIR=%~dp0"
set "RUNTIME_DIR=%NM_DIR%runtime"
set "LOGS_DIR=%NM_DIR%logs"
set "BACKEND_DIR=%NM_DIR%backend"
set "FRONTEND_DIR=%NM_DIR%frontend"
set "LAUNCHER_LOG=%LOGS_DIR%\launcher.log"

REM Ensure directories exist
if not exist "%RUNTIME_DIR%" mkdir "%RUNTIME_DIR%"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"

REM ── State tracking ───────────────────────────────────────────
set "OLLAMA_WAS_RUNNING=0"
set "BACKEND_WAS_RUNNING=0"
set "FRONTEND_WAS_RUNNING=0"
set "OLLAMA_STARTED=0"
set "BACKEND_STARTED=0"
set "FRONTEND_STARTED=0"
set "ERRORS=0"

REM ── Clear old PID files ─────────────────────────────────────
if exist "%RUNTIME_DIR%\backend.pid" del "%RUNTIME_DIR%\backend.pid" 2>nul
if exist "%RUNTIME_DIR%\frontend.pid" del "%RUNTIME_DIR%\frontend.pid" 2>nul
if exist "%RUNTIME_DIR%\ollama.pid" del "%RUNTIME_DIR%\ollama.pid" 2>nul

REM ── Header ───────────────────────────────────────────────────
echo.
echo ========================================
echo        NativeMind - Local AI
echo ========================================
echo.
echo  Log: %LAUNCHER_LOG%
echo.

REM ── Log launcher start ───────────────────────────────────────
echo [%date% %time%] NativeMind launcher started >> "%LAUNCHER_LOG%" 2>nul

REM ============================================================
REM   STEP 1: Check prerequisites
REM ============================================================

echo Checking prerequisites...
echo.

REM -- Python --
set "PYTHON_CMD="
where python >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_CMD=python"
    for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo  [OK] %%v
) else (
    where python3 >nul 2>&1
    if !errorlevel! equ 0 (
        set "PYTHON_CMD=python3"
        for /f "tokens=*" %%v in ('python3 --version 2^>^&1') do echo  [OK] %%v
    ) else (
        echo  [!!] Python not found. NativeMind requires Python 3.10+.
        echo       Please install Python from https://www.python.org/downloads/
        echo.
        set /a ERRORS+=1
        goto :prereq_done
    )
)

REM -- Node.js --
where node >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=*" %%v in ('node --version 2^>^&1') do echo  [OK] %%v
) else (
    echo  [!!] Node.js not found. NativeMind requires Node.js 18+.
    echo       Please install Node.js from https://nodejs.org/
    echo.
    set /a ERRORS+=1
    goto :prereq_done
)

REM -- npm --
where npm >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] npm available
) else (
    echo  [!!] npm not found. Please install npm.
    set /a ERRORS+=1
)

REM -- curl --
where curl >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] curl available
) else (
    echo  [!!] curl not found. NativeMind needs curl for health checks.
    echo       curl is included in Windows 10+.
    set /a ERRORS+=1
)

:prereq_done
echo.

if %ERRORS% gtr 0 (
    echo ========================================
    echo  Missing prerequisites - cannot continue
    echo ========================================
    echo.
    pause
    exit /b 1
)

REM ============================================================
REM   STEP 2: Check Ollama
REM ============================================================

echo [1/6] Checking Ollama...
echo.

REM Check if Ollama is already running on port 11434
call :check_port %OLLAMA_PORT%
if %errorlevel% equ 0 (
    echo  [OK] Ollama running on port %OLLAMA_PORT%
    set "OLLAMA_WAS_RUNNING=1"
    goto :ollama_running
)

REM Check if Ollama process exists but isn't responding yet
tasklist /fi "imagename eq ollama.exe" 2>nul | findstr /i "ollama.exe" >nul 2>&1
if %errorlevel% equ 0 (
    echo  [..] Ollama process found but not responding on port %OLLAMA_PORT%
    echo       Waiting for Ollama to become ready...
    call :wait_for_port %OLLAMA_PORT% 30
    if !errorlevel! equ 0 (
        echo  [OK] Ollama is now responding
        set "OLLAMA_WAS_RUNNING=1"
        goto :ollama_running
    ) else (
        echo  [!!] Ollama process exists but failed to respond on port %OLLAMA_PORT%
        echo       Try: ollama serve
        echo.
        set /a ERRORS+=1
        goto :ollama_done
    )
)

REM Ollama not running - try to start it
echo  [..] Ollama not detected. Attempting to start...
where ollama >nul 2>&1
if %errorlevel% equ 0 (
    start "Ollama" /min ollama serve
    echo  [..] Starting Ollama...
    call :wait_for_port %OLLAMA_PORT% 30
    if !errorlevel! equ 0 (
        echo  [OK] Ollama started successfully
        set "OLLAMA_STARTED=1"
        goto :ollama_running
    ) else (
        echo  [!!] Failed to start Ollama.
        echo       Please install Ollama from https://ollama.com/download
        echo       Then run: ollama serve
        echo.
        set /a ERRORS+=1
        goto :ollama_done
    )
) else (
    echo  [!!] Ollama is not installed.
    echo       Please install Ollama from https://ollama.com/download
    echo.
    set /a ERRORS+=1
    goto :ollama_done
)

:ollama_running

REM ── Check required models ────────────────────────────────────
echo.
echo [2/6] Checking required models...
echo.

set "MODEL_QWEN3=0"
set "MODEL_QWEN3_VL=0"

REM Check qwen3:8b
curl -s http://localhost:%OLLAMA_PORT%/api/tags 2>nul | findstr /i "qwen3:8b" >nul 2>&1
if %errorlevel% equ 0 (
    set "MODEL_QWEN3=1"
    echo  [OK] qwen3:8b available
) else (
    echo  [!!] qwen3:8b not found.
    echo       Install with: ollama pull qwen3:8b
    echo       This model is required for text chat.
    echo.
)

REM Check qwen3-vl:4b
curl -s http://localhost:%OLLAMA_PORT%/api/tags 2>nul | findstr /i "qwen3-vl:4b" >nul 2>&1
if %errorlevel% equ 0 (
    set "MODEL_QWEN3_VL=1"
    echo  [OK] qwen3-vl:4b available
) else (
    echo  [!!] qwen3-vl:4b not found.
    echo       Install with: ollama pull qwen3-vl:4b
    echo       This model is required for image analysis.
    echo.
)

REM qwen3:8b is mandatory, qwen3-vl:4b is optional but recommended
if "%MODEL_QWEN3%"=="0" (
    echo.
    echo  NativeMind requires qwen3:8b to function.
    echo  Run: ollama pull qwen3:8b
    echo.
    set /a ERRORS+=1
)

:ollama_done
echo.

if %ERRORS% gtr 0 (
    echo ========================================
    echo  Cannot continue - please fix errors above
    echo ========================================
    echo.
    pause
    exit /b 1
)

REM ============================================================
REM   STEP 3: Check/Start Backend
REM ============================================================

echo [3/6] Checking backend...
echo.

REM Check if backend is already running
call :check_port %BACKEND_PORT%
if %errorlevel% equ 0 (
    REM Port occupied - check if it's our backend
    curl -s http://localhost:%BACKEND_PORT%/api/health >nul 2>&1
    if !errorlevel! equ 0 (
        echo  [OK] Backend already running on port %BACKEND_PORT% (reusing)
        set "BACKEND_WAS_RUNNING=1"
        goto :backend_ready
    ) else (
        echo  [!!] Port %BACKEND_PORT% is occupied by another process.
        echo       Please stop the conflicting application or change NATIVEMIND_BACKEND_PORT.
        echo.
        set /a ERRORS+=1
        goto :backend_done
    )
)

REM Start backend
echo  [..] Starting backend on port %BACKEND_PORT%...
start "NativeMind Backend" /min cmd /c "cd /d "%BACKEND_DIR%" && %PYTHON_CMD% -m uvicorn app.main:app --host 127.0.0.1 --port %BACKEND_PORT% > "%LOGS_DIR%\backend.log" 2>&1"

REM Wait for backend to be healthy
echo  [..] Waiting for backend to start...
call :wait_for_health "http://localhost:%BACKEND_PORT%/api/health" 45
if %errorlevel% equ 0 (
    echo  [OK] Backend ready on port %BACKEND_PORT%
    set "BACKEND_STARTED=1"

    REM Save backend PID for tracking
    for /f "tokens=2" %%a in ('netstat -ano ^| findstr ":%BACKEND_PORT% " ^| findstr "LISTENING"') do (
        echo %%a > "%RUNTIME_DIR%\backend.pid"
    )
) else (
    echo  [!!] Backend failed to start within 45 seconds.
    echo       Check logs: %LOGS_DIR%\backend.log
    echo       Manual test: cd backend && %PYTHON_CMD% -m uvicorn app.main:app --port %BACKEND_PORT%
    echo.
    set /a ERRORS+=1
)

:backend_done
echo.

if %ERRORS% gtr 0 (
    echo ========================================
    echo  Backend failed - cannot continue
    echo ========================================
    echo.
    pause
    exit /b 1
)

:backend_ready

REM ============================================================
REM   STEP 4: Check/Start Frontend
REM ============================================================

echo [4/6] Checking frontend...
echo.

REM Check if frontend is already running
call :check_port %FRONTEND_PORT%
if %errorlevel% equ 0 (
    echo  [OK] Frontend already running on port %FRONTEND_PORT% (reusing)
    set "FRONTEND_WAS_RUNNING=1"
    goto :frontend_ready
)

REM Check if a production build exists
if exist "%FRONTEND_DIR%\dist\index.html" (
    echo  [..] Production build found. Starting with preview server...
    cd /d "%FRONTEND_DIR%"
    start "NativeMind Frontend" /min cmd /c "cd /d "%FRONTEND_DIR%" && npm run preview -- --port %FRONTEND_PORT% --host 127.0.0.1 > "%LOGS_DIR%\frontend.log" 2>&1"
    cd /d "%NM_DIR%"
) else (
    echo  [..] Starting development server...
    cd /d "%FRONTEND_DIR%"
    start "NativeMind Frontend" /min cmd /c "cd /d "%FRONTEND_DIR%" && npm run dev > "%LOGS_DIR%\frontend.log" 2>&1"
    cd /d "%NM_DIR%"
)

REM Wait for frontend
echo  [..] Waiting for frontend...
call :wait_for_port %FRONTEND_PORT% 60
if %errorlevel% equ 0 (
    echo  [OK] Frontend ready on port %FRONTEND_PORT%
    set "FRONTEND_STARTED=1"

    REM Save frontend PID for tracking
    for /f "tokens=2" %%a in ('netstat -ano ^| findstr ":%FRONTEND_PORT% " ^| findstr "LISTENING"') do (
        echo %%a > "%RUNTIME_DIR%\frontend.pid"
    )
) else (
    echo  [!!] Frontend failed to start within 60 seconds.
    echo       Check logs: %LOGS_DIR%\frontend.log
    echo       Manual test: cd frontend && npm run dev
    echo.
    set /a ERRORS+=1
)

:frontend_done
echo.

if %ERRORS% gtr 0 (
    echo ========================================
    echo  Frontend failed - cannot continue
    echo ========================================
    echo.
    pause
    exit /b 1
)

:frontend_ready

REM ============================================================
REM   STEP 5: Final health check
REM ============================================================

echo [5/6] Final verification...
echo.

curl -s http://localhost:%BACKEND_PORT%/api/health >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Backend responding
) else (
    echo  [!!] Backend not responding
    set /a ERRORS+=1
)

call :check_port %FRONTEND_PORT%
if %errorlevel% equ 0 (
    echo  [OK] Frontend responding
) else (
    echo  [!!] Frontend not responding
    set /a ERRORS+=1
)

call :check_port %OLLAMA_PORT%
if %errorlevel% equ 0 (
    echo  [OK] Ollama responding
) else (
    echo  [!!] Ollama not responding
    set /a ERRORS+=1
)

echo.

REM ============================================================
REM   STEP 6: Open browser
REM ============================================================

echo [6/6] Opening NativeMind...
echo.

if %ERRORS% gtr 0 (
    echo ========================================
    echo  Some services had issues - check above
    echo ========================================
    echo.
    pause
    exit /b 1
)

REM ── Summary ──────────────────────────────────────────────────
echo ========================================
echo   NativeMind is ready!
echo ========================================
echo.
echo  [OK] Ollama      - http://localhost:%OLLAMA_PORT%
echo  [OK] Backend     - http://localhost:%BACKEND_PORT%
echo  [OK] Frontend    - http://localhost:%FRONTEND_PORT%
echo.
echo  Frontend URL: http://localhost:%FRONTEND_PORT%
echo.

REM Open browser
start "" "http://localhost:%FRONTEND_PORT%"

REM Log the successful launch
echo [%date% %time%] NativeMind launched successfully >> "%LAUNCHER_LOG%" 2>nul

echo ========================================
echo  Keep this window open while using
echo  NativeMind. Press any key to stop.
echo ========================================
echo.

pause

REM ============================================================
REM   Shutdown (when user presses a key)
REM ============================================================

echo.
echo ========================================
echo       NativeMind Shutdown
echo ========================================
echo.

REM ── Stop Frontend ────────────────────────────────────────
if not "%FRONTEND_STARTED%"=="1" goto :shutdown_frontend_skip
if not exist "%RUNTIME_DIR%\frontend.pid" goto :shutdown_frontend_skip
set /p FRONTEND_PID=<"%RUNTIME_DIR%\frontend.pid"
if not defined FRONTEND_PID goto :shutdown_frontend_skip
taskkill /pid !FRONTEND_PID! /t /f >nul 2>&1
if !errorlevel! equ 0 (
    echo  [OK] Frontend stopped
) else (
    echo  [!!] Frontend stop failed
)
del "%RUNTIME_DIR%\frontend.pid" 2>nul
goto :shutdown_frontend_done
:shutdown_frontend_skip
echo  [--] Frontend was already running - not stopping
:shutdown_frontend_done

REM ── Stop Backend ─────────────────────────────────────────
if not "%BACKEND_STARTED%"=="1" goto :shutdown_backend_skip
if not exist "%RUNTIME_DIR%\backend.pid" goto :shutdown_backend_skip
set /p BACKEND_PID=<"%RUNTIME_DIR%\backend.pid"
if not defined BACKEND_PID goto :shutdown_backend_skip
taskkill /pid !BACKEND_PID! /t /f >nul 2>&1
if !errorlevel! equ 0 (
    echo  [OK] Backend stopped
) else (
    echo  [!!] Backend stop failed
)
del "%RUNTIME_DIR%\backend.pid" 2>nul
goto :shutdown_backend_done
:shutdown_backend_skip
echo  [--] Backend was already running - not stopping
:shutdown_backend_done

REM ── Stop Ollama (only if NativeMind started it) ──────────
if not "%OLLAMA_STARTED%"=="1" goto :shutdown_ollama_skip
if not exist "%RUNTIME_DIR%\ollama.pid" goto :shutdown_ollama_skip
set /p OLLAMA_PID=<"%RUNTIME_DIR%\ollama.pid"
if not defined OLLAMA_PID goto :shutdown_ollama_skip
taskkill /pid !OLLAMA_PID! /t /f >nul 2>&1
echo  [OK] Ollama stopped - was started by NativeMind
del "%RUNTIME_DIR%\ollama.pid" 2>nul
goto :shutdown_ollama_done
:shutdown_ollama_skip
if "%OLLAMA_WAS_RUNNING%"=="1" echo  [--] Ollama was already running - leaving active
:shutdown_ollama_done

echo.
echo ========================================
echo  NativeMind stopped.
echo ========================================
echo.

REM Log the shutdown (ensure directory exists first)
if defined LOGS_DIR if exist "%LOGS_DIR%" echo [%date% %time%] NativeMind shutdown >> "%LAUNCHER_LOG%" 2>nul

endlocal
exit /b 0


REM ============================================================
REM   HELPER FUNCTIONS
REM ============================================================

REM ── check_port PORT ──────────────────────────────────────────
REM Returns 0 if port is in use, 1 if free
:check_port
netstat -ano | findstr ":%1 " | findstr "LISTENING" >nul 2>&1
if %errorlevel% equ 0 (
    exit /b 0
) else (
    exit /b 1
)

REM ── wait_for_port PORT TIMEOUT_SECONDS ───────────────────────
REM Waits until a port becomes available
:wait_for_port
set /a "_count=0"
:wait_for_port_loop
if %_count% geq %2 exit /b 1
call :check_port %1
if %errorlevel% equ 0 exit /b 0
set /a "_count+=1"
timeout /t 1 /nobreak >nul
goto :wait_for_port_loop

REM ── wait_for_health URL TIMEOUT_SECONDS ──────────────────────
REM Waits until an HTTP endpoint returns 200
:wait_for_health
set /a "_count=0"
:wait_for_health_loop
if %_count% geq %2 exit /b 1
curl -s -o nul -w "%%{http_code}" "%~1" 2>nul | findstr "200" >nul 2>&1
if %errorlevel% equ 0 exit /b 0
set /a "_count+=1"
timeout /t 1 /nobreak >nul
goto :wait_for_health_loop
