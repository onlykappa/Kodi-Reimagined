"""Puts everything a tablet held sideways needs into a phone package, as the last step on its skin: the pages (tablet_pages.py), the add-on with their words and commands
(tablet_addon.py), and the two lists Kodi and the first start go by.
The screen shape is not written here: each tablet writes its own into the skin's addon.xml (portrait.add_resolutions), and a phone writes none.

    python scripts/tablet_package.py --base <package>          (the folder with `addons` and `system` in it)

Kodi's own library must know the folder `tablet` (migration/android/kodi/patch_source.py)."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import shared_files
sys.path.append(str(shared_files.LIB))      # bootstrap.py in Android's copy asks for a file beside it
import skin_extras
import skin_setting_names
import tablet_addon
import tablet_pages

SKIN = 'skin.arctic.fuse.3'
SEED = 'addons/service.kodi.ios.bootstrap/seed/seed-manifest.json'


def listed(path):
    """Kodi turns on by itself what its own list names without `optional`."""
    tree = ET.parse(path)
    if tablet_addon.NAME in {node.text for node in tree.getroot()}:
        raise ValueError('%s is in the list already' % tablet_addon.NAME)
    ET.SubElement(tree.getroot(), 'addon').text = tablet_addon.NAME
    ET.indent(tree.getroot())
    tree.write(path, encoding='utf-8', xml_declaration=True)


def digest(folder):
    """As the first start reckons it (bootstrap.stage_skins): it copies the skin only when this is the number in its list."""
    spec = importlib.util.spec_from_file_location('tablet_bootstrap', shared_files.LIB / 'bootstrap.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.tree_digest(folder)


def seal(base, own_files):
    path = base / SEED
    seed = json.loads(path.read_text(encoding='utf-8'))
    own, = [row for row in seed['mutable_skins'] if row['id'] == SKIN]
    own['own_files'] = own_files        # an app that updates keeps its skin: skin_extras.py brings it these
    own['tree_sha256'] = digest(base / 'addons' / SKIN)
    path.write_text(json.dumps(seed, indent=2) + '\n', encoding='utf-8', newline='\n')


def add(base, pages=tablet_pages.make):
    base = Path(base).resolve()
    skin = base / 'addons' / SKIN
    made, pictures, clashes = pages(skin)
    scripts = tablet_addon.make(base / 'addons')
    listed(base / 'system/addon-manifest.xml')
    skin_setting_names.again(base / 'addons')       # these pages and scripts ask for settings of their own
    names = [name for name in ['tablet/' + page for page in made] + list(pictures) if (skin / name).is_file()]      # leave_out took some pages away again
    seal(base, skin_extras.write_list(skin, names))         # last: nothing may change the skin after it
    return {'pages': len(made), 'pictures': len(pictures), 'left as on the phone': clashes, 'add-on files': len(scripts)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--base', type=Path, required=True)
    print(json.dumps(add(parser.parse_args().base)))
