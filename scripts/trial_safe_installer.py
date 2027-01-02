"""Tries the safe update of the real installer script (windows_installer_safe.py) on a made-up kodi.exe: every step cut once or twice, a crash, a hang, a held file, no room, uninstalling. Windows only, needs
Inno Setup; about a minute. python scripts/trial_safe_installer.py <ISCC.exe> <new folder for the runs> [<an app's lib_airplay\\python311>]: with it one case runs the real setup_copy.py.

It has an app id, a name and a start list of its own (Software\\KodiUpdateTrial), makes no icon and no entry among the installed programs, and starts and ends only its own programs. A "sign-in" does
what Windows does with RunOnce: it takes the entry out, then runs its line."""
import ctypes
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_installer
import windows_installer_safe as safe

KEY = r'Software\KodiUpdateTrial\RunOnce'
CSC = r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
FAKE = r'''using System; using System.IO;
static class Python { static int Main(string[] a) {      // stands in for the app's own Python: notes what it was asked, answers what copy-code.txt says
  string data = Path.Combine(a[a.Length - 2], "portable_data"), code = Path.Combine(data, "copy-code.txt");
  File.AppendAllText(Path.Combine(data, "copy-asked.txt"), string.Join("|", a) + "\n"); return File.Exists(code) ? int.Parse(File.ReadAllText(code)) : 0;
} }'''
KINDS = ('good', 'crash', 'crash-once', 'hang', 'closed', 'late', 'helper', 'helper-stays')
APP = r'''using System; using System.IO; using System.Threading;
static class TrialApp { static void Main(string[] a) {
  if (AppDomain.CurrentDomain.FriendlyName.StartsWith("helper")) { Thread.Sleep(int.Parse(a[0])); return; }
  string here = AppDomain.CurrentDomain.BaseDirectory, notes = Path.Combine(here, @"portable_data\userdata\addon_data\service.kodi.windows.bootstrap");
  string build = File.ReadAllText(Path.Combine(here, "build.txt")).Trim(), behave = File.ReadAllText(Path.Combine(here, "behave.txt")).Trim();
  Directory.CreateDirectory(notes); string log = Path.Combine(notes, "starts.txt");
  bool before = File.Exists(log) && File.ReadAllText(log).Contains("start " + build + "\n"); File.AppendAllText(log, "start " + build + "\n");
  if (build == "2") File.WriteAllText(Path.Combine(here, @"portable_data\userdata\guisettings.xml"), "touched by 2");
  Thread.Sleep(400);
  if (behave.StartsWith("helper")) { System.Diagnostics.Process.Start(Path.Combine(here, @"addons\one\helper.exe"), behave == "helper" ? "6000" : "90000"); Environment.Exit(3); }
  if (behave == "crash" || (behave == "crash-once" && !before)) Environment.Exit(3);
  if (behave == "closed") return;
  if (behave == "late") Thread.Sleep(7000);      // somebody signs in at Kodi's login screen
  if (behave == "hang") { Thread.Sleep(90000); return; }
  File.WriteAllText(Path.Combine(notes, "started-well.txt"), build); Thread.Sleep(2000);
} }'''


def package(path, build, behave, work):
    (path / 'addons/one').mkdir(parents=True)
    shutil.copy2(work / 'kodi.exe', path)
    shutil.copy2(work / 'kodi.exe', path / 'addons/one/helper.exe')
    python = path / safe.PYTHON
    python.parent.mkdir(parents=True)
    shutil.copy2(work / 'python.exe', python)
    for name, text in (('build.txt', build), ('behave.txt', behave), ('addons/one/code.txt', 'code of build ' + build), ('only-in-%s.txt' % build, build)):
        (path / name).write_text(text)


def entries():
    import winreg
    out = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            for n in range(winreg.QueryInfoKey(key)[1]):
                try:
                    name, value, _ = winreg.EnumValue(key, n)
                    out[name] = value
                except OSError:
                    break
    except FileNotFoundError:
        pass
    return out


def children(pid):
    asked = 'Get-CimInstance Win32_Process -Filter "ParentProcessId=%d" | ForEach-Object ProcessId' % pid
    return [int(x) for x in subprocess.run(['powershell', '-NoProfile', '-Command', asked], capture_output=True, text=True).stdout.split()]


class Case:
    def __init__(self, work, name, behave, deep=''):
        self.name, self.base, self.bad, self.copy = name, work / 'runs' / (name + deep), [], 'copy loaded'
        self.home, self.temp = self.base / 'App', self.base / 'temp'
        package(self.home, '1', 'good', work)
        self.temp.mkdir()
        self.setup = self.home / 'portable_data/userdata/addon_data/service.kodi.windows.bootstrap/Kodi-Reimagined-Setup-x64.exe'
        self.setup.parent.mkdir(parents=True)
        shutil.copy2(work / 'out' / (behave + '.exe'), self.setup)
        for name, text in (('portable_data/mine.txt', 'mine'), ('my own.txt', 'mine'), ('My folder/film.txt', 'mine'), ('unins000.dat', 'old'), ('addons/script.embuary.info/addon.xml', 'info'),
                           ('addons/script.embuary.helper/addon.xml', 'helper'), ('portable_data/addons/skin.mine/addon.xml', '<import addon="script.embuary.info"/>')):
            (self.home / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / name).write_text(text)
        self.env = dict(os.environ, TEMP=str(self.temp), TMP=str(self.temp))

    def want(self, what, ok):
        self.bad += [] if ok else [what]

    def log(self):
        try:
            return (self.home / 'portable_data/safe-update.log').read_text()
        except OSError:
            return ''

    def entry(self):
        return [(n, v) for n, v in entries().items() if '"%s"' % self.setup in v]

    def begin(self, *more):
        return subprocess.Popen([str(self.setup), '/safe=1', '/DIR=%s' % self.home, '/limit=4', '/closing=2', '/moving=2', '/helpers=8', '/NORESTART', '/SUPPRESSMSGBOXES', '/VERYSILENT', *more], env=self.env)

    def cut(self, process, stop):
        mark, end = self.home / 'portable_data/stopped', time.time() + 30
        while not mark.exists() and process.poll() is None and time.time() < end:
            time.sleep(.1)
        self.want('was not cut at ' + stop, mark.exists() and process.poll() is None)
        for pid in children(process.pid) + [process.pid]:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
        process.wait(10)
        if mark.exists():
            mark.unlink()
        time.sleep(.3)

    def sign_in(self, *more, wait=True):
        import winreg
        found = self.entry()
        self.want('%d entries' % len(found), len(found) == 1)
        if not found:
            return None
        self.want('the line is too long', len(found[0][1]) <= 260)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, found[0][0])
        process = subprocess.Popen(found[0][1] + ' /limit=4 /moving=1 /rounds=1' + ''.join(' ' + m for m in more), env=self.env)
        if wait:
            process.wait(40)
        return process

    def end(self, build):
        home, other = self.home, {'1': '2', '2': '1'}[build]
        read = lambda name: (home / name).read_text() if (home / name).is_file() else 'NOT THERE'
        self.want('build is %s, not %s' % (read('build.txt'), build), read('build.txt') == build)
        self.want('not whole', (home / 'kodi.exe').is_file() and read('addons/one/code.txt') == 'code of build ' + build and (home / ('only-in-%s.txt' % build)).is_file())
        self.want('a file of the other version', build == '1' and not (home / 'only-in-2.txt').exists() or build == '2')      # a name the new package no longer has stays, as with today's installer
        self.want('own files', [read(x) for x in ('portable_data/mine.txt', 'my own.txt', 'My folder/film.txt')] == ['mine'] * 3)
        self.want('the add-on a skin needs', read('addons/script.embuary.info/addon.xml') == 'info')
        self.want('the add-on nobody needs', (home / 'addons/script.embuary.helper').exists() == (build == '1'))
        self.want('the uninstaller', (home / 'unins000.dat').is_file())
        ran = (self.setup.parent / 'starts.txt').is_file() and 'start 2' in (self.setup.parent / 'starts.txt').read_text()
        self.want('the setup copy: ' + read(safe.RESULT), read(safe.RESULT) == (self.copy if build == '1' and ran else 'NOT THERE'))
        self.want('entry left', not self.entry())
        self.want('.update left', not (home / '.update').exists())
        return '%-4s %-32s %s' % ('BAD' if self.bad else 'OK', self.name, '; '.join(self.bad))


def plain(work, behave, build):
    case = Case(work, behave, behave)
    case.begin().wait(40)
    if behave == 'closed':
        case.want('not seen as closed', 'closed by the person' in case.log())
    return case.end(build)


def cut_once(work, behave, stop, build):
    case = Case(work, '%s-cut-%s' % (behave, stop), behave)
    case.cut(case.begin('/stopat=' + stop), stop)
    case.sign_in()
    return case.end(build)


def cut_twice(work, stop, again, build, behave='good'):
    case = Case(work, '%s-cut-%s-then-%s' % (behave, stop, again), behave)
    case.cut(case.begin('/stopat=' + stop), stop)
    process = case.sign_in('/stopat=' + again, wait=False)
    if process:
        case.cut(process, again)
    case.sign_in()
    return case.end(build)


def helper_at_aside(work, seconds, ended):
    """One of Kodi's helpers lives longer than Kodi: waited for, and ended when it does not go. A person's own program in the folder is left alone."""
    case = Case(work, 'helper-%ds-at-aside' % seconds, 'good')
    shutil.copy2(work / 'kodi.exe', case.home / 'My folder/helper.exe')
    own = subprocess.Popen([str(case.home / 'My folder/helper.exe'), '90000'])
    helper = subprocess.Popen([str(case.home / 'addons/one/helper.exe'), str(seconds * 1000)])
    case.begin().wait(60)
    case.want('ended: %s' % (not ended), ('programs of ours ended' in case.log()) == ended and helper.poll() == (9 if ended else 0))
    case.want('the person\'s program', own.poll() is None)
    own.kill()
    own.wait(10)
    return case.end('2')


def helper_going_back(work, kind):
    case = Case(work, kind + '-at-back-clear', kind)
    case.begin().wait(60)
    case.want('ended', ('programs of ours ended' in case.log()) == (kind == 'helper-stays'))
    return case.end('1')


def held_at_back_fill(work, seconds):
    """A virus scanner reads a file of the old version just when it is to come back. Longer than one round (2 s here): it goes on by itself, no sign-in needed."""
    case = Case(work, 'held-%ds-at-back-fill' % seconds, 'crash')
    process, held, end = case.begin(), None, time.time() + 50
    while process.poll() is None and time.time() < end:
        try:
            held = held or open(case.home / '.update/old/addons/one/code.txt')
        except OSError:
            pass
        if held and 'note back-fill' in case.log():
            time.sleep(seconds)
            held.close()
            break
        time.sleep(.02)
    process.wait(40)
    case.want('was not held', 'cannot move addons' in case.log())
    return case.end('1')


def copy_fails(work):
    case = Case(work, 'copy-not-loaded', 'crash')
    case.copy = 'copy not loaded'
    (case.home / 'portable_data/copy-code.txt').write_text('1')
    case.begin().wait(40)
    asked = (case.home / 'portable_data/copy-asked.txt').read_text().split('\n')[0].split('|')
    case.want('asked %s' % asked, asked == ['-I', '-B', str(case.home / safe.COPIER), 'put-back', str(case.home), str(case.home / safe.STORE)])
    return case.end('1')


def real_copy(work, python):
    """The app's own Python and the real setup_copy.py: what the new version did to the settings is gone, and the copy is still there."""
    case = Case(work, 'real-setup-copy', 'crash')
    shutil.rmtree(str((case.home / safe.PYTHON).parent))
    shutil.copytree(python, str((case.home / safe.PYTHON).parent))
    (case.home / safe.COPIER).parent.mkdir(parents=True)
    shutil.copy2(windows_installer_safe_copier(), case.home / safe.COPIER)
    settings = case.home / 'portable_data/userdata/guisettings.xml'
    settings.write_text('mine')
    saved = subprocess.run([str(case.home / safe.PYTHON), '-I', '-B', str(case.home / safe.COPIER), 'save', str(case.home), str(case.home / safe.STORE), '1'], capture_output=True, text=True)
    case.want('not saved: ' + saved.stdout[-90:], saved.returncode == 0)
    case.begin().wait(60)
    case.want('settings: ' + settings.read_text(), settings.read_text() == 'mine')
    case.want('the copy is gone', len(list((case.home / safe.STORE).glob('setup-*/list.json'))) == 1)
    return case.end('1')


def windows_installer_safe_copier():
    import shared_files
    return next(Path(shared_files.LIB).rglob('setup_copy.py'))


def login_screen(work, on):
    case = Case(work, 'login-screen-' + ('on' if on else 'off'), 'late')
    (case.home / 'portable_data/userdata').mkdir(exist_ok=True)
    (case.home / 'portable_data/userdata/profiles.xml').write_text('<profiles><useloginscreen>%s</useloginscreen></profiles>' % ('true' if on else 'false'))
    case.begin().wait(40)
    return case.end('2' if on else '1')


def refused(work, name, said, *more, deep='', before=None):
    case = Case(work, name, 'good', deep)
    held = before(case) if before else None
    process = case.begin(*more)
    process.wait(40)
    if held:
        held.terminate()
        held.wait(10)
    case.want('says it went well', process.returncode != 0)
    case.want('does not say ' + said, said in case.log())
    case.want('something was begun', 'note' not in case.log())
    starts = case.setup.parent / 'starts.txt'
    time.sleep(.5)
    case.want('open once', starts.exists() and starts.read_text().count('start 1') == 1)      # Kodi closed for it, so it comes back; one that never closed is left alone and not doubled
    return case.end('1')


def cannot_write(work):
    """A file of the new version cannot be written: Setup gives up in the middle, and the old version is opened again at once, not only at the next sign-in."""
    case = Case(work, 'cannot-write', 'good')
    (case.home / '.update/new/only-in-2.txt').mkdir(parents=True)
    with open(case.home / '.update/new/only-in-2.txt/held', 'w'):
        process = case.begin()
        process.wait(40)
        time.sleep(.5)
        case.want('says it went well', process.returncode != 0)
        case.want('not opened again', (case.setup.parent / 'starts.txt').exists())
    time.sleep(2.5)
    case.sign_in()      # what was held then goes now
    return case.end('1')


def two_at_once(work):
    case = Case(work, 'two-at-once', 'good')
    first, end = case.begin('/stopat=beside'), time.time() + 20
    while not (case.home / 'portable_data/stopped').exists() and time.time() < end:
        time.sleep(.1)
    second = case.begin()
    second.wait(20)
    case.want('the second one began', second.returncode != 0 and 'another one is at work' in case.log())
    case.cut(first, 'beside')
    case.sign_in()
    return case.end('1')


def held_at_sign_in(work):
    case = Case(work, 'held-at-sign-in', 'good')
    case.cut(case.begin('/stopat=swap-in'), 'swap-in')
    held = [open(path) for path in case.home.rglob('code.txt')]
    case.sign_in()
    case.want('entry gone while not mended', len(case.entry()) == 1)
    for handle in held:
        handle.close()
    case.sign_in()
    return case.end('1')


def uninstall(work):
    """Today's way first (no /safe), then a safe update over it, then the uninstaller: only the person's own things stay."""
    case = Case(work, 'uninstall', 'good')
    (case.home / 'unins000.dat').unlink()
    args = [str(case.setup), '/DIR=%s' % case.home, '/NORESTART', '/SUPPRESSMSGBOXES', '/VERYSILENT']
    subprocess.run(args, env=case.env, timeout=40)
    case.want('today\'s way', (case.home / 'build.txt').read_text() == '2' and (case.home / 'unins000.exe').is_file() and not (case.home / '.update').exists() and not case.log())
    case.want('today\'s way keeps what a skin needs', (case.home / 'addons/script.embuary.info').exists() and not (case.home / 'addons/script.embuary.helper').exists())
    case.begin().wait(40)
    done = case.end('2')
    time.sleep(2.5)      # the made-up program is still open for a moment
    subprocess.run([str(case.home / 'unins000.exe'), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], env=case.env, timeout=40)
    end = time.time() + 15
    while (case.home / 'unins000.exe').exists() and time.time() < end:
        time.sleep(.2)
    left = sorted(p.name for p in case.home.iterdir())
    case.want('left: %s' % left, set(left) <= {'portable_data', 'my own.txt', 'My folder', 'only-in-1.txt'} and {'portable_data', 'my own.txt', 'My folder'} <= set(left))
    return done if not case.bad else case.end('2') + ' (left after uninstalling: %s)' % left


def main():
    compiler, work = sys.argv[1], Path(sys.argv[2]).resolve()
    work.mkdir(parents=True)
    (work / 'app.cs').write_text(APP)
    subprocess.run([CSC, '/nologo', '/target:winexe', '/out:%s' % (work / 'kodi.exe'), str(work / 'app.cs')], check=True)
    (work / 'python.cs').write_text(FAKE)
    subprocess.run([CSC, '/nologo', '/target:winexe', '/out:%s' % (work / 'python.exe'), str(work / 'python.cs')], check=True)
    builds = []
    for kind in KINDS:
        package(work / ('new-' + kind), '2', kind, work)
        (work / ('new-' + kind) / 'portable_data').mkdir()
        (work / ('new-' + kind) / 'portable_data/seed.txt').write_text('seed')
        text = windows_installer.script(work / ('new-' + kind), work / 'out', '9.9', 2, app_id='KodiUpdateTrialMadeUp', name='Kodi update trial', safe={'trial': True, 'key': KEY})
        text = text.replace('OutputBaseFilename=' + windows_installer.OUTPUT, 'OutputBaseFilename=' + kind).replace('[Setup]\n', '[Setup]\nCreateUninstallRegKey=no\nUsePreviousAppDir=no\n')
        text = text.replace('Compression=lzma2/fast', 'Compression=none').replace('SolidCompression=yes', 'SolidCompression=no')
        text = '\n'.join(line for line in text.split('\n') if not line.startswith('Name: "{auto'))      # no icon
        (work / (kind + '.iss')).write_text(text, encoding='utf-8')
        builds.append(subprocess.Popen([compiler, '/Q', str(work / (kind + '.iss'))]))
    if any(build.wait() for build in builds):
        raise SystemExit('not built')

    def running(case):
        (case.home / 'behave.txt').write_text('hang')
        process = subprocess.Popen([str(case.home / 'kodi.exe')])
        time.sleep(.5)
        return process
    jobs = [(plain, kind, build) for kind, build in (('good', '2'), ('crash', '1'), ('crash-once', '2'), ('hang', '1'), ('closed', '2'))]
    jobs += [(cut_once, 'good', stop, build) for stop, build in (('beside', '1'), ('written', '1'), ('aside', '1'), ('swap-in', '1'), ('wait', '2'), ('finish', '2'))]
    jobs += [(cut_once, 'crash', stop, '1') for stop in ('back-clear', 'back-fill', 'setup-back')]
    jobs += [(cut_twice, 'aside', 'back-fill', '1'), (cut_twice, 'swap-in', 'back-clear', '1'), (cut_twice, 'swap-in', 'back-fill', '1'), (cut_twice, 'swap-in', 'finish', '1'),
             (cut_twice, 'wait', 'finish', '2'), (cut_twice, 'wait', 'back-clear', '1', 'crash')]
    jobs += [(two_at_once,), (held_at_sign_in,), (uninstall,), (copy_fails,), (cannot_write,), (helper_at_aside, 5, False), (helper_at_aside, 90, True), (helper_going_back, 'helper'), (helper_going_back, 'helper-stays'), (held_at_back_fill, 5), (login_screen, True), (login_screen, False)] + [(real_copy, sys.argv[3])] * (len(sys.argv) > 3)
    with ThreadPoolExecutor(6) as pool:
        some = [pool.submit(job[0], work, *job[1:]) for job in jobs]
        some += [pool.submit(refused, work, 'line-too-long', 'entry refused', deep='-' + 'x' * (225 - len(str(work / 'runs/line-too-long-/App/portable_data/userdata/addon_data/service.kodi.windows.bootstrap/Kodi-Reimagined-Setup-x64.exe')))), pool.submit(refused, work, 'kodi-still-open', 'Kodi is still open', before=running),
                 pool.submit(refused, work, 'another-folder', 'another folder', '/DIR=%s' % (work / 'elsewhere'))]
        lines = [job.result() for job in some]
    print('\n'.join(lines))
    print('OK', sum(line.startswith('OK') for line in lines), 'of', len(lines), '| start entries left:', len(entries()))


if __name__ == '__main__':
    main()
