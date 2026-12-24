"""The Apple TV file: official Kodi 21.3 for tvOS with the TV version in it, unsigned. Private; making or giving it out needs the owner's word.

  tv_apple.py --deb KODI.deb --source BASE --output NEW_DIR        (the .deb is fetched when it is not there)

BASE is a checkout of the base commit, as for tv_payload.py. NEW_DIR gets the .ipa and a report. Nothing here has ever run on an Apple TV: only the owner's box
can show that. What is different from Android:

  the app's folder can't be written    the two files the skin makes for itself on a first start are put in ready-made (migration/tv/apple/ready)
  Python can't keep what it compiled   it is compiled here, as for the iPhone
  the Siri remote has its own keys     migration/tv/apple/siri.xml
  an app can't send itself away        the Exit card has no Close; the remote's TV button does that
  the shelf above the Home Screen      left out: it needs a second signature and shows only Kodi's own library
"""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_customized_ipa as phone
import build_unsigned_ipa as unsigned
import tv_payload
sys.path.insert(0, str(ROOT / 'migration/tv/ui'))
import apply as tv_ui

URL = 'https://mirrors.kodi.tv/releases/darwin/tvos/org.xbmc.kodi-tvos_21.3-tvos.deb'
SHA = '0ab12ab674c931dfa14e3f50d3f31bdae13b9e191c044e40e0cf7b582bc5a5ff'
HOME = 'AppData/AppHome'
SKIN = 'addons/skin.arctic.fuse.3'
OURS = ROOT / 'migration/tv/apple'
# What the two ready-made files were made from. When it changes: start the app once from a folder it can write to, copy the two files, and put the new sum here.
READY = '463b96574bdc1f41cd81db68a848aa6f323300a3cd4741d3e2dead579013cfc1'
# Kodi's own 3D screensavers and two small games: nothing of ours uses them, each part has to be signed, and with them the file is too large to be sent (over 500 MiB).
EXTRAS = ('screensaver.rsxs.*', 'screensaver.shadertoy', 'game.libretro.mrboom', 'game.libretro.2048')


def made_from(skin):
    total = hashlib.sha256()
    for path in sorted((Path(skin) / 'shortcuts').rglob('*')):
        if path.is_file():
            total.update(path.relative_to(skin).as_posix().encode() + b'\0' + path.read_bytes())
    return total.hexdigest()


def fetch(path):
    path = Path(path)
    if not path.exists():
        with urllib.request.urlopen(URL, timeout=60) as source, open(path, 'wb') as target:
            shutil.copyfileobj(source, target)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError('not the official Kodi 21.3 for tvOS')
    return path


def unpack(deb, folder):
    folder.mkdir(parents=True)
    ar = subprocess.Popen(['ar', 'p', str(deb), 'data.tar.xz'], stdout=subprocess.PIPE)
    subprocess.run(['tar', '-xJ', '-C', str(folder)], stdin=ar.stdout, check=True)
    ar.stdout.close()
    if ar.wait():
        raise ValueError('the .deb does not open')
    return folder / 'Applications/Kodi.app'


def exit_card(addons):
    tv_ui.exit_card(addons, ('9801', '9811'), (('Close keeps Kodi ready for next time. Quit ends it.', 'The TV button leaves Kodi and keeps it ready.'),
                                               ('Close keeps them going. ', '')))
    tv_ui.change(addons / 'service.kodi.windows.bootstrap/exit_page.py', ("'ask': 9801, 'ask_busy': 9811", "'ask': 9803, 'ask_busy': 9813"))


def listed(home, *names):
    """The app compares its files with this list when it starts, and does not start when a program file differs."""
    path = home / 'windows-manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    for name in names:
        if name not in manifest['files']:
            raise ValueError('not in the list of files: ' + name)
        manifest['files'][name] = hashlib.sha256((home / name).read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding='utf-8')


def dress(app, payload):
    """Kodi.app with the TV version's folders in the place of its own."""
    home = app / HOME
    for name in tv_payload.FOLDERS:
        shutil.rmtree(home / name)
    for path in sorted(payload.iterdir()):
        shutil.move(str(path), str(home / path.name))
    skin = home / SKIN
    if made_from(skin) != READY:
        raise ValueError('the skin changed: make the two files in migration/tv/apple/ready again (now %s)' % made_from(skin))
    for path in sorted((OURS / 'ready').glob('*.xml')):
        ET.parse(path)
        shutil.copyfile(path, skin / '1080i' / path.name)
    shutil.copyfile(OURS / 'siri.xml', home / 'system/keymaps/zz-tv-siri.xml')
    exit_card(home / 'addons')
    listed(home, 'addons/service.kodi.windows.bootstrap/exit_page.py', SKIN + '/1080i/IOSExit.xml', *(SKIN + '/1080i/' + p.name for p in (OURS / 'ready').glob('*.xml')))
    shutil.rmtree(app / 'PlugIns')
    for pattern in EXTRAS:
        found = sorted((home / 'addons').glob(pattern))
        if not found:
            raise ValueError('This Kodi has no %s any more: check EXTRAS' % pattern)
        for folder in found:
            shutil.rmtree(folder)
    path = app / 'Info.plist'
    info = plistlib.loads(path.read_bytes())
    info['CFBundleDisplayName'] = 'Kodi Reimagined'
    path.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))


def strip(app):
    """Take the old signature off every program file, as for the iPhone; the tool that installs the app puts a new one on. Returns how many there are."""
    count = 0
    for path in sorted(app.rglob('*')):
        if path.is_symlink():
            if not path.resolve().is_relative_to(app.resolve()):
                raise ValueError('a link out of the app: ' + path.name)
        elif path.is_file():
            if path.name == 'embedded.mobileprovision' or '_CodeSignature' in path.parts:
                path.unlink()
                continue
            with open(path, 'rb') as stream:
                magic = stream.read(4)
            if magic in (b'\x7fELF', b'MZ\x90\x00'):
                raise ValueError("another system's program: " + path.relative_to(app).as_posix())
            if magic == unsigned.MACHO:
                data = path.read_bytes()
                if unsigned.build_object(data, path.relative_to(app).as_posix()):
                    path.unlink()
                    continue
                new, removed = unsigned.unsign(data)
                if removed:
                    path.write_bytes(new)
                count += 1
    return count


def build(deb, source, output, payload=None):
    output = Path(output).resolve()
    if output.exists() or ROOT in output.parents:
        raise ValueError('A new folder outside the checkout is required')
    work = output / 'work'
    app = unpack(fetch(deb), work / 'Payload-raw')
    payload = Path(payload) if payload else tv_payload.build(source, app / HOME, work / 'tv')
    stage = work / 'stage/Payload/Kodi.app'
    stage.parent.mkdir(parents=True)
    shutil.move(str(app), str(stage))
    dress(stage, payload)
    compiled = phone.precompile(stage)
    programs = strip(stage)
    ipa = output / 'Kodi-Reimagined-AppleTV-unsigned.ipa'
    digest = unsigned.zip_tree(work / 'stage', ipa)
    commit = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    report = {'file': ipa.name, 'sha256': digest, 'megabytes': round(ipa.stat().st_size / 1e6), 'kodi': SHA, 'commit': commit, 'program_files': programs,
              'python_files_compiled': compiled['added'], 'accounts_included': False, 'signed': False, 'tried_on_an_apple_tv': False}
    (output / 'report.json').write_text(json.dumps(report, indent=1) + '\n')
    shutil.rmtree(work)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--deb', type=Path, required=True)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--payload', type=Path, help='an app folder tv_payload.py made from this .deb (instead of --source)')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.deb, args.source, args.output, args.payload), indent=1))
