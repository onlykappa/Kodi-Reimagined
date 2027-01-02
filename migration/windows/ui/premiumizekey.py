"""Windows-only "Premiumize API key" card (IOSPremiumizeKey.xml): the same card as the Subtitles key card (subtitlekey.py), reworded. Owner, 2026-12-22: the key step must look like the Subtitles key page.

A 800-wide centred pop-up over the dimmed page: three plain steps (open the key page, copy the key, paste it) and Open key page, Paste key, Not now. premiumize_key_card.py in the bootstrap add-on
opens it; the line under the steps is the window property PmKey.note.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'IOSPremiumizeKey.xml'
CARD_W, PAD = 800, 48
INNER = CARD_W - 2 * PAD
OPEN, PASTE, LATER = 9841, 9842, 9843
STEPS = (('1', 'Open the key page', 'Sign in on premiumize.me, then open Account.'),
         ('2', 'Copy your API key', 'It is a long line of letters and numbers.'),
         ('3', 'Paste it here', 'Choose Paste key. Ctrl+V works in the box.'))


def _button(ident, y, fill, text, onup, ondown, dark=False):
    ink = 'FF000000' if dark else p.WHITE
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>80</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
            '<onup>%d</onup><ondown>%d</ondown></control>' % (ident, PAD, y, INNER, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, onup, ondown))


def window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')
    body = p.label(PAD, 44, INNER, 52, '[B]Add a Premiumize key[/B]', 'wd_page', p.WHITE, 'left')
    body += p.textbox(PAD, 104, INNER, 70, 'Your Premiumize key lets Kodi stream from and download to your cloud. You do this once.', 'wd_body', p.GREY)
    y = 190
    for n, (num, title, sub) in enumerate(STEPS):
        if n:
            body += p.image(PAD, y - 6, INNER, 2, p.MEDIA + 'white.png', '1FEBEBF5')
        body += p.surface(PAD, y + 8, 44, 44, 'tile84.png', p.SURFACE2, 22) + p.label(PAD, y + 8, 44, 44, '[B]%s[/B]' % num, 'wd_caption', p.WHITE, 'center', '<aligny>center</aligny>')
        body += p.label(PAD + 68, y, INNER - 68, 36, '[B]%s[/B]' % title, 'wd_body', p.WHITE, 'left')
        body += p.label(PAD + 68, y + 36, INNER - 68, 30, sub, 'wd_caption', p.GREY, 'left')
        y += 86
    body += p.label(PAD, y + 6, INNER, 36, '$INFO[Window.Property(PmKey.note)]', 'wd_caption', p.ACCENT, 'left', '<scroll>false</scroll>')
    y += 54
    body += _button(OPEN, y, p.WHITE, 'Open key page', LATER, PASTE, True)
    body += _button(PASTE, y + 96, p.SURFACE2, 'Paste key', OPEN, LATER)
    body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>60</height><label>Not now</label><font>wd_body</font>'
             '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
             '<onup>%d</onup><ondown>%d</ondown></control>' % (LATER, PAD, y + 192, INNER, p.ACCENT, p.WHITE, PASTE, OPEN))
    body += p.label(PAD, y + 258, INNER, 30, 'Your key stays on this PC. It is never written to the log.', 'wd_caption', p.GREY, 'center')
    height = y + 258 + 30 + 36
    card = ('<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop Premiumize key card -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, OPEN, dim, card)


def install(skin):
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
