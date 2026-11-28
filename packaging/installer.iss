; Inno Setup — فایلی دامەزراندنی ConstructionLab
; داتاکان لە %APPDATA%\ConstructionLab هەڵدەگیرێن و لە کاتی لابردنی بەرنامە ناسڕدرێنەوە.
#define AppName "Construction Lab"
#define AppVersion "1.3.0"
#define AppExe "ConstructionLab.exe"

[Setup]
AppId={{6B0F2C1E-5A7D-4C2B-9E8F-3D1A7C5B9E21}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Construction Lab
DefaultDirName={autopf}\ConstructionLab
DefaultGroupName={#AppName}
OutputDir=..\dist
OutputBaseFilename=ConstructionLab-Setup-{#AppVersion}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\ConstructionLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{#AppName} (LAN server)"; Filename: "{app}\start_lan_server.bat"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
