#define MyAppName "NOVIX Runtime"
#define MyAppVersion "2.0.2"
#define MyAppPublisher "Shubh Srivastava (NOVIX Community)"
#define MyAppURL "https://github.com/Shubh-2202/NOVIX"

[Setup]
AppId={{8E7B8B4A-76E9-40BA-91A0-686D5151D5A6}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} 2.0.2
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\NOVIX
DefaultGroupName=NOVIX
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
OutputDir=dist\installer
OutputBaseFilename=NOVIX-Setup-2.0.2
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=NOVIX Runtime 2.0.2
UninstallDisplayIcon={app}\novix.exe
ChangesEnvironment=yes
ChangesAssociations=yes
SetupLogging=yes
Uninstallable=yes
VersionInfoVersion=2.0.2.0
VersionInfoProductVersion=2.0.2.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=NOVIX standalone runtime and VS Code language support
VersionInfoProductName=NOVIX Runtime

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a NOVIX Terminal desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\novix.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "vscode-extension\source\novix-language-support-1.10.0.vsix"; DestDir: "{app}"; Flags: ignoreversion
Source: "installer\novix-terminal.bat"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\NOVIX Terminal"; Filename: "{app}\novix-terminal.bat"; WorkingDir: "{app}"
Name: "{autodesktop}\NOVIX Terminal"; Filename: "{app}\novix-terminal.bat"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{group}\Uninstall NOVIX"; Filename: "{uninstallexe}"

[Registry]
Root: HKCU; Subkey: "Software\Classes\.nvx"; ValueType: string; ValueName: ""; ValueData: "NOVIX.SourceFile"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\NOVIX.SourceFile"; ValueType: string; ValueName: ""; ValueData: "NOVIX Source File"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\NOVIX.SourceFile\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\novix.exe,0"

[Code]
function PathHasEntry(const CurrentPath, Entry: string): Boolean;
var
  I, StartPos: Integer;
  Item: string;
  IsSeparator: Boolean;
begin
  Result := False;
  StartPos := 1;
  for I := 1 to Length(CurrentPath) + 1 do
  begin
    if I > Length(CurrentPath) then
      IsSeparator := True
    else
      IsSeparator := CurrentPath[I] = ';';

    if IsSeparator then
    begin
      Item := Trim(Copy(CurrentPath, StartPos, I - StartPos));
      if (Item <> '') and (CompareText(Item, Entry) = 0) then
      begin
        Result := True;
        Exit;
      end;
      StartPos := I + 1;
    end;
  end;
end;

function AddPathEntry(const CurrentPath, Entry: string): string;
begin
  if CurrentPath = '' then
    Result := Entry
  else if Copy(CurrentPath, Length(CurrentPath), 1) = ';' then
    Result := CurrentPath + Entry
  else
    Result := CurrentPath + ';' + Entry;
end;

function RemovePathEntry(const CurrentPath, Entry: string): string;
var
  I, StartPos: Integer;
  Item: string;
  IsSeparator: Boolean;
begin
  Result := '';
  StartPos := 1;
  for I := 1 to Length(CurrentPath) + 1 do
  begin
    if I > Length(CurrentPath) then
      IsSeparator := True
    else
      IsSeparator := CurrentPath[I] = ';';

    if IsSeparator then
    begin
      Item := Trim(Copy(CurrentPath, StartPos, I - StartPos));
      if (Item <> '') and (CompareText(Item, Entry) <> 0) then
      begin
        if Result <> '' then
          Result := Result + ';';
        Result := Result + Item;
      end;
      StartPos := I + 1;
    end;
  end;
end;

function FindVSCodeCLI(): string;
var
  Candidate, PathValue, Dir: string;
  I, StartPos: Integer;
  IsSeparator: Boolean;
begin
  Result := '';

  Candidate := ExpandConstant('{localappdata}\Programs\Microsoft VS Code\bin\code.cmd');
  if FileExists(Candidate) then begin Result := Candidate; Exit; end;

  Candidate := ExpandConstant('{pf}\Microsoft VS Code\bin\code.cmd');
  if FileExists(Candidate) then begin Result := Candidate; Exit; end;

  Candidate := ExpandConstant('{pf32}\Microsoft VS Code\bin\code.cmd');
  if FileExists(Candidate) then begin Result := Candidate; Exit; end;

  Candidate := ExpandConstant('{localappdata}\Programs\Microsoft VS Code Insiders\bin\code-insiders.cmd');
  if FileExists(Candidate) then begin Result := Candidate; Exit; end;

  PathValue := GetEnv('PATH');
  StartPos := 1;
  for I := 1 to Length(PathValue) + 1 do
  begin
    if I > Length(PathValue) then
      IsSeparator := True
    else
      IsSeparator := PathValue[I] = ';';

    if IsSeparator then
    begin
      Dir := Trim(Copy(PathValue, StartPos, I - StartPos));
      if (Dir <> '') and (Dir[1] = '"') then
        Dir := Copy(Dir, 2, Length(Dir) - 2);
      if Dir <> '' then
      begin
        Candidate := Dir;
        if Copy(Candidate, Length(Candidate), 1) <> '\' then
          Candidate := Candidate + '\';
        Candidate := Candidate + 'code.cmd';
        if FileExists(Candidate) then begin Result := Candidate; Exit; end;
      end;
      StartPos := I + 1;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  UserPath, NewPath, InstallPath, OpenCommand: string;
  CodeCLI, VsixPath, CmdExe: string;
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    InstallPath := ExpandConstant('{app}');
    OpenCommand := 'cmd.exe /k ""' + ExpandConstant('{app}\novix.exe') + '" "%1""';

    if not RegWriteStringValue(
      HKEY_CURRENT_USER,
      'Software\Classes\NOVIX.SourceFile\shell\open\command',
      '',
      OpenCommand) then
      MsgBox('Could not register the .nvx open command. You can still run NOVIX from PowerShell.',
        mbError, MB_OK);

    if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', UserPath) then
      UserPath := '';

    if not PathHasEntry(UserPath, InstallPath) then
    begin
      NewPath := AddPathEntry(UserPath, InstallPath);
      if not RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', NewPath) then
        MsgBox('Could not add NOVIX to your user PATH. You can still run it from its install folder.',
          mbError, MB_OK);
    end;

    VsixPath := ExpandConstant('{app}\novix-language-support-1.10.0.vsix');
    CodeCLI := FindVSCodeCLI();

    if CodeCLI <> '' then
    begin
      CmdExe := ExpandConstant('{sys}\cmd.exe');
      if Exec(CmdExe,
        '/C ""' + CodeCLI + '" --install-extension "' + VsixPath + '" --force"',
        '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
      begin
        if ResultCode = 0 then
          MsgBox('NOVIX Runtime and NOVIX Language Support were installed successfully.'#13#10#13#10 +
            'Open Visual Studio Code and create a .nvx file.',
            mbInformation, MB_OK)
        else
          MsgBox('NOVIX Runtime was installed, but automatic VS Code extension installation returned exit code ' +
            IntToStr(ResultCode) + '.'#13#10#13#10 +
            'You can install the bundled VSIX later from:' + #13#10 + VsixPath,
            mbInformation, MB_OK);
      end
      else
        MsgBox('NOVIX Runtime was installed, but VS Code extension installation could not be started.'#13#10#13#10 +
          'Bundled VSIX: ' + VsixPath,
          mbInformation, MB_OK);
    end
    else
      MsgBox('NOVIX Runtime was installed successfully.'#13#10#13#10 +
        'Visual Studio Code was not detected. Install VS Code and run NOVIX setup again to add language support.'#13#10#13#10 +
        'The VSIX is bundled at: ' + VsixPath,
        mbInformation, MB_OK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  UserPath, NewPath, InstallPath: string;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    InstallPath := ExpandConstant('{app}');
    if RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', UserPath) then
    begin
      NewPath := RemovePathEntry(UserPath, InstallPath);
      if NewPath <> UserPath then
      begin
        if NewPath = '' then
          RegDeleteValue(HKEY_CURRENT_USER, 'Environment', 'Path')
        else
          RegWriteExpandStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', NewPath);
      end;
    end;
  end;
end;
