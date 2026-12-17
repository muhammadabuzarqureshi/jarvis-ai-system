; One setup program for the terminal chat (Inno Setup 6).
;   python package_for_windows.py
;   iscc jarvis_lightweight_installer\jarvis_setup.iss

[Setup]
AppId={{6C5B0E0B-3F0E-4C55-9A0B-6B2E7C1E6F21}
AppName=JARVIS Chat
AppVersion=2.1.0
AppPublisher=Muhammad Abuzar Qureshi
AppPublisherURL=https://github.com/muhammadabuzarqureshi/jarvis-ai-system
DefaultDirName={userpf}\JARVIS Chat
DefaultGroupName=JARVIS Chat
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2
SolidCompression=yes
LicenseFile=..\LICENSE
SetupIconFile=..\jarvis_icon.ico
UninstallDisplayIcon={app}\jarvis_icon.ico
OutputDir=..\dist\release
OutputBaseFilename=JarvisChatSetup

[Files]
Source: "..\jarvis_windows_package\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\JARVIS Chat"; Filename: "{app}\launch.bat"; IconFilename: "{app}\jarvis_icon.ico"; WorkingDir: "{app}"
Name: "{userdesktop}\JARVIS Chat"; Filename: "{app}\launch.bat"; IconFilename: "{app}\jarvis_icon.ico"; WorkingDir: "{app}"

[Run]
; Runs in a visible window, so that the download of the model can be followed.
Filename: "{app}\install.bat"; Parameters: "/auto"; Description: "Set up Ollama and download a small AI model (1 GB)"; Flags: postinstall shellexec skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: filesandordirs; Name: "{app}\packages"
