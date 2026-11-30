; Inno Setup 6 script — creates dist\EngReport-Setup-1.0.0.exe
; User data is kept in %APPDATA%\EngReportSystem and is NOT removed on uninstall or update.
#define AppVersion "1.0.0"

[Setup]
AppId={{DC818F2E-C4BF-4D6F-B1A6-D1E777576CA3}
AppName=Engineering Project Monitoring & Monthly Reporting System
AppVersion={#AppVersion}
AppPublisher=Sulaymaniyah Investment Directorate
DefaultDirName={autopf}\EngReport
DefaultGroupName=Engineering Reports
UninstallDisplayIcon={app}\EngReport.exe
OutputDir=..\dist
OutputBaseFilename=EngReport-Setup-{#AppVersion}
SetupIconFile=app.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\EngReport\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\USER_GUIDE.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\docs\BUILD_AND_INSTALL.md"; DestDir: "{app}\docs"; Flags: ignoreversion

[Icons]
Name: "{group}\Engineering Reports"; Filename: "{app}\EngReport.exe"
Name: "{group}\User guide"; Filename: "{app}\docs\USER_GUIDE.md"
Name: "{autodesktop}\Engineering Reports"; Filename: "{app}\EngReport.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\EngReport.exe"; Description: "{cm:LaunchProgram,Engineering Reports}"; Flags: nowait postinstall skipifsilent
