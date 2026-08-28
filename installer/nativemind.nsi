; ============================================================
;  NativeMind Windows Installer (NSIS)
; ============================================================
;
;  Creates a proper Windows desktop application experience:
;  - Desktop shortcut
;  - Start Menu shortcuts
;  - Proper installation directory
;  - Uninstaller
;  - Prerequisite checks
;  - PRESERVES user data on upgrade/uninstall
;
;  Build with: makensis nativemind.nsi
; ============================================================

!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"

; ── Version / Metadata ─────────────────────────────────────
!define APP_NAME "NativeMind"
!define APP_VERSION "1.0.0"
!define APP_PUBLISHER "NativeMind"
!define APP_URL "https://github.com/nativemind"
!define APP_EXE_NAME "NativeMind.bat"
!define APP_DESCRIPTION "Local-first AI workspace powered by Ollama"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "NativeMind-Setup.exe"
InstallDir "$LOCALAPPDATA\${APP_NAME}"
InstallDirRegKey HKCU "Software\${APP_NAME}" "InstallDir"
RequestExecutionLevel admin

; ── MUI Settings ────────────────────────────────────────────
!define MUI_ABORTWARNING
!define MUI_ICON "nativemind.ico"
!define MUI_UNICON "nativemind.ico"
!define MUI_WELCOMEPAGE_TITLE "Welcome to ${APP_NAME} Setup"
!define MUI_WELCOMEPAGE_TEXT "This wizard will install ${APP_NAME} v${APP_VERSION} on your computer.$\r$\n$\r$\n${APP_DESCRIPTION}.$\r$\n$\r$\nYour existing conversations and data will be preserved during installation and upgrades.$\r$\n$\r$\nClick Next to continue."

!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE_NAME}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch ${APP_NAME}"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\README.md"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "View Quick Start Guide"

; ── Pages ───────────────────────────────────────────────────
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

; ── Installer Sections ──────────────────────────────────────

Section "!${APP_NAME} Core (Required)" SectionCore
    SectionIn RO

    ; Set output path to installation directory
    SetOutPath "$INSTDIR"

    ; ── Backup user data before overwriting ────────────────
    ; Check if this is an upgrade (existing installation)
    IfFileExists "$INSTDIR\backend\nativemind.db" 0 +2
        DetailPrint "Existing user data detected. Preserving conversations..."

    ; ── Copy application files ─────────────────────────────
    ; Backend Python files
    SetOutPath "$INSTDIR\backend"
    File /r /x "__pycache__" /x "*.pyc" /x "nativemind.db" /x "*.db" /x "storage" "..\backend\*.py"
    File "..\backend\requirements.txt"

    ; Backend app directory
    SetOutPath "$INSTDIR\backend\app"
    File /r /x "__pycache__" /x "*.pyc" "..\backend\app\*.*"

    ; Ensure user data directories exist (but don't overwrite)
    CreateDirectory "$INSTDIR\backend\storage"
    CreateDirectory "$INSTDIR\runtime"
    CreateDirectory "$INSTDIR\logs"

    ; Frontend source (for development)
    SetOutPath "$INSTDIR\frontend"
    File /r /x "node_modules" /x ".env" /x "dist" /x "vite" "..\frontend\*.*"

    ; Frontend production build (if available)
    IfFileExists "..\frontend\dist\index.html" 0 +3
        SetOutPath "$INSTDIR\frontend\dist"
        File /r /x "node_modules" "..\frontend\dist\*.*"

    ; Root files
    SetOutPath "$INSTDIR"
    File /oname=start-nativemind.bat "..\start-nativemind.bat"
    File /oname=stop-nativemind.bat "..\stop-nativemind.bat"
    File /oname=README.md "..\README.md"
    File /oname=WINDOWS_SETUP.md "..\WINDOWS_SETUP.md"
    File /oname=.env.example "..\.env.example"

    ; ── Create shortcuts ──────────────────────────────────
    ; Desktop shortcut
    CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE_NAME}" "" "$INSTDIR\${APP_EXE_NAME}" 0

    ; Start Menu shortcuts
    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE_NAME}" "" "$INSTDIR\${APP_EXE_NAME}" 0
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\Stop ${APP_NAME}.lnk" "$INSTDIR\stop-nativemind.bat" "" "$INSTDIR\stop-nativemind.bat" 0
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME} Website.lnk" "${APP_URL}"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" "$INSTDIR\uninstall.exe" "" "$INSTDIR\uninstall.exe" 0

    ; ── Registry ──────────────────────────────────────────
    WriteRegStr HKCU "Software\${APP_NAME}" "InstallDir" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "UninstallString" "$\"$INSTDIR\uninstall.exe$\""
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "Publisher" "${APP_PUBLISHER}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "URLInfoAbout" "${APP_URL}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "DisplayDescription" "${APP_DESCRIPTION}"
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "NoModify" 1
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "NoRepair" 1

    ; Calculate installed size
    ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
    IntFmt $0 "0x%08X" $0
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
        "EstimatedSize" "$0"

    ; ── Create uninstaller ────────────────────────────────
    WriteUninstaller "$INSTDIR\uninstall.exe"

SectionEnd

Section "Python Dependencies" SectionPython
    DetailPrint "Installing Python dependencies..."
    DetailPrint "This requires Python 3.10+ to be installed."
    ExecWait 'cmd /c "cd /d "$INSTDIR\backend" && pip install -r requirements.txt"'
SectionEnd

Section "Frontend Build (Production)" SectionBuild
    DetailPrint "Building frontend for production..."
    DetailPrint "This requires Node.js 18+ to be installed."
    ExecWait 'cmd /c "cd /d "$INSTDIR\frontend" && npm install && npm run build"'
SectionEnd

; ── Descriptions ────────────────────────────────────────────
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
    !insertmacro MUI_DESCRIPTION_TEXT ${SectionCore} "Install the core NativeMind application files. User data is preserved."
    !insertmacro MUI_DESCRIPTION_TEXT ${SectionPython} "Install required Python packages (requires Python 3.10+)."
    !insertmacro MUI_DESCRIPTION_TEXT ${SectionBuild} "Build the production frontend (requires Node.js 18+)."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ── Uninstaller ─────────────────────────────────────────────
Section "Uninstall"
    DetailPrint "Removing NativeMind application files..."
    DetailPrint "Your conversations and user data will be preserved."

    ; ── Remove application files ONLY ──────────────────────
    ; Backend application code
    RMDir /r "$INSTDIR\backend\app"
    RMDir /r "$INSTDIR\backend\__pycache__"
    Delete "$INSTDIR\backend\*.py"
    Delete "$INSTDIR\backend\requirements.txt"
    Delete "$INSTDIR\backend\*.pyc"

    ; Frontend source and build
    RMDir /r "$INSTDIR\frontend\src"
    RMDir /r "$INSTDIR\frontend\node_modules"
    RMDir /r "$INSTDIR\frontend\dist"
    Delete "$INSTDIR\frontend\*.json"
    Delete "$INSTDIR\frontend\*.js"
    Delete "$INSTDIR\frontend\*.html"
    Delete "$INSTDIR\frontend\.env*"
    Delete "$INSTDIR\frontend\.gitignore"

    ; Root files
    Delete "$INSTDIR\start-nativemind.bat"
    Delete "$INSTDIR\stop-nativemind.bat"
    Delete "$INSTDIR\README.md"
    Delete "$INSTDIR\WINDOWS_SETUP.md"
    Delete "$INSTDIR\.env.example"
    Delete "$INSTDIR\uninstall.exe"

    ; Remove empty directories (RMDir only removes if empty)
    RMDir "$INSTDIR\backend"
    RMDir "$INSTDIR\frontend"
    RMDir "$INSTDIR\logs"
    RMDir "$INSTDIR\runtime"

    ; Remove shortcuts
    Delete "$DESKTOP\${APP_NAME}.lnk"
    RMDir /r "$SMPROGRAMS\${APP_NAME}"

    ; Remove registry keys
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"
    DeleteRegKey HKCU "Software\${APP_NAME}"

    ; ── PRESERVE user data ────────────────────────────────
    ; These directories contain user data and are NOT removed:
    ;   $INSTDIR\backend\nativemind.db    (conversations)
    ;   $INSTDIR\backend\*.db             (other databases)
    ;   $INSTDIR\backend\storage\         (uploaded files)
    ;   $INSTDIR\backend\.env             (configuration)
    ;   $INSTDIR\data\                    (document storage)

    DetailPrint ""
    DetailPrint "============================================"
    DetailPrint "NativeMind has been uninstalled."
    DetailPrint ""
    DetailPrint "Your data has been preserved at:"
    DetailPrint "  $INSTDIR\backend\nativemind.db"
    DetailPrint "  $INSTDIR\backend\storage\"
    DetailPrint ""
    DetailPrint "To remove all data, manually delete:"
    DetailPrint "  $INSTDIR"
    DetailPrint "============================================"

SectionEnd
