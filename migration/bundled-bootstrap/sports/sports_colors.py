"""The colour behind a team's crest (Sports game page hero and the opening card). Moved out of sports_game.py so the opening card can use it without that page's imports."""
NEUTRAL,TINT = '445F6B7A','B8'   # a team without a colour gets a soft grey glow; ESPN's colours are 6 hex digits


def lighten(color, amount=.3):
    """ESPN's team colours are often very dark (navy, maroon): mix them toward white so the glow behind the crest is a colour, not black."""
    return ''.join('%02X' % round(int(color[i:i+2],16)+(255-int(color[i:i+2],16))*amount) for i in (0,2,4))


MAX_GLOW = .62   # the brightest a glow may be (relative luminance): above it the hero washes out to white


def _luminance(rgb):
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255


def glow(color):
    """The tint of a team's glow behind its crest: its colour, lightened a little, but never bright. Owner, 2026-11-20: "the colors seem to flash white
    ... then goes to all white": a team whose ESPN colour is white or very light (Cologne's is ffffff) lit the hero up white at 72 % opacity, and two
    light teams washed the whole hero out. A light colour is pulled down to MAX_GLOW and a colour that is nearly white gets the soft grey of a team with
    no colour at all."""
    rgb = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
    if _luminance(rgb) > .85:
        return NEUTRAL
    mixed = [round(c + (255 - c) * .3) for c in rgb]
    light = _luminance(mixed)
    if light > MAX_GLOW:
        mixed = [round(c * MAX_GLOW / light) for c in mixed]
    return TINT + ''.join('%02X' % c for c in mixed)


def _hex(value):
    value = str(value or '').strip().lstrip('#')
    return value if len(value) == 6 and all(c in '0123456789abcdefABCDEF' for c in value) else ''


def _far(a, b, gap=110):
    """True when two hex colours are different enough to tell apart on the hero (sum of channel differences)."""
    return sum(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) for i in (0, 2, 4)) >= gap


def pick_colors(away, home):
    """The colour behind each crest: the team's own ESPN colour, but when the two teams' colours are alike (Wizards red e31837 against Heat 98002e) the team whose
    crest is not that colour uses its second colour (Wizards navy 002b5c), so each glow matches its crest and the two sides read apart. A second colour that is
    near black or near white is never used. Owner, 2026-12-04: "the colors need to glow the team colors"."""
    ca, cb = _hex(away.get('color')), _hex(home.get('color'))
    aa, ab = _hex(away.get('alt')), _hex(home.get('alt'))
    usable = lambda c: bool(c) and .08 < _luminance([int(c[i:i + 2], 16) for i in (0, 2, 4)]) < .8
    if ca and cb and not _far(ca, cb):
        if usable(aa) and _far(aa, cb):
            ca = aa
        elif usable(ab) and _far(ab, ca):
            cb = ab
    return ca, cb


