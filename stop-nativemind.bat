@echo off
setlocal EnableDelayedExpansion

REM ============================================================
REM   NativeMind - Stop Script
REM ============================================================
REM
REM  Stops only processes that NativeMind started.
REM  Does NOT kill unrelated Python/Node/Ollama processes.
REM  Uses goto-based flow to avoid nested-parenthesis CMD bugs.
REM
REM ============================================================

set "RUNTIME_DIR=%~dp0runtime"
set "LOGS_DIR=%~dp0logs"

REM Ensure logs directory exists (start script creates it, stop script should too)
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%" 2>nul

echo.
echo ========================================
echo       NativeMind Shutdown
echo ========================================
echo.

set "STOPPED=0"

REM ── Stop Frontend ────────────────────────────────────────────
if not exist "%RUNTIME_DIR%\frontend.pid" goto :no_frontend_pid
set /p FRONTEND_PID=<"%RUNTIME_DIR%\frontend.pid"
if not defined FRONTEND_PID goto :no_frontend_pid
tasklist /fi "PID eq !FRONTEND_PID!" 2>nul | findstr "!FRONTEND_PID!" >nul 2>&1
if !errorlevel! neq 0 goto :frontend_gone
taskkill /pid !FRONTEND_PID! /t /f >nul 2>&1
if !errorlevel! neq 0 goto :frontend_fail
echo  [OK] Frontend stopped - PID !FRONTEND_PID!
set /a STOPPED+=1
goto :frontend_done

:frontend_fail
echo  [!!] Frontend stop failed for PID !FRONTEND_PID!
goto :frontend_done

:frontend_gone
echo  [--] Frontend process already gone
goto :frontend_done

:no_frontend_pid
echo  [--] No frontend PID file - was it running?

:frontend_done
if exist "%RUNTIME_DIR%\frontend.pid" del "%RUNTIME_DIR%\frontend.pid" 2>nul

REM ── Stop Backend ─────────────────────────────────────────────
if not exist "%RUNTIME_DIR%\backend.pid" goto :no_backend_pid
set /p BACKEND_PID=<"%RUNTIME_DIR%\backend.pid"
if not defined BACKEND_PID goto :no_backend_pid
tasklist /fi "PID eq !BACKEND_PID!" 2>nul | findstr "!BACKEND_PID!" >nul 2>&1
if !errorlevel! neq 0 goto :backend_gone
taskkill /pid !BACKEND_PID! /t /f >nul 2>&1
if !errorlevel! neq 0 goto :backend_fail
echo  [OK] Backend stopped - PID !BACKEND_PID!
set /a STOPPED+=1
goto :backend_done

:backend_fail
echo  [!!] Backend stop failed for PID !BACKEND_PID!
goto :backend_done

:backend_gone
echo  [--] Backend process already gone
goto :backend_done

:no_backend_pid
echo  [--] No backend PID file - was it running?

:backend_done
if exist "%RUNTIME_DIR%\backend.pid" del "%RUNTIME_DIR%\backend.pid" 2>nul

REM ── Stop Ollama (only if NativeMind started it) ──────────────
if not exist "%RUNTIME_DIR%\ollama.pid" goto :no_ollama_pid
set /p OLLAMA_PID=<"%RUNTIME_DIR%\ollama.pid"
if not defined OLLAMA_PID goto :no_ollama_pid
tasklist /fi "PID eq !OLLAMA_PID!" 2>nul | findstr "!OLLAMA_PID!" >nul 2>&1
if !errorlevel! neq 0 goto :ollama_gone
taskkill /pid !OLLAMA_PID! /t /f >nul 2>&1
if !errorlevel! neq 0 goto :ollama_fail
echo  [OK] Ollama stopped - PID !OLLAMA_PID! - was started by NativeMind
set /a STOPPED+=1
goto :ollama_done

:ollama_fail
echo  [!!] Ollama stop failed for PID !OLLAMA_PID!
goto :ollama_done

:ollama_gone
echo  [--] Ollama process already gone
goto :ollama_done

:no_ollama_pid
echo  [--] No Ollama PID file - not started by NativeMind

:ollama_done
if exist "%RUNTIME_DIR%\ollama.pid" del "%RUNTIME_DIR%\ollama.pid" 2>nul

REM ── Summary ──────────────────────────────────────────────────
echo.
echo ========================================
if %STOPPED% gtr 0 (
    echo  Stopped %STOPPED% NativeMind process^!
) else (
    echo  No NativeMind processes were running.
)
echo  NativeMind shutdown complete.
echo ========================================
echo.

REM Log the shutdown (ensure directory exists first)
if defined LOGS_DIR if exist "%LOGS_DIR%" echo [%date% %time%] NativeMind manually stopped (%STOPPED% processes) >> "%LOGS_DIR%\launcher.log" 2>nul

endlocal
exit /b 0
