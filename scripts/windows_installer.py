"""Windows installer (Setup.exe) for the Kodi Reimagined test package, built with Inno Setup from a staged package folder.

One double-click: installs for the current user (no administrator prompt) under %LOCALAPPDATA%\\Programs, adds a Start menu entry (and an optional
desktop icon) that starts Kodi in portable mode (-p, so the owner's normal Kodi is never read or changed) and an uninstaller. An upgrade installs over
the same folder: the seed profile files under portable_data are written only when missing, so the owner's settings, library and sign-ins survive,
and an uninstall asks whether to delete portable_data (their data) too; No, or a silent uninstall, leaves it in place.
"""
import re
import argparse
import os
from pathlib import Path
import shutil
import subprocess

APP_ID = '{{8F3C2D5A-6B1E-4F7A-9C40-2E5B7A1D9C63}'   # fixed: the same id is what makes a newer Setup.exe upgrade in place
NAME = 'Kodi Reimagined'
OUTPUT = 'Kodi-Reimagined-Setup-x64-TEST'
RELEASE = 'Windows release'      # the workflow says these words in PACKAGE_KIND for the real one (windows_package.build_number)
# Program files an earlier release shipped and this one no longer does: an upgrade only copies over, so it deletes each by name. Under {app}, never in portable_data.
REMOVED = (
    'README-TEST.txt',      # a release has README.txt; a test package brings its own again
    'addons\\script.module.clouddrive.common\\resources\\__init__.py',      # 1.1: it hid an installed add-on's own `resources` (OneDrive)
    # 1.5: moved to the shared resources/lib. A copy left in the Windows add-on could be imported in place of the new one.
    'addons\\service.kodi.windows.bootstrap\\audio_language.py',
    'addons\\service.kodi.windows.bootstrap\\net_wait.py',
    'addons\\service.kodi.windows.bootstrap\\provider_autocheck.py',
    'addons\\service.kodi.windows.bootstrap\\trakt_twice.py',
)
# Whole add-ons an earlier release shipped (1.4: the two Embuary helpers). Only the program's own copy goes: their saved settings and a copy the person installed are in portable_data.
RETIRED = ('script.embuary.helper', 'script.embuary.info',
           'plugin.video.jacktook', 'script.jacktook.radar', 'script.module.magneto', 'script.module.routing', 'plugin.video.pov', 'plugin.video.otaku', 'plugin.video.prism', 'context.prism', 'context.otaku')      # 1.4 (Sir, 2026-12-27)
# What one of ours needs: it stays as long as a person's add-on names the one that needs it.
NEEDED_BY = {'script.jacktook.radar': ('plugin.video.jacktook',), 'script.module.routing': ('plugin.video.jacktook', 'script.embuary.info'),
             'context.prism': ('plugin.video.prism',), 'context.otaku': ('plugin.video.otaku',)}


def keeps(name):
    """The Inno Setup condition under which the program's own copy of `name` may go."""
    return ' and '.join("NobodyNeeds('%s')" % n for n in (name,) + NEEDED_BY.get(name, ()))


# An update from the app starts Setup while Kodi is still closing. Once in seven tries it gave up with 5 (GitHub's machine, 2027-01-01, 1.4 to 1.5): quiet, it answers "Abort" by itself when a
# program of ours cannot be closed (before it deletes) or a file cannot be replaced (after it deleted). 1.4's command line cannot be changed any more, so Setup itself has the patience:
#   1. PatientPrepare: our programs are waited for; one that stays is ended, as 1.4's line asks for (/FORCECLOSEAPPLICATIONS).
#   2. PatientStep: every file is free, or Abort. At ssInstall: nothing is changed yet, and an Abort there ends Setup (Setup.MainForm.pas: SetStep(ssInstall, False) stands before PerformInstall).
#      Not in a Check: those are also asked while Setup lists files, and an error raised in one did not stop it (run of 4572b078, 2027-01-01: half old, half new).
#      Inno Setup has Windows close other programs only after ssInstall, so ours have to be gone by then.
#   3. PatientBegin: from here on something is changed. Before it, PatientEnd opens the old version again.
#   4. PatientFile: a file that somebody takes during the copying is waited for.
# scripts/trial_patient_installer.py holds files on purpose.
PATIENCE = 30      # seconds in all
PATIENT = r'''
{ Patience with what is still held: see PATIENT in scripts/windows_installer.py. }
var
  PatientUsed, PatientLooked: Integer;      { fifths of a second; files }
  PatientAsked, PatientBegun: Boolean;

function PatientOpen(Name: String; Access, Share, Security, Creation, Flags: LongWord; Template: Integer): Integer;
  external 'CreateFileW@kernel32.dll stdcall';
function PatientClose(Handle: Integer): Integer;
  external 'CloseHandle@kernel32.dll stdcall';

{ Can it be replaced? Asked with the right to delete, everything shared: what Setup needs, and no virus scanner looks at the file for it (0.1 ms; opened for writing 4 to 5 ms, 80 s for the
  whole app on a laptop). A library in use gives that right all the same, so programs are opened for writing. }
function PatientFree(Name: String; Writing: Boolean): Boolean;
var
  F: TFileStream;
  Handle: Integer;
begin
  Result := True;
  if Writing then
  begin
    try
      F := TFileStream.Create(Name, fmOpenReadWrite or fmShareExclusive);
      F.Free;
    except
      Result := False;
    end;
  end
  else
  begin
    Handle := PatientOpen(Name, $00010000, 7, 0, 3, 0, 0);
    if Handle = -1 then
      Result := False
    else
      PatientClose(Handle);
  end;
  if not Result then
    Result := not FileExists(Name);
end;

function PatientWait(Name: String; Attributes: Integer): Boolean;
var
  Before: Integer;
  Kind: String;
  Writing: Boolean;
begin
  Kind := Lowercase(ExtractFileExt(Name));
  Writing := ((Kind = '.exe') or (Kind = '.dll') or (Kind = '.pyd')) and (Attributes and FILE_ATTRIBUTE_READONLY = 0);      { nobody can open a read-only one for writing }
  PatientLooked := PatientLooked + 1;
  Before := PatientUsed;
  Result := PatientFree(Name, Writing);
  while not Result and (PatientUsed < %(all)d * 5) do
  begin
    PatientUsed := PatientUsed + 1;
    Sleep(200);
    Result := PatientFree(Name, Writing);
  end;
  if not Result then
    Log('patience: still held: ' + Name)
  else if PatientUsed > Before then
    Log('patience: free after ' + IntToStr((PatientUsed - Before) * 200) + ' ms: ' + Name);
end;

function PatientAll(Folder, Mask: String; Deep: Boolean): Boolean;
var
  Found: TFindRec;
begin
  Result := True;
  if FindFirst(Folder + '\' + Mask, Found) then
  try
    repeat
      if Found.Attributes and FILE_ATTRIBUTE_DIRECTORY = 0 then
        Result := PatientWait(Folder + '\' + Found.Name, Found.Attributes);
    until not Result or not FindNext(Found);
  finally
    FindClose(Found);
  end;
  if not Result or not Deep then
    exit;
  if FindFirst(Folder + '\*', Found) then
  try
    repeat
      if (Found.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0) and (Found.Name <> '.') and (Found.Name <> '..') then
        Result := PatientAll(Folder + '\' + Found.Name, Mask, True);
    until not Result or not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

function PatientHome: String;
begin
  Result := RemoveBackslash(ExpandConstant('{app}'));
end;

{ Only what Setup brings: the person's own files and folders beside it are nobody's business. }
function PatientOurs(Mask: String): Boolean;
begin
  Result := PatientAll(PatientHome + '\addons', Mask, True);
  if Result then
    Result := PatientAll(PatientHome + '\system', Mask, True);
  if Result then
    Result := PatientAll(PatientHome + '\media', Mask, True);
end;

function PatientPrograms: Boolean;
begin
  Result := PatientAll(PatientHome, '*.exe', False);
  if Result then
    Result := PatientOurs('*.exe');
end;

{ Ends what still runs out of the folders Setup replaces. The program a person put beside them stays, and so does this Setup, which lies in the personal folder. }
procedure PatientFinish;
var
  Locator, Service, List, One: Variant;
  I: Integer;
  Home, Name: String;
begin
  Home := Lowercase(PatientHome) + '\';
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\CIMV2');
    List := Service.ExecQuery('SELECT * FROM Win32_Process WHERE ExecutablePath IS NOT NULL');
    for I := 0 to List.Count - 1 do
    begin
      One := List.ItemIndex(I);
      Name := One.ExecutablePath;      { a Variant: Lowercase takes only a String }
      Name := Lowercase(Name);
      if (Name = Home + 'kodi.exe') or (Pos(Home + 'addons\', Name) = 1) or (Pos(Home + 'system\', Name) = 1) then
      begin
        Log('patience: ended: ' + Name);
        One.Terminate;
      end;
    end;
  except
    Log('patience: could not end what runs: ' + GetExceptionMessage);
  end;
end;

<event('PrepareToInstall')>
function PatientPrepare(var NeedsRestart: Boolean): String;
begin
  Result := '';
  PatientAsked := True;
  if Relaunch then
    if not PatientPrograms then
      PatientFinish;
end;

function PatientEvery: Boolean;
begin
  if not WizardSilent or (PatientUsed > (%(all)d - 10) * 5) then
    PatientUsed := (%(all)d - 10) * 5;      { a program that was only just ended lets go in a moment; a person at the screen is asked after 10 s }
  Result := PatientAll(PatientHome, '*.exe', False);
  if Result then
    Result := PatientAll(PatientHome, '*.dll', False);
  if Result then
    Result := PatientOurs('*');
end;

{ The last moment before the first change. Abort here ends Setup, and nothing was changed. }
<event('CurStepChanged')>
procedure PatientStep(Step: TSetupStep);
begin
  if (Step <> ssInstall) or (ExpandConstant('{param:safe|0}') = '1') then
    exit;
  if not Relaunch then
    if WizardForm.PreparingYesRadio.Visible and WizardForm.PreparingYesRadio.Checked then
      exit;      { started by hand while Kodi or a helper runs: Inno Setup has asked the person and closes them next }
  Log('patience: looking at every file');
  while not PatientEvery do
  begin
    Log('patience: a file is held, nothing is changed');
    if WizardSilent then      { on its own: nothing here relies on "or" leaving its second half out }
      Abort;
    if MsgBox('Another program is still using a file of %(name)s. Nothing has been changed yet.' + #13#10 + #13#10 +
              'Close other programs and choose Retry. Choose Cancel to keep the version you have.', mbError, MB_RETRYCANCEL) <> IDRETRY then
      Abort;
  end;
  Log('patience: every file is free, ' + IntToStr(PatientLooked) + ' looked at');
  PatientUsed := 0;      { the same patience again for the copying }
end;

{ BeforeInstall of the first thing Setup deletes. }
procedure PatientBegin;
begin
  PatientBegun := True;
  Log('patience: the change begins');
end;

{ Before each program file is replaced. }
procedure PatientFile;
var
  Found: TFindRec;
begin
  if FindFirst(ExpandConstant(CurrentFileName), Found) then
  begin
    FindClose(Found);
    PatientWait(ExpandConstant(CurrentFileName), Found.Attributes);
  end;
end;

{ Kodi closed for this update and nothing was changed: it opens again. One that is still open is left alone. }
<event('DeinitializeSetup')>
procedure PatientEnd;
var
  Code: Integer;
begin
  if not PatientAsked or PatientBegun or not Relaunch or (ExpandConstant('{param:safe|0}') = '1') then
    exit;
  if not FileExists(PatientHome + '\kodi.exe') then
    exit;
  if PatientFree(PatientHome + '\kodi.exe', True) then
  begin
    Log('patience: nothing was changed, the old version is opened again');
    Exec(PatientHome + '\kodi.exe', '-p', PatientHome, SW_SHOWNORMAL, ewNoWait, Code);
  end;
end;
''' % {'all': PATIENCE, 'name': NAME}
PATIENT_FIRST = '; BeforeInstall: PatientBegin'      # on the first line of [InstallDelete], whatever that line is


UPDATER = 'addons/service.kodi.windows.bootstrap/updater.py'


def package_safe(source):
    """updater.SAFE of the app in this package, the one switch for the update that can go back: True or False, None for a folder without that file."""
    path = Path(source) / UPDATER
    if not path.is_file():
        return None
    found = re.findall(r'^SAFE = (True|False)\b', path.read_text(encoding='utf-8'), re.M)
    if len(found) != 1:
        raise ValueError('The package does not say once whether its update can go back (SAFE in updater.py)')
    return found[0] == 'True'


def script(source, output_dir, version='0.1-test', number=0, app_id=APP_ID, name=NAME, safe=None, patient=True):
    """`app_id` and `name`: a trial has its own, or it would take over the entry and the icon of the app that is installed. `safe`: more words for windows_installer_safe.apply,
    for a trial only: whether the installer can go back is what the app in the package says (package_safe), so the two are never on alone."""
    switch = package_safe(source)
    if switch is False and safe is not None:
        raise ValueError('The installer can go back but the app in the package does not use it (SAFE in updater.py)')
    if switch and safe is None:
        safe = {}
    source, output_dir = str(source), str(output_dir)
    text = r'''; Generated by scripts/windows_installer.py. Do not edit by hand.
[Setup]
AppId=%(id)s
AppName=%(name)s
AppVersion=%(version)s
VersionInfoVersion=%(numbers)s
AppPublisher=%(publisher)s
DefaultDirName={localappdata}\Programs\%(name)s
DefaultGroupName=%(name)s
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=%(out)s
OutputBaseFilename=%(base)s
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\kodi.exe
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Add a desktop icon"; Flags: unchecked

[Files]
; Program files: always replaced on upgrade.
Source: "%(src)s\*"; DestDir: "{app}"; Excludes: "portable_data\*"; Flags: recursesubdirs createallsubdirs ignoreversion overwritereadonly; BeforeInstall: PatientFile
; The owner's profile: written only when missing, never replaced, never removed by the uninstaller.
Source: "%(src)s\portable_data\*"; DestDir: "{app}\portable_data"; Flags: recursesubdirs createallsubdirs onlyifdoesntexist uninsneveruninstall

[InstallDelete]
%(removed)s

[Icons]
Name: "{autoprograms}\%(name)s"; Filename: "{app}\kodi.exe"; Parameters: "-p"; WorkingDir: "{app}"
Name: "{autodesktop}\%(name)s"; Filename: "{app}\kodi.exe"; Parameters: "-p"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\kodi.exe"; Parameters: "-p"; WorkingDir: "{app}"; Description: "Start %(name)s"; Flags: nowait postinstall skipifsilent
; An in-app update runs this installer quietly with /relaunch=1 and Kodi opens again when it is done.
Filename: "{app}\kodi.exe"; Parameters: "-p"; WorkingDir: "{app}"; Flags: nowait; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;

{ An add-on of ours that is retired stays when one the person installed (a skin, say) names it. }
function NobodyNeeds(Name: String): Boolean;
var
  Found: TFindRec;
  Text: AnsiString;
begin
  Result := True;
  if FindFirst(ExpandConstant('{app}\portable_data\addons\*'), Found) then
  try
    repeat
      if LoadStringFromFile(ExpandConstant('{app}\portable_data\addons\') + Found.Name + '\addon.xml', Text) then
        if Pos(Name, String(Text)) > 0 then
          Result := False;
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

{ An uninstall asks whether to remove the owner's data too; No (the default) and a silent uninstall keep it, as before. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
    if MsgBox('Also delete your settings, sign-ins and library?' + #13#10 + #13#10 + 'Choose No to keep them for a later install.',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{app}\portable_data'), True, True, True);
end;
''' % {'publisher': 'Kodi Reimagined' if os.environ.get('PACKAGE_KIND') == RELEASE else 'Kodi Reimagined test build', 'id': app_id, 'name': name, 'version': version, 'numbers': '.'.join((re.findall(r'\d+', version) + ['0'] * 3)[:3] + [str(number)]), 'out': output_dir, 'base': OUTPUT, 'src': source,
       'removed': '\n'.join('Type: files; Name: "{app}\\%s"%s' % (path, '' if n else PATIENT_FIRST) for n, path in enumerate(REMOVED)) + ''.join(
           '\nType: filesandordirs; Name: "{app}\\addons\\%s"; Check: %s' % (gone, keeps(gone)) for gone in RETIRED)}
    if patient:
        text += PATIENT
    else:      # for the trial: as it was up to build 241
        text = text.replace(' overwritereadonly; BeforeInstall: PatientFile', '').replace(PATIENT_FIRST, '')
    if safe is None:
        return text
    import windows_installer_safe
    return windows_installer_safe.apply(text, source, number, [(gone, keeps(gone)) for gone in RETIRED], **safe)


def find_compiler():
    found = shutil.which('ISCC') or shutil.which('ISCC.exe')
    if found:
        return found
    for base in (os.environ.get('ProgramFiles(x86)', ''), os.environ.get('ProgramFiles', ''), os.environ.get('LOCALAPPDATA', '') + '\\Programs'):
        candidate = Path(base) / 'Inno Setup 6' / 'ISCC.exe'
        if base and candidate.is_file():
            return str(candidate)
    raise FileNotFoundError('Inno Setup (ISCC.exe) is not installed')


def build(source, output_dir, work, version='0.1-test', number=0):
    """Compile Setup.exe from the staged package folder `source` into `output_dir`; returns the exe path."""
    source, output_dir, work = Path(source).resolve(), Path(output_dir).resolve(), Path(work).resolve()
    if not (source / 'kodi.exe').is_file():
        raise ValueError('Not a package folder: kodi.exe is missing')
    if package_safe(source) is None:
        raise ValueError('Not a package folder: ' + UPDATER + ' is missing')
    output_dir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    iss = work / 'Kodi-Reimagined.iss'
    iss.write_text(script(source, output_dir, version, number), encoding='utf-8')
    subprocess.run([find_compiler(), '/Q', str(iss)], check=True, timeout=1800)
    exe = output_dir / (OUTPUT + '.exe')
    if not exe.is_file():
        raise FileNotFoundError('Inno Setup finished without writing the installer')
    return exe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    print(build(args.source, args.output, args.work))


if __name__ == '__main__':
    main()
