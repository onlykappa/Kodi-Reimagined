"""The pieces the phone's Saved links and Link history pages are drawn with (boards v1.5/mobile-19 and mobile-21): the colours of the phone's Providers page and the small helpers both need."""
from providers_phone_page import BLACK, CARD, COLOUR, FADE, GREY, LINE, PICKED, RAISED, SHORT_ZOOM, TILE, WHITE  # noqa: F401  (the pages take them from here)

Y0 = 200          # where a page's first card begins, under the heading


def prop(name):
    return '$INFO[Window().Property(%s)]' % name


def has(name):
    return '!String.IsEmpty(Window().Property(%s))' % name


def no(name):
    return 'String.IsEmpty(Window().Property(%s))' % name


def is_(name, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (name, value)


def both(*conditions):
    return ' + '.join(c for c in conditions if c)


def see(condition):
    return '<visible>%s</visible>' % condition if condition else ''


def slide(by, condition):
    return '<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % (by, condition)


def group(inner, condition='', moves=''):
    return '<control type="group">%s%s%s</control>' % (see(condition), moves, inner)


class Kit(object):
    """Drawing with the skin's own helpers (`p` is portrait.py)."""

    def __init__(self, p):
        self.p, self.x, self.w = p, p.SIDE, p.WIDTH - 2 * p.SIDE
        self.ix, self.iw = self.x + 40, self.w - 80      # inside a card

    def pic(self, x, y, w, h, name, colour, cond='', border=0):
        return self.p.image(x, y, w, h, self.p.MEDIA + name, colour, see(cond), border=border or '')

    def card(self, x, y, w, h, colour, cond=''):
        return self.pic(x, y, w, h, 'card43.png', colour, cond, 43)

    def text(self, x, y, w, h, value, font, colour, align='left', cond=''):
        return self.p.label(x, y, w, h, value, font, colour, align, '<scroll>false</scroll>' + see(cond))

    def lines(self, x, y, w, h, value, font, colour, align='left', cond=''):
        """Words that may need more than one line, in the middle of their room."""
        return self.p.label(x, y, w, h, value, font, colour, align, '<wrapmultiline>true</wrapmultiline>' + see(cond))

    def press(self, ident, x, y, w, h, cond='', border=44):
        return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
                '<texturefocus border="%d" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus />%s</control>' % (ident, x, y, w, h, border, self.p.MEDIA, see(cond)))

    def wide(self, ident, x, y, w, words, colour, ink, cond='', h=128):
        """A round button with its words in the middle."""
        return group(self.pic(x, y, w, h, 'pill_%d.png' % h, colour, '', h // 2) + self.text(x, y, w, h, words, 'p_btn', ink, 'center') +
                     (self.press(ident, x, y, w, h) if ident else ''), cond)

    def heading(self, words):
        p = self.p
        return (p.image(0, 0, p.WIDTH, 190, p.MEDIA + 'white.png', p.BG) + self.text(self.x + 120, 36, self.w - 120, 108, words, 'p_title', WHITE) +
                p.nav_button(9001, self.x, 36, 'chevron-left.png', [('', 'noop')]))

    def fit(self, inner):
        """A home-button phone's screen is 170 units shorter: the page is drawn a little smaller there (as the phone's Providers page)."""
        return group(inner, '', '<animation effect="zoom" start="100" end="%d" center="%d,%d" time="0" condition="String.IsEqual(Skin.AspectRatio,9:16)">Conditional</animation>'
                     % (SHORT_ZOOM, self.p.WIDTH // 2, Y0))

    def window(self, body, first, about):
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s: %s -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
                '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s%s</controls></window>\n') % (self.p.MARKER, about, first, self.p.backdrop(), body)
