; Inno Setup 6 — установщик PhasePilot
; Сборка: ISCC.exe /DAppVersion=0.8.0 installer\phasepilot.iss   (после pyinstaller -> dist\PhasePilot)
#ifndef AppVersion
  #define AppVersion "0.8.0"
#endif

[Setup]
AppId={{B7D2A1E4-5C93-4F0A-8E61-3A9C4D7F1B20}
AppName=PhasePilot
AppVersion={#AppVersion}
AppPublisher=PhasePilot
DefaultDirName={autopf}\PhasePilot
DefaultGroupName=PhasePilot
UninstallDisplayIcon={app}\PhasePilot.exe
SetupIconFile=..\assets\phasepilot.ico
OutputDir=..\installer_output
OutputBaseFilename=PhasePilot-Setup-{#AppVersion}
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
Source: "..\assets\phasepilot.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "..\dist\PhasePilot\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\PhasePilot"; Filename: "{app}\PhasePilot.exe"; IconFilename: "{app}\assets\phasepilot.ico"
Name: "{group}\{cm:UninstallProgram,PhasePilot}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\PhasePilot"; Filename: "{app}\PhasePilot.exe"; IconFilename: "{app}\assets\phasepilot.ico"; Comment: "Time & phase alignment for car audio"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.ppilot"; ValueType: string; ValueData: "PhasePilot.Project"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\PhasePilot.Project"; ValueType: string; ValueData: "Проект PhasePilot"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\PhasePilot.Project\DefaultIcon"; ValueType: string; ValueData: "{app}\assets\phasepilot.ico"
Root: HKA; Subkey: "Software\Classes\PhasePilot.Project\shell\open\command"; ValueType: string; ValueData: """{app}\PhasePilot.exe"" ""%1"""

[Run]
Filename: "{app}\PhasePilot.exe"; Description: "{cm:LaunchProgram,PhasePilot}"; Flags: nowait postinstall skipifsilent
