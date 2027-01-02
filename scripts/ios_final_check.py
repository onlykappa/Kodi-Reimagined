"""The finished iPhone package before it is published: what the final of 1.5 promises is really in the .ipa. Prints every fault and ends red.

python3 -B scripts/ios_final_check.py <the .ipa> <build number>
The Google values are only looked for, never printed."""
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADDONS = 'Payload/Kodi.app/AppData/AppHome/addons/'
DRIVE = ADDONS + 'script.module.clouddrive.common/clouddrive/common/remote/google_direct.json'
BUILD = ADDONS + 'service.kodi.ios.bootstrap/build.json'
LOCKS = {'airplay': 'airplay-ios', 'glassbar': 'glassbar-ios', 'ios-portrait': 'ios-portrait'}


def pins(root=ROOT):
    found = {}
    for name, folder in LOCKS.items():
        lock = json.loads((root / 'migration' / folder / 'source-lock.json').read_text(encoding='utf-8'))
        found[name] = (lock.get('framework_release') or lock['executable_release'])['tag']
    return found


def faults(ipa, number, wanted=None):
    wrong = []
    with zipfile.ZipFile(ipa) as package:
        names = set(package.namelist())

        def read(name):
            try:
                return json.loads(package.read(name))
            except (KeyError, ValueError):
                return None
        client = read(DRIVE) or {}
        if not re.fullmatch(r'[\w.-]+\.apps\.googleusercontent\.com', str(client.get('client_id', ''))) or not client.get('client_secret'):
            wrong.append('Google Drive sign-in is not set up in it')
        built = read(BUILD) or {}
        if built.get('build') != int(number):
            wrong.append('its number is %s, not %s' % (built.get('build'), number))
        inside = {name: part.get('tag') for name, part in built.get('frameworks', {}).items()}
        for name, tag in (wanted or pins()).items():
            if inside.get(name) != tag:
                wrong.append('%s is %s, the pin says %s' % (name, inside.get(name), tag))
        if not any(name.startswith(ADDONS + 'skin.arctic.fuse.3/tablet/') and name.endswith('.xml') for name in names):
            wrong.append('the pages of an iPad held sideways are missing')
        if not any(name.startswith(ADDONS) and name.endswith('/setting_names.json') for name in names):
            wrong.append('the list of skin settings is missing (the cure for the closing at a first start)')
    return wrong


if __name__ == '__main__':
    found = faults(sys.argv[1], sys.argv[2])
    for text in found:
        print('::error::' + text)
    print('%d faults' % len(found) if found else 'Drive, number, parts, sideways pages and the list of settings are in the package')
    sys.exit(1 if found else 0)
