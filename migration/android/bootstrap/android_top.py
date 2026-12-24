"""Android only: a few settings pages open on their back arrow instead of on their first row, so that the title stays on the screen.

These pages open with the first row of a card selected, before the rows are filled in. Kodi then scrolls until the end of the whole card is in view, and the
title goes off the top: by 100 on Skin Settings, Player and System in runs 51486743403 and 51490182240, more on a shorter phone.
Everything else on the pages stands where the iPhone has it (owner, DEC-AND-010: the back arrows are back, so the pages no longer move up into their row).
android_payload.py puts this file in the bootstrap's library folder and makes portrait.py pass its finished pages through use().
"""
import re

AT_TOP = ('IOSSection', 'IOSProvider', 'IOSProviders', 'IOSLibraryFreeUp')
FIRST = re.compile(rb'(<defaultcontrol[^>]*>)\d+(</defaultcontrol>)')
ARROW, DONE = b'9001', b'<!-- Android: opens on the arrow -->'


def page(data):
    """The page's bytes. Raises when the page is not built as this file knows it."""
    if b'id="%s"' % ARROW not in data:
        raise ValueError('no back arrow')
    data, count = FIRST.subn(rb'\g<1>' + ARROW + rb'\g<2>', data)
    if count != 1:
        raise ValueError('%d first controls' % count)
    return data.replace(b'<window', DONE + b'\n<window', 1)


def missing(folder):
    """The pages in a finished portrait folder that still open further down: the app's build stops on them (android_payload.py)."""
    return [name for name in AT_TOP if DONE not in (folder / (name + '.xml')).read_bytes()]


def use(module):
    build = module['portrait_files']

    def android_files(skin, profile):
        files = build(skin, profile)
        for name in AT_TOP:
            path = module['FOLDER'] + '/%s.xml' % name
            try:
                files[path] = page(files[path])
            except Exception as error:      # the page still works
                try:
                    import xbmc
                    xbmc.log('Kodi Android skin: %s opens further down: %r' % (name, error), xbmc.LOGWARNING)
                except ImportError:
                    pass
        return files
    module['portrait_files'] = android_files
    module['REVISION'] += ' android-top 2'      # raise it when this file changes: phones then draw their pages again
