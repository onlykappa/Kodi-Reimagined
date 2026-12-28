"""Native Windows: build the portable TEST package, unzip it somewhere new and start it.

Evidence class: native Windows Kodi, real pinned payload, no accounts/media. The zip is uploaded by
the workflow for the owner to test; this script never publishes anything itself.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET
import zipfile
from windows_initialize import ROOT, ID
from windows_runtime_probe import download, rpc, wait_for
from windows_payload import build
import windows_package as pack
import windows_installer as installer


def installer_build(source, output, work, number=0):
    return installer.build(source, output, work, '0.%d' % number)


def check_converter(package):
    """The finished package must hold the converter: without it nothing is converted and Drive uploads of films stop."""
    want = 'addons/service.kodi.windows.bootstrap/bin/ffmpeg.exe'
    with zipfile.ZipFile(package) as archive:
        sizes = [item.file_size for item in archive.infolist() if item.filename.endswith(want)]
    if not sizes or not min(sizes):
        raise RuntimeError('The package has no converter (%s): %s' % (want, 'it is empty' if sizes else 'it is not there'))
    return sizes[0]


def check_installer(setup, target):
    """Silent install into a new folder, check the shortcut targets exist, then uninstall and check the program files are gone."""
    subprocess.run([str(setup), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/DIR=' + str(target)], check=True, timeout=900)
    found = {name: (target / name).is_file() for name in ('kodi.exe', 'Start Reimagined.cmd', 'portable_data/userdata/guisettings.xml', 'unins000.exe')}
    if not all(found.values()):
        raise RuntimeError('Installed folder is missing: ' + ', '.join(k for k, v in found.items() if not v))
    subprocess.run([str(target / 'unins000.exe'), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], check=True, timeout=300)
    time.sleep(5)
    return {'installed': found, 'program_removed_by_uninstall': not (target / 'kodi.exe').exists(), 'profile_kept': (target / 'portable_data/userdata').exists()}


PAGES = ('notifications', 'sports', 'accounts_page', 'live', 'profiles_page', 'providers_page', 'library_status', 'settings_search')


def current_window():
    return rpc('GUI.GetProperties', {'properties': ['currentwindow']}).get('currentwindow', {})


def close_pages():
    """Back until Kodi's own Home is on the screen. Input.Home does not close a page that is modal: every page stayed open on top of the one before."""
    for _ in range(8):
        if current_window().get('id') == 10000:
            return True
        rpc('Input.Back')
        time.sleep(1)
    return current_window().get('id') == 10000


def log_lines(home):
    """Kodi's own log in the portable copy. A missing log is a failure: until 2026-12-28 this read portable_data/temp/kodi.log, which never exists, so every page passed unread."""
    log = home / 'portable_data/kodi.log'
    if not log.is_file():
        raise RuntimeError("Kodi's log was not found: %s" % log)
    return log.read_text(encoding='utf-8', errors='replace').splitlines()


def errors_in(lines):
    return [line.strip()[:240] for line in lines if 'Error Type:' in line or 'Error Contents:' in line]


def open_pages(home):
    """Open each page the way a button does (RunScript through the app's default.py), close it, and read Kodi's own log for a Python error. A page that raises
    (for example on Python 3.8: str.removesuffix) shows 'Error Type' in the log."""
    seen, stayed = {}, []
    for page in PAGES:
        before = len(log_lines(home))
        rpc('Addons.ExecuteAddon', {'addonid': 'service.kodi.ios.bootstrap', 'params': [page], 'wait': False})
        time.sleep(6)
        if not close_pages():
            stayed.append('%s: %s' % (page, json.dumps(current_window())))
        seen[page] = errors_in(log_lines(home)[before:])
    # The UIndex browser must open in the packaged Kodi, not just in host mocks.
    before = len(log_lines(home))
    on_top = current_window()
    rpc('Addons.ExecuteAddon', {'addonid': 'service.kodi.ios.bootstrap',
                               'params': ['providers_page', 'stream:uindex'], 'wait': False})
    for _ in range(30):
        time.sleep(1)
        window = current_window()
        if window.get('id') == 12000:  # Kodi DialogSelect
            break
    else:
        lines = log_lines(home)[before:]
        raise RuntimeError('UIndex browse menu did not open: %s' % json.dumps({'window': window, 'before': on_top, 'pages_that_stayed_open': stayed,
                                                                              'errors': errors_in(lines), 'log': [line.strip()[:200] for line in lines[-25:]]}))
    close_pages()
    seen['uindex_browse'] = errors_in(log_lines(home)[before:])
    broken = {page: errors for page, errors in seen.items() if errors}
    if broken:
        raise RuntimeError('Pages raised Python errors: ' + json.dumps(broken))
    return {page: 'opened, no Python error' for page in seen}


def main():
    if os.name != 'nt':
        raise RuntimeError('Requires native Windows')
    work = Path(os.environ['RUNNER_TEMP']) / 'windows-package-probe';work.mkdir()
    out = Path(os.environ['RUNNER_TEMP']) / 'windows-package-out';out.mkdir(exist_ok=True)   # outside the checkout: the builder refuses to write inside it
    evidence = ROOT / 'windows-package-evidence';evidence.mkdir(exist_ok=True)
    result = {'evidence': 'native Windows Kodi; real pinned payload; portable test package', 'passed': False}
    process = None
    try:
        spec = json.loads((ROOT / 'migration/windows/foundation.json').read_text(encoding='utf-8'))
        installer = work / 'kodi.exe';download(spec, installer)
        install = work / 'Kodi'
        subprocess.run([str(installer), '/S', '/D=' + str(install)], check=True, timeout=180)
        payload = build(work / 'payload')
        target, digest, count = pack.build(install, payload, out)
        result.update(zip=target.name, sha256=digest, files=count, bytes=target.stat().st_size)
        result['converter_bytes'] = check_converter(target)
        # What the owner will do: unzip into a new folder and start it.
        run = work / 'unzipped'
        with zipfile.ZipFile(target) as archive:
            archive.extractall(run)
        home = run / pack.NAME
        # This build's number (the CI run number; 0 off CI), read by the in-app updater to know what is newer.
        number = int(os.environ.get('GITHUB_RUN_NUMBER') or 0)
        (home / 'addons' / ID).mkdir(parents=True, exist_ok=True)
        (home / 'addons' / ID / 'build.json').write_text(json.dumps({'build': number, 'channel': 'windows', 'commit': os.environ.get('GITHUB_SHA') or 'unknown', 'workflow_run': os.environ.get('GITHUB_RUN_ID') or ''}), encoding='utf-8')
        # The installer is built from this clean copy, before the test settings below go into it.
        setup = installer_build(home, Path(os.environ['RUNNER_TEMP']) / 'windows-installer-out', work / 'installer-work', number)
        result.update(setup=setup.name, setup_bytes=setup.stat().st_size, setup_sha256=hashlib.sha256(setup.read_bytes()).hexdigest())
        settings = home / 'portable_data/userdata/guisettings.xml';tree = ET.parse(settings)
        for key, value in [('services.webserver', 'true'), ('services.webserverport', '18765'),
                           ('services.webserverauthentication', 'false'), ('videoscreen.screenmode', 'WINDOW')]:
            ET.SubElement(tree.getroot(), 'setting', id=key).text = value   # test copy only, not the zip
        tree.write(settings, encoding='utf-8', xml_declaration=True)
        process = subprocess.Popen([str(home / 'kodi.exe'), '-p'], cwd=home)
        result['started'] = wait_for(lambda: rpc('Application.GetProperties', {'properties': ['version']}), process)
        wait_for(lambda: json.loads((home / 'portable_data/userdata/addon_data' / ID / 'workers.json').read_text(encoding='utf-8')), process, 120)
        time.sleep(20)
        result['pages'] = open_pages(home)
        rpc('Application.Quit');process.wait(timeout=45)
        result['exit'] = process.returncode
        result['installer'] = check_installer(setup, work / 'installed')
        result['passed'] = True
    except Exception as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if process is not None and process.poll() is None:
            process.terminate();process.wait(timeout=30)
        if 'error' in result:   # why Kodi did not exit (packages #98 to #100): the log's exit-related lines
            try:
                lines = []
                for path in sorted((home / 'portable_data').glob('kodi*.log')):
                    lines += path.read_text(encoding='utf-8', errors='replace').splitlines()
                result['log_tail'] = [line[:240] for line in lines if any(k in line for k in ('exit guard', 'Kodi Windows timing', 'Application stopped', 'hutdown', 'Unloading', 'topping', 'script successfully', 'onExecutionDone'))][-50:]
            except Exception as error:
                result['log_tail'] = 'unreadable: ' + type(error).__name__
        (evidence / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
