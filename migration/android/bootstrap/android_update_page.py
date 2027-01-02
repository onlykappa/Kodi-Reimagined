"""portrait/AndroidUpdates.xml: the Android screens of board v1.5/mobile-09 (A to D), with the phone's cards from updates_phone_page.py.
android_updates.show_page fills the window's properties (up.*) and handles the presses. Added by scripts/android_payload.py."""
import android_updates as au
import updates_phone_page as phone
from reimagined_words import t

WINDOW = au.PAGE


def _tile(p, y, state):
    """The blue arrow of screens B and C, each at its own card's height; updates_phone_page draws the other states' tiles."""
    see = phone._see(state)
    x = phone.CX + (phone.CW - phone.TILE) // 2
    return p.image(x, y + phone.PAD, phone.TILE, phone.TILE, p.MEDIA + 'circle72.png', phone.BLUE, see) + p.icon(x + 40, y + phone.PAD + 40, 64, 'download.png', p.WHITE, see)


def _buttons(p, state, title_rows):
    """One card with the round tile, the two lines and the given buttons: (id, words, fill, state)."""
    h = phone.HEAD + len(title_rows) * phone.BH + max(len(title_rows) - 1, 0) * phone.GAP + phone.PAD
    y = (p.HEIGHT - h) // 2
    see = phone._see(state)
    out = phone._card(p, y, h, state) + '<control type="group">%s%s</control>' % (see, phone._head(p, y))
    if 'updating' in state or 'permission' in state:
        out += _tile(p, y, state)
    for n, (ident, words, fill, shown) in enumerate(title_rows):
        out += phone._pill(p, ident, y + phone.HEAD + n * (phone.BH + phone.GAP), words, fill, shown)
    return out


def _plain(p):
    """Up to date, could not check, did not finish, and C (updating, which has no button)."""
    both = phone._is('current', 'nocheck', 'failed')
    out = _buttons(p, phone._is('checking', 'current', 'nocheck', 'failed'),
                   [(au.CHECK_AGAIN, t('Check again'), phone.BLUE, phone._is('current')), (au.CLOSE, t('Close'), phone.GREY_FILL, both)])
    out += phone._pill(p, au.TRY_AGAIN, (p.HEIGHT - (phone.HEAD + 2 * phone.BH + phone.GAP + phone.PAD)) // 2 + phone.HEAD, t('Try again'), phone.BLUE,
                       phone._is('nocheck', 'failed'))
    return out + _buttons(p, phone._is('updating'), [])


def _ready(p):
    """A: the version card with Update now and Later, and the notes under it."""
    y = 250
    h = phone.HEAD + 2 * phone.BH + phone.GAP + phone.PAD
    see = phone._see(phone._is('ready'))
    top = y + h + 28
    bottom = p.HEIGHT - 80
    x, width = phone.CX + phone.PAD, phone.BW
    out = phone._card(p, y, h, phone._is('ready')) + '<control type="group">%s%s</control>' % (see, phone._head(p, y))
    out += phone._pill(p, au.UPDATE_NOW, y + phone.HEAD, t('Update now'), phone.BLUE, phone._is('ready'))
    out += phone._pill(p, au.LATER, y + phone.HEAD + phone.BH + phone.GAP, t('Later'), phone.GREY_FILL, phone._is('ready'))
    out += phone._card(p, top, bottom - top, phone._is('ready'))
    out += p.label(x, top + 30, width, 60, phone._prop('heading'), 'p_foot_b', p.WHITE, 'left', see)
    return out + ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>%s'
                  '<control type="textbox"><width>%d</width><height max="20000">auto</height><font>p_cap</font><textcolor>FFC7C7CC</textcolor>'
                  '<label>%s</label></control></control>' % (au.NOTES, x, top + 108, width, bottom - top - 138, see, width, phone._prop('notes')))


def _permission(p):
    """B: the first time only."""
    shown = phone._is('permission')
    return _buttons(p, shown, [(au.ALLOW, t('Open Android settings'), phone.BLUE, shown), (au.LATER_ALLOW, t('Later'), phone.GREY_FILL, shown)])


def _last_step(p):
    """D: the file is saved and Android wants a yes."""
    steps = ((t('Tap Install'), t('Saved in My Files \u203a Downloads \u203a Kodi Updates')), (t('Say yes if Android asks'), t('It may ask you to allow installs from Kodi')),
             (t('Tap Update'), t('On Android\u2019s own screen')))
    row = 150
    h = phone.HEAD + len(steps) * row + 2 * phone.BH + phone.GAP + phone.PAD + 16
    y = (p.HEIGHT - h) // 2
    see = phone._see(phone._is('done'))
    x = phone.CX + phone.PAD
    out = phone._card(p, y, h, phone._is('done')) + '<control type="group">%s%s</control>' % (see, phone._head(p, y))
    for n, (words, under) in enumerate(steps):
        top = y + phone.HEAD + n * row
        out += p.image(x, top + 22, 72, 72, p.MEDIA + 'circle72.png', phone.GREY_FILL, see)
        out += p.label(x, top + 22, 72, 72, str(n + 1), 'p_foot_b', p.WHITE, 'center', see)
        out += p.label(x + 100, top + 8, phone.BW - 100, 56, words, 'p_foot_b', p.WHITE, 'left', see)
        out += p.label(x + 100, top + 64, phone.BW - 100, 50, under, 'p_cap', p.GREY, 'left', see)
    buttons = y + phone.HEAD + len(steps) * row + 16
    out += phone._pill(p, au.INSTALL, buttons, t('Install'), phone.BLUE, phone._is('done'))
    return out + phone._pill(p, au.LATER_DONE, buttons + phone.BH + phone.GAP, t('Later'), phone.GREY_FILL, phone._is('done'))


def page(p):
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', p.BG)
    body += p.label(190, 110, p.WIDTH - 220, 108, t('Check for updates'), 'p_h2', p.WHITE)
    body += _plain(p) + _ready(p) + phone._downloading(p) + _permission(p) + _last_step(p) + p.nav_button(au.BACK, 30, 110, 'chevron-left.png', [])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: Check for updates on Android (board v1.5/mobile-09, A to D) -->\n'
            '<window type="dialog"><defaultcontrol always="true">9001</defaultcontrol><zorder>2</zorder>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n' % body)
