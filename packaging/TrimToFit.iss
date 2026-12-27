; TrimToFit installer. Build with packaging/build_installers.py, which passes the defines below.
;   /DFULL            include FFmpeg, FFprobe and Deno (offline installer)
;   otherwise         web installer: checks the PC and downloads the missing tools
; Tool URLs, versions and SHA-256 come from trimtofit/utils/deps.py.

#define AppName "TrimToFit"
#ifndef AppVersion
  #error AppVersion not defined. Use packaging/build_installers.py
#endif
#define Root ".."

[Setup]
AppId={{8F3C2A6E-5B1D-4E7A-9C2F-3D6B1A7E9F40}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=TrimToFit
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\TrimToFit
DefaultGroupName=TrimToFit
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir={#Root}\dist\installers
#ifdef FULL
OutputBaseFilename=TrimToFit-{#AppVersion}-Setup-Full
#else
OutputBaseFilename=TrimToFit-{#AppVersion}-Setup-Web
#endif
SetupIconFile=trimtofit.ico
UninstallDisplayIcon={app}\TrimToFit.exe
UninstallDisplayName={#AppName}
Compression=lzma2/ultra
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[InstallDelete]
; Remove files of an older version before copying the new one
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Root}\dist\TrimToFit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef FULL
Source: "{#ToolsDir}\ffmpeg.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "{#ToolsDir}\ffprobe.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "{#ToolsDir}\deno.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
#endif

[Icons]
Name: "{autoprograms}\TrimToFit"; Filename: "{app}\TrimToFit.exe"
Name: "{autodesktop}\TrimToFit"; Filename: "{app}\TrimToFit.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\TrimToFit.exe"; Description: "Launch TrimToFit"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Tools downloaded during setup or by the app's Repair
Type: filesandordirs; Name: "{app}\bin"
Type: dirifempty; Name: "{app}"

#ifndef FULL
[Code]
var
  ToolsPage: TInputOptionWizardPage;
  DownloadPage: TDownloadWizardPage;
  ToolsPageShown, GotFfmpeg, GotDeno: Boolean;

function AppBin: String;
begin
  Result := ExpandConstant('{app}\bin');
end;

function UserBin: String;
begin
  Result := ExpandConstant('{localappdata}\TrimToFit\bin');
end;

function HasFfmpeg: Boolean;
begin
  Result := (FileExists(AppBin + '\ffmpeg.exe') and FileExists(AppBin + '\ffprobe.exe')) or
            (FileExists(UserBin + '\ffmpeg.exe') and FileExists(UserBin + '\ffprobe.exe'));
end;

function HasDeno: Boolean;
begin
  Result := FileExists(AppBin + '\deno.exe') or FileExists(UserBin + '\deno.exe');
end;

function SkipDenoParam: Boolean;
begin
  Result := Pos('/NODENO', Uppercase(GetCmdTail)) > 0;
end;

function OnDownloadProgress(const Url, FileName: String; const Progress, ProgressMax: Int64): Boolean;
begin
  Result := True;
end;

procedure InitializeWizard;
begin
  ToolsPage := CreateInputOptionPage(wpSelectTasks, 'Checking your PC',
    'TrimToFit uses a few free tools. Setup downloads them from their official sources and checks each file.',
    'Ticked items will be downloaded and installed:', False, False);
  ToolsPage.Add('FFmpeg {#FfmpegVersion}: needed for all editing (about {#FfmpegMB} MB download)');
  ToolsPage.Add('Deno {#DenoVersion}: needed for YouTube downloads, optional (about {#DenoMB} MB download)');
  DownloadPage := CreateDownloadPage('Downloading tools',
    'Please wait while Setup downloads and checks the tools.', @OnDownloadProgress);
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = ToolsPage.ID) and HasFfmpeg and HasDeno;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = ToolsPage.ID then
  begin
    ToolsPageShown := True;
    ToolsPage.Values[0] := not HasFfmpeg;
    ToolsPage.CheckListBox.ItemEnabled[0] := False;   { required: always installed if missing }
    if HasFfmpeg then
      ToolsPage.CheckListBox.ItemCaption[0] := 'FFmpeg: already installed';
    ToolsPage.Values[1] := not HasDeno;
    ToolsPage.CheckListBox.ItemEnabled[1] := not HasDeno;
    if HasDeno then
      ToolsPage.CheckListBox.ItemCaption[1] := 'Deno (YouTube support): already installed';
  end;
end;

function WantFfmpeg: Boolean;
begin
  Result := not HasFfmpeg;
end;

function WantDeno: Boolean;
begin
  if HasDeno then
    Result := False
  else if ToolsPageShown then
    Result := ToolsPage.Values[1]
  else
    Result := not SkipDenoParam;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Retry: Boolean;
begin
  Result := True;
  if CurPageID <> wpReady then
    exit;
  GotFfmpeg := False;
  GotDeno := False;
  if not (WantFfmpeg or WantDeno) then
    exit;
  repeat
    Retry := False;
    DownloadPage.Clear;
    if WantFfmpeg then
      DownloadPage.Add('{#FfmpegUrl}', 'ffmpeg.zip', '{#FfmpegSha}');
    if WantDeno then
      DownloadPage.Add('{#DenoUrl}', 'deno.zip', '{#DenoSha}');
    DownloadPage.Show;
    try
      try
        DownloadPage.Download;
        GotFfmpeg := WantFfmpeg;
        GotDeno := WantDeno;
      except
        if DownloadPage.AbortedByUser then
          Log('Download cancelled by the user.')
        else
          Retry := SuppressibleMsgBox('Could not download the tools:' + #13#10 + GetExceptionMessage + #13#10#13#10 +
            'Check your internet connection and click Yes to try again.' + #13#10 +
            'Click No to continue without them. TrimToFit will offer to install them when it starts.',
            mbError, MB_YESNO, IDNO) = IDYES;
      end;
    finally
      DownloadPage.Hide;
    end;
  until not Retry;
end;

function Unzip(Zip, Dest: String): Boolean;
var
  Code: Integer;
begin
  StringChangeEx(Zip, '''', '''''', True);
  StringChangeEx(Dest, '''', '''''', True);
  Result := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath ''' +
    Zip + ''' -DestinationPath ''' + Dest + ''' -Force"', '', SW_HIDE, ewWaitUntilTerminated, Code)
    and (Code = 0);
end;

procedure InstallTool(ToolName, Zip, Inner: String; Names: array of String);
var
  Work: String;
  I: Integer;
begin
  WizardForm.StatusLabel.Caption := 'Installing ' + ToolName + '...';
  Work := ExpandConstant('{tmp}\unpack-') + ToolName;
  ForceDirectories(AppBin);
  if not Unzip(ExpandConstant('{tmp}\') + Zip, Work) then
  begin
    SuppressibleMsgBox(ToolName + ' could not be unpacked. TrimToFit will offer to install it when it starts.',
      mbError, MB_OK, IDOK);
    exit;
  end;
  for I := 0 to GetArrayLength(Names) - 1 do
    if not FileCopy(Work + Inner + '\' + Names[I], AppBin + '\' + Names[I], False) then
      Log('Could not copy ' + Names[I]);
  DelTree(Work, True, True, True);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if GotFfmpeg then
      InstallTool('FFmpeg', 'ffmpeg.zip', '\{#FfmpegDir}\bin', ['ffmpeg.exe', 'ffprobe.exe']);
    if GotDeno then
      InstallTool('Deno', 'deno.zip', '', ['deno.exe']);
  end;
end;
#endif
