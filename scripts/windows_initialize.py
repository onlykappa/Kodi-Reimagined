"""Assemble a Windows startup payload in a new, isolated native Kodi installation.

Consumes an explicitly supplied generated application add-on directory. Never
reads a personal profile or imports iOS native libraries. No account seed allowed.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import tempfile
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import shared_files
import windows_addon_xml

ROOT = Path(__file__).resolve().parents[1]
ID = 'service.kodi.windows.bootstrap'
SKIN = 'skin.arctic.fuse.3'


def closure(addons, roots):
    found = {}
    def visit(name):
        if name in found:return
        descriptor = addons / name / 'addon.xml'
        if not descriptor.is_file():raise ValueError('Missing dependency: ' + name)
        node = ET.parse(descriptor).getroot()
        if node.get('id') != name:raise ValueError('Add-on identity mismatch')
        found[name] = node.get('version', '')
        for dependency in node.findall('./requires/import'):
            if dependency.get('optional') == 'true':continue
            key = dependency.get('addon', '')
            visit(key)
            required = dependency.get('version', '0')
            def version(v):return tuple(int(x) for x in v.split(':')[-1].split('+')[0].split('.') if x.isdigit())
            if version(found[key]) < version(required):raise ValueError('Dependency too old: ' + key)
    for name in roots:visit(name)
    return found


PADS = 'peripheral.joystick/resources/buttonmaps/xml/directinput'
PS4_NEW, PS4_FIRST = 'Wireless_Controller_v054C_p09CC_14b_1h_6a.xml', 'Wireless_Controller_v054C_p05C4_14b_1h_6a.xml'


def first_ps4_pad(addons):
    """Kodi knows the later PlayStation 4 controller (054C:09CC) over DirectInput, not the first one (054C:05C4), which reports the same buttons in the same order: the same map
    under its own number. Kodi's own maps stay as they are. The PlayStation 5 one is not here: how many buttons it reports has to be read from a real one."""
    folder = addons / PADS
    if not folder.is_dir() or (folder / PS4_FIRST).exists():return False
    text = (folder / PS4_NEW).read_bytes()
    if text.count(b'"09CC"') != 1:raise ValueError('The PlayStation 4 map of peripheral.joystick changed')
    (folder / PS4_FIRST).write_bytes(text.replace(b'"09CC"', b'"05C4"'))
    return True


def addons_data():
    spec = importlib.util.spec_from_file_location('windows_addons_data', str(ROOT / 'migration/windows' / ID / 'addons_data.py'))
    data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(data)
    return data


def save_shipped(addons):
    """Every add-on this package brings, for the add-on pages (addons_data.py): none of them is the person's own (Sir, 2026-12-23: a fresh start shows 0 add-ons and 0 updates)."""
    shipped = sorted(p.name for p in addons.iterdir() if (p / 'addon.xml').is_file())
    (addons / ID / addons_data().SHIPPED).write_text('\n'.join(shipped) + '\n', encoding='utf-8')
    return shipped


def keep_ours(addons, source):
    """The add-ons the payload build changed, and the ones on the Pre-integrated add-ons page, keep our version (windows_kept.py)."""
    receipt = source.parent / 'payload-provenance.json'
    if not receipt.is_file():return []
    data = addons_data()
    ours = [i for i in json.loads(receipt.read_text(encoding='utf-8')).get('changed', ())]
    missing = [i for i in data.INTEGRATED if not (addons / i / 'addon.xml').is_file()]
    if missing:raise ValueError('Pre-integrated add-ons are not in the package: ' + ', '.join(missing))
    kept = sorted((set(ours) | set(data.KEPT)) - set(data.UPDATABLE))      # YouTube has a path of ours in the built-in copy, and still takes newer versions
    unknown = [i for i in kept if not (addons / i / 'addon.xml').is_file()]
    if unknown:raise ValueError('Add-ons to keep are not in the package: ' + ', '.join(unknown))
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import windows_kept
    windows_kept.keep(addons, kept)
    import windows_fixpacks
    windows_fixpacks.write(addons, source.parent, addons / ID / 'fixpacks')
    (addons / ID / data.KEPT_FILE).write_text('\n'.join(kept) + '\n', encoding='utf-8')
    return kept


# Python 3.8's `_ssl` keeps its error table and SSLError classes in C variables shared by every add-on, and forgets its saved copy of the module when the add-on that loaded it
# first ends. The next add-on sets it up again; when that one ends, the next failed secure connection in an older add-on reads freed memory and Kodi crashes (the 1.3 start
# crash; reproduced outside Kodi by load order). So the first set-up is kept for the life of the process, and loads go one at a time (msvcrt and time are built in).
SSL_LINE = "import _ssl             # if we can't import it, let the error propagate"
SSL_LOCKED = """def _load_ssl_kept():
    # Python 3.8 forgets its saved copy of _ssl when the add-on that loaded it first ends, and the next one sets it up again; when THAT one ends, older add-ons read freed
    # memory (the 1.3 start crash). So the first set-up's contents are kept for the life of the process, on the built-in module type (one per process).
    try:
        import gc
        shared = gc.get_referents(type(sys).__dict__)[0]
        kept = shared.get('_kodi_ssl_kept')
        if kept is None:
            module = __import__('_ssl')
            shared['_kodi_ssl_kept'] = dict(vars(module))
            return module
        module = type(sys)('_ssl')
        module.__dict__.update(kept)
        sys.modules['_ssl'] = module
        return module
    except Exception:
        return __import__('_ssl')


def _load_ssl_one_at_a_time():   # KODI-REIMAGINED-SSL-ONE-LOAD: two add-ons loading _ssl together can crash Kodi later
    handle = path = None
    try:
        import msvcrt, time
        path = os.path.join(os.environ['TEMP'], 'kodi-ssl-%d.lock' % os.getpid())
        handle = os.open(path, os.O_RDWR | os.O_CREAT)
        deadline = time.monotonic() + 10
        while True:
            try:
                msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() > deadline:
                    break
                time.sleep(0.005)
    except Exception:
        pass
    try:
        return _load_ssl_kept()
    finally:
        if handle is not None:
            try:
                msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
            except Exception:
                pass
            try:
                os.close(handle)
                os.remove(path)          # fails while another add-on still has it open
            except OSError:
                pass


_ssl = _load_ssl_one_at_a_time()   # if we can't import it, let the error propagate"""


def lock_first_ssl_load(install):
    path = Path(install) / 'system/python/Lib/ssl.py'
    if not path.is_file():return False                  # a test's stand-in Kodi has no Python
    text = path.read_bytes()
    newline = b'\r\n' if b'\r\n' in text else b'\n'
    text = text.decode('utf-8').replace('\r\n', '\n')
    if 'KODI-REIMAGINED-SSL-ONE-LOAD' in text:return True
    if text.count(SSL_LINE) != 1:raise ValueError('ssl.py changed: the one-at-a-time _ssl load has nowhere to go')
    path.write_bytes(text.replace(SSL_LINE, SSL_LOCKED).encode('utf-8').replace(b'\n', newline))
    return True


def no_version_check(addons):
    """Kodi's own version check tells the person to fetch a newer Kodi from kodi.tv, which is not this app. Off by default here; the service switches the add-on itself off, as on the phone."""
    path = addons / 'service.xbmc.versioncheck/resources/settings.xml'
    if not path.is_file():
        return
    tree = ET.parse(path)
    for setting in tree.getroot().iter('setting'):
        if setting.get('id') == 'versioncheck_enable':
            setting.find('default').text = 'false'
    tree.write(path, encoding='utf-8', xml_declaration=True)


def _stage(install, source):
    install, source = Path(install).resolve(), Path(source).resolve()
    if install == ROOT or ROOT in install.parents:raise ValueError('Stage outside checkout')
    if not (install / 'kodi.exe').is_file():raise ValueError('Native Kodi installation required')
    if (install / 'portable_data').exists():raise ValueError('Use a new installation; existing profiles are never overwritten')
    if (install / 'windows-manifest.json').exists():raise ValueError('Already staged')
    lock_first_ssl_load(install)
    addons = install / 'addons'
    # Native/core dependencies come from the native Windows installation only.
    for folder in sorted(source.iterdir()):
        if not folder.is_dir() or folder.name == ID:continue
        if (addons / folder.name).exists():continue
        if any(p.is_symlink() for p in folder.rglob('*')):raise ValueError('Symlink in input')
        if any(p.suffix.lower() in ('.dylib', '.so') or p.name.endswith('.framework') for p in folder.rglob('*')):
            raise ValueError('Non-Windows native dependency: ' + folder.name)
        shutil.copytree(folder, addons / folder.name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shared = addons / 'service.kodi.ios.bootstrap/addon.xml'
    if shared.exists():
        descriptor = ET.parse(shared)
        windows_addon_xml.without_service(descriptor.getroot())
        descriptor.write(shared, encoding='utf-8', xml_declaration=True)
    shutil.copytree(ROOT / 'migration/windows' / ID, addons / ID)
    application_runtime=(addons/'service.kodi.ios.bootstrap/addon.xml').is_file()
    if application_runtime:
        # Small source-only connector; uses installed Chrome and Python, never a
        # bundled browser, account state, user extension ID or machine profile.
        chrome_resources = addons / ID / 'resources'
        reader = chrome_resources / 'chrome-reader'
        reader.mkdir(parents=True, exist_ok=True)
        for name in ('manifest.json', 'popup.html', 'popup.js', 'reader-core.js', 'lease.js', 'pagination.js', 'native-worker.js'):
            shutil.copy2(ROOT / 'migration/browser-chrome-reader' / name, reader / name)
        helper = chrome_resources / 'native-host'
        (helper / 'scripts').mkdir(parents=True, exist_ok=True)
        libraries = helper / 'migration/bundled-bootstrap/resources/lib'
        libraries.mkdir(parents=True, exist_ok=True)
        for name in ('chrome_metadata_host.py', 'install_chrome_metadata_host.py'):
            shutil.copy2(ROOT / 'scripts' / name, helper / 'scripts' / name)
        for name in ('browser_native_bridge', 'browser_page_results', 'browser_catalog', 'shared_link_catalog'):
            shutil.copy2(shared_files.find(name, ROOT), libraries / (name + '.py'))
        descriptor=addons/ID/'addon.xml';tree=ET.parse(descriptor)
        windows_addon_xml.with_needed(tree.getroot())
        tree.write(descriptor,encoding='utf-8',xml_declaration=True)
        # Shared transfer functions use Addon() for these existing preferences. drive_upload_delete is read every upload pass (service.py); without it getSettingBool raised TypeError 'Invalid setting type' every 20 s on the PC (2026-12-20). True (owner 2026-12-20): with Drive signed in the PC deletes its copy of a download after the upload is verified, like the phone; only the shared upload pass does it and it checks the upload first.
        settings=addons/ID/'resources/settings.xml';settings.parent.mkdir(exist_ok=True)
        settings.write_text('<settings><setting id="drive_upload" type="bool" default="true"/><setting id="prepare_downloads" type="bool" default="false"/><setting id="follow_episodes" type="bool" default="true"/><setting id="drive_upload_delete" type="bool" default="true"/></settings>',encoding='utf-8')
    no_version_check(addons)
    keep_ours(addons, source)
    required = closure(addons, [SKIN, ID] + [p.name for p in source.iterdir() if (p / 'addon.xml').is_file() and p.name != 'service.kodi.ios.bootstrap'])
    if not (addons / SKIN / '1080i/Home.xml').is_file():raise ValueError('Generated landscape Home required')
    # Register before Kodi scans add-ons or constructs its first interface.
    path = install / 'system/addon-manifest.xml'
    tree = ET.parse(path)
    first_ps4_pad(addons)
    save_shipped(addons)
    for node in list(tree.getroot()):
        if node.text in required:tree.getroot().remove(node)
    for name in sorted(required):ET.SubElement(tree.getroot(), 'addon').text = name
    tree.write(path, encoding='utf-8', xml_declaration=True)
    profile = install / 'portable_data/userdata'
    profile.mkdir(parents=True)
    settings = ET.Element('settings', version='2')
    ET.SubElement(settings, 'setting', id='lookandfeel.skin').text = SKIN
    ET.SubElement(settings, 'setting', id='general.addonupdates').text = '1'
    ET.ElementTree(settings).write(profile / 'guisettings.xml', encoding='utf-8', xml_declaration=True)
    # the first-open rows and heroes, written now, so the first launch shows them at once (owner: "needs to be instant")
    spec = importlib.util.spec_from_file_location('windows_prebake', str(Path(__file__).resolve().parent / 'windows_prebake.py'))
    prebake = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prebake)
    prebake.prebake(install, profile)
    # Fuse's generated views and shortcuts, ready-made, so a new person does not wait ~30 s for them and then see the skin reload (windows_bake.py); a skin they no longer match gets none
    spec = importlib.util.spec_from_file_location('windows_bake', str(Path(__file__).resolve().parent / 'windows_bake.py'))
    windows_bake = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(windows_bake)
    baked = windows_bake.seed(install, install / 'portable_data')
    print(windows_bake.report(baked))
    # Some existing providers require a writable module at special://home/addons.
    # Copy only the build's explicit source payload, never a personal profile.
    writable=addons/'service.kodi.ios.bootstrap/payload'
    if writable.is_dir():
        for folder in writable.iterdir():
            if folder.is_dir() and (folder/'addon.xml').is_file():
                shutil.copytree(folder,profile.parent/'addons'/folder.name)
    # Kodi's own "KODI 21.3" picture off, as on the phone (ios_portrait.disable_splash): it reads this before the profile's own file.
    advanced = install / 'system/advancedsettings.xml'
    root = ET.parse(advanced).getroot() if advanced.is_file() else ET.Element('advancedsettings', version='1.0')
    (root.find('splash') if root.find('splash') is not None else ET.SubElement(root, 'splash')).text = 'false'
    # HTTP/2 off on Windows (Sir, 2026-12-29): Kodi 21.3 here carries curl 7.67, whose read over HTTP/2 never comes back while a fast host keeps sending, and Kodi hangs with it
    # (13 minutes, a hosted episode; repeated with a server of our own, where HTTP/1.1 ran clean). Every install replaces this file, and a person's own entry in the profile is read
    # after it and wins. The iPhone carries curl 8.10, which returns after each round, and keeps HTTP/2.
    network = root.find('network') if root.find('network') is not None else ET.SubElement(root, 'network')
    (network.find('disablehttp2') if network.find('disablehttp2') is not None else ET.SubElement(network, 'disablehttp2')).text = 'true'
    ET.ElementTree(root).write(advanced, encoding='utf-8', xml_declaration=True)
    keys = profile / 'keymaps';keys.mkdir()
    shutil.copy2(ROOT / 'migration/windows/keymaps/desktop.xml', keys / 'windows-desktop.xml')
    # The profile (portable_data) is only written when missing, so an upgrade never replaced its keymap: the PC kept the 110-byte one from before the mouse wheel was
    # mapped (PC test round 2, 2026-12-11). The same file in the program's own folder is replaced by every install, and Kodi reads it before the profile's.
    (install / 'system/keymaps').mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'migration/windows/keymaps/desktop.xml', install / 'system/keymaps/zz-windows-desktop.xml')
    files = {}
    for name in required:
        for item in sorted((addons / name).rglob('*')):
            if item.is_file() and '__pycache__' not in item.parts:
                files[item.relative_to(install).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    manifest = {'schema': 1, 'revision': hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
                'addons': required, 'files': files, 'application_runtime': application_runtime}
    provenance=source.parent/'payload-provenance.json'
    if provenance.is_file():shutil.copy2(provenance,install/'windows-provenance.json')
    (install / 'windows-manifest.json').write_text(json.dumps(manifest, sort_keys=True), encoding='utf-8')
    # -p prevents Kodi from opening the owner's roaming Kodi profile.
    (install / 'Start Reimagined.cmd').write_text('@echo off\r\ncd /d "%~dp0"\r\nstart "" "%~dp0kodi.exe" -p\r\n', encoding='utf-8')
    return manifest


def stage(install, source):
    install, source = Path(install).resolve(), Path(source).resolve()
    if ROOT == install or ROOT in install.parents:raise ValueError('Stage outside checkout')
    if (install / 'portable_data').exists():raise ValueError('Existing profile refused')
    if source == install or install in source.parents:raise ValueError('Input must be outside installation')
    # Build/validate in a sibling first. Failed dependency or asset checks leave
    # the native installation byte-for-byte unchanged.
    with tempfile.TemporaryDirectory(prefix='windows-stage-', dir=install.parent) as temporary:
        staged, backup = Path(temporary) / 'Kodi', Path(temporary) / 'foundation'
        shutil.copytree(install, staged)
        manifest = _stage(staged, source)
        os.replace(str(install), str(backup))
        try:os.replace(str(staged), str(install))
        except BaseException:
            os.replace(str(backup), str(install))
            raise
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', type=Path, required=True)
    parser.add_argument('--addons', type=Path, required=True)
    args = parser.parse_args()
    stage(args.install, args.addons)
