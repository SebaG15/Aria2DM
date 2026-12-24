; Inno Setup script para generar Aria2DM-Setup.exe en Windows
[Setup]
AppName=Aria2DM
AppVersion=1.7.0
AppPublisher=Aria2DM
DefaultDirName={localappdata}\Aria2DM
DefaultGroupName=Aria2DM
OutputDir=..\..\dist
OutputBaseFilename=Aria2DM-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "..\..\dist\Aria2DM.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\extension\*"; DestDir: "{app}\extension"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Aria2DM"; Filename: "{app}\Aria2DM.exe"
Name: "{autodesktop}\Aria2DM"; Filename: "{app}\Aria2DM.exe"

[Run]
Filename: "{app}\Aria2DM.exe"; Description: "Iniciar Aria2DM"; Flags: nowait postinstall skipifsilent
