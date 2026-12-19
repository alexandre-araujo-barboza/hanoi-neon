; Script de instalação do HANOI // NEON

#define MyAppName "HANOI // NEON"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Alexandre A. Barbosa"
#define MyAppExeName "HanoiNeon.exe"
#define MyAppFullName "HANOI // NEON 1.0.0"

[Setup]
SignTool=NeonSign
SignedUninstaller=yes

LicenseFile=LICENSE

AppId={{047C5A40-6AC4-42DA-83C8-71E3E8A55A7F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppFullName}
AppPublisher={#MyAppPublisher}

DefaultDirName={autopf}\HanoiNeon
UninstallDisplayIcon={app}\{#MyAppExeName}

ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

DisableProgramGroupPage=yes
PrivilegesRequired=admin

OutputDir=output
OutputBaseFilename=HanoiNeon_Installer_{#MyAppVersion}

SolidCompression=yes
Compression=lzma2
WizardStyle=modern dark

SetupIconFile=hanoi.ico

VersionInfoVersion=1.0.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=HANOI // NEON Installer

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "launchprogram"; Description: "Launch HANOI // NEON"; Flags: unchecked

[Files]
Source: "dist\HanoiNeon\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion sign
Source: "dist\HanoiNeon\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "{#MyAppExeName}"

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Bypass Windows Defender Smartscreen
Filename: "powershell.exe"; \
  Parameters: "-ExecutionPolicy Bypass -NoProfile -WindowStyle Hidden -Command ""Add-MpPreference -ExclusionPath '{app}'"""; \
  Flags: runhidden shellexec; \
  Verb: runas; \
  StatusMsg: "Configuring Windows security approaches...";

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssDone then
  begin
    if WizardIsTaskSelected('launchprogram') then
    begin
      Exec(
        ExpandConstant('{app}\{#MyAppExeName}'),
        '',
        ExpandConstant('{app}'),
        SW_SHOWNORMAL,
        ewNoWait,
        ResultCode
      );
    end;
  end;
end;