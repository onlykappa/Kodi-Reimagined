"""Android only: pages where the top row held nothing but the back arrow start higher, so no empty strip is left (owner, DEC-AND-006).

The arrow is gone on Android (DEC-AND-003). Pages that have a button or a title in that row (Live, Sports, Accounts...) stay as they are.
The large title goes where the arrow was; everything under it moves by the same amount, and lists reach the bottom edge as before.
android_payload.py puts this file in the bootstrap's library folder and makes portrait.py pass its finished pages through use().
"""
import re
import xml.etree.ElementTree as ET

ROW = (36, 154)         # the arrow's row on the pages; a control inside it stays there
LOW = 1500              # further down things hang from the bottom of the screen (the Favourites picker's Skip button)
MOVED = '<!-- Android: moved up %d -->\n'

# How far: the large title's middle comes to about 90, the height of the Library tab's title and of the arrow before.
UP = {'IOSAirPlayCheck': 125, 'IOSDownloadProblems': 115, 'IOSHistory': 125, 'IOSHowSteps': 175, 'IOSLibraryFiles': 115, 'IOSLibraryFreeUp': 115,
      'IOSProvider': 160, 'IOSProviders': 165, 'IOSQueue': 125, 'IOSSection': 175, 'IOSSettingsCategory': 170, 'IOSSkinList': 170,
      'IOSSportsLive': 125, 'IOSTransfers': 125, 'IOSUpscale': 115, 'IOSUpscaleShow': 115, 'IOSFavManage': 115, 'IOSFavPick': 115,
      'IOSFavourites': 175, 'Settings': 180, 'MyVideoNav': 145}
# These open with the first row of a card selected, before the rows are filled in. Kodi then scrolls until the end of the whole card is in view, and
# the title goes off the top: by 100 on Skin Settings, Player and System in runs 51486743403 and 51490182240, more on a shorter phone. They open on
# the arrow instead, which stands beside the screen, as most pages do.
AT_TOP = ('IOSSection', 'IOSProvider', 'IOSProviders', 'IOSLibraryFreeUp')
# The name of the page the arrow led to, written beside it: it goes with the arrow.
BESIDE = ('$INFO[Window().Property(parent)]', '$INFO[Window().Property(back)]')


def _number(control, tag):
    text = (control.findtext(tag) or '').strip()
    return int(text) if re.fullmatch(r'-?\d+', text) else None


def _up(control, by):
    """One control of the page, and the ones in a group that only holds them together."""
    top, height = _number(control, 'top'), _number(control, 'height')
    if top is None:
        if control.get('type') == 'group' and height is None:
            for child in control.findall('control'):
                _up(child, by)
        return
    if top == 0 and (height or 0) > LOW or top >= LOW or ROW[0] <= top and top + (height or LOW) <= ROW[1]:
        return          # the page's background; the bottom of the page; the arrow's own row
    control.find('top').text = str(top - by)
    if height and top + height > LOW + by:
        control.find('height').text = str(height + by)


def _controls(root):
    return root.find('controls').findall('control')


def _is(control, words):
    return any(words in (node.text or '') for node in control.iter('label')) or any(words in (node.text or '') for node in control.iter('visible'))


def page(name, data):
    """The page's bytes, moved up. Raises when the page is not built as this file knows it."""
    text = data.decode('utf-8')
    head, by = text[:text.index('<window')], UP[name]
    root = ET.fromstring(text[len(head):])
    controls = _controls(root)
    if name in AT_TOP:
        root.find('defaultcontrol').text = '9001'
    if name == 'Settings':          # its home only: the pages behind it have their name in the arrow's row
        home = 'String.IsEmpty(Window(10004).Property(Settings.Page))'
        chosen = [c for c in controls if c.findtext('visible') == home]
        if [c.get('type') for c in chosen] != ['grouplist', 'group']:
            raise ValueError('the Settings home is built differently')
        for control in chosen:
            _up(control, by)
    elif name == 'IOSFavourites':   # Edit stands in the row as soon as there is a favourite: only the empty page moves
        empty = 'String.IsEmpty(Window().Property(fav.1.title)) + String.IsEmpty(Window().Property(editing))'
        chosen = [c for c in controls if (_number(c, 'height') or 0) <= LOW and not ROW[0] <= (_number(c, 'top') or 0) <= ROW[1]]
        if len(chosen) != 3:
            raise ValueError('Favourites is built differently')
        for control in chosen:
            slide = ET.SubElement(control, 'animation', effect='slide', start='0,0', end='0,%d' % -by, time='0', condition=empty)
            slide.text = 'Conditional'
    elif name == 'MyVideoNav':      # the poster grid ("See all"); show pages have no strip
        grid = 'Container.Content(movies) | Container.Content(tvshows)'
        chosen = [c for c in controls if (c.findtext('visible') or '').startswith(grid[:40]) and c.get('type') in ('label', 'panel')]
        beside = [c for c in controls if c.get('type') == 'label' and _number(c, 'left') == 190]
        if [c.get('type') for c in chosen] != ['label', 'panel'] or len(beside) != 1:
            raise ValueError('the poster grid is built differently')
        for control in chosen:
            _up(control, by)
        root.find('controls').remove(chosen[0])
        root.find('controls').append(chosen[0])          # over the dark edge at the top of the screen, which would dim it
        beside[0].find('left').text = '54'
        beside[0].find('width').text = str(_number(beside[0], 'width') + 136)
    else:
        for control in controls:
            if control.get('type') == 'label' and control.findtext('label') in BESIDE:
                root.find('controls').remove(control)
            else:
                _up(control, by)
    return (head + MOVED % by + ET.tostring(root, encoding='unicode') + '\n').encode('utf-8')


def missing(folder):
    """The pages in a finished portrait folder that were not moved: the app's build stops on them (android_payload.py)."""
    return [name for name in sorted(UP) if MOVED % UP[name] not in (folder / (name + '.xml')).read_text(encoding='utf-8')]


def use(module):
    build = module['portrait_files']

    def android_files(skin, profile):
        files = build(skin, profile)
        for name in UP:
            path = module['FOLDER'] + '/%s.xml' % name
            try:
                files[path] = page(name, files[path])
            except Exception as error:      # the page still works, with the empty strip
                try:
                    import xbmc
                    xbmc.log('Kodi Android skin: %s not moved up: %r' % (name, error), xbmc.LOGWARNING)
                except ImportError:
                    pass
        return files
    module['portrait_files'] = android_files
    module['REVISION'] += ' android-top 1'      # raise it when this file changes: phones then draw their pages again
