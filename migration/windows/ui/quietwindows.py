"""Windows-only (Version 1.1): Kodi's own PVR windows and Arctic Fuse's old Options side bar can never open.

PC 2026-12-22, owner's screenshot: the stock "No PVR add-on enabled" box over Home, and the old Options side bar (date card, Settings, F, Favourites, File manager, Switch
user, Quit) on the right. This app has no PVR add-on (Live is its own page), and Settings, Exit, Favourites, Switch user and the file manager have their own places in the app.

Openers found in the skin: Fuse's window 1170 (Custom_1170_Dialog_Options.xml) is opened by ActivateWindow(1170) in the hubs' invisible top-left button, by the context menu's
"Home menu" row (label 33061) and by DialogButtonMenu.xml (Kodi's "Menu" action, the M key). Kodi's own PVR windows are opened by the skin's tvchannels / tvguide / tvrecordings /
tvtimers / tvsearch / radio* actions and by Kodi's keys (see keymaps/desktop.xml, which turns those keys off). Here:
  - the two windows 1170 and DialogButtonMenu close themselves the moment they load (whatever still tries to open them shows nothing);
  - no skin file opens window 1170 or a PVR window any more (the call becomes Dialog.Close(1170), which does nothing when it is not open);
  - the context menu's "Home menu" row is removed.
The phone skin does not go through this module (its window 1170 is the More menu, built by portrait.py).
Compatible with Kodi's embedded Python 3.8.
"""
from pathlib import Path
import re

STUB = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows: this window never shows (Version 1.1) -->\n<window type="dialog"><onload>Close</onload><controls/></window>\n'
STUBBED = ('Custom_1170_Dialog_Options.xml', 'DialogButtonMenu.xml')
NOTHING = 'Dialog.Close(1170)'
OPENERS = re.compile(r'(?:ActivateWindow|ReplaceWindow)\(\s*(?:1170|tv(?:channels|guide|recordings|timers|timerrules|search)|radio(?:channels|guide|recordings|timers|timerrules|search)'
                     r'|pvrguidecontrols|pvrchannelguide|pvrosdchannels|pvrosdguide)\b[^)<]*\)', re.I)
MENU_ROW = re.compile(r'<item>(?:(?!</item>).)*?ActivateWindow\(1170\)(?:(?!</item>).)*?</item>\s*', re.S)


def clean(text):
    """One skin file with no way left to open window 1170 or a PVR window."""
    text = MENU_ROW.sub('', text)
    return OPENERS.sub(NOTHING, text)


def install(skin):
    changed = []
    folder = Path(skin) / '1080i'
    for name in STUBBED:
        target = folder / name
        if target.is_file() and target.read_text(encoding='utf-8') != STUB:
            target.write_text(STUB, encoding='utf-8')
            changed.append(name)
    for target in sorted(folder.glob('*.xml')):
        if target.name in STUBBED:
            continue
        text = target.read_text(encoding='utf-8')
        out = clean(text)
        if out != text:
            target.write_text(out, encoding='utf-8')
            changed.append(target.name)
    return changed
