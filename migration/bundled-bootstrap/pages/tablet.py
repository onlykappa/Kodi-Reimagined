"""Is this device a tablet, and how large is its upright page? (Sir, 2026-12-31: tablets come with 1.5; board v1.6/tablet-01-shrink.)

The phone pages are drawn 1080 units wide for a screen 402 points wide. A tablet held upright keeps that scale, so text, posters and touch areas
stay as large as on the phone and the wider page holds more of them. portrait.py asks here once, when it is loaded. Phones, Windows and the
build machine get None and change nothing."""
import os

UNITS = 1080 / 402.0        # page units for one point (iPhone) or one dp (Android)
SMALLEST = 600              # Android's own rule: a screen whose short side has 600 dp or more is a tablet
LARGEST = 1100              # wider than any tablet known: the density was read wrong
USUAL = 820                 # an 11 inch tablet, when the density is not known
SHAPES = (0.65, 0.80)       # short side by long side when only the shape is known: 3:2 and 4:3 yes; phones (to 0.61 above a button bar) and opened foldables no


HOME_LINE = 20             # points an iPad without a home button keeps free at its foot; with its status bar hidden, as ours is, nothing at the top


def size(width, height, points=None, foot=0):
    """(page width, page height) for a tablet with this screen in pixels, else None. points: its short side in points or dp, None when not known.
    foot: points at the lower edge Kodi leaves free; it draws the page into the rest, so the page must have the shape of the rest."""
    try:
        short, long = sorted((int(width), int(height)))
    except (TypeError, ValueError):
        return None
    if short <= 0:
        return None
    if points is None:
        if not SHAPES[0] <= short / float(long) <= SHAPES[1]:
            return None
        points = USUAL
    elif points < SMALLEST:
        return None
    wide = int(round(min(points, LARGEST) * UNITS / 2.0)) * 2
    return wide, int(round(wide * (long / float(short) - foot / float(points))))


def sideways(width, height, foot=0, points=None):
    """(1920, height) of the page for this tablet held sideways: the Windows page with the height of this screen. None for anything but a tablet."""
    if size(width, height, points) is None:
        return None
    short, long = sorted((int(width), int(height)))
    share = foot / float(points) if points else 0      # of the short side: the home line is at the foot whichever way it is held
    return 1920, int(round(1920 * short * (1 - share) / float(long)))


def _android_density():
    """Dots per inch as Android uses them now (a person can change it in the display settings), else None."""
    import subprocess
    for command in (['/system/bin/wm', 'density'], ['/system/bin/getprop', 'ro.sf.lcd_density']):
        try:
            said = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=2).stdout.decode('ascii', 'ignore')
            number = int(said.split()[-1])
        except Exception:
            continue
        if 80 <= number <= 800:
            return number
    return None


def points(short, android, machine):
    """The short side in points or dp: None when it cannot be known, 0 for a device that is surely no tablet."""
    if android:
        density = _android_density()
        return short * 160.0 / density if density else None
    if machine.startswith('iPad'):
        return short / 2.0              # every iPad draws two pixels for a point
    return 0 if machine.startswith('iP') else None      # the phones and the iPod


def foot(short, long, machine):
    """An iPad with a home button is 4:3 and has no home line. The large 4:3 iPads have none of these buttons, but for two old ones, whose page is then 1.5 % too flat."""
    if not machine.startswith('iPad'):
        return 0                        # phones, Android: as before
    return 0 if short / float(long) > 0.74 and short / 2.0 < 1000 else HOME_LINE


def machine():
    """The machine's own name, as iPad14,8. In Apple's simulator that is the Mac's, and the device's stands in this variable, which no real device has."""
    return os.environ.get('SIMULATOR_MODEL_IDENTIFIER') or (os.uname().machine if hasattr(os, 'uname') else '')


def here(held_sideways=False):
    """size() of the device this runs on, or sideways() of it."""
    if os.name == 'nt':
        return None
    try:
        import xbmc
        screen = [int(xbmc.getInfoLabel('System.Screen' + side)) for side in ('Width', 'Height')]
        name = machine()
        known, free = points(min(screen), xbmc.getCondVisibility('System.Platform.Android'), name), foot(min(screen), max(screen), name)
        return sideways(screen[0], screen[1], free, known) if held_sideways else size(screen[0], screen[1], known, free)
    except Exception:
        return None                     # the build machine, or a screen that cannot be read: the phone's page


def across(width, cell, side, gap=0):
    """How many cells of this width stand side by side between the two margins (at least one)."""
    return max(1, int((width - 2 * side + gap) // (cell + gap)))


# --- lists, sheets and cards: a column in the middle ------------------------------------------------------
# A settings row drawn across a whole tablet has its name at one edge and its value at the other. These pages are therefore made once more at the
# column's width, exactly as on a phone, and stand in the middle. Pages full of posters are the other kind: they use the whole width.
COLUMN = 1500
WHOLE = {'Home.xml', 'Custom_1101_Hub.xml', 'Custom_1102_Hub.xml', 'Custom_1103_Hub.xml', 'Custom_1104_Hub.xml', 'Custom_1105_Search.xml', 'MyVideoNav.xml',
         'DialogVideoInfo.xml', 'IOSLibraryFiles.xml', 'IOSGettingReady.xml', 'Startup.xml', 'Font.xml', 'Includes.xml', 'Custom_1198_Dialog_Startup.xml',
         'Custom_1182_Dialog_Topmenu_Overlay.xml', 'IOSLive.xml'}


DONE = '<!-- tablet column -->'      # centred() leaves it: such a page is not made a second time


def is_column(name, text):
    """Our own pages and sheets (they carry the phone's mark) except those of WHOLE and those with the menu bar, which must not jump from page to page."""
    return name not in WHOLE and 'Portrait.NativeTabBar' not in text


def centred(text, width, height, column=COLUMN):
    """A page drawn `column` wide, put in the middle of a page `width` wide. What covered the phone's whole screen (the ground, the dark veil behind a
    sheet, the button that closes it) covers the tablet's whole screen."""
    start, end = text.find('<controls>'), text.rfind('</controls>')
    if start < 0 or end < 0:
        return text
    start += len('<controls>')
    left = (width - column) // 2
    body = text[start:end]
    for high in ('<height>%d</height>' % height, '<height>100%</height>', '<bottom>0</bottom>'):
        for top in ('<left>0</left><top>0</top>', '<top>0</top><left>0</left>'):
            body = body.replace('%s<width>%d</width>%s' % (top, column, high), '<left>-%d</left><top>0</top><width>%d</width>%s' % (left, width, high))
    return '%s%s<control type="group"><left>%d</left><top>0</top><width>%d</width>%s</control>%s' % (text[:start], DONE, left, column, body, text[end:])


def columns(files, narrow, folder, width, height):
    """files with every list page taken from narrow (the same set made COLUMN wide) and centred. Pictures and the sideways folder stay."""
    for path, data in narrow.items():
        name = path.rsplit('/', 1)[-1]
        if not path.startswith(folder + '/') or not name.endswith('.xml') or path not in files:
            continue
        text = data.decode('utf-8') if isinstance(data, bytes) else data
        wide = files[path]
        if is_column(name, text) and DONE not in (wide.decode('utf-8') if isinstance(wide, bytes) else wide):
            files[path] = centred(text, width, height).encode('utf-8')
    return files
