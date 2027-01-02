"""The Edit capsule at the top of every Sports page (approved board B): "Edit" in blue; white with "Edit · 2" while a league filter
is on. One helper for the hub, Upcoming and Leagues, so the three agree. Uses the existing pill texture and text styles."""
import status_ui as u

ID = 9007
W, H = 250, 78


def xml(p, x, y, w=W):
    """`w` lets a desktop page draw the longer \"League selection\" label on a wider capsule (default: the phone's)."""
    W = w
    P = u.P
    font = 'p_foot_b' if w == globals()['W'] else 'wd_action'   # a wider capsule is a desktop page: its own font, the phone font was cut to "League sele..." (tester 2026-12-17)
    off = p.image(0, 0, W, H, p.MEDIA + 'pill_72.png', '2A0A84FF', '<visible>String.IsEmpty(Window().Property(edit.on))</visible>', border=39)
    on = p.image(0, 0, W, H, p.MEDIA + 'pill_72.png', p.WHITE, '<visible>!String.IsEmpty(Window().Property(edit.on))</visible>', border=39)
    label = (u.text(p, 0, 0, W, H, P('edit.label'), font, p.ACCENT, 'center')
             .replace('</control>', '<visible>String.IsEmpty(Window().Property(edit.on))</visible></control>', 1)
             + u.text(p, 0, 0, W, H, P('edit.label'), font, 'FF000000', 'center')
             .replace('</control>', '<visible>!String.IsEmpty(Window().Property(edit.on))</visible></control>', 1))
    tap = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>118</height><label></label>'
           '<texturefocus /><texturenofocus /><animation effect="fade" start="100" end="65" time="0" condition="Control.HasFocus(%d)">Conditional</animation></control>'
           % (ID, W, ID))
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s%s%s</control>' % (x, y, W, H, off, on, label, tap)
