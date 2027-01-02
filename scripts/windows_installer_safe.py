"""The safe update inside the Windows installer: /safe=1 (only an in-app update will pass it). windows_installer.script(safe=True) puts it in; without it today's installer comes out unchanged.
NOTHING PASSES safe=True YET, except scripts/trial_safe_installer.py (a made-up program).

  beside     the new files are written to {app}\\.update\\new while the old version stands untouched
  aside      the old ones are renamed into .update\\old: only names this package has at its top, so a file of the person's own in that folder is never moved or deleted; the uninstaller stays
  swap-in    the new ones are renamed into their place, with the retired add-ons the person's own add-ons still name
  wait       Kodi is started; it writes its build number into STARTED when it stands
  back-clear, back-fill    it ended twice or hung: the new files go to .update\\bad, the old ones come back
  setup-back the setup copy (setup_copy.py, run by the old version's own Python) is put back, only when the new version has run; RESULT says for the card of the old version how that went
  finish     .update and the start entry go

The note says the step that is being done, and is on the disk before it begins. A one-time start entry of this user (RunOnce) runs this Setup again after a cut; Windows takes the entry out before
it runs it, so it is put back first of all."""
import re
from pathlib import Path

RUN_ONCE = r'Software\Microsoft\Windows\CurrentVersion\RunOnce'
STARTED = r'portable_data\userdata\addon_data\service.kodi.windows.bootstrap\started-well.txt'
DATA = 'portable_data'
STORE = r'portable_data\setup-copies'      # beside userdata: setup_copy refuses a place inside it
RESULT = r'portable_data\safe-update.result'      # safe_update.read
PYTHON = r'addons\service.kodi.windows.bootstrap\lib_airplay\python311\python.exe'
COPIER = r'addons\service.kodi.ios.bootstrap\resources\lib\setup_copy.py'

CODE = r'''
const
  UPDATE_DATA = 'portable_data';
  UPDATE_ENTRIES = '%(key)s';
  UPDATE_LONGEST = 260;      { Windows does not run a longer line }

type
  TUpdateExecuteInfo = record
    cbSize: DWORD; fMask: Cardinal; Wnd: HWND; lpVerb: String; lpFile: String; lpParameters: String; lpDirectory: String; nShow: Integer; hInstApp: THandle;
    lpIDList: DWORD; lpClass: String; hkeyClass: THandle; dwHotKey: DWORD; hMonitor: THandle; hProcess: THandle;
  end;
  TUpdateProcessList = array [0..8191] of DWORD;
function UpdateExecute(var Info: TUpdateExecuteInfo): BOOL; external 'ShellExecuteExW@shell32.dll stdcall';
function UpdateWaitFor(H: THandle; Ms: DWORD): DWORD; external 'WaitForSingleObject@kernel32.dll stdcall';
function UpdateEnd(H: THandle; Code: Cardinal): BOOL; external 'TerminateProcess@kernel32.dll stdcall';
function UpdateExitCode(H: THandle; var Code: DWORD): BOOL; external 'GetExitCodeProcess@kernel32.dll stdcall';
function UpdateClose(H: THandle): BOOL; external 'CloseHandle@kernel32.dll stdcall';
function UpdateProcesses(var List: TUpdateProcessList; Size: DWORD; var Used: DWORD): BOOL; external 'K32EnumProcesses@kernel32.dll stdcall';
function UpdateOpen(Access: DWORD; Inherit: BOOL; Pid: DWORD): THandle; external 'OpenProcess@kernel32.dll stdcall';
function UpdateProgram(H: THandle; Flags: DWORD; Name: String; var Size: DWORD): BOOL; external 'QueryFullProcessImageNameW@kernel32.dll stdcall';
function UpdateMove(A, B: String; Flags: DWORD): BOOL; external 'MoveFileExW@kernel32.dll stdcall';

var
  UpdateHome: String;
  UpdateMine, UpdateOpened: Boolean;      { this Setup is the one at work; Kodi was started by it }

function Safe: Boolean;
begin
  Result := ExpandConstant('{param:safe|0}') = '1';
end;

function NotSafe: Boolean;
begin
  Result := not Safe;
end;

function UpdateAt(Name: String): String;
begin
  Result := UpdateHome + '\.update\' + Name;
end;

{ Where the program files are written. }
function UpdateTarget(Param: String): String;
begin
  if Safe then
    Result := ExpandConstant('{app}\.update\new')
  else
    Result := ExpandConstant('{app}');
end;

procedure UpdateSay(S: String);
begin
  Log('safe update: ' + S);
  SaveStringToFile(UpdateHome + '\' + UPDATE_DATA + '\safe-update.log', S + #13#10, True);
end;

procedure UpdatePoint(Name: String);
begin
%(point)s
end;

{ Written beside and renamed over, so a cut never leaves half a note. }
procedure UpdateNote(Step: String);
begin
  ForceDirectories(UpdateHome + '\.update');
  SaveStringToFile(UpdateAt('note.tmp'), Step, False);
  if not UpdateMove(UpdateAt('note.tmp'), UpdateAt('note'), 1 or 8) then
    RaiseException('the note cannot be written');
  UpdateSay('note ' + Step);
end;

function UpdateNoted: String;
var
  S: AnsiString;
begin
  Result := '';
  if LoadStringFromFile(UpdateAt('note'), S) then
    Result := String(S);
end;

{ The names at the top of this package, the data folder left out. Nothing else in the folder is ever touched. }
procedure UpdateNames(Names: TStringList);
begin
%(names)s
end;

{ A program that runs from what is moved here: ours by its place, never by its name. Something else a person keeps in this folder is not. The torrent engine lies in the data folder; it would
  hold its files when the setup is put back. }
function UpdateOurs(Name: String; WithKodi: Boolean): Boolean;
var
  Rest: String;
  Names: TStringList;
begin
  Result := False;
  if (CompareText(Copy(Name, 1, Length(UpdateHome) + 1), UpdateHome + '\') <> 0) or (CompareText(Name, ExpandConstant('{srcexe}')) = 0) then
    exit;
  Rest := Lowercase(Copy(Name, Length(UpdateHome) + 2, Length(Name)));
  if (Rest = 'kodi.exe') and not WithKodi then
    exit;
  if (Pos('.update\', Rest) = 1) or (Pos(UPDATE_DATA + '\userdata\addon_data\plugin.video.elementum\', Rest) = 1) then
  begin
    Result := True;
    exit;
  end;
  if Pos('\', Rest) > 0 then
    Rest := Copy(Rest, 1, Pos('\', Rest) - 1);
  Names := TStringList.Create;
  try
    UpdateNames(Names);
    Result := Names.IndexOf(Rest) >= 0;      { this list looks without regard to capitals }
  finally
    Names.Free;
  end;
end;

{ How many of them run; with Finish they are ended. }
function UpdateRunning(WithKodi, Finish: Boolean): Integer;
var
  List: TUpdateProcessList;
  Used, Size: DWORD;
  I: Integer;
  H: THandle;
  Name: String;
begin
  Result := 0;
  Used := 0;
  if not UpdateProcesses(List, 32768, Used) then
    exit;
  for I := 0 to (Used div 4) - 1 do
  begin
    H := UpdateOpen($101001, False, List[I]);      { look, end, wait: only this user's own }
    if H <> 0 then
    begin
      Name := StringOfChar(' ', 1024);
      Size := 1024;
      if UpdateProgram(H, 0, Name, Size) then
        if UpdateOurs(Copy(Name, 1, Size), WithKodi) then
        begin
          Result := Result + 1;
          if Finish then
          begin
            UpdateEnd(H, 9);
            UpdateWaitFor(H, 5000);
          end;
        end;
      UpdateClose(H);
    end;
  end;
end;

{ Kodi's helpers live a little longer than Kodi. They get time to end by themselves; what is still there then is ended. }
procedure UpdateFree(WithKodi: Boolean);
var
  I: Integer;
begin
  for I := 1 to StrToInt(ExpandConstant('{param:helpers|10}')) * 5 do
  begin
    if UpdateRunning(WithKodi, False) = 0 then
      exit;
    Sleep(200);
  end;
  UpdateSay('programs of ours ended: ' + IntToStr(UpdateRunning(WithKodi, True)));
end;

{ Somebody may hold a file for a moment (a virus scanner reads what is new), and then its whole folder cannot be renamed. }
function UpdateRename(A, B: String): Boolean;
var
  I: Integer;
begin
  for I := 1 to StrToInt(ExpandConstant('{param:moving|20}')) * 5 do
  begin
    Result := RenameFile(A, B);
    if Result then
      exit;
    Sleep(200);
  end;
end;

{ A rename on the same drive moves no bytes. }
function UpdateMoveAll(From, Into, Stop: String): Boolean;
var
  Names: TStringList;
  I, Moved: Integer;
begin
  Result := True;
  Moved := 0;
  Names := TStringList.Create;
  try
    UpdateNames(Names);
    ForceDirectories(Into);
    for I := 0 to Names.Count - 1 do
      if FileExists(From + '\' + Names[I]) or DirExists(From + '\' + Names[I]) then
      begin
        if not UpdateRename(From + '\' + Names[I], Into + '\' + Names[I]) then
        begin
          UpdateSay('cannot move ' + Names[I]);
          Result := False;
          exit;
        end;
        Moved := Moved + 1;
        if Moved = 1 then
          UpdatePoint(Stop);
      end;
  finally
    Names.Free;
  end;
end;

{ This Setup lies in the program's own data folder, which is never moved. At a sign-in it finds the program by that: with /DIR the line would be longer than Windows runs. }
function UpdateOwnPlace: String;
var
  Here: String;
begin
  Here := ExpandConstant('{srcexe}');
  Result := Copy(Here, 1, Pos('\' + UPDATE_DATA + '\', Here) - 1);
end;

function UpdateEntry: String;
begin
  Result := 'KodiReimaginedUpdate-' + Copy(GetSHA1OfString(Lowercase(UpdateHome)), 1, 8);
end;

function UpdateSetEntry: Boolean;
var
  Line: String;
begin
  Line := '"' + ExpandConstant('{srcexe}') + '" /safe=1 /recover=1 /VERYSILENT /SUPPRESSMSGBOXES';
  Result := (Length(Line) <= UPDATE_LONGEST) and RegWriteStringValue(HKCU, UPDATE_ENTRIES, UpdateEntry, Line);
  if Result then
    UpdateSay('entry set')
  else
    UpdateSay('entry refused');
end;

procedure UpdateFinish;
var
  Tries: Integer;
begin
  UpdateNote('finish');
  UpdatePoint('finish');
  for Tries := 1 to 5 do
  begin
    DelTree(UpdateAt('old'), True, True, True);
    DelTree(UpdateAt('new'), True, True, True);
    DelTree(UpdateAt('bad'), True, True, True);
    if not (DirExists(UpdateAt('old')) or DirExists(UpdateAt('new')) or DirExists(UpdateAt('bad'))) then
      break;
    if Tries = 5 then
    begin
      UpdateSetEntry;
      UpdateSay('something is left, the next sign-in tidies');      { the note and the entry stay; the app itself is whole }
      exit;
    end;
    Sleep(500);
  end;
  DelTree(UpdateHome + '\.update', True, True, True);
  RegDeleteValue(HKCU, UPDATE_ENTRIES, UpdateEntry);      { last: until here a cut still has somebody who tidies }
  UpdateSay('finished');
end;

function UpdateStart: THandle;
var
  Info: TUpdateExecuteInfo;
begin
  Info.cbSize := SizeOf(Info);
  Info.fMask := $40;
  Info.lpFile := UpdateHome + '\kodi.exe';
  Info.lpParameters := '-p';
  Info.lpDirectory := UpdateHome;
  Info.nShow := 1;
  Result := 0;
  UpdateOpened := True;
  if UpdateExecute(Info) then
    Result := Info.hProcess;
end;

{ The old version stands again. What the new one did to the settings goes too, when it has run at all. }
procedure UpdateOldStands;
var
  Code, Tries: Integer;
begin
  if FileExists(UpdateAt('ran')) then
  begin
    UpdateNote('setup-back');
    UpdateFree(True);
    UpdatePoint('setup-back');
    for Tries := 1 to 5 do      { something may hold a file for a moment; asked again, it mends a half one first }
    begin
      if not Exec(UpdateHome + '\%(python)s', '-I -B "' + UpdateHome + '\%(copier)s" put-back "' + UpdateHome + '" "' + UpdateHome + '\%(store)s"', UpdateHome, 0, ewWaitUntilTerminated, Code) then
        Code := -1;
      if Code = 0 then
        break;
      UpdateSay('setup copy: ' + IntToStr(Code));
      Sleep(1000);
    end;
    if Code = 0 then
      SaveStringToFile(UpdateHome + '\%(result)s', 'copy loaded', False)
    else
      SaveStringToFile(UpdateHome + '\%(result)s', 'copy not loaded', False);
  end;
  UpdateFinish;
  UpdateClose(UpdateStart);
  UpdateSay('went back');
end;

{ Clear = the new files go first. Not when moving the old ones aside was cut short: what still stands there is old. }
{ Half of one version and half of the other cannot start: going back is tried on and on (at first for 20 seconds, then for minutes), and only then left to the next sign-in. }
function UpdateMoveBack(From, Into, Stop: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to StrToInt(ExpandConstant('{param:rounds|40}')) do
  begin
    UpdateFree(True);
    Result := UpdateMoveAll(From, Into, Stop);
    if Result then
      exit;
  end;
  UpdateSay('left to the next sign-in');
end;

procedure UpdateGoBack(Clear: Boolean);
begin
  if Clear then
  begin
    UpdateNote('back-clear');
    if not UpdateMoveBack(UpdateHome, UpdateAt('bad'), 'back-clear') then
      exit;
  end;
  UpdateNote('back-fill');
  if not UpdateMoveBack(UpdateAt('old'), UpdateHome, 'back-fill') then
    exit;
  UpdateOldStands;
end;

{ Kodi's own login screen comes before our service: nobody may have signed in yet, so no time limit then. }
function UpdateLoginScreen: Boolean;
var
  S: AnsiString;
begin
  Result := LoadStringFromFile(UpdateHome + '\portable_data\userdata\profiles.xml', S) and (Pos('<useloginscreen>true</useloginscreen>', Lowercase(String(S))) > 0);
end;

function UpdateStartedWell: Boolean;
var
  S: AnsiString;
begin
  Result := LoadStringFromFile(UpdateHome + '\%(started)s', S) and (Trim(String(S)) = '%(number)d');
end;

{ Kodi's own codes for: closed by the person, power off, restart the PC, restart Kodi. Whoever can close it has it running. }
function UpdateClosedByPerson(P: THandle): Boolean;
var
  Code: DWORD;
begin
  Result := False;
  if P <> 0 then
    if UpdateExitCode(P, Code) then
      Result := (Code = 0) or ((Code >= 64) and (Code <= 66));
end;

procedure UpdateWait;
var
  Ends, Tenths, Limit: Integer;
  Login: Boolean;
  P: THandle;
begin
  UpdateNote('wait');
  SaveStringToFile(UpdateAt('ran'), 'yes', False);
  Ends := 0;
  Tenths := 0;
  Limit := StrToInt(ExpandConstant('{param:limit|300}')) * 10;
  Login := UpdateLoginScreen;
  P := UpdateStart;
  UpdatePoint('wait');
  while True do
  begin
    if UpdateStartedWell then
    begin
      UpdateSay('started well');
      UpdateClose(P);
      UpdateFinish;
      exit;
    end;
    if (P = 0) or (UpdateWaitFor(P, 0) = 0) then
    begin
      if UpdateClosedByPerson(P) then
      begin
        UpdateSay('closed by the person');
        UpdateClose(P);
        UpdateFinish;
        exit;
      end;
      Ends := Ends + 1;
      UpdateSay('ended without the note');
      if P <> 0 then
        UpdateClose(P);
      P := 0;
      if Ends >= 2 then
        break;
      P := UpdateStart;
    end;
    if (Tenths >= Limit) and not Login then
    begin
      UpdateSay('time is up');
      break;
    end;
    Sleep(100);
    Tenths := Tenths + 1;
  end;
  if P <> 0 then
  begin
    UpdateEnd(P, 9);      { a program that hangs holds its own files }
    UpdateWaitFor(P, 5000);
    UpdateClose(P);
  end;
  UpdateGoBack(True);
end;

{ An update that was cut short: finish it or go back. }
procedure UpdateRecover;
var
  Step: String;
begin
  Step := UpdateNoted;
  if Step = '' then
  begin
    RegDeleteValue(HKCU, UPDATE_ENTRIES, UpdateEntry);
    exit;
  end;
  UpdateSay('recover from ' + Step);
  UpdateSetEntry;
  if (Step = 'finish') or (Step = 'beside') then
    UpdateFinish
  else if Step = 'wait' then
  begin
    if UpdateStartedWell then
      UpdateFinish
    else
      UpdateWait;
  end
  else if Step = 'setup-back' then
    UpdateOldStands
  else
    UpdateGoBack((Step = 'back-clear') or (Step = 'swap-in'));
end;

{ A running program's file cannot be opened for writing. }
function UpdateKodiClosed: Boolean;
var
  I: Integer;
  F: TFileStream;
begin
  Result := False;
  for I := 1 to StrToInt(ExpandConstant('{param:closing|60}')) * 5 do
  begin
    try
      F := TFileStream.Create(UpdateHome + '\kodi.exe', fmOpenReadWrite or fmShareExclusive);
      F.Free;
      Result := True;
      exit;
    except
      Sleep(200);
    end;
  end;
  UpdateSay('Kodi is still open');
end;

function InitializeSetup: Boolean;
var
  Free, Total: Int64;
begin
  Result := NotSafe;
  if Result then
    exit;
  UpdateHome := UpdateOwnPlace;
  if (UpdateHome = '') or not DirExists(UpdateHome + '\' + UPDATE_DATA) then
    exit;
  if CheckForMutexes('KodiReimaginedUpdate-' + GetSHA1OfString(Lowercase(UpdateHome))) then
  begin
    UpdateSay('another one is at work');
    exit;
  end;
  CreateMutex('KodiReimaginedUpdate-' + GetSHA1OfString(Lowercase(UpdateHome)));
  UpdateMine := True;
  UpdateRecover;
  if (ExpandConstant('{param:recover|0}') = '1') or (UpdateNoted <> '') then      { still a note: it could not be mended now, so nothing new is begun }
    exit;
  if not GetSpaceOnDisk64(UpdateHome, Free, Total) or (Free < %(need)s) then
  begin
    UpdateSay('no room');
    exit;
  end;
  Result := UpdateKodiClosed and UpdateSetEntry;      { without the entry a cut could leave no program to start: then nothing is begun }
end;

{ An add-on of ours that is retired stays when one the person installed names it: it is copied, so that going back still finds it. }
procedure UpdateCopyTree(From, Into: String);
var
  Found: TFindRec;
begin
  ForceDirectories(Into);
  if FindFirst(From + '\*', Found) then
  try
    repeat
      if Found.Attributes and FILE_ATTRIBUTE_DIRECTORY = 0 then
        CopyFile(From + '\' + Found.Name, Into + '\' + Found.Name, False)
      else if (Found.Name <> '.') and (Found.Name <> '..') then
        UpdateCopyTree(From + '\' + Found.Name, Into + '\' + Found.Name);
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

procedure UpdateKeep(Name: String; NobodyNeedsIt: Boolean);
begin
  if DirExists(UpdateAt('old\addons\' + Name)) and not NobodyNeedsIt then
    UpdateCopyTree(UpdateAt('old\addons\' + Name), UpdateHome + '\addons\' + Name);
end;

{ The folder Setup installs into has to be the one this Setup lies in: with two installs on one PC they can differ. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if Safe and (CompareText(RemoveBackslash(ExpandConstant('{app}')), UpdateHome) <> 0) then
  begin
    UpdateSay('another folder');
    RegDeleteValue(HKCU, UPDATE_ENTRIES, UpdateEntry);
    Result := 'This update belongs to another folder.';
  end;
end;

{ Kodi closed for this update. When nothing came of it (no room, a file that cannot be written), it is opened again all the same; its next start says that nothing was changed. }
procedure DeinitializeSetup;
begin
  if not UpdateMine or UpdateOpened or (ExpandConstant('{param:recover|0}') = '1') then
    exit;
  if UpdateNoted <> '' then
    UpdateRecover;
  if not UpdateOpened and ((UpdateNoted = '') or (UpdateNoted = 'finish')) and UpdateKodiClosed then
  begin
    UpdateSay('nothing changed, opened again');
    UpdateClose(UpdateStart);
  end;
end;

procedure CurStepChanged(Step: TSetupStep);
begin
  if not Safe then
    exit;
  if Step = ssInstall then
  begin
    DeleteFile(UpdateHome + '\%(result)s');
    UpdateNote('beside');
    UpdatePoint('beside');
  end;
  if Step = ssPostInstall then
  begin
    UpdatePoint('written');
    WizardForm.Hide;
    UpdateNote('aside');
    UpdateFree(False);      { Kodi itself has closed; one that was opened again meanwhile is the person's }
    if not UpdateMoveAll(UpdateHome, UpdateAt('old'), 'aside') then
    begin
      UpdateGoBack(False);
      exit;
    end;
    UpdateNote('swap-in');
    if not UpdateMoveAll(UpdateAt('new'), UpdateHome, 'swap-in') then
    begin
      UpdateGoBack(True);
      exit;
    end;
%(keep)s
    UpdateWait;
  end;
end;
'''

POINT = """  UpdateSay('point ' + Name);
  if ExpandConstant('{param:stopat|}') = Name then
  begin
    SaveStringToFile(UpdateHome + '\\portable_data\\stopped', Name, False);
    Sleep(60000);
  end;"""


def names(source):
    """What lies at the top of the package. Every one is ours."""
    found = sorted(p.name for p in Path(source).iterdir() if p.name.lower() != DATA)
    if '.update' in found or any("'" in n or re.match(r'unins\d', n, re.I) for n in found):
        raise ValueError('a name in the package would clash with the update')
    return found


def size(source):
    return sum(p.stat().st_size for p in Path(source).rglob('*') if p.is_file())


def apply(text, source, number, retired, trial=False, key=RUN_ONCE):
    """Today's installer script with the safe update in it. `retired`: (add-on, the condition under which it may go)."""
    if not number:
        raise ValueError('a safe update needs a build number: Kodi says with it that it has started')
    top = names(source)

    def put(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError('the installer script has changed: ' + old[:60])
        text = text.replace(old, new)
    put('DestDir: "{app}"; Excludes: "portable_data\\*"', 'DestDir: "{code:UpdateTarget}"; Excludes: "portable_data\\*"')
    put('Check: Relaunch', 'Check: Relaunch and NotSafe')
    head, rest = text.split('[InstallDelete]\n', 1)      # those files are not in the new folder anyway, and the old version must stay whole
    lines, after = rest.split('\n\n[Icons]', 1)
    lines = '\n'.join(line + (' and NotSafe' if 'Check: ' in line else '; Check: NotSafe') for line in lines.split('\n'))
    text = head + '[InstallDelete]\n' + lines + '\n\n[Icons]' + after
    put('[Code]\n', '[UninstallDelete]\n; What a safe update brought in is not in the uninstaller\'s own list.\n' +
        ''.join('Type: filesandordirs; Name: "{app}\\%s"\n' % name for name in top + ['.update']) + '\n[Code]\n')
    return text + CODE % {
        'key': key, 'point': POINT if trial else '', 'names': '\n'.join("  Names.Add('%s');" % name for name in top), 'started': STARTED, 'python': PYTHON, 'copier': COPIER, 'store': STORE, 'result': RESULT, 'number': number,
        'need': "StrToInt64('%d')" % (size(source) + 200 * 1024 * 1024), 'keep': '\n'.join("    UpdateKeep('%s', %s);" % row for row in retired)}
