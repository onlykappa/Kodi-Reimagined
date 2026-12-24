"""A new profile on a TV. On a PC the app starts with its settings folder (portable_data) already in place; Android gives an app an empty one, so the first
start fills it here: the ready-made first rows and the skin's own settings. Nothing a person already has is replaced, and it is done once."""
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

SKIN = 'skin.arctic.fuse.3'
DONE = 'addon_data/service.kodi.windows.bootstrap/tv_profile.json'


def commands(path):
    """The skin's settings as the commands that set them, as Kodi already runs with its own by now."""
    out = []
    for node in ET.parse(str(path)).getroot().findall('setting'):
        name, value = node.get('id'), node.text or ''
        if node.get('type') == 'bool':
            if value == 'true':
                out.append('Skin.SetBool(%s)' % name)
        elif value:
            out.append('Skin.SetString(%s,"%s")' % (name, value.replace('\\', '\\\\').replace('"', '\\"')))
    return out


def seed(root, profile, run, log):
    ready, profile = Path(root) / 'portable_data/userdata', Path(profile)
    marker = profile / DONE
    if marker.exists() or not ready.is_dir() or os.path.realpath(str(ready)) == os.path.realpath(str(profile)):
        return False
    count = 0
    settings = ready / 'addon_data' / SKIN / 'settings.xml'
    for source in sorted((ready / 'addon_data').rglob('*')):
        target = profile / source.relative_to(ready)
        if source.is_file() and source != settings and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(source), str(target))        # not copy2: Android refuses to set times and labels on its shared storage
            count += 1
    todo = commands(settings) if settings.is_file() else []
    for command in todo:
        run(command)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({'schema': 1, 'files': count, 'settings': len(todo)}), encoding='utf-8')
    log('Kodi TV: new profile filled (%d files, %d skin settings)' % (count, len(todo)))
    return True
