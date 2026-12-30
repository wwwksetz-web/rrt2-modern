; One-click installer (Inno Setup 6). Built by scripts/make-installer.sh.
; No questions: it installs for the current user, puts an icon on the desktop and starts the
; game, which finds the original Railroad Tycoon II by itself. No original game file is packaged.

; Not the name of the original, whose icon may be on the same desktop.
#define AppName "Railroad Tycoon II - Nieuw"

[Setup]
; Fixed forever: Windows uses it to recognise an installed copy. Differs from upstream's.
AppId={{7B0E4C52-6B1F-4C0B-9C3B-2D7F0F2A9E61}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName}
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName}
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\Railroad Tycoon II Modern
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableFinishedPage=yes
ShowLanguageDialog=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
SetupIconFile=rrt2.ico
UninstallDisplayIcon={app}\rrt2.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
OutputDir={#OutputDir}
OutputBaseFilename=Railroad Tycoon II

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\rrt2.exe"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\rrt2.exe"

[Run]
Filename: "{app}\rrt2.exe"; Flags: nowait skipifsilent

; Settings and saved games stay in the user's AppData after an uninstall.
