Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "version.nsh"
!define TITLE "映研 JP ${VERSION} · Codex工作台"
!define SHORTCUT "Codex工作台（启动）.lnk"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\YingyanJP3"
Name "${TITLE}"
OutFile "release\Codex工作台.exe"
InstallDir "$LOCALAPPDATA\Programs\YingyanJP3"
RequestExecutionLevel user
SetCompressor zlib
SetCompress auto
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${TITLE}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "映研 JP · Codex工作台安装程序"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "映研 JP"
!define MUI_ICON "YingyanJP\resources\app\dragon.ico"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "需要 Windows x64" /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Section
  !include "files.nsh"
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ; Silent extraction for verification must leave shortcuts and registry alone.
  ${IfNot} ${Silent}
    CreateShortcut "$DESKTOP\${SHORTCUT}" "$INSTDIR\YingyanJP.exe" "" "$INSTDIR\resources\app\dragon.ico" 0
    CreateShortcut "$SMPROGRAMS\${SHORTCUT}" "$INSTDIR\YingyanJP.exe" "" "$INSTDIR\resources\app\dragon.ico" 0
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${TITLE}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  ${EndIf}
SectionEnd

Section "Uninstall"
  ${IfNot} ${Silent}
    Delete "$DESKTOP\${SHORTCUT}"
    Delete "$SMPROGRAMS\${SHORTCUT}"
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
  ${EndIf}
  !include "owned.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
