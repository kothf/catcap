; Inno Setup script for the Windows installer.
; Built by packaging/desktop/build.py: iscc /DAppVersion=<ver> /DSourceDir=<dist\CatCap> /DOutputDir=<dist> catcap.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F1D3A52-6C2B-4F1E-9B0A-CA7CA9C0A001}
AppName=CatCap
AppVersion={#AppVersion}
AppVerName=CatCap {#AppVersion}
AppPublisher=Andrey Dumchin
AppPublisherURL=https://github.com/kothf/catcap
AppSupportURL=https://github.com/kothf/catcap/issues
AppUpdatesURL=https://github.com/kothf/catcap/releases
DefaultDirName={autopf}\CatCap
DefaultGroupName=CatCap
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=CatCap-{#AppVersion}-windows-x64-setup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\CatCap.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
LicenseFile={#LicenseFile}

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\CatCap"; Filename: "{app}\CatCap.exe"
Name: "{autodesktop}\CatCap"; Filename: "{app}\CatCap.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CatCap.exe"; Description: "{cm:LaunchProgram,CatCap}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\CatCap.exe"; Parameters: "--quit"; Flags: runhidden skipifdoesntexist; RunOnceId: "QuitCatCap"

[Registry]
; Start at login is switched on from CatCap's settings; remove it with the program.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "CatCap"; Flags: uninsdeletevalue dontcreatekey
