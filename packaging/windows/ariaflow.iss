; Inno Setup script para generar AriaFlow-Setup.exe en Windows
[Setup]
AppName=AriaFlow
AppVersion=1.0.0
AppPublisher=AriaFlow
DefaultDirName={localappdata}\AriaFlow
DefaultGroupName=AriaFlow
OutputDir=..\..\dist
OutputBaseFilename=AriaFlow-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "..\..\dist\AriaFlow.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\extension\*"; DestDir: "{app}\extension"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AriaFlow"; Filename: "{app}\AriaFlow.exe"
Name: "{autodesktop}\AriaFlow"; Filename: "{app}\AriaFlow.exe"

[Run]
Filename: "{app}\AriaFlow.exe"; Description: "Iniciar AriaFlow"; Flags: nowait postinstall skipifsilent
