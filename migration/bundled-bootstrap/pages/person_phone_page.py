"""portrait/IOSPerson.xml: the person page on a phone (board v1.5/mobile-04, approved by Sir 2026-12-28): the Windows person page, sized for a phone. The words, the control
numbers and the window's properties (pe.*) are the Windows page's, so person_page.py (copied into the phone add-on when the app is built) runs both."""
from reimagined_words import t

WINDOW = 'IOSPerson.xml'
COLUMN, BAR, BACK, MORE = 9300, 9390, 9001, 9101
SHEET, SHUT, BESIDE, STORY_BAR = 9110, 9111, 9098, 9115
BEST, FILMS, SHOWS, WORKED = 9201, 9202, 9203, 9204
ROWS = ((BEST, 'best', 'Best known for'), (FILMS, 'films', 'Films'), (SHOWS, 'shows', 'Shows'), (WORKED, 'worked', 'Worked on'))
PHOTO = 415
STORY_LINES, STORY_SIZE, LINE_H = 4, 40, 48
BEST_W, BEST_ART = 747, 420
POSTER_W, POSTER_H = 300, 450
CAPTION, TITLE_H, GAP = 140, 110, 32
ROW_PEOPLE = ('cast', 'crew')       # the rows of a film's or show's page whose people open this page


def _prop(key):
    return '$INFO[Window().Property(pe.%s)]' % key


def _has(key):
    return '!String.IsEmpty(Window().Property(pe.%s))' % key


def _no(key):
    return 'String.IsEmpty(Window().Property(pe.%s))' % key


def _see(condition):
    return '<visible>%s</visible>' % condition


def textures(p):
    """The figure for someone with no photo (the Windows page's, ui/person.py)."""
    def figure(x, y):
        k = 210 / PHOTO
        x, y = (x + .5) * k, (y + .5) * k
        head = 24 - ((x - 105) ** 2 + (y - 84) ** 2) ** .5
        body = min(48 - ((x - 105) ** 2 + ((y - 164) * 1.25) ** 2) ** .5, 158 - y)
        soft = lambda d: max(0, min(1, (4 - abs(d - 3)) / k))
        return (142, 142, 147, int(200 * max(soft(head), soft(body))))
    return {'person_none.png': p.png(PHOTO, PHOTO, figure)}


def opens(ident, kind):
    """The clicks of a row of people: who it is goes to Home's properties, then the page opens. The row is named: on a film's page a bare ListItem is the film."""
    of = lambda label: '$ESCINFO[Container(%d).ListItem.%s]' % (ident, label)
    values = (('Name', of('Label')), ('Role', of('Label2')), ('Photo', of('Art(poster)')), ('Thumb', of('Art(thumb)')), ('Id', of('Property(tmdb_id)')),
              ('Unique', of('UniqueID(tmdb)')), ('Path', of('FolderPath')), ('Kind', kind), ('Row', ident), ('At', '$INFO[Container(%d).CurrentItem]' % ident))
    return (''.join('<onclick>SetProperty(KodiIOS.Person.%s,%s,Home)</onclick>' % (key, value) for key, value in values) +
            '<onclick>RunScript(service.kodi.ios.bootstrap,person)</onclick>')


def _box(p, x, y, w, h, value, font, colour, extra='', align='left'):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>%s</align>'
            '<label>%s</label><autoscroll>false</autoscroll>%s</control>' % (x, y, w, h, font, colour, align, value, extra))


def head(p, top):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    px = (p.WIDTH - PHOTO) // 2
    mask = p.MEDIA + 'avatar.png'
    name_y = top + PHOTO + 40
    facts_y = name_y + 100
    story_y = facts_y + 130
    height = story_y + STORY_LINES * LINE_H + 150
    photo = _prop('photo')
    body = (p.image(px, top, PHOTO, PHOTO, mask, p.SURFACE) +
            p.image(px, top, PHOTO, PHOTO, p.MEDIA + 'person_none.png', p.WHITE, _see('String.IsEmpty(Window().Property(pe.photo))')) +
            p.image(px, top, PHOTO, PHOTO, photo, p.WHITE, '', ' aligny="top" scalediffuse="false">scale', mask, background=True) +
            p.label(x, name_y, w, 100, _prop('name'), 'p_h2', p.WHITE, 'center', '<scroll>false</scroll>') +
            _box(p, x, facts_y, w, 104, _prop('facts'), 'p_foot', p.GREY, _see(_no('failed')), 'center') +
            p.label(x, facts_y, w, 60, t("Can't load this right now"), 'p_foot', p.GREY, 'center', _see(_has('failed'))) +
            _box(p, x, story_y, w, STORY_LINES * LINE_H, _prop('story'), 'p_sub', 'FFE5E5EA', _see(_no('none'))) +
            p.label(x, story_y - 30, w, 60, _prop('story'), 'p_sub', p.GREY, 'center', _see(_has('none'))))
    more_y = story_y + STORY_LINES * LINE_H + 24
    down = ''.join('<ondown condition="%s">%d</ondown>' % (_has(key), ident) for ident, key, _ in ROWS)
    body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>290</width><height>96</height><label>%s</label><font>p_foot_b</font><textcolor>FFFFFFFF</textcolor>'
             '<focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny><texturefocus border="48" colordiffuse="FF48484A">%spill_96.png</texturefocus>'
             '<texturenofocus border="48" colordiffuse="FF2C2C2E">%spill_96.png</texturenofocus><onup>%d</onup>%s%s</control>'
             % (MORE, x, more_y, t('Read more'), p.MEDIA, p.MEDIA, BACK, down, _see(_has('more'))))
    return '<control type="group"><height>%d</height>%s</control>' % (height, body)


def row(p, ident, key, title):
    best = key == 'best'
    w, h = (BEST_W, BEST_ART) if best else (POSTER_W, POSTER_H)
    mask = p.MEDIA + ('thumb_mask.png' if best else 'poster_mask.png')

    def layout(focused):
        zoom = '<animation effect="zoom" start="100" end="104" time="160" center="auto">Focus</animation>' if focused else ''
        out = '<control type="group"><left>%d</left><top>10</top>%s' % (p.SIDE, zoom)
        out += p.image(0, 0, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=mask)
        out += p.image(0, 0, w, h, '$INFO[ListItem.Art(%s)]' % ('fanart' if best else 'poster'), p.WHITE, '', '>scale', mask, background=True)
        if best:
            out += p.image(36, h - 150, w - 320, 120, '$INFO[ListItem.Art(clearlogo)]', p.WHITE, '', ' aligny="bottom" align="left">keep', background=True)
        out += p.textbox(0, h + 14, w, 58, '$INFO[ListItem.Label]', 'p_foot_b', p.WHITE)
        out += p.textbox(0, h + 72, w, 52, '$INFO[ListItem.Label2]', 'p_cap', p.GREY)
        return out + '</control>'

    height = TITLE_H + h + CAPTION + GAP
    return ('<control type="group"><height>%d</height>%s' % (height, _see(_has(key))) +
            p.label(p.SIDE, 0, p.WIDTH - 2 * p.SIDE, TITLE_H, t(title), 'p_h3', p.WHITE) +
            '<control type="list" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
            '<scrolltime tween="cubic" easing="out">300</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control></control>'
            % (ident, TITLE_H, p.WIDTH, h + CAPTION, w + p.GAP, h + CAPTION, layout(False), w + p.GAP, h + CAPTION, layout(True)))


def sheet(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    top = 760
    return ('<control type="group" id="%d">%s<animation effect="fade" start="0" end="100" time="180">Visible</animation>' % (SHEET, _see(_has('sheet'))) +
            p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', 'B3000000') +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /></control>' % (BESIDE, p.WIDTH, top) +
            p.image(0, top, p.WIDTH, p.HEIGHT - top + 90, p.MEDIA + 'card43.png', 'FF1C1C1E', border=43) +
            p.label(x, top + 50, w - 130, 100, _prop('name'), 'p_h2', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.close_button(SHUT, p.WIDTH - x - 118, top + 40, navigation='<onleft>%d</onleft><ondown>%d</ondown>' % (SHUT, STORY_BAR)) +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_sub</font><textcolor>FFE5E5EA</textcolor><label>%s</label>'
            '<pagecontrol>%d</pagecontrol><autoscroll>false</autoscroll></control>' % (x, top + 190, w, p.SHORT - top - 320, _prop('story'), STORY_BAR) +
            '<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>8</width><height>%d</height><orientation>vertical</orientation><texturesliderbackground />'
            '<texturesliderbar colordiffuse="66FFFFFF">%swhite.png</texturesliderbar><texturesliderbarfocus colordiffuse="99FFFFFF">%swhite.png</texturesliderbarfocus></control>'
            % (STORY_BAR, p.WIDTH - 24, top + 190, p.SHORT - top - 320, p.MEDIA, p.MEDIA) +
            p.label(x, p.SHORT - 110, w, 60, t('Text from TMDb'), 'p_cap', p.GREY) + '</control>')


def page(p):
    top = 170
    down = '<ondown condition="%s">%d</ondown>' % (_has('more'), MORE) + ''.join('<ondown condition="%s">%d</ondown>' % (_has(key), ident) for ident, key, _ in ROWS)
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', p.BG)
    body += ('<control type="grouplist" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<scrolltime tween="cubic" easing="out">300</scrolltime><usecontrolcoords>true</usecontrolcoords>%s</control>'
             % (COLUMN, p.WIDTH, p.HEIGHT - 160, head(p, top) + ''.join(row(p, *r) for r in ROWS)))
    body += p.nav_button(BACK, 30, 110, 'chevron-left.png', [], down) + sheet(p)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the person page on a phone (board v1.5/mobile-04) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (BACK, body))
