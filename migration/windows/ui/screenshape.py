"""Windows: the skin declares canvases for 16:10 and 3:2 screens so Kodi stops stretching a 16:9 skin to fit them (owner 2026-12-19: a 2880x1920 laptop stretched everything
about 18.5 % taller, so rings warped and cards lost their shape). The same 1080i folder serves every shape; things placed from the top stay where they are and the extra
height is empty at the bottom. 16:9 is untouched. Ultrawide and other shapes are not declared here."""
import re
from pathlib import Path

NEW = (('16:10', 1920, 1200), ('3:2', 1920, 1280))
ANCHOR = '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />'


def install(skin):
    path = Path(skin) / 'addon.xml'
    with open(path, encoding='utf-8', newline='') as handle:
        text = handle.read()
    if 'aspect="3:2"' in text:
        return []
    if text.count(ANCHOR) != 1:
        raise ValueError('The skin addon.xml has no single 16:9 canvas to extend')
    nl = '\r\n' if '\r\n' in text else '\n'
    extra = ''.join('%s        <res aspect="%s" default="false" folder="1080i" width="%d" height="%d" />' % (nl, a, w, h) for a, w, h in NEW)
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text.replace(ANCHOR, ANCHOR + extra))
    return ['addon.xml']


# Slice 1 of "fill the extra height" (owner 2026-12-19): a full-canvas picture (a page background, a dim) is drawn 1080 tall, so on a taller canvas a black band is left at the bottom.
# Pinning its bottom edge to the canvas instead of giving it a height makes it cover whatever height Kodi gives the window; on 16:9 that is 1080, so nothing changes there.
FULL_IMAGE = re.compile(r'(<control type="image"[^>]*>\s*)<left>0</left>(\s*)<top>0</top>(\s*)<width>1920</width>\s*<height>1080</height>')


def fill_height(skin):
    """Pin every full-canvas image's bottom to the canvas. Returns the changed file names; a second run changes nothing."""
    changed = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        with open(path, encoding='utf-8', newline='') as handle:
            text = handle.read()
        new = FULL_IMAGE.sub(r'\1<left>0</left>\2<top>0</top>\3<width>1920</width><bottom>0</bottom>', text)
        if new != text:
            with open(path, 'w', encoding='utf-8', newline='') as handle:
                handle.write(new)
            changed.append(path.name)
    return changed
