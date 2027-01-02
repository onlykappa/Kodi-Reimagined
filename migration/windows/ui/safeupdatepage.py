"""Windows-only: Check for updates with the setup saved first (IOSSafeUpdate.xml), to the approved boards v1.5/settings-32 (screens 1-4, 6, 7) and settings-33, at twice their size.

NOTHING OPENS IT YET: today's page stays IOSUpdates.xml (updatespage.py). The two share the cards of settings-13 that did not change (checking, up to date, could not check, did not
finish, and the version card with its notes, here lower so that the blue box fits above). safe_update.py (Windows bootstrap) sets the window properties and handles the presses:
  up.state   checking | current | ready | nocheck | failed (updatespage)   saving | fetching | closing | noroom | back | nocopy (here)
  up.title, up.sub, up.done, up.later, and up.name, up.size, up.keep, up.heading, up.notes of the version card
Ids: 9001 back, 9750 the bar, 9741 Cancel, 9711-9712 no room, 9721-9722 went back, 9731-9733 the copy could not be loaded. The last two cards are the whole screen: no Back arrow."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import updatespage as u
import addonshome as home
import linkparts as k
import portrait as p
import reportpage as r

NAME = 'IOSSafeUpdate.xml'
BACK, BAR, CANCEL = 9001, 9750, 9741
SAVING, FETCHING, CLOSING, NOROOM, WENT, NOCOPY = 'saving', 'fetching', 'closing', 'noroom', 'back', 'nocopy'
X, W, TOP = 60, 1800, 152
SKY, AMBER, GREEN, BLUE = r.SKY, 'FFFF9F0A', r.GREEN, r.BLUE
HERO, STEP, BTN_H, GAP = 216, 92, r.BTN_H, 20
SAFE_H, READY_TOP = 140, 330
DISC, CW = 148, 1200
CX = (1920 - CW) // 2
READY_WORDS = ('Your setup is saved first', 'Settings and sign-ins are copied on this PC before anything changes. The copy is never sent anywhere.')
# state: (round tile, its ink, its picture, height of the words, the words, the blue box or None, buttons (id, word, width))
CARDS = {
    CLOSING: ('FF0A3A70', SKY, 'arrows-rotate.png', 80, 'Kodi closes for a moment and opens again by itself. Your saved setup waits in case it is needed.', None, ()),
    NOROOM: ('FF4A3206', AMBER, 'exclamation.png', 80, 'The update was not started, so nothing was changed. Free some space on this PC and try again.', None,
             ((9711, 'Try again', 440), (9712, 'Close', 320))),
    WENT: ('FF4A3206', AMBER, 'arrow-rotate-left.png', 80, 'The new version did not start, so Kodi put your old version and your setup back. Nothing is lost.',
           ('circle-info.png', 'Try again later', k.own('up.later')), ((9721, 'Report a problem', 480), (9722, 'Close', 320))),
    NOCOPY: ('FF4A3206', AMBER, 'arrow-rotate-left.png', 118,
             'The new version did not start, so Kodi went back to your old version. Your saved setup could not be loaded. The copy is still on this PC.',
             ('circle-info.png', 'The copy is kept', 'Kodi never deletes it by itself. Going on without it may mean signing in again.'),
             ((9731, 'Try again', 400), (9732, 'Report a problem', 480), (9733, 'Go on without it', 480))),
}
TITLES = {CLOSING: 'Updating', NOROOM: 'Not enough room to save your setup'}      # the other two have the version in them: up.title
FONTS = r.FONTS + (('wd_su_head', 'Inter-Bold.ttf', '52'),)
PICTURES = {'su_hero.png': r._fade('0D2B4D', W, HERO), 'su_disc.png': k.circle(DISC)}
PICTURES.update({name: r.PICTURES[name] for name in ('rp_r32.png', 'rp_edge32.png', 'rp_r28.png', 'rp_tile32.png', 'rp_tile20.png', 'rp_bar.png', 'rp_dot.png', 'rp_wait.png')})
_v, _text = k._v, k._text
AT = lambda *states: ' | '.join(k._eq('up.state', state) for state in states)


def _group(states, body):
    return '<control type="group">%s%s</control>' % (_v(AT(*states)), body)


def _centred(x, y, w, h, text, font, colour):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align><label>%s</label>'
            '<autoscroll>false</autoscroll></control>' % (x, y, w, h, font, colour, text))


def _safe(x, y, w, icon, title, line):
    """The boards' blue box (.saf)."""
    out = k.box(x, y, w, SAFE_H, 'rp_r32.png', 'FF0F2238', 32) + k.box(x, y, w, SAFE_H, 'rp_edge32.png', '550A84FF', 32)
    out += k._pic(x + 32, y + 24, 68, 68, 'rp_tile20.png', '330A84FF') + p.icon(x + 49, y + 41, 34, icon, SKY)
    return out + _text(x + 126, y + 16, w - 160, 42, '[B]%s[/B]' % title, 'wd_v12_row', k.WHITE) + r._lines(x + 126, y + 60, w - 160, 72, line, 'wd_body', k.PALE)


def _hero(icon, title, line):
    out = k._pic(X, TOP, W, HERO, 'su_hero.png') + k._pic(X + 44, TOP + (HERO - 112) // 2, 112, 112, 'rp_tile32.png', 'FF0A3A70') + p.icon(X + 74, TOP + (HERO - 52) // 2, 52, icon, SKY)
    return out + _text(X + 188, TOP + 38, W - 230, 58, '[B]%s[/B]' % title, 'wd_rp_head', k.WHITE) + _text(X + 188, TOP + 98, W - 230, 40, line, 'wd_body', k.SOFT)


def _bar():
    """One bar for saving and downloading: it stands at the same place in both."""
    return ('<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>16</height><texturebg border="8" colordiffuse="%s">%s</texturebg>'
            '<midtexture border="8" colordiffuse="%s">%s</midtexture>%s</control>'
            % (BAR, X + 188, TOP + 160, W - 230, k.RAISED, p.MEDIA + 'rp_bar.png', BLUE, p.MEDIA + 'rp_bar.png', _v(AT(SAVING, FETCHING))))


def _button(ident, x, y, wide, word, state, first=True, up=0, left=0, right=0):
    """Its own state is on the button too: Kodi must not choose one of a card that is not there."""
    ink = k.BLACK if first else k.WHITE
    return (k.box(x, y, wide, BTN_H, 'rp_r28.png', k.WHITE if first else k.RAISED, 28) + _text(x + 12, y, wide - 24, BTN_H, '[B]%s[/B]' % word, 'wd_v12_row', ink, align='center')
            + k.button(ident, x, y, wide, BTN_H, 28, AT(state), up=up, left=left, right=right))


def _fetching():
    """Screen 3: the download with its three steps, and Cancel."""
    y, out = TOP + HERO + 28, _hero('download.png', k.own('up.title'), k.own('up.sub'))
    out += k.box(X, y, W, 3 * STEP, 'rp_r32.png', k.CARD, 32)
    for n, (title, line) in enumerate((('Your setup is saved', 'done'), ('Downloading', k.own('up.done')), ('Updating', 'next'))):
        top, dot = y + n * STEP, y + n * STEP + (STEP - 44) // 2
        out += p.image(X, top, W, 2, p.MEDIA + 'white.png', k.RAISED) if n else ''
        if n == 0:
            out += k._pic(X + 32, dot, 44, 44, 'rp_dot.png', 'FF12421F') + p.icon(X + 43, dot + 11, 22, 'check.png', GREEN)
        elif n == 1:
            out += p.image(X + 32, dot, 44, 44, p.MEDIA + 'ring.png', SKY, '<animation effect="rotate" start="0" end="-360" center="auto" time="1000" loop="true" condition="true">Conditional</animation>')
        else:
            out += k._pic(X + 32, dot, 44, 44, 'rp_wait.png', 'FF48484A')
        out += _text(X + 100, top, W - 560, STEP, '[B]%s[/B]' % title, 'wd_v12_row', k.WHITE) + _text(X + W - 452, top, 420, STEP, line, 'wd_body', k.GREY, align='right')
    return out + _button(CANCEL, X, y + 3 * STEP + 32, 320, 'Cancel', FETCHING, False, up=BACK)


def _card(state):
    """Screens 4, 6 and 7, and settings-33: the round tile, the title, the words, the blue box, the buttons, all in the middle."""
    tile, ink, icon, words_h, words, safe, buttons = CARDS[state]
    high = DISC + 28 + 68 + 12 + words_h + (28 + SAFE_H if safe else 0) + (36 + BTN_H if buttons else 0)
    y = TOP + (1080 - TOP - 40 - high) // 2
    out = k._pic((1920 - DISC) // 2, y, DISC, DISC, 'su_disc.png', tile) + p.icon((1920 - 68) // 2, y + 40, 68, icon, ink)
    y += DISC + 28
    out += _text(160, y, 1600, 68, '[B]%s[/B]' % TITLES.get(state, k.own('up.title')), 'wd_su_head', k.WHITE, align='center')
    y += 68 + 12
    out += _centred(CX, y, CW, words_h, words, 'wd_v12_text', k.SOFT)
    y += words_h
    if safe:
        out += _safe(CX, y + 28, CW, *safe)
        y += 28 + SAFE_H
    x = (1920 - sum(b[2] for b in buttons) - GAP * (len(buttons) - 1)) // 2
    for n, (ident, word, wide) in enumerate(buttons):
        out += _button(ident, x, y + 36, wide, word, state, not n, up=BACK if state == NOROOM else 0, left=buttons[n - 1][0] if n else 0, right=buttons[n + 1][0] if n + 1 < len(buttons) else 0)
        x += wide + GAP
    return out


def xml():
    alone = AT(WENT, NOCOPY)
    down = ''.join('<ondown condition="%s">%d</ondown>' % (AT(state), ident) for state, ident in (
        ('current', u.CHECK_AGAIN), ('nocheck', u.TRY_AGAIN), ('failed', u.TRY_AGAIN), ('ready', u.UPDATE_NOW), (FETCHING, CANCEL), (NOROOM, 9711)))
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', k.BG) + u.middle_card() + u.ready(READY_TOP, 1080 - READY_TOP - 40)
    body += _group(('ready',), _safe(u.M, TOP + 12, 1920 - 2 * u.M, 'shield-halved.png', *READY_WORDS))
    body += _group((SAVING,), _hero('shield-halved.png', 'Saving your setup', 'Before the update, so nothing can be lost')) + _group((FETCHING,), _fetching()) + _bar()
    body += ''.join(_group((state,), _card(state)) for state in CARDS)
    body += '<control type="group"><visible>![%s]</visible>%s%s</control>' % (
        alone, home.back(down, BACK, '', u.M), p.label(u.M + 108, 36, 1300, 78, '[B]Check for updates[/B]', 'wd_s_title', p.WHITE, 'left'))
    body += _group((WENT, NOCOPY), p.label(u.M, 36, 1300, 78, '[B]Kodi[/B]', 'wd_s_title', p.WHITE, 'left'))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows Check for updates, the setup saved first (boards v1.5 settings-32 and settings-33) -->\n'
            '<window type="dialog"><defaultcontrol always="false">%d</defaultcontrol><zorder>2</zorder><animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (BACK, body))


def install(skin):
    return k.place(skin, {NAME: xml()}, PICTURES, FONTS)
