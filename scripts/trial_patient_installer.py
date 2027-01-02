"""Tries on purpose what an update from the app met once (run 53164814868, Setup ended with 5): a file that is still held, and a Kodi that is still closing. Made-up programs in a made-up app
folder; the installer script is the real one, once as it was up to build 241 and once with the patience (windows_installer.PATIENT).

    python -B scripts/trial_patient_installer.py <new folder>

Only on GitHub's machines: it compiles and runs Setups. They have an app id and a name of their own and leave no entry. Red when the patient one fails, or when the old one does not fail at
the long-held file, because then nothing was proven. A file that is held for ever: the patient one has to leave the old version whole and open it again."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_installer                       # noqa: E402

CSC = r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
PROGRAM = r'''using System; using System.IO; using System.Threading;
static class TrialProgram { static void Main(string[] a) {
  if (a.Length > 0 && a[0] == "hold") { using (new FileStream(a[1], FileMode.Open, FileAccess.Read, a.Length > 4 ? FileShare.ReadWrite | FileShare.Delete : FileShare.None)) { File.WriteAllText(a[3], "held"); Thread.Sleep(int.Parse(a[2])); } return; }
  if (a.Length > 0 && a[0] == "run") { Thread.Sleep(int.Parse(a[1])); return; }
  File.WriteAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "opened.txt"), "opened");
} }'''
LINE = ['/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS', '/FORCECLOSEAPPLICATIONS', '/relaunch=1']      # 1.4's own (updater.command)
GONE = 'addons/service.kodi.windows.bootstrap/net_wait.py'      # 1.4 has it, Setup deletes it before it copies
CODE, LIBRARY = 'addons/one/code.txt', 'addons/one/part.dll'
SCANNED = 'read by a scanner for ever'      # it allows deleting: Setup can replace the file and must not wait
READ_ONLY = 'a read-only file'
# name: (the file that is held, ms and whether its holder shares it, ms until kodi.exe ends, ms until a helper out of the app's folder ends)
CASES = {'nothing held': (None, 0, 0), 'Kodi ends after 0.5 s': (None, 500, 0), 'Kodi ends after 1.5 s': (None, 1500, 0), 'Kodi ends after 3 s': (None, 3000, 0),
         'a file held 5 s': ((CODE, 5000), 0, 0), 'a file held 12 s': ((CODE, 12000), 0, 0), 'a library held 12 s': ((LIBRARY, 12000), 0, 0), 'kodi.exe held 12 s': (('kodi.exe', 12000), 0, 0),
         'a helper runs 8 s': (None, 1500, 8000), 'a helper never ends': (None, 1500, 90000), 'a file held for ever': ((CODE, 90000), 0, 0), 'a library held for ever': ((LIBRARY, 90000), 0, 0),
         SCANNED: ((CODE, 90000, 'all'), 0, 0), READ_ONLY: (None, 0, 0)}
MUST_FAIL_OLD = 'a file held 12 s'
FOR_EVER = ('a file held for ever', 'a library held for ever')      # Setup gives up, and then the old version has to be whole and open again


def package(folder, build, program):
    for name in ('kodi.exe', 'addons/one/helper.exe'):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(program, folder / name)
    for name in ['addons/a.txt', CODE, LIBRARY, 'build.txt', 'zz.txt'] + ([GONE] if build == '1' else []):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(build)
    (folder / 'portable_data').mkdir()
    (folder / 'portable_data/mine.txt').write_text('mine ' + build)


def state(app):
    """What lies there: '1' or '2' when every file is of that build, else which are which; and whether a file 1.4 needs is gone although 1.4 stands."""
    builds = {name: (app / name).read_text() if (app / name).is_file() else 'gone' for name in ('addons/a.txt', CODE, LIBRARY, 'build.txt', 'zz.txt')}
    whole = set(builds.values())
    said = 'build ' + whole.pop() if len(whole) == 1 else 'MIXED ' + str(builds)
    if said == 'build 1' and not (app / GONE).is_file():
        said += ', but a file it needs is GONE'
    return said


def good(code, said, opened, mine):
    return code == 0 and said == 'build 2' and opened and mine == 'mine 1'


def verdict(results):
    """What makes the trial red. results: {(kind, case): (code, state, opened again, the person's file)}"""
    bad = ['patient, %s: %s' % (case, value) for (kind, case), value in results.items() if kind == 'patient' and case not in FOR_EVER and not good(*value)]
    for case in FOR_EVER:
        code, said, opened, mine = results['patient', case]
        if code == 0 or said != 'build 1' or not opened or mine != 'mine 1':
            bad.append('patient, %s: the old version is not as it was and open: %s' % (case, results['patient', case]))
    if good(*results['old', MUST_FAIL_OLD]):
        bad.append('the old Setup did not fail at the held file: nothing is proven')
    return bad


def one(work, kind, number, held, kodi_ms, helper_ms):
    base = work / 'runs' / ('%s-%d' % (kind, number))
    app, others = base / 'App', []
    package(app, '1', work / 'program.exe')
    if number == list(CASES).index(READ_ONLY):
        os.chmod(app / CODE, 0o444)
    setup = app / 'portable_data/Kodi-Reimagined-Setup-x64.exe'
    shutil.copy2(work / 'out' / (kind + '.exe'), setup)
    if held:
        mark = base / 'held.txt'
        others.append(subprocess.Popen([str(work / 'program.exe'), 'hold', str(app / held[0]), str(held[1]), str(mark), *held[2:]]))
        while not mark.exists():
            time.sleep(.02)
    if helper_ms:
        others.append(subprocess.Popen([str(app / 'addons/one/helper.exe'), 'run', str(helper_ms)]))
    if kodi_ms:
        others.append(subprocess.Popen([str(app / 'kodi.exe'), 'run', str(kodi_ms)]))
    log, began = base / 'setup.log', time.monotonic()
    code = subprocess.run([str(setup), *LINE, '/DIR=' + str(app), '/LOG=' + str(log)], timeout=120).returncode
    took = time.monotonic() - began
    for _ in range(25):
        if (app / 'opened.txt').exists():
            break
        time.sleep(.2)
    for other in others:
        other.kill()
        other.wait(10)
    value = (code, state(app), (app / 'opened.txt').exists(), (app / 'portable_data/mine.txt').read_text())
    words = [line.strip()[:230] for line in log.read_text(encoding='utf-8-sig', errors='replace').splitlines()] if log.is_file() else ['no log']
    print('%-8s %-24s ended with %d after %4.1f s, %s%s' % (kind, list(CASES)[number], code, took, value[1], ', opened again' if value[2] else ', NOT opened again'), flush=True)
    trouble = [x for x in words if code and 'patience' not in x and any(w in x.lower() for w in ('in use', 'abort', 'retry', 'error', 'fail', 'rolling', 'shut', 'code ', 'exception', 'fatal', 'cancel'))]
    for line in words[1:3] * (not number) + [x for x in words if 'patience' in x] + trouble[-12:]:
        print('             ' + line, flush=True)
    return value


def main(folder):
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise SystemExit("Only on GitHub's own machines: it compiles and runs Setups")
    work = Path(folder).resolve()
    work.mkdir(parents=True)
    (work / 'program.cs').write_text(PROGRAM)
    subprocess.run([CSC, '/nologo', '/target:winexe', '/out:%s' % (work / 'program.exe'), str(work / 'program.cs')], check=True)
    package(work / 'new', '2', work / 'program.exe')
    for kind, patient in (('old', False), ('patient', True)):
        text = windows_installer.script(work / 'new', work / 'out', '9.9', 2, app_id='KodiPatienceTrialMadeUp', name='Kodi patience trial', safe={}, patient=patient)      # with the safe update in it, as in build 241; this line does not ask for it
        text = text.replace('OutputBaseFilename=' + windows_installer.OUTPUT, 'OutputBaseFilename=' + kind).replace('[Setup]\n', '[Setup]\nCreateUninstallRegKey=no\nUsePreviousAppDir=no\n')
        text = '\n'.join(line for line in text.split('\n') if not line.startswith('Name: "{auto'))      # no icon
        (work / (kind + '.iss')).write_text(text, encoding='utf-8')
        subprocess.run([windows_installer.find_compiler(), '/Q', str(work / (kind + '.iss'))], check=True, timeout=300)
    results = {(kind, case): one(work, kind, number, *CASES[case]) for number, case in enumerate(CASES) for kind in ('old', 'patient')}
    bad = verdict(results)
    print('\n'.join(['RED'] + bad) if bad else 'PASS: the patient Setup goes through every time, the old one gives up at a held file')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
