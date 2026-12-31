; Builds AutoToolkit-Setup.exe with Inno Setup (https://jrsoftware.org/isinfo.php).
; Installs for the current user only, so it never asks for an administrator password.
; Running a newer version's setup updates the app in place.

#ifndef AppVersion
  #error Pass the version, for example: ISCC /DAppVersion=1.3.0 packaging\installer.iss
#endif

[Setup]
AppId={{6E0B6C5B-3B0E-4C57-9C57-1D6E0E5B7A41}
AppName=Auto Toolkit
AppVersion={#AppVersion}
AppPublisher=Worof Ahmed
AppPublisherURL=https://github.com/Worof/Python-Automation-Toolkit
DefaultDirName={localappdata}\Programs\Auto Toolkit
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
CloseApplications=yes
OutputDir=..\dist
OutputBaseFilename=AutoToolkit-Setup
SetupIconFile=..\build\icon.ico
UninstallDisplayIcon={app}\AutoToolkit.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
#if FileExists(AddBackslash(CompilerPath) + "Languages\Arabic.isl")
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; Remove the previous version's libraries so old and new never mix.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\installed\AutoToolkit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Auto Toolkit"; Filename: "{app}\AutoToolkit.exe"
Name: "{autodesktop}\Auto Toolkit"; Filename: "{app}\AutoToolkit.exe"; Tasks: desktopicon

[UninstallRun]
; Otherwise Windows would keep trying to start an app that is gone.
Filename: "{app}\AutoToolkit.exe"; Parameters: "--stop-auto-tidy"; RunOnceId: "StopAutoTidy"; Flags: runhidden

[Run]
Filename: "{app}\AutoToolkit.exe"; Description: "{cm:LaunchProgram,Auto Toolkit}"; Flags: nowait postinstall skipifsilent
