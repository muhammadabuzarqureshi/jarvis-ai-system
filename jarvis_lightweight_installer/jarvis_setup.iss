[Setup]
AppName=JARVIS Chat
AppVersion=1.0
DefaultDirName={userpf}\JARVIS Chat
DefaultGroupName=JARVIS Chat
Compression=lzma2
SolidCompression=yes
OutputDir=Output
OutputBaseFilename=JarvisSetup

[Files]
Source: "app\*"; DestDir: "{app}\app"; Flags: recursesubdirs createallsubdirs
Source: "ollama\*"; DestDir: "{app}\ollama"
Source: "python\*"; DestDir: "{app}\python"
Source: "wheels\*"; DestDir: "{app}\wheels"
Source: "requirements.txt"; DestDir: "{app}"
Source: "launch.bat"; DestDir: "{app}"
Source: "install_lightweight.bat"; DestDir: "{app}"
Source: "download_models.bat"; DestDir: "{app}"

[Icons]
Name: "{group}\JARVIS Chat"; Filename: "{app}\launch.bat"
Name: "{userdesktop}\Launch JARVIS Chat"; Filename: "{app}\launch.bat"

[Run]
Filename: "{app}\install_lightweight.bat"; StatusMsg: "Installing Ollama, setting up environment, and downloading models (this may take a while)..."; Flags: runhidden
