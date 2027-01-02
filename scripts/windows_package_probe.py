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
    return installer.build(source, output, work, pack.APP_VERSION, number)      # Windows' list of apps names the version people know; the build number is in the file's details


GOOGLE = ('GOOGLE_DESKTOP_CLIENT_ID', 'GOOGLE_DESKTOP_CLIENT_SECRET')
TEST_PACKAGE = 'Windows test package, not a release'      # the workflow says these words in PACKAGE_KIND, or the build needs the Google values


def google_wanted(env=os.environ):
    """True: the package must carry Google's values. Without them nobody can sign in to Google Drive, and nothing else would show it (Advisor, 2026-12-31: a red final is better than a final
    without Google Drive). Only a workflow that calls its package a test may leave them out. The message names what is missing, never a value."""
    missing = [name for name in GOOGLE if not (env.get(name) or '').strip()]
    if not missing:
        return True
    if env.get('PACKAGE_KIND') == TEST_PACKAGE:
        return False
    raise RuntimeError('Google Drive sign-in would be missing: %s is empty. A test package says so in its workflow: PACKAGE_KIND: %s' % (' and '.join(missing), TEST_PACKAGE))


def check_google(package):
    """The finished package must hold both values where the sign-in reads them (google_direct.json of the Drive add-on)."""
    want = 'clouddrive/common/remote/google_direct.json'
    with zipfile.ZipFile(package) as archive:
        names = [name for name in archive.namelist() if name.endswith(want)]
        held = [json.loads(archive.read(name).decode('utf-8')) for name in names]
    if not held or not all(one.get('client_id') and one.get('client_secret') for one in held):
        raise RuntimeError('The package has no Google Drive sign-in (%s): %s' % (want, 'a value is empty' if held else 'it is not there'))
    return 'in the package'


def check_ready_made(package, env=os.environ):
    """The finished package must hold Fuse's ready-made views and shortcuts (windows_bake.py). When they no longer fit the skin the packer leaves them out with a warning, and every new person
    waits about 30 s and sees the skin reload once: red for a release, only said for a package that its workflow calls a test."""
    marks = ('addons/skin.arctic.fuse.3/kodi-includes-built.json', 'addon_data/service.kodi.windows.bootstrap/skin_includes.json')
    views = ('1080i/script-skinviewtypes-includes.xml', '1080i/script-skinvariables-generator-includes-.xml')
    wrong = []
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
        for want in marks + views:
            held = [archive.read(name).decode('utf-8') for name in names if name.endswith(want)]
            if not held:
                wrong.append(want.rsplit('/', 1)[1] + ' is not there')
            elif want in marks and not all(json.loads(one).get('baked') for one in held) or want in views and not all('<include ' in one or '<expression' in one for one in held):
                wrong.append(want.rsplit('/', 1)[1] + ' is not the ready-made one')
    if not wrong:
        return 'ready-made'
    text = 'The skin files are not ready-made, a new person would wait and see the skin reload (%s). Make them again: scripts/windows_bake.py capture' % ', '.join(wrong)
    if env.get('PACKAGE_KIND') == TEST_PACKAGE:
        return text
    raise RuntimeError(text)


def check_provenance(package):
    """windows-provenance.json is what anybody reads later to know whether a package can sign in to Google Drive: it has to say so itself."""
    with zipfile.ZipFile(package) as archive:
        held = [json.loads(archive.read(name).decode('utf-8')) for name in archive.namelist() if name.partition('/')[2] == 'windows-provenance.json']
    if len(held) != 1 or held[0].get('google_client_configured') is not True:
        raise RuntimeError('windows-provenance.json does not say google_client_configured: true')
    return True


CONVERTER = 'addons/service.kodi.windows.bootstrap/bin/ffmpeg.exe'


def check_converter(package):
    """The finished package must hold the converter: without it nothing is converted and Drive uploads of films stop."""
    want = CONVERTER
    with zipfile.ZipFile(package) as archive:
        sizes = [item.file_size for item in archive.infolist() if item.filename.endswith(want)]
    if not sizes or not min(sizes):
        raise RuntimeError('The package has no converter (%s): %s' % (want, 'it is empty' if sizes else 'it is not there'))
    return sizes[0]


def check_licences(package):
    """The converter is GPL: the finished package must hold its licence, and notices that are about this very program."""
    with zipfile.ZipFile(package) as archive:
        names = {name.partition('/')[2]: name for name in archive.namelist()}
        for want in (CONVERTER, CONVERTER.replace('ffmpeg.exe', 'LICENSE-ffmpeg-GPL-3.0.txt'), 'THIRD-PARTY-NOTICES.txt', 'LICENSES/README.md', 'LICENSES/GPL-2.0-or-later'):
            if want not in names or not archive.getinfo(names[want]).file_size:
                raise RuntimeError('The package has no %s' % want)
        if hashlib.sha256(archive.read(names[CONVERTER])).hexdigest() not in archive.read(names['THIRD-PARTY-NOTICES.txt']).decode('utf-8'):
            raise RuntimeError('THIRD-PARTY-NOTICES.txt is about another ffmpeg.exe than the one in the package')
    return 'in the package'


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
    for _ in range(30):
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
            raise RuntimeError('Page did not close before the next test: ' + stayed[-1]
                               + '; Python errors: ' + json.dumps(errors_in(log_lines(home)[before:])))
        seen[page] = errors_in(log_lines(home)[before:])
    # These menus must open in the packaged Kodi, not just in host mocks.
    for name, label, params in (('uindex_browse', 'UIndex browse', ['providers_page', 'stream:uindex']), ('saved_sources', 'Saved sources', ['saved_sources'])):
        before = len(log_lines(home))
        on_top = current_window()
        rpc('Addons.ExecuteAddon', {'addonid': 'service.kodi.ios.bootstrap', 'params': params, 'wait': False})
        for _ in range(30):
            time.sleep(1)
            window = current_window()
            if window.get('id') == 12000:  # Kodi DialogSelect
                break
        else:
            lines = log_lines(home)[before:]
            raise RuntimeError('%s menu did not open: %s' % (label, json.dumps({'window': window, 'before': on_top, 'pages_that_stayed_open': stayed,
                                                                                'errors': errors_in(lines), 'log': [line.strip()[:200] for line in lines[-25:]]})))
        if not close_pages():
            raise RuntimeError(label + ' menu did not close before the next test: ' + json.dumps(current_window()))
        seen[name] = errors_in(log_lines(home)[before:])
    broken = {page: errors for page, errors in seen.items() if errors}
    if broken:
        raise RuntimeError('Pages raised Python errors: ' + json.dumps(broken))
    return {page: 'opened, no Python error' for page in seen}


def log_tail(home):
    """The lines of Kodi's log that say why it did not exit, or in words why there are none: the build can stop before there is a Kodi to start."""
    if home is None:
        return 'no log: the build stopped before Kodi was unpacked'
    try:
        lines = []
        for path in sorted((home / 'portable_data').glob('kodi*.log')):
            lines += path.read_text(encoding='utf-8', errors='replace').splitlines()
        return [line[:240] for line in lines if any(k in line for k in ('exit guard', 'Kodi Windows timing', 'Application stopped', 'hutdown', 'Unloading', 'topping', 'script successfully', 'onExecutionDone'))][-50:]
    except Exception as error:
        return 'unreadable: ' + type(error).__name__


def main():
    if os.name != 'nt':
        raise RuntimeError('Requires native Windows')
    work = Path(os.environ['RUNNER_TEMP']) / 'windows-package-probe';work.mkdir()
    out = Path(os.environ['RUNNER_TEMP']) / 'windows-package-out';out.mkdir(exist_ok=True)   # outside the checkout: the builder refuses to write inside it
    evidence = ROOT / 'windows-package-evidence';evidence.mkdir(exist_ok=True)
    result = {'evidence': 'native Windows Kodi; real pinned payload; portable test package', 'passed': False}
    process = home = None
    try:
        google = google_wanted()      # first: a wrong build is red at once, not after half an hour
        number = pack.build_number()
        result.update(kind=pack.RELEASE if pack.is_release() else 'test', version=pack.APP_VERSION, build=number)
        result['google_drive'] = 'in the package' if google else 'left out, this is a test package'
        spec = json.loads((ROOT / 'migration/windows/foundation.json').read_text(encoding='utf-8'))
        installer = work / 'kodi.exe';download(spec, installer)
        install = work / 'Kodi'
        subprocess.run([str(installer), '/S', '/D=' + str(install)], check=True, timeout=180)
        payload = build(work / 'payload')
        target, digest, count = pack.build(install, payload, out)
        result.update(zip=target.name, sha256=digest, files=count, bytes=target.stat().st_size)
        result['converter_bytes'] = check_converter(target)
        result['licences'] = check_licences(target)
        if google:
            result['google_drive'] = check_google(target)
            result['google_client_configured'] = check_provenance(target)
        result['skin_files'] = check_ready_made(target)
        # What the owner will do: unzip into a new folder and start it.
        run = work / 'unzipped'
        with zipfile.ZipFile(target) as archive:
            archive.extractall(run)
        home = run / pack.NAME
        # build.json has this build's number, read by the in-app updater to know what is newer.
        (home / 'addons' / ID).mkdir(parents=True, exist_ok=True)
        (home / 'addons' / ID / 'build.json').write_text(json.dumps({'version': pack.APP_VERSION, 'build': number, 'channel': 'windows', 'commit': os.environ.get('GITHUB_SHA') or 'unknown', 'workflow_run': os.environ.get('GITHUB_RUN_ID') or ''}), encoding='utf-8')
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
            result['log_tail'] = log_tail(home)
        (evidence / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
