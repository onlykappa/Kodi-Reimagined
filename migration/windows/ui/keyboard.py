"""Windows-only text entry: no on-screen keys (owner, 2026-12-11: "the over-screen keyboard has to go; use the native PC keyboard everywhere").

Kodi's own keyboard dialog already takes typing from the physical keyboard (letters, Backspace, Enter, Esc), so the dialog only has to stop drawing the QWERTY
keys. This replaces DialogKeyboard.xml with one compact card: the heading Kodi gives it, the text box (control 312, a real `edit` control, so Kodi fills in
the typed text, the hidden dots of a password and the cursor), a hint line, and Cancel / Done. Control ids are Kodi's own for this dialog: 311 heading, 312 text
box, 300 Done, 301 Cancel. Done has the focus at the start, so Enter confirms and Esc cancels; a mouse user has the two buttons.

The text boxes of the Search page (Fuse's Includes_Search.xml, control 3000) and of Settings search (IOSSettingsSearch.xml, 9161) get a heading: without one Kodi
shows its fallback "Enter the new label" (PC test pass, 2026-12-11).
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'DialogKeyboard.xml'
BACKUP = 'windows-original-DialogKeyboard.xml'
HEADING, EDIT, DONE, CANCEL = 311, 312, 300, 301      # Kodi's control ids for the keyboard dialog
CARD_W, CARD_H, PAD = 1100, 420, 48
INNER = CARD_W - 2 * PAD
BUTTON_W = 300
SEARCH_EDITS = (('Includes_Search.xml', '3000', 'Search'), ('IOSSettingsSearch.xml', '9161', 'Search settings'))
HINT = 'Type, then press Enter. Esc cancels.'


def _button(ident, x, y, fill, text, ink, onleft, onright, onup, ondown=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
            '<onleft>%s</onleft><onright>%s</onright><onup>%d</onup>%s</control>'
            % (ident, x, y, BUTTON_W, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, onleft, onright, onup, ondown))


def window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', 'B3000000')
    heading = ('<control type="label" id="%d"><left>%d</left><top>40</top><width>%d</width><height>56</height><font>wd_page</font><textcolor>%s</textcolor>'
               '<align>left</align><aligny>center</aligny><label></label></control>' % (HEADING, PAD, INNER, p.WHITE))
    field = p.surface(PAD, 120, INNER, 96, 'pill_96.png', p.SURFACE, 48)      # a pill: its ends are as round as the box is high
    # The edit control draws the typed text (label2) and the cursor itself; the grey box above is its background.
    edit = ('<control type="edit" id="%d"><left>%d</left><top>120</top><width>%d</width><height>96</height><font>wd_body</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>0</textoffsetx><texturefocus /><texturenofocus />'
            '<ondown>%d</ondown></control>' % (EDIT, PAD + 28, INNER - 56, p.WHITE, p.WHITE, DONE))
    hint = p.label(PAD + 28, 232, INNER - 56, 40, HINT, 'wd_caption', p.GREY, 'left', '')     # its own line, above the buttons, as wide as the box
    y = CARD_H - PAD - 72
    cancel = _button(CANCEL, PAD + INNER - 2 * BUTTON_W - 16, y, p.SURFACE2, 'Cancel', p.WHITE, CANCEL, DONE, EDIT)
    done = _button(DONE, PAD + INNER - BUTTON_W, y, p.WHITE, 'Done', 'FF000000', CANCEL, DONE, EDIT)
    card = ('<control type="group"><centerleft>50%%</centerleft><centertop>45%%</centertop><width>%d</width><height>%d</height>%s%s%s%s%s%s%s</control>'
            % (CARD_W, CARD_H, p.surface(0, 0, CARD_W, CARD_H, 'group.png', p.SURFACE2, 72), heading, field, edit, hint, cancel, done))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop text entry (no on-screen keys) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="140">WindowOpen</animation><animation effect="fade" start="100" end="0" time="100">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, DONE, dim, card)


def _add_heading(path, ident, text):
    """Give the edit control `ident` in `path` a heading, when the file has the control and it has none. True when the file changed."""
    if not path.is_file():
        return False
    tree = ET.parse(path)
    changed = False
    for control in tree.getroot().iter('control'):
        if control.get('type') == 'edit' and control.get('id') == ident and control.find('heading') is None:
            ET.SubElement(control, 'heading').text = text
            changed = True
    if changed:
        tree.write(path, encoding='utf-8', xml_declaration=True)
    return changed


def install(skin):
    folder = Path(skin) / '1080i'
    done = []
    target = folder / FILE
    backup = Path(skin) / BACKUP
    if target.is_file() and not backup.exists():
        backup.write_bytes(target.read_bytes())
    text = window()
    if not target.is_file() or target.read_text(encoding='utf-8') != text:
        target.write_text(text, encoding='utf-8')
        done.append(FILE)
    for name, ident, heading in SEARCH_EDITS:
        if _add_heading(folder / name, ident, heading):
            done.append(name)
    return done
