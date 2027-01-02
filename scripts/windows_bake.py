"""Ship Fuse's generated views and shortcuts ready-made in the Windows package, so a brand-new person does not wait for them.

Until now the package carried an empty stub for both generated include files and the first start built them behind the scenes (script.skinvariables: skin views, then the
Home shortcuts), 25-33 s on the PC, then reloaded the whole skin once (fresh-profile logs, 2026-12-30: built in 24.7, 33.2 and 29.6 s, the reload at 34, 42 and 39 s after the
start). This step puts the finished outputs into the package at build time and writes the two "already built" marks the service looks for (service.build_skin_includes), so that
call returns at once and there is no reload.

Nothing personal is in them: the outputs only depend on the skin's own shortcut files, Fuse's rebuild string (set by windows_prebake) and the add-on versions. They are kept in
migration/windows/baked/ with a key over those inputs. A package whose skin no longer matches the key gets NOTHING from here (the old first-start build runs, as before) and
the build says so; make new ones with
    py -3 scripts/windows_bake.py capture --install <a Kodi copy that finished its first start on the new package>
Shared files are used and not edited."""
import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_files      # where the shared files lie (sorted by subject)
BAKED = ROOT / 'migration/windows/baked'
SKIN = 'skin.arctic.fuse.3'
ID = 'service.kodi.windows.bootstrap'
SERVICE = ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py'
INCLUDES = ('script-skinviewtypes-includes.xml', 'script-skinvariables-generator-includes-.xml')   # in the skin's 1080i folder
MARK = 'kodi-includes-built.json'          # beside the skin's addon.xml (service.INCLUDES_MARK)
STAMP = 'skin_includes.json'               # in the profile's addon_data/<ID> (service.INCLUDES_STAMP)
PROFILE_PARTS = ('script.skinvariables',)  # copied whole from addon_data


def nodes_revision():
    """The service's own NODES_REVISION, read from its source (it cannot be imported here: it needs Kodi)."""
    found = re.search(r"^NODES_REVISION\s*=\s*'([^']*)'", SERVICE.read_text(encoding='utf-8'), re.M)
    if not found:
        raise ValueError('NODES_REVISION not found in service.py')
    return found.group(1)


def addon_version(addon_xml):
    import xml.etree.ElementTree as ET
    try:
        return ET.parse(str(addon_xml)).getroot().get('version', '')
    except Exception:
        return ''


def versions(install):
    """The three values service.build_skin_includes compares with its stamp, worked out the same way."""
    install = Path(install)
    return {'skin': addon_version(install / 'addons' / SKIN / 'addon.xml'), 'package': addon_version(install / 'addons' / ID / 'addon.xml'), 'nodes': nodes_revision()}


NAVIGATION = shared_files.find('navigation')
SEED_NODES = 'addons/service.kodi.ios.bootstrap/seed/addon_data/script.skinvariables/nodes/skin.arctic.fuse.3'      # the row definitions the first start copies into a new profile


def rebuild_string(profile=None):
    """Fuse's `Shortcuts.RebuildDateTime` skin string AS THE FIRST START HAS IT when it builds: navigation.REVISION, which the service's skin seed sets before the build (the
    package's own settings file holds an older date until then; script.skinvariables hashes this string into every build)."""
    found = re.search(r"^REVISION\s*=\s*'([^']*)'", NAVIGATION.read_text(encoding='utf-8'), re.M)
    if not found:
        raise ValueError('REVISION not found in navigation.py')
    return found.group(1)


def inputs_key(install, profile=None):
    """What the generated files are made from: the skin's shortcut and view files, its version, Fuse's rebuild string and the nodes revision."""
    install = Path(install)
    profile = Path(profile) if profile else install / 'portable_data'
    skin = install / 'addons' / SKIN
    digest = hashlib.sha256()
    for path in sorted((skin / 'shortcuts').rglob('*')):
        if path.is_file():
            digest.update(path.relative_to(skin).as_posix().encode() + b'\0' + hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).digest())
    for path in sorted((install / SEED_NODES).glob('*.json')):      # the rows the build starts from
        digest.update(path.name.encode() + b'\0' + hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).digest())
    digest.update(('|'.join([addon_version(skin / 'addon.xml'), rebuild_string(), nodes_revision()])).encode())
    return digest.hexdigest()


def seed(install, profile=None, baked=BAKED):
    """Put the ready-made files into a staged install. Returns None when there is nothing to put (no baked set), a string saying why when the set does not match this skin,
    else the list of names placed."""
    install = Path(install)
    profile = Path(profile) if profile else install / 'portable_data'
    baked = Path(baked)
    info = baked / 'bake.json'
    if not info.is_file():
        return None
    meta = json.loads(info.read_text(encoding='utf-8'))
    key = inputs_key(install, profile)
    if meta.get('key') != key:
        return 'stale: the skin or its shortcuts changed since the ready-made files were made (%s, now %s); run scripts/windows_bake.py capture' % (str(meta.get('key'))[:12], key[:12])
    skin = install / 'addons' / SKIN
    placed = []
    for name in INCLUDES:
        shutil.copyfile(str(baked / name), str(skin / '1080i' / name))
        placed.append(name)
    value = json.dumps(dict(versions(install), baked=True), sort_keys=True)      # `baked`: the service builds once more for a profile that was there before (service.build_skin_includes)
    (skin / MARK).write_text(value, encoding='utf-8')
    stamp = profile / 'userdata/addon_data' / ID / STAMP
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(value, encoding='utf-8')
    placed += [MARK, STAMP]
    for part in PROFILE_PARTS:
        source = baked / 'profile' / part
        if source.is_dir():
            shutil.copytree(str(source), str(profile / 'userdata/addon_data' / part), dirs_exist_ok=True)
            placed.append(part)
    return placed


def report(result):
    """The words for the package log. A set that does not fit the skin is shouted: nobody reads a quiet line, and every new person then waits ~30 s and sees the skin reload."""
    if isinstance(result, list):
        return 'skin includes ready-made: ' + ', '.join(result)
    if result is None:
        return 'skin includes ready-made: none kept (migration/windows/baked is missing)'
    banner = '!' * 100
    return '\n'.join([banner, '!!! SKIN INCLUDES ARE NOT READY-MADE IN THIS PACKAGE: ' + result,
                      '!!! A new person will wait about 30 s after the first start and see the skin reload once.', banner,
                      '::warning title=Skin includes not ready-made::' + result])


def capture(install, profile=None, baked=BAKED):
    """Keep what a finished first start made: the two include files and script.skinvariables' own data, with the key of the inputs. Refuses a copy that has not built them."""
    install = Path(install)
    profile = Path(profile) if profile else install / 'portable_data'
    baked = Path(baked)
    skin = install / 'addons' / SKIN
    stamp = profile / 'userdata/addon_data' / ID / STAMP
    if not stamp.is_file() or not (skin / MARK).is_file():
        raise ValueError('This copy has not built the skin includes yet (no stamp or mark): let its first start finish, then close it')
    if json.loads(stamp.read_text(encoding='utf-8')) != versions(install):
        raise ValueError('The stamp does not match this copy\'s skin, package and nodes versions')
    for name in INCLUDES:
        text = (skin / '1080i' / name).read_text(encoding='utf-8')
        if '<include ' not in text and '<expression' not in text:
            raise ValueError('%s is empty: the build did not write it' % name)
    if baked.exists():
        shutil.rmtree(str(baked))
    (baked / 'profile').mkdir(parents=True)
    for name in INCLUDES:
        shutil.copyfile(str(skin / '1080i' / name), str(baked / name))
    for part in PROFILE_PARTS:
        shutil.copytree(str(profile / 'userdata/addon_data' / part), str(baked / 'profile' / part))
    (baked / 'bake.json').write_text(json.dumps({'key': inputs_key(install, profile), 'versions': versions(install), 'files': list(INCLUDES)}, indent=1, sort_keys=True), encoding='utf-8')
    return sorted(p.relative_to(baked).as_posix() for p in baked.rglob('*') if p.is_file())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('capture', 'check'))
    parser.add_argument('--install', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'capture':
        print('\n'.join(capture(args.install)))
    else:
        meta = json.loads((BAKED / 'bake.json').read_text(encoding='utf-8')) if (BAKED / 'bake.json').is_file() else {}
        now = inputs_key(args.install)
        print('ready-made files match this install' if meta.get('key') == now else 'ready-made files are for another skin (%s, this one is %s)' % (str(meta.get('key'))[:12], now[:12]))


if __name__ == '__main__':
    sys.exit(main())
