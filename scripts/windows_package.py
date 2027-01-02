"""Build the Windows portable TEST package from a native Kodi install and the application payload.

Evidence class: assembled by this script; whether it runs is only shown by native Windows Kodi
(CI) or the owner's PC. It is a test distribution, not a release: nothing here publishes it.

  python scripts/windows_package.py --install C:/work/Kodi --payload C:/work/payload/addons --output C:/work/out

--install is a fresh official Kodi 21.3 x64 installation (never one in use), --payload the add-ons
folder written by windows_payload.py. Output: <name>.zip, <name>.zip.sha256 and a manifest.
No profile, account token, log or media goes in; the audit below refuses a package that has any.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

import windows_exe_name
import windows_mfra_patch
import windows_sleep_patch
from windows_initialize import ROOT, stage
from windows_installer import RELEASE

NAME = 'Kodi-Reimagined-Windows-x64-TEST'
APP_VERSION = '1.5'   # the app's own version, shown in Settings > System information (set_values.version_words); change it with each version
LAST_OUT = 240         # the highest number a package has had so far: 239 is the public 1.4, 240 every test package of 1.5 and 1.6
BUILD = 244            # the number of the next real release: above every package that is out, or no installed app is offered it. Set with the version, for the release only
ENGINE_NAME = 'Kodi Reimagined (peer engine)'   # what the Windows Firewall pop-up calls the peer engine
FORBIDDEN_SUFFIX = ('.log', '.pyc', '.dylib')            # anywhere
PROFILE_FORBIDDEN_SUFFIX = ('.db', '.sqlite')            # in the profile (portable_data): a database there is the owner's; add-ons ship public seed databases
FORBIDDEN_NAMES = ('settings.xml.bak', 'oauth.json', 'tokens.json')
RELEASE_README = """Kodi Reimagined for Windows, Version %s

Start it from the Start menu, or with "Start Reimagined.cmd" in this folder. Your settings, library and sign-ins are in the folder
portable_data; a normal Kodi on this PC is never read or changed.

Keyboard: arrows move, Enter selects, Backspace/Esc goes back, F toggles full screen.
Windows 10/11 64-bit.

The Kodi program files are the official Kodi 21.3 Omega x64 (GPL-2.0-or-later). THIRD-PARTY-NOTICES.txt and the folder LICENSES
name the other programs inside; add-on licences are in each add-on's folder under addons.
"""
LICENCES = ROOT / 'migration/windows/licences'      # what the package says about the programs of others in it
README = """Kodi Reimagined for Windows - TEST package (not a release)

1. Unzip this folder anywhere you can write to (for example C:\\KodiReimagined). Do not use Program Files.
2. Double-click "Start Reimagined.cmd". It runs Kodi in portable mode (-p): your normal Kodi
   settings and library are never read or changed, and everything it saves stays in this folder
   (portable_data). Delete the folder to remove it completely.
3. First start sets itself up. Sign in to Google Drive, Trakt, AllDebrid or TorBox from the
   on-screen checklist when you want to test those; nothing is signed in for you.

Keyboard: arrows move, Enter selects, Backspace/Esc goes back, F toggles full screen.
Windows 10/11 64-bit. Sound needs a working audio device.

This is a test build: report what looks wrong with a screenshot and what you pressed.
The Kodi program files are the official Kodi 21.3 Omega x64 (GPL-2.0-or-later); add-on licences are
inside each add-on folder under addons, and PACKAGE-MANIFEST.json lists every file with its SHA-256.
"""


PREBAKED = (('addon_data', 'plugin.video.kodi.ios.watch', 'listings'), ('addon_data', 'skin.arctic.fuse.3', 'settings.xml'))
BAKED_SKIN = (('addon_data', 'script.skinvariables'), ('addon_data', 'service.kodi.windows.bootstrap', 'skin_includes.json'))   # the ready-made views and shortcuts (windows_bake.py)


def is_release(env=None):
    return (os.environ if env is None else env).get('PACKAGE_KIND') == RELEASE


def build_number(env=None):
    """The number in build.json. A test package has the one its workflow gives; the real release has BUILD, because the private repository counts its runs from 1 and the public app is at 239."""
    env = os.environ if env is None else env
    if not is_release(env):
        return int(env.get('GITHUB_RUN_NUMBER') or 0)
    if type(BUILD) is not int or BUILD <= LAST_OUT:
        raise RuntimeError('A release needs its own number, above %d: BUILD in scripts/windows_package.py' % LAST_OUT)
    return BUILD


def _prebaked(relative):
    """The first-open rows and the skin flags that read them (windows_prebake.py): public TMDb lists and settings, written by the build, nothing of an owner's."""
    parts = relative.parts
    if parts[:1] == ('userdata',):
        parts = parts[1:]
    if parts[:2] == BAKED_SKIN[0]:
        return relative.suffix == '.json' and len(parts) > 2      # script.skinvariables' own files: the row layout and view numbers, nothing of an owner's
    return parts[:3] == PREBAKED[0] and relative.suffix == '.json' and len(parts) == 4 or parts == PREBAKED[1] or parts == BAKED_SKIN[1]


def audit(root):
    """Names of files that must never ship (logs, databases, tokens, personal state)."""
    root = Path(root)
    bad = []
    profile = root / 'portable_data'
    for path in root.rglob('*'):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if path.name.lower().endswith(FORBIDDEN_SUFFIX) or path.name in FORBIDDEN_NAMES:
            bad.append(rel)
        if profile in path.parents and path.name.lower().endswith(PROFILE_FORBIDDEN_SUFFIX):
            bad.append(rel)
        if profile in path.parents and 'addon_data' in path.relative_to(profile).parts and not _prebaked(path.relative_to(profile)):
            bad.append(rel)
    return sorted(set(bad))


def reseal(work, changed):
    """Write the new hashes of files changed after stage() into windows-manifest.json, and its revision with them. PC 2026-12-20 (packages 1b1f40c3 and 7ca25c88): naming the
    engine after stage() left the manifest with the old engine hash, so every launch's background check logged "package check failed" and its receipt said failed."""
    path = work / 'windows-manifest.json'
    if not path.is_file():
        return 0
    manifest = json.loads(path.read_text(encoding='utf-8'))
    count = 0
    for item in changed:
        name = item.relative_to(work).as_posix()
        if name in manifest.get('files', {}):
            manifest['files'][name] = hashlib.sha256(item.read_bytes()).hexdigest()
            count += 1
    if count:
        manifest['revision'] = hashlib.sha256(json.dumps(manifest['files'], sort_keys=True).encode()).hexdigest()
        path.write_text(json.dumps(manifest, sort_keys=True), encoding='utf-8')
    return count


def build(install, payload, output):
    install, payload, output = Path(install).resolve(), Path(payload).resolve(), Path(output).resolve()
    for path in (output,):
        if ROOT == path or ROOT in path.parents:
            raise ValueError('Write the package outside the checkout')
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='windows-package-', dir=output) as temporary:
        # stage() works in place on a fresh install; give it a copy so the given one stays untouched.
        work = Path(temporary) / NAME
        shutil.copytree(install, work)
        stage(work, payload)
        if (work / 'kodi.exe').is_file() and (work / 'kodi.exe').stat().st_size > 1 << 20:   # a real Kodi (the unit tests use a stub); # Drive films open by their index, not by walking every fragment (4K 27 s to 5 s on the PC); see windows_mfra_patch.py
            print('kodi.exe fragment index: ' + windows_mfra_patch.patch(work / 'kodi.exe'))
            print('kodi.exe frame nap: ' + windows_sleep_patch.patch(work / 'kodi.exe'))   # 80 ms a frame while scripts run; see windows_sleep_patch.py
        for engine in sorted((work / 'addons' / 'plugin.video.elementum' / 'resources' / 'bin').rglob('elementum.exe')) if os.name == 'nt' else ():
            # owner 2026-12-20: the Windows Firewall pop-up named the engine plain "elementum"; it shows the file's description, so the package writes ours into it
            if engine.stat().st_size > 1 << 20:
                print('peer engine name: %s %s' % (engine.relative_to(work).as_posix(), 'set' if windows_exe_name.set_description(engine, ENGINE_NAME) else 'NOT set'))
                print('manifest entries resealed: %d' % reseal(work, [engine]))
        number = build_number()
        if number:   # CI only: the zip names its own build (tester, #102: every log said build "unknown", commit "unknown" because only the installer copy had this file)
            folder = work / 'addons' / 'service.kodi.windows.bootstrap'
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'build.json').write_text(json.dumps({'build': number, 'version': APP_VERSION, 'channel': 'windows', 'commit': os.environ.get('GITHUB_SHA') or 'unknown',
                                                           'workflow_run': os.environ.get('GITHUB_RUN_ID') or ''}), encoding='utf-8')
        name, text = ('README.txt', RELEASE_README % APP_VERSION) if is_release() else ('README-TEST.txt', README)
        (work / name).write_text(text, encoding='utf-8', newline='\r\n')
        shutil.copytree(LICENCES, work, dirs_exist_ok=True)
        problems = audit(work)
        if problems:
            raise ValueError('Package would contain private or generated files: ' + ', '.join(problems[:10]))
        files = {}
        for path in sorted(work.rglob('*')):
            if path.is_file():
                files[path.relative_to(work).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest = {'schema': 1, 'name': NAME, 'kodi': json.loads((ROOT / 'migration/windows/foundation.json').read_text())['version'],
                    'test_package': not is_release(), 'accounts_included': False, 'files': files}
        (work / 'PACKAGE-MANIFEST.json').write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding='utf-8')
        target = output / (NAME + '.zip')
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(work.rglob('*')):
                if path.is_file():
                    info = zipfile.ZipInfo.from_file(path, NAME + '/' + path.relative_to(work).as_posix())
                    info.date_time = (2026, 1, 1, 0, 0, 0)  # same input, same bytes
                    info.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(info, path.read_bytes())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (output / (NAME + '.zip.sha256')).write_text('%s  %s\n' % (digest, target.name), encoding='utf-8')
    return target, digest, len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', type=Path, required=True)
    parser.add_argument('--payload', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    target, digest, count = build(args.install, args.payload, args.output)
    print('%s: %d files, sha256 %s' % (target, count, digest))


if __name__ == '__main__':
    main()
