; 小丸工具箱爱丸版（ai重构）安装脚本
; 版本号与打包目录可由 build.py 通过 /D 覆盖
#ifndef MyAppVersion
#define MyAppVersion "3.0.0"
#endif
#ifndef MyDistDir
#define MyDistDir "..\dist\v3.0.0"
#endif

#define MyAppName "小丸工具箱爱丸版（ai重构）"
#define MyAppNameEn "MarukoToolbox Aiwan Edition"
#define MyAppPublisher "MarukoToolbox Aiwan Edition"
#define MyAppExeName "MarukoToolbox-Aiwan.exe"
#define MyAppUrl "https://github.com/wangsansui963/MarukoToolbox-Aiwan-Edition"

[Setup]
AppId={{8F3A6C21-4D5B-4E7A-9C12-6B8E5A0D3F47}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppUrl}
AppSupportURL={#MyAppUrl}/issues
AppUpdatesURL={#MyAppUrl}/releases
VersionInfoVersion={#MyAppVersion}
DefaultDirName={autopf}\MarukoToolbox-Aiwan
DefaultGroupName={#MyAppName}
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\assets\icon.ico
OutputDir=..\release
OutputBaseFilename=MarukoToolbox-Aiwan-Setup-{#MyAppVersion}
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
DisableProgramGroupPage=yes
AllowNoIcons=yes
ShowLanguageDialog=no
MinVersion=10.0

[Languages]
Name: "chinesesimplified"; MessagesFile: "languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "{#MyDistDir}\MarukoToolbox-Aiwan\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}\bin"; Permissions: users-modify

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\bin"
Type: filesandordirs; Name: "{app}\_internal"

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
end;
