; FerroCore — Inno Setup 6 Windows Installer Script
; Produces a single zero-dependency Setup.exe for non-technical structural engineers.

#define MyAppName "FerroCore"
#ifndef MyAppVersion
  #define MyAppVersion "1.3.0"
#endif
#define MyAppPublisher "FerroCore Steel Engineering"
#define MyAppExeName "FerroCore.exe"

[Setup]
AppId={{7D9F3C21-9A4B-4E1C-B612-8F0C4E1F52A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=FerroCore_Setup_v{#MyAppVersion}
SetupIconFile=..\assets\ferrocore.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ChangesAssociations=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "teklaintegration"; Description: "Tekla Structures (19.0 - 2026.0) şablon ve makrolarını otomatik kur"; GroupDescription: "Tekla Entegrasyonu"

[Files]
Source: "..\dist\FerroCore\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\Tekla Entegrasyonunu Güncelle"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--install-tekla"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; Install path lookup for Tekla macros
Root: HKLM; Subkey: "Software\FerroCore"; ValueType: string; ValueName: "InstallDir"; ValueData: "{app}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\FerroCore"; ValueType: string; ValueName: "InstallDir"; ValueData: "{app}"; Flags: uninsdeletekey

; .tmetraj file association -> FerroCore.exe (opens Kesim PDF headlessly, Teklif in GUI!)
Root: HKCR; Subkey: ".tmetraj"; ValueType: string; ValueName: ""; ValueData: "FerroCore.Document"; Flags: uninsdeletevalue
Root: HKCR; Subkey: "FerroCore.Document"; ValueType: string; ValueName: ""; ValueData: "FerroCore Tekla Raporu"; Flags: uninsdeletekey
Root: HKCR; Subkey: "FerroCore.Document\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"
Root: HKCR; Subkey: "FerroCore.Document\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

; .ferro project file -> FerroCore.exe
Root: HKCR; Subkey: ".ferro"; ValueType: string; ValueName: ""; ValueData: "FerroCore.Project"; Flags: uninsdeletevalue
Root: HKCR; Subkey: "FerroCore.Project"; ValueType: string; ValueName: ""; ValueData: "FerroCore Projesi"; Flags: uninsdeletekey
Root: HKCR; Subkey: "FerroCore.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"
Root: HKCR; Subkey: "FerroCore.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--install-tekla --silent"; StatusMsg: "Tekla Structures şablonları ve makroları kuruluyor..."; Flags: runhidden waituntilterminated; Tasks: teklaintegration
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
