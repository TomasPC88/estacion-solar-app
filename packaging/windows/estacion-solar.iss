; Instalador de Windows (Inno Setup). Lo compila GitHub Actions:
;   iscc /DVersion=X.Y.Z packaging\windows\estacion-solar.iss
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6F1C3E2A-5B7D-4E8F-9A10-2C3D4E5F6A7B}
AppName=Estación solar
AppVersion={#Version}
AppPublisher=TomasPC88
AppPublisherURL=https://github.com/TomasPC88/estacion-solar-app
DefaultDirName={localappdata}\Programs\EstacionSolar
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=estacion-solar-{#Version}-windows
SetupIconFile=estacion-solar.ico
UninstallDisplayIcon={app}\EstacionSolar.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
LicenseFile=..\..\LICENSE

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "driver"; Description: "Instalar el driver del adaptador USB-serie (CH340, de WCH; pide permiso de administrador)"; GroupDescription: "Opciones:"
Name: "autoarranque"; Description: "Iniciar con Windows"; GroupDescription: "Opciones:"

[Files]
Source: "..\..\build\windows\EstacionSolar\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "config.ini.ejemplo"; DestDir: "{app}"; Flags: ignoreversion
; Driver oficial CH341SER de WCH, firmado por Microsoft (lo descarga y verifica GitHub Actions)
Source: "..\..\build\driver-ch340\*"; DestDir: "{app}\driver-ch340"; Flags: ignoreversion; Tasks: driver

[Icons]
Name: "{userprograms}\Estación solar"; Filename: "{app}\EstacionSolar.exe"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; \
  ValueName: "EstacionSolar"; ValueData: """{app}\EstacionSolar.exe"""; Tasks: autoarranque; \
  Flags: uninsdeletevalue
; Al desinstalar, borrar también el autoarranque si se activó desde el menú de la app.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; \
  ValueName: "EstacionSolar"; Flags: uninsdeletevalue

[Run]
; Solo este paso pide administrador (ventana de Windows); pnputil no hace nada si ya está.
; {sysnative}: el instalador es de 32 bits y Windows le redirige System32 a SysWOW64, donde
; pnputil no existe (error «ShellExecuteEx falló; código 2»).
Filename: "{sysnative}\pnputil.exe"; Parameters: "/add-driver ""{app}\driver-ch340\CH341SER.INF"" /install"; \
  Verb: runas; Flags: shellexec runhidden waituntilterminated; Tasks: driver; \
  StatusMsg: "Instalando el driver del adaptador USB-serie…"
Filename: "{app}\EstacionSolar.exe"; Description: "Abrir Estación solar"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM EstacionSolar.exe /F"; Flags: runhidden; RunOnceId: "CerrarApp"
