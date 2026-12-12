; Run makensis from the repository root after building the x64 client.
; makensis -WX windows/installer.nsi
; Use -DPAYLOAD=... and -DOUTPUT=... before the script name to override paths.
; Relative paths are resolved from this script's directory.
Unicode true
RequestExecutionLevel user
ManifestDPIAware true
ManifestSupportedOS all
SetCompressor /SOLID lzma
AllowSkipFiles off
AutoCloseWindow true

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"
!include "WinVer.nsh"
!include "x64.nsh"

!ifndef PAYLOAD
  !define PAYLOAD "bin\publish"
!endif
!ifndef OUTPUT
  !define OUTPUT "../dist/Handover-Setup.exe"
!endif
!define VERSION "1.0.0"
!define APP_DIR "$LOCALAPPDATA\Programs\Handover"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handover"

Name "Handover"
Caption "Handover Setup"
UninstallCaption "Uninstall Handover"
BrandingText "Handover ${VERSION}"
OutFile "${OUTPUT}"
InstallDir "${APP_DIR}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1033 "ProductName" "Handover"
VIAddVersionKey /LANG=1033 "FileDescription" "Handover Setup"
VIAddVersionKey /LANG=1033 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1033 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=1033 "LegalCopyright" "Handover"

!define MUI_ICON "Handover.ico"
!define MUI_UNICON "Handover.ico"
!define MUI_PAGE_HEADER_TEXT "Install Handover"
!define MUI_PAGE_HEADER_SUBTEXT "Choose how to open your widget."
!define MUI_COMPONENTSPAGE_TEXT_TOP "Handover will install for your Windows account and open when setup finishes."
!define MUI_COMPONENTSPAGE_TEXT_COMPLIST "Shortcuts"
!define MUI_COMPONENTSPAGE_TEXT_DESCRIPTION_TITLE "Details"
!define MUI_COMPONENTSPAGE_TEXT_DESCRIPTION_INFO "Point to an option to see what it does."
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES

!define MUI_UNCONFIRMPAGE_TEXT_TOP "Handover will close and its program files and shortcuts will be removed. Your local notes and settings will stay on this PC."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; The running tray process can take a moment to release the image after --exit.
; Check that it is writable before changing any of the installed files.
!macro CloseHandover
  ${If} ${FileExists} "$INSTDIR\Handover.exe"
    DetailPrint "Closing Handover..."
    ExecWait '"$INSTDIR\Handover.exe" --exit' $0
    StrCpy $1 50
    ${Do}
      ClearErrors
      FileOpen $0 "$INSTDIR\Handover.exe" a
      ${IfNot} ${Errors}
        FileClose $0
        ${ExitDo}
      ${EndIf}
      IntOp $1 $1 - 1
      ${If} $1 == 0
        MessageBox MB_OK|MB_ICONEXCLAMATION "Handover is still in use. Quit Handover from the system tray and try again." /SD IDOK
        SetErrorLevel 1
        Abort
      ${EndIf}
      Sleep 100
    ${Loop}
  ${EndIf}
!macroend

Section "!Handover and Start menu shortcut" App
  SectionIn RO
  !insertmacro CloseHandover
  SetOutPath "$INSTDIR"
  SetOverwrite on
  File "${PAYLOAD}\Handover.exe"
  File "${PAYLOAD}\Microsoft.Web.WebView2.Core.dll"
  File "${PAYLOAD}\Microsoft.Web.WebView2.WinForms.dll"
  File "${PAYLOAD}\WebView2Loader.dll"
  File "${PAYLOAD}\server.txt"
  File /oname=Handover-LICENSE.txt "..\LICENSE"
  !if /FileExists "${PAYLOAD}\Handover.exe.config"
    File "${PAYLOAD}\Handover.exe.config"
  !else
    Delete "$INSTDIR\Handover.exe.config"
  !endif
  !if /FileExists "${PAYLOAD}\WebView2-LICENSE.txt"
    File "${PAYLOAD}\WebView2-LICENSE.txt"
  !endif

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Handover.lnk" "$INSTDIR\Handover.exe" "" "$INSTDIR\Handover.exe" 0
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Handover"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" '"$INSTDIR\Handover.exe",0'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
  SectionGetSize ${App} $0
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "EstimatedSize" $0
SectionEnd

Section /o "Desktop shortcut" Desktop
  CreateShortcut "$DESKTOP\Handover.lnk" "$INSTDIR\Handover.exe" "" "$INSTDIR\Handover.exe" 0
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "DesktopShortcut" 1
SectionEnd

Section /o "Start with Windows" Startup
  CreateShortcut "$SMSTARTUP\Handover.lnk" "$INSTDIR\Handover.exe" "--background" "$INSTDIR\Handover.exe" 0
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "StartupShortcut" 1
SectionEnd

; Remove only shortcuts which this installer previously created.
!macro RemoveShortcut name folder
  ReadRegDWORD $0 HKCU "${UNINSTALL_KEY}" "${name}Shortcut"
  ${If} $0 == 1
    Delete "${folder}\Handover.lnk"
    DeleteRegValue HKCU "${UNINSTALL_KEY}" "${name}Shortcut"
  ${EndIf}
!macroend

Section -UpdateShortcuts
  ${IfNot} ${SectionIsSelected} ${Desktop}
    !insertmacro RemoveShortcut Desktop "$DESKTOP"
  ${EndIf}
  ${IfNot} ${SectionIsSelected} ${Startup}
    !insertmacro RemoveShortcut Startup "$SMSTARTUP"
  ${EndIf}
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${App} "Open Handover from the Start menu or Windows Search."
  !insertmacro MUI_DESCRIPTION_TEXT ${Desktop} "Add a Handover icon to your desktop."
  !insertmacro MUI_DESCRIPTION_TEXT ${Startup} "Keep your shortcut ready by starting Handover in the system tray when you sign in."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function .onInit
  SetShellVarContext current
  StrCpy $INSTDIR "${APP_DIR}"
  ${IfNot} ${IsNativeAMD64}
  ${OrIfNot} ${AtLeastBuild} 19045
    MessageBox MB_OK|MB_ICONEXCLAMATION "Handover needs an x64 PC running Windows 10 version 22H2 or Windows 11." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}

  SetRegView 64
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full" "Release"
  ${If} $0 < 528040
    MessageBox MB_OK|MB_ICONEXCLAMATION "Handover needs Microsoft .NET Framework 4.8 or later. Install it through Windows Update or from Microsoft, then run setup again." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}

  ; On upgrades, preserve the current user's choices, including manual removals.
  ReadRegDWORD $0 HKCU "${UNINSTALL_KEY}" "DesktopShortcut"
  ${If} $0 == 1
  ${AndIf} ${FileExists} "$DESKTOP\Handover.lnk"
    !insertmacro SelectSection ${Desktop}
  ${EndIf}
  ReadRegDWORD $0 HKCU "${UNINSTALL_KEY}" "StartupShortcut"
  ${If} $0 == 1
  ${AndIf} ${FileExists} "$SMSTARTUP\Handover.lnk"
    !insertmacro SelectSection ${Startup}
  ${EndIf}
FunctionEnd

Function .onInstSuccess
  ${IfNot} ${Silent}
    Exec '"$INSTDIR\Handover.exe"'
  ${EndIf}
FunctionEnd

Function un.onInit
  SetShellVarContext current
  StrCpy $INSTDIR "${APP_DIR}"
  SetRegView 64
FunctionEnd

Section "Uninstall"
  !insertmacro CloseHandover
  Delete "$SMPROGRAMS\Handover.lnk"
  !insertmacro RemoveShortcut Desktop "$DESKTOP"
  !insertmacro RemoveShortcut Startup "$SMSTARTUP"

  ; Keep the WebView2 profile, app settings and any unrecognized files.
  Delete "$INSTDIR\Handover.exe"
  Delete "$INSTDIR\Handover.exe.config"
  Delete "$INSTDIR\Microsoft.Web.WebView2.Core.dll"
  Delete "$INSTDIR\Microsoft.Web.WebView2.WinForms.dll"
  Delete "$INSTDIR\WebView2Loader.dll"
  Delete "$INSTDIR\WebView2-LICENSE.txt"
  Delete "$INSTDIR\Handover-LICENSE.txt"
  Delete "$INSTDIR\server.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
SectionEnd
