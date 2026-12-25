; Heat Recovery per-user installer (no administrator rights needed)
Unicode true
ManifestDPIAware true
!define APPNAME "Heat Recovery"
!ifndef VERSION
  !define VERSION "1.14.0"            ; build.sh passes the version from package.json
!endif
!define EXE "Heat Recovery.exe"
!define UNINST "Uninstall Heat Recovery.exe"
!define UKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HeatRecovery"

Name "${APPNAME}"
Caption "${APPNAME} ${VERSION} Setup"
OutFile "dist/Heat-Recovery-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Heat Recovery"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
BrandingText "Trevor van den Heuvel, CHE 482"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "FileDescription" "${APPNAME} Setup"
VIAddVersionKey "CompanyName" "Trevor van den Heuvel"
VIAddVersionKey "LegalCopyright" "Trevor van den Heuvel, 2026"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"

!include "MUI2.nsh"
!define MUI_ICON "build/icon.ico"
!define MUI_UNICON "build/icon.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install Heat Recovery"
!define MUI_WELCOMEPAGE_TEXT "Heat Recovery is the gas plant heat-integration design tool for the CHE 482 capstone.$\r$\n$\r$\nIt installs for your Windows account only, adds Start menu and desktop shortcuts, and opens .hrproj project files. No administrator rights are needed.$\r$\n$\r$\nClick Install to continue."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Open Heat Recovery now"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Install"
  nsExec::Exec 'taskkill /IM "${EXE}" /F'
  Sleep 300
  SetOutPath "$INSTDIR"
  File /r "dist/win-unpacked/*"
  WriteUninstaller "$INSTDIR\${UNINST}"
  CreateShortCut "$SMPROGRAMS\${APPNAME}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\${EXE}" 0
  CreateShortCut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\${EXE}" 0
  WriteRegStr HKCU "${UKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UKEY}" "Publisher" "Trevor van den Heuvel"
  WriteRegStr HKCU "${UKEY}" "DisplayIcon" "$INSTDIR\${EXE}"
  WriteRegStr HKCU "${UKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UKEY}" "UninstallString" '"$INSTDIR\${UNINST}"'
  WriteRegDWORD HKCU "${UKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UKEY}" "NoRepair" 1
  ; open .hrproj project files with Heat Recovery when double-clicked
  WriteRegStr HKCU "Software\Classes\.hrproj" "" "HeatRecovery.Project"
  WriteRegStr HKCU "Software\Classes\HeatRecovery.Project" "" "Heat Recovery project"
  WriteRegStr HKCU "Software\Classes\HeatRecovery.Project\DefaultIcon" "" "$INSTDIR\${EXE},0"
  WriteRegStr HKCU "Software\Classes\HeatRecovery.Project\shell\open\command" "" '"$INSTDIR\${EXE}" "%1"'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /IM "${EXE}" /F'
  Sleep 300
  Delete "$SMPROGRAMS\${APPNAME}.lnk"
  Delete "$DESKTOP\${APPNAME}.lnk"
  ; the install folder is fixed and belongs to this app only
  RMDir /r "$INSTDIR\locales"
  RMDir /r "$INSTDIR\resources"
  Delete "$INSTDIR\*.*"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UKEY}"
  DeleteRegKey HKCU "Software\Classes\HeatRecovery.Project"
  ReadRegStr $0 HKCU "Software\Classes\.hrproj" ""
  StrCmp $0 "HeatRecovery.Project" 0 +2
  DeleteRegKey HKCU "Software\Classes\.hrproj"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd
