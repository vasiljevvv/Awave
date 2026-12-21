; Inno Setup 6 — установщик Awave
; Сборка: ISCC.exe /DAppVersion=0.8.0 installer\awave.iss   (после pyinstaller -> dist\Awave)
#ifndef AppVersion
  #define AppVersion "0.8.0"
#endif

[Setup]
AppId={{6F1B7C52-0A3E-4C57-9B1D-0A1B2C3D4E5F}
AppName=Awave
AppVersion={#AppVersion}
AppPublisher=Awave
DefaultDirName={autopf}\Awave
DefaultGroupName=Awave
UninstallDisplayIcon={app}\Awave.exe
SetupIconFile=..\assets\awave.ico
OutputDir=..\installer_output
OutputBaseFilename=Awave-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Awave\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Awave"; Filename: "{app}\Awave.exe"
Name: "{group}\{cm:UninstallProgram,Awave}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Awave"; Filename: "{app}\Awave.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.awave"; ValueType: string; ValueData: "Awave.Project"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\Awave.Project"; ValueType: string; ValueData: "Проект Awave"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Awave.Project\DefaultIcon"; ValueType: string; ValueData: "{app}\Awave.exe,0"
Root: HKA; Subkey: "Software\Classes\Awave.Project\shell\open\command"; ValueType: string; ValueData: """{app}\Awave.exe"" ""%1"""

[Run]
Filename: "{app}\Awave.exe"; Description: "{cm:LaunchProgram,Awave}"; Flags: nowait postinstall skipifsilent
