; Script de instalação do HANOI // NEON
; Baseado na configuração original do MoneyPulse

#define MyAppName "HANOI - NEON"
#define MyAppVersion "1.0.2"
#define MyAppPublisher "Alexandre A. Barbosa"
#define MyAppExeName "HanoiNeon.exe"
#define MyAppFullName "HANOI - NEON 1.0.2"

[Setup]
; Vincula o Inno Setup ao Sign Tool
SignTool=MsSign

; Assina o instalador final gerado
SignedUninstaller=yes

; Identificação exclusiva deste aplicativo
AppId={{047C5A40-6AC4-42DA-83C8-71E3E8A55A7F}

AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppFullName}
AppPublisher={#MyAppPublisher}

DefaultDirName={autopf}\HanoiNeon
UninstallDisplayIcon={app}\{#MyAppExeName}

; Arquitetura x64
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

DisableProgramGroupPage=yes

; Instalação administrativa
PrivilegesRequired=admin

; Diretório de saída: mesma pasta do config.iss e hanoi.ico
OutputDir=C:\Users\Alexandre\Projetos\Python\Games\Hanoi

OutputBaseFilename=HanoiNeon_Installer_1.0.2

SolidCompression=yes
Compression=lzma2
WizardStyle=modern dark

; Ícone do instalador
SetupIconFile=C:\Users\Alexandre\Documents\Projetos\Python\Games\Hanoi\hanoi.ico

VersionInfoVersion=1.0.2.0
VersionInfoCompany=Alexandre A. Barbosa
VersionInfoDescription=HANOI // NEON Installer

[Languages]
Name: "english"; MessagesFile: "compiler:Languages\English.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "launchprogram"; Description: "Executar o HANOI // NEON"; Flags: unchecked

[Files]
; 1. Pega APENAS o executável principal e o ASSINA antes de empacotar
Source: "C:\Users\Alexandre\Projetos\Python\Games\Hanoi\dist\HanoiNeon\HanoiNeon.exe"; DestDir: "{app}"; Flags: ignoreversion sign

; 2. Pega TODO O RESTO da pasta, excluindo o executável já tratado acima
Source: "C:\Users\Alexandre\Projetos\Python\Games\Hanoi\dist\HanoiNeon\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "HanoiNeon.exe"

[Dirs]
Name: "{app}"; Permissions: users-modify

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Comando para exclusão no Windows Defender
Filename: "powershell.exe"; \
  Parameters: "-ExecutionPolicy Bypass -NoProfile -WindowStyle Hidden -Command ""Add-MpPreference -ExclusionPath '{app}'"""; \
  Flags: runhidden shellexec; \
  Verb: runas; \
  StatusMsg: "Configurando exceções de segurança do Windows...";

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
