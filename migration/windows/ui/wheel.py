"""The mouse wheel keeps its place on the PC pages (owner, real mouse on b7b3e036, 2026-12-18: "one click of the wheel jumps around",
"the Home pill gets highlighted and the wheel then does not scroll", "the wheel only works over the highlighted row").

How Kodi routes it (xbmc Matrix, guilib): the wheel is mapped to Up / Down in keymaps/desktop.xml (a row would otherwise take the wheel and
scroll sideways), so a notch is a key press sent to the FOCUSED control. Kodi drops focus whenever the pointer leaves a control
(CGUIWindow::OnMouseAction -> UnfocusFromPoint), e.g. over a row title, a gap or the hero text. With nothing focused,
CGUIWindow::OnAction only moves focus to the window's default control and drops the key: on Home that is the Home pill (101), so the
notch highlighted the pill and the next notches went down from the top of the page (kodi.log trail 07:44: "focus -", then "focus 101").

The fix gives every page a default control that is a 1 x 1 'anchor' button off screen. Its first focus (the page opening) goes where the
page always went; any later focus (nothing focused, the wheel or a key arrives) goes to the page's own scrolling column. A grouplist that
is asked to take focus keeps the control that had it if that one is still on screen, else the first one on screen
(CGUIControlGroupList GUI_MSG_SETFOCUS), so the next notch carries on from the rows the person is looking at, never from the top.
"""
import re

ANCHOR = 9097
OPENED = 'KodiWindows.Opened'
# file -> (where focus goes when the page opens, [(condition, scrolling column), ...] for focus that was lost later, window whose property marks
# "opened", whether the mark is cleared when the page closes). Home opens on its saved focus after the first time, so its mark stays; the show
# page and Live open on their default control every time (always="true"), so theirs is cleared on close.
PAGES = {
    'Home.xml': ('101', [('![String.IsEqual(Window(Home).Property(Portrait.Tab),movies) | String.IsEqual(Window(Home).Property(Portrait.Tab),tv)]', 9000),
                         ('String.IsEqual(Window(Home).Property(Portrait.Tab),movies)', 9010),
                         ('String.IsEqual(Window(Home).Property(Portrait.Tab),tv)', 9020)], 'home', False),
    'MyVideoNav.xml': (None, [('Control.IsVisible(9900)', 9900)], 'videos', True),
    'IOSPerson.xml': (None, [('Control.IsVisible(9300)', 9300)], '', True),
    'IOSLive.xml': (None, [('Control.IsVisible(9300)', 9300)], '', True),
}
DEFAULT = re.compile(r'<defaultcontrol(?P<attrs>[^>]*)>(?P<id>\d+)</defaultcontrol>')
MARK = '<!-- windows-wheel-anchor -->'


def anchor(first, later, window=''):
    """The off-screen button. `first` is the page's own opening focus; `later` the columns for focus that was lost; `window` the window that
    holds the mark ('' = the page itself, for a script's window that has no name). Kodi evaluates every condition before it runs any action
    (CGUIAction::ExecuteActions), so the mark set here does not switch the other actions of the same focus."""
    opened = 'String.IsEmpty(%s.Property(%s))' % ('Window(%s)' % window if window else 'Window', OPENED)
    actions = '<onfocus condition="%s">SetFocus(%s)</onfocus><onfocus condition="%s">SetProperty(%s,1%s)</onfocus>' % (
        opened, first, opened, OPENED, ',' + window if window else '')
    fallback = []
    for condition, column in later:
        actions += '<onfocus condition="!%s + %s">SetFocus(%d)</onfocus>' % (opened, condition, column)
        fallback.append(condition)
    # nothing to go to (no column shown): back to where the page opened
    actions += '<onfocus condition="!%s + ![%s]">SetFocus(%s)</onfocus>' % (opened, ' | '.join(fallback), first)
    nav = ''.join('<%s>%s</%s>' % (t, first, t) for t in ('onup', 'ondown', 'onleft', 'onright'))
    return ('%s<control type="button" id="%d"><left>-40</left><top>-40</top><width>1</width><height>1</height><texturefocus /><texturenofocus />'
            '<label /><font>font10</font>%s%s</control>' % (MARK, ANCHOR, actions, nav))


def place(xml, name):
    """`xml` with the anchor as its default control (idempotent). The window's own default becomes the anchor's first focus."""
    if MARK in xml or name not in PAGES:
        return xml
    first, later, window, clear = PAGES[name]
    m = DEFAULT.search(xml)
    if not m:
        return xml
    first = first or m.group('id')
    xml = xml[:m.start()] + '<defaultcontrol%s>%d</defaultcontrol>' % (m.group('attrs'), ANCHOR) + xml[m.end():]
    if clear:
        xml = xml.replace('<controls>', '<onunload>ClearProperty(%s%s)</onunload><controls>' % (OPENED, ',' + window if window else ''), 1)
    i = xml.rindex('</controls>')
    return xml[:i] + anchor(first, later, window) + xml[i:]


def install(skin):
    from pathlib import Path
    done = []
    for name in PAGES:
        path = Path(skin) / '1080i' / name
        if path.is_file():
            text = path.read_text(encoding='utf-8')
            new = place(text, name)
            if new != text:
                path.write_text(new, encoding='utf-8')
                done.append(name)
    return done
