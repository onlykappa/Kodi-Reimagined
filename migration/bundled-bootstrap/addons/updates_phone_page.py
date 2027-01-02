"""portrait/IOSPhoneUpdates.xml: Check for updates on a phone (board v1.5/mobile-09, iPhone screens, approved by Sir 2026-12-28): the Windows cards at phone size,
and the last step, because the person installs the file. updates.show_page fills the window's properties (up.*) and handles the presses."""
from reimagined_words import t

WINDOW = 'IOSPhoneUpdates.xml'
BACK = 9001
CHECK_AGAIN, CLOSE, DOWNLOAD, LATER, CANCEL, TRY_AGAIN, DONE, BAR, NOTES = 9611, 9612, 9613, 9614, 9615, 9616, 9617, 9620, 9630
CARD, BLUE, GREEN, RED, GREY_FILL = 'FF1C1C1E', 'FF0A84FF', 'FF30D158', 'FFFF453A', 'FF2C2C2E'
CX, CW, PAD = 54, 972, 48
BW, BH, GAP = CW - 2 * PAD, 112, 24
TILE = 144


def _is(*states):
    return '[%s]' % ' | '.join('String.IsEqual(Window().Property(up.state),%s)' % s for s in states)


def _see(condition):
    return '<visible>%s</visible>' % condition


def _prop(key):
    return '$INFO[Window().Property(up.%s)]' % key


def _card(p, y, h, visible=''):
    return p.image(CX, y, CW, h, p.MEDIA + 'card43.png', CARD, _see(visible) if visible else '', border=43)


def _pill(p, ident, y, words, fill, visible):
    look = 'border="48" colordiffuse="%s">%spill_96.png' % (fill, p.MEDIA)
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>p_foot_b</font>'
            '<textcolor>FFFFFFFF</textcolor><focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus %s</texturefocus><texturenofocus %s</texturenofocus>%s</control>' % (ident, CX + PAD, y, BW, BH, words, look, look, _see(visible)))


def _head(p, y):
    """The round tile, the title and the line under it, from the card's top."""
    out, x = '', CX + (CW - TILE) // 2
    for states, fill, glyph in ((('current', 'done'), GREEN, 'check.png'), (('ready', 'downloading'), BLUE, 'download.png'),
                                (('nocheck', 'failed'), RED, 'triangle-exclamation.png'), (('checking',), GREY_FILL, 'arrows-rotate.png')):
        out += p.image(x, y + PAD, TILE, TILE, p.MEDIA + 'circle72.png', fill, _see(_is(*states)))
        out += p.icon(x + 40, y + PAD + 40, 64, glyph, p.WHITE, _see(_is(*states)))
    out += p.label(CX + 20, y + PAD + TILE + 28, CW - 40, 70, _prop('title'), 'p_h2', p.WHITE, 'center')
    return out + p.label(CX + 20, y + PAD + TILE + 100, CW - 40, 52, _prop('sub'), 'p_cap', p.GREY, 'center')


HEAD = PAD + TILE + 28 + 70 + 52 + 36      # where the buttons (or the bar) start, from the card's top


def _plain(p):
    """Screens 1, 5 and 6: one card with two buttons."""
    h = HEAD + 2 * BH + GAP + PAD
    y = (p.HEIGHT - h) // 2
    both = _is('current', 'nocheck', 'failed')
    out = _card(p, y, h, _is('checking', 'current', 'nocheck', 'failed'))
    out += '<control type="group">%s%s</control>' % (_see(_is('checking', 'current', 'nocheck', 'failed')), _head(p, y))
    out += _pill(p, CHECK_AGAIN, y + HEAD, t('Check again'), BLUE, _is('current'))
    out += _pill(p, TRY_AGAIN, y + HEAD, t('Try again'), BLUE, _is('nocheck', 'failed'))
    return out + _pill(p, CLOSE, y + HEAD + BH + GAP, t('Close'), GREY_FILL, both)


def _downloading(p):
    h = HEAD + 70 + BH + PAD
    y = (p.HEIGHT - h) // 2
    see = _see(_is('downloading'))
    bar = ('<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>16</height><texturebg colordiffuse="%s">%swhite.png</texturebg>'
           '<midtexture colordiffuse="%s">%swhite.png</midtexture>%s</control>' % (BAR, CX + PAD, y + HEAD, BW, GREY_FILL, p.MEDIA, BLUE, p.MEDIA, see))
    return (_card(p, y, h, _is('downloading')) + '<control type="group">%s%s</control>' % (see, _head(p, y)) + bar +
            p.label(CX + PAD, y + HEAD + 22, BW, 46, _prop('done'), 'p_cap', p.GREY, 'center', see) +
            _pill(p, CANCEL, y + HEAD + 70, t('Cancel'), BLUE, _is('downloading')))


def _ready(p):
    """Screen 2: the version card with Download and Later, and the notes under it, which scroll with a swipe."""
    y = 250
    h = HEAD + 2 * BH + GAP + PAD
    see = _see(_is('ready'))
    top = y + h + 28
    bottom = p.SHORT - 80
    out = _card(p, y, h, _is('ready')) + '<control type="group">%s%s</control>' % (see, _head(p, y))
    out += _pill(p, DOWNLOAD, y + HEAD, t('Download'), BLUE, _is('ready')) + _pill(p, LATER, y + HEAD + BH + GAP, t('Later'), GREY_FILL, _is('ready'))
    out += _card(p, top, bottom - top, _is('ready'))
    out += p.label(CX + PAD, top + 30, BW, 60, _prop('heading'), 'p_foot_b', p.WHITE, 'left', see)
    return out + ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>%s'
                  '<control type="textbox"><width>%d</width><height max="20000">auto</height><font>p_cap</font><textcolor>FFC7C7CC</textcolor>'
                  '<label>%s</label></control></control>' % (NOTES, CX + PAD, top + 108, BW, bottom - top - 138, see, BW, _prop('notes')))


def _last_step(p):
    """Screen 4 (iPhone only): the file is saved; the three things the person does."""
    steps = ((t('Open SideStore or AltStore'), t('The app you installed Kodi with')), (t('Tap +'), t('Top corner')),
             (t('Pick the Kodi file'), 'Files \u203a On My iPhone \u203a Kodi \u203a Kodi Updates'))
    row = 150
    h = HEAD + len(steps) * row + BH + PAD + 16
    y = (p.HEIGHT - h) // 2
    see = _see(_is('done'))
    out = _card(p, y, h, _is('done')) + '<control type="group">%s%s</control>' % (see, _head(p, y))
    for n, (words, under) in enumerate(steps):
        top = y + HEAD + n * row
        out += p.image(CX + PAD, top + 22, 72, 72, p.MEDIA + 'circle72.png', GREY_FILL, see)
        # never a bare number as a label: Kodi reads it as the number of one of its own words (1 was "Pictures")
        out += p.label(CX + PAD, top + 22, 72, 72, '[B]%d[/B]' % (n + 1), 'p_foot_b', p.WHITE, 'center', see)
        out += p.label(CX + PAD + 100, top + 8, BW - 100, 56, words, 'p_foot_b', p.WHITE, 'left', see)
        out += p.label(CX + PAD + 100, top + 64, BW - 100, 50, under, 'p_cap', p.GREY, 'left', see)
    return out + _pill(p, DONE, y + HEAD + len(steps) * row + 16, t('Done'), BLUE, _is('done'))


def page(p):
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', p.BG)
    body += p.label(190, 110, p.WIDTH - 220, 108, t('Check for updates'), 'p_h2', p.WHITE)
    body += _plain(p) + _ready(p) + _downloading(p) + _last_step(p) + p.nav_button(BACK, 30, 110, 'chevron-left.png', [])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: Check for updates on a phone (board v1.5/mobile-09) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>2</zorder>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n' % (BACK, body))
