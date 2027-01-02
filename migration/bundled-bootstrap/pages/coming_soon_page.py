"""portrait/IOSComingSoon.xml: the phone's "Coming soon" page (board v1.5/mobile-11, screen 3; like Games and Profiles on Windows), for P2P and AI Upscale.
coming_soon.py sets soon.name (the page's title) and soon.line."""
from reimagined_words import t

WINDOW = 'IOSComingSoon.xml'
BACK, PILL = 9001, 9611


def page(p):
    w, x = p.WIDTH - 2 * p.SIDE, p.SIDE
    y = 760
    look = 'border="48" colordiffuse="FF2C2C2E">%spill_96.png' % p.MEDIA
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', p.BG)
    body += p.label(190, 110, p.WIDTH - 220, 108, '$INFO[Window().Property(soon.name)]', 'p_h2', p.WHITE)
    body += p.label(x, y, w, 90, t('Coming soon'), 'p_h2', p.WHITE, 'center')
    body += p.label(x, y + 110, w, 60, '$INFO[Window().Property(soon.line)]', 'p_cap', p.GREY, 'center')
    body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>420</width><height>112</height><label>%s</label><font>p_foot_b</font>'
             '<textcolor>FFFFFFFF</textcolor><focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny><texturefocus %s</texturefocus>'
             '<texturenofocus %s</texturenofocus></control>' % (PILL, (p.WIDTH - 420) // 2, y + 230, t('Back'), look, look))
    body += p.nav_button(BACK, 30, 110, 'chevron-left.png', [])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: Coming soon on a phone (board v1.5/mobile-11) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>2</zorder>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n' % (PILL, body))
