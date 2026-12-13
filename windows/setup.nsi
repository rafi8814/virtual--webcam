Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "Virtual Webcam"
OutFile "VirtualWebcam-Setup.exe"
InstallDir "$PROGRAMFILES64\Virtual Webcam"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
!define MUI_ICON "icon.ico"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Virtual Webcam has been installed. Launch it from the desktop shortcut."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "English"
Section
  IfFileExists "$PROGRAMFILES64\PhoneCam\uninstall.exe" 0 +2
  ExecWait '"$PROGRAMFILES64\PhoneCam\uninstall.exe" /S _?=$PROGRAMFILES64\PhoneCam'
  SetOutPath "$INSTDIR"
  RMDir /r "$INSTDIR\python"
  File /r "python"
  File "phonecam.py"
  File "icon.ico"
  File "UnityCaptureFilter32.dll"
  File "UnityCaptureFilter64.dll"
  ExecWait '"$SYSDIR\regsvr32.exe" /s "/i:UnityCaptureName=Virtual Webcam" "$INSTDIR\UnityCaptureFilter32.dll"'
  ${DisableX64FSRedirection}
  ExecWait '"$SYSDIR\regsvr32.exe" /s "/i:UnityCaptureName=Virtual Webcam" "$INSTDIR\UnityCaptureFilter64.dll"'
  ${EnableX64FSRedirection}
  SetRegView 64
  ReadRegStr $1 HKCR "CLSID\{860BB310-5D01-11d0-BD3B-00A0C911CE86}\Instance\{5C2CD55C-92AD-4999-8666-912BD3E70010}" "FriendlyName"
  SetRegView 32
  StrCmp $1 "" 0 +2
  MessageBox MB_ICONEXCLAMATION "The Virtual Webcam camera could not be registered. You can still use the app by selecting 'Output to: OBS'."
  SetShellVarContext all
  CreateShortcut "$DESKTOP\Virtual Webcam.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\phonecam.py"' "$INSTDIR\icon.ico"
  CreateShortcut "$SMPROGRAMS\Virtual Webcam.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\phonecam.py"' "$INSTDIR\icon.ico"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\VirtualWebcam" "DisplayName" "Virtual Webcam"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\VirtualWebcam" "UninstallString" '"$INSTDIR\uninstall.exe"'
SectionEnd
Section "Uninstall"
  ExecWait '"$SYSDIR\regsvr32.exe" /u /s "$INSTDIR\UnityCaptureFilter32.dll"'
  ${DisableX64FSRedirection}
  ExecWait '"$SYSDIR\regsvr32.exe" /u /s "$INSTDIR\UnityCaptureFilter64.dll"'
  ${EnableX64FSRedirection}
  SetShellVarContext all
  Delete "$DESKTOP\Virtual Webcam.lnk"
  Delete "$SMPROGRAMS\Virtual Webcam.lnk"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\VirtualWebcam"
SectionEnd
