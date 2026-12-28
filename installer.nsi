; GPU Mama NSIS installer script
; Build with:  makensis /DPRODUCT_VERSION=1.0.0 /DPRODUCT_VERSION4=1.0.0.0 installer.nsi
; (build_exe.py does this for you and writes release\GPU-Mama-Setup-<version>.exe)

Unicode true
!include "MUI2.nsh"

!ifndef PRODUCT_VERSION
  !define PRODUCT_VERSION "1.0.0"
!endif
!ifndef PRODUCT_VERSION4
  !define PRODUCT_VERSION4 "1.0.0.0"
!endif

!define APP_NAME "GPU Mama"
!define APP_PUBLISHER "Ashraful Islam Tanzil"
!define APP_URL "https://github.com/ai-tanzil811/gpu-mama"
!define EXE_NAME "GPU Mama.exe"
!define SOURCE_DIR "dist\GPU Mama"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\GPU Mama"

Name "${APP_NAME} ${PRODUCT_VERSION}"
OutFile "release\GPU-Mama-Setup-${PRODUCT_VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\GPU Mama"
InstallDirRegKey HKCU "Software\GPU Mama" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

VIProductVersion "${PRODUCT_VERSION4}"
VIAddVersionKey "ProductName" "GPU Mama"
VIAddVersionKey "FileDescription" "GPU Mama installer"
VIAddVersionKey "FileVersion" "${PRODUCT_VERSION}"
VIAddVersionKey "ProductVersion" "${PRODUCT_VERSION}"
VIAddVersionKey "CompanyName" "${APP_PUBLISHER}"
VIAddVersionKey "LegalCopyright" "MIT License"
VIAddVersionKey "OriginalFilename" "GPU-Mama-Setup-${PRODUCT_VERSION}.exe"

!define MUI_ICON "assets\gpu-mama.ico"
!define MUI_UNICON "assets\gpu-mama.ico"
!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_SMALLDESC

!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE_NAME}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch GPU Mama now"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

; ---------------------------------------------------------------------------
; Main install section (required)
; ---------------------------------------------------------------------------
Section "GPU Mama (required)" SecMain
  SectionIn RO
  SetShellVarContext current

  ; Clean a previous install in the same folder so stale files don't linger
  RMDir /r "$INSTDIR"

  SetOutPath "$INSTDIR"
  File /r "${SOURCE_DIR}\*.*"

  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; Start Menu shortcuts
  CreateDirectory "$SMPROGRAMS\GPU Mama"
  CreateShortCut "$SMPROGRAMS\GPU Mama\GPU Mama.lnk" "$INSTDIR\${EXE_NAME}" "" "$INSTDIR\${EXE_NAME}" 0
  CreateShortCut "$SMPROGRAMS\GPU Mama\Uninstall GPU Mama.lnk" "$INSTDIR\Uninstall.exe"

  ; Add/Remove Programs entry (per-user, no admin needed)
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "GPU Mama"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${PRODUCT_VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "${UNINST_KEY}" "URLInfoAbout" "${APP_URL}"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${EXE_NAME}"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
  WriteRegStr HKCU "Software\GPU Mama" "InstallDir" "$INSTDIR"
SectionEnd

; ---------------------------------------------------------------------------
; Optional desktop shortcut
; ---------------------------------------------------------------------------
Section "Desktop shortcut" SecDesktop
  SetShellVarContext current
  CreateShortCut "$DESKTOP\GPU Mama.lnk" "$INSTDIR\${EXE_NAME}" "" "$INSTDIR\${EXE_NAME}" 0
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "Install GPU Mama (required)."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} "Create a shortcut on your Desktop."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------------------
; Uninstaller
; ---------------------------------------------------------------------------
Section "Uninstall"
  SetShellVarContext current

  Delete "$SMPROGRAMS\GPU Mama\GPU Mama.lnk"
  Delete "$SMPROGRAMS\GPU Mama\Uninstall GPU Mama.lnk"
  RMDir "$SMPROGRAMS\GPU Mama"
  Delete "$DESKTOP\GPU Mama.lnk"

  RMDir /r "$INSTDIR"

  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "Software\GPU Mama"
SectionEnd
