"""Windows-only: the person page (IOSPerson.xml), board person-01 (40 Design/Boards/v1.2/person-01-person-page-mockups.html, approved by Sir 2026-12-26). person_page.py opens it.

One column (9300) that scrolls as a whole with the page bar: the round photo and who they are, "Best known for" (three wide cards), Films and Shows, or one row "Worked on" for
someone with three titles or fewer. Back stays at the top left. "Read more" opens the whole story on a card over the page. Every number is the board's, on the 1920 wide canvas."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import home
from reimagined_wordsui import X

NAME = 'IOSPerson.xml'
W, H = 1920, 1080
COLUMN, BAR, BACK, MORE, HEAD = 9300, 9390, 9001, 9101, 9093
SHEET, SHUT, BESIDE, CARD, STORY, STORY_BAR = 9110, 9111, 9098, 9099, 9114, 9115
BEST, FILMS, SHOWS, WORKED = 9201, 9202, 9203, 9204
ROWS = ((BEST, 'best', 'Best known for'), (FILMS, 'films', 'Films'), (SHOWS, 'shows', 'Shows'), (WORKED, 'worked', 'Worked on'))
PHOTO, TEXT_X, TEXT_W = 380, 512, 1336
HEAD_H, BEST_H, ROW_H = 540, 494, 556             # "Best known for" at 540, Films at 1034, Shows 556 further on
BW, BH, BSTEP, BR = 576, 324, 600, 24
INK, GREY, GREY2 = 'FFE5E5EA', 'FF8E8E93', 'FFA1A1A6'
SW, SH, SR = 1200, 1020, 40
PILL_H, HALO = 52, 9                              # Read more; its picture has room for the board's blue ring (4 clear, 5 blue)
BLUE = 'FF0A84FF'
prop = lambda key: 'Window().Property(pe.%s)' % key
has = lambda key: '!String.IsEmpty(%s)' % prop(key)
no = lambda key: 'String.IsEmpty(%s)' % prop(key)
seen = lambda condition: '<visible>%s</visible>' % condition
pic = lambda name: p.MEDIA + 'person_%s.png' % name


def pictures():
    """Masks, the figure for no photo, the card's shade and ring, the story card and the two looks of "Read more"."""
    import show

    def inside(x, y, w, h, r):
        dx, dy = max(r - (x + .5), x + .5 - (w - r), 0), max(r - (y + .5), y + .5 - (h - r), 0)
        return max(0, min(1, r - (dx * dx + dy * dy) ** .5 + .5)) if dx or dy else 1

    def figure(x, y):
        k = 210 / PHOTO
        x, y = (x + .5) * k, (y + .5) * k
        head = 24 - ((x - 105) ** 2 + (y - 84) ** 2) ** .5
        body = min(48 - ((x - 105) ** 2 + ((y - 164) * 1.25) ** 2) ** .5, 158 - y)
        soft = lambda d: max(0, min(1, (4 - abs(d - 3)) / k))
        return (142, 142, 147, int(200 * max(soft(head), soft(body))))

    def pill(focused):
        w, h = 2 * PILL_H + 2 * HALO, PILL_H + 2 * HALO

        def at(x, y):
            body = inside(x - HALO, y - HALO, w - 2 * HALO, PILL_H, PILL_H // 2) if HALO <= x < w - HALO and HALO <= y < h - HALO else 0
            if body or not focused:
                return (0x48, 0x48, 0x4A, int(255 * body)) if focused else (0x2C, 0x2C, 0x2E, int(255 * body))
            gap = inside(x - 5, y - 5, w - 10, h - 10, h // 2 - 5) if 5 <= x < w - 5 and 5 <= y < h - 5 else 0
            return (0x0A, 0x84, 0xFF, int(255 * inside(x, y, w, h, h // 2) * (1 - gap)))
        return p.png(w, h, at)
    white = lambda w, h, r: p.png(w, h, lambda x, y: (255, 255, 255, int(255 * inside(x, y, w, h, r))))
    shade = lambda x, y: (0, 0, 0, int(191 * max(0, (y - BH * .45) / (BH * .55)) * inside(x, y, BW, BH, BR)))
    return {'person_mask.png': white(PHOTO, PHOTO, PHOTO // 2), 'person_none.png': p.png(PHOTO, PHOTO, figure), 'person_card.png': white(BW, BH, BR),
            'person_shade.png': p.png(BW, BH, shade), 'person_ring.png': show.ring_picture(BW, BH, BR), 'person_sheet.png': white(2 * SR + 8, 2 * SR + 8, SR),
            'person_more.png': pill(False), 'person_more_on.png': pill(True)}


def moves(ident):
    """Up and down go to the nearest row that is there. Above the first one is "Read more", else the top of the page (HEAD brings the page up and hands on to Back)."""
    ids = [r[0] for r in ROWS]
    n = ids.index(ident)
    way = lambda tag, rows: ''.join('<%s condition="%s">%d</%s>' % (tag, has(key), i, tag) for i, key, _ in rows)
    return (way('onup', reversed(ROWS[:n])) + '<onup condition="%s">%d</onup><onup>%d</onup>' % (has('more'), MORE, HEAD) + way('ondown', ROWS[n + 1:]))


def head():
    down = ''.join('<ondown condition="%s">%d</ondown>' % (has(key), i) for i, key, _ in ROWS)
    photo = '$INFO[%s]' % prop('photo')
    text = lambda key, y, h, font, colour, extra='': home.label(TEXT_X, y, TEXT_W, h, '$INFO[%s]' % prop(key), font, colour, extra)
    lower = '<animation effect="slide" end="0,72" time="0" condition="%s">Conditional</animation>' % has('none')
    more = ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>auto</width><height>%d</height><label>%s</label><font>wd_pe_more</font><textcolor>FFFFFFFF</textcolor>'
            '<focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny><textoffsetx>%d</textoffsetx><texturefocus border="%d">%s</texturefocus>'
            '<texturenofocus border="%d">%s</texturenofocus><onup>%d</onup>%s<onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (MORE, TEXT_X - HALO, 144 + 4 * 41 + 20 - HALO, PILL_H + 2 * HALO, X('Read more'), 28 + HALO, PILL_H // 2 + HALO, pic('more_on'), PILL_H // 2 + HALO, pic('more'), BACK, down, BACK, MORE,
               seen(has('more'))))
    return ('<control type="group"><height>%d</height>' % HEAD_H +
            p.image(72, 104, PHOTO, PHOTO, p.MEDIA + 'white.png', p.SURFACE, diffuse=pic('mask')) + p.image(72, 104, PHOTO, PHOTO, pic('none'), p.WHITE) +
            p.image(72, 104, PHOTO, PHOTO, photo, p.WHITE, '', ' aligny="top" scalediffuse="false">scale', pic('mask'), background=True) +
            '<control type="button" id="%d"><left>-20</left><top>0</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus /><onfocus>SetFocus(%d)</onfocus></control>'
            % (HEAD, BACK) +
            '<control type="group"><top>108</top>%s' % lower +
            text('name', 0, 76, 'wd_pe_name', p.WHITE) + text('facts', 86, 34, 'wd_pe_facts', GREY2) +
            home.label(TEXT_X, 86, TEXT_W, 34, X("Can't load this right now"), 'wd_pe_facts', GREY2, seen(has('failed'))) +
            '<control type="textbox"><left>%d</left><top>144</top><width>%d</width><height>%d</height><font>wd_pe_bio</font><textcolor>%s</textcolor><label>$INFO[%s]</label><autoscroll>false</autoscroll>%s</control>'
            % (TEXT_X, TEXT_W, 4 * 41, INK, prop('story'), seen(no('none'))) +
            text('story', 144, 41, 'wd_pe_bio', GREY, seen(has('none'))) + more + '</control></control>')


def best_item(focused):
    out = p.image(12, 10, BW, BH, p.MEDIA + 'white.png', p.SURFACE, diffuse=pic('card'))
    out += p.image(12, 10, BW, BH, '$INFO[ListItem.Art(fanart)]', p.WHITE, '', '>scale', pic('card'), background=True) + p.image(12, 10, BW, BH, pic('shade'), p.WHITE)
    out += p.image(12 + 28, 10 + BH - 26 - 96, 270, 96, '$INFO[ListItem.Art(clearlogo)]', p.WHITE, '', ' align="left" aligny="bottom">keep', background=True)
    if focused:
        out += p.image(12 - 10, 0, BW + 20, BH + 20, pic('ring'), p.WHITE, seen('Control.HasFocus(%d)' % BEST))
    return (out + home.label(12, 10 + BH + 14, BW, 34, '$INFO[ListItem.Label]', 'wd_pe_facts') +
            home.label(12, 10 + BH + 48, BW, 34, '$INFO[ListItem.Label2]', 'wd_pe_facts', GREY))


def row(ident, key, title):
    if ident == BEST:
        left, step, count, height, item = 60, BSTEP, 3, BEST_H, best_item
    else:
        w, _, step, count, pad, _ = home.LOOK[False]
        left, height = home.ROW_LEFT - pad, ROW_H
        item = lambda focused: home.poster(focused, ident) + home.label(pad, home.ROW_PIC + 351 + 48, w, 34, '$INFO[ListItem.Label2]', 'wd_caption', GREY)
    tall = height - home.ROW_LIST
    return ('<control type="group"><height>%d</height>%s' % (height, seen(has(key))) + home.label(home.ROW_LEFT, 0, 1500, 52, X(title), 'wd_heading') +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>%s<onleft>%d</onleft><onright>%d</onright>'
            '<scrolltime tween="cubic" easing="out">300</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (ident, left, home.ROW_LIST, step * count, tall, moves(ident), ident, ident, step, tall, item(False), step, tall, item(True)) +
            ('' if ident == BEST else home.arrows(ident)) + '</control>')


def sheet():
    """The whole story. The cross, Back or a click beside the card closes it; the card itself takes a click and does nothing."""
    plain = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width>%s<label></label><texturefocus /><texturenofocus />'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>')
    room, top, tall = SW - 2 * 64, 150, 16 * 46
    cross = 'Control.HasFocus(%d)' % SHUT
    card = (p.surface(0, 0, SW, SH, 'person_sheet.png', p.SURFACE, SR) + plain % (CARD, SW, '<height>%d</height>' % SH, SHUT, STORY_BAR, SHUT, SHUT) +
            home.label(64, 56, SW - 64 - 120, 60, '$INFO[%s]' % prop('name'), 'wd_pe_head') +
            '<control type="textbox" id="%d"><left>64</left><top>%d</top><width>%d</width><height>%d</height><font>wd_pe_story</font><textcolor>%s</textcolor><pagecontrol>%d</pagecontrol>'
            '<label>$INFO[%s]</label></control>' % (STORY, top, room, tall, INK, STORY_BAR, prop('story')) +
            home.scrollbar(STORY_BAR, top, tall).replace('<left>1902</left>', '<left>%d</left>' % (SW - 44)).replace('<orientation>', '<onup>%d</onup><orientation>' % SHUT) +
            home.label(64, SH - 48 - 32, 600, 32, X('Text from TMDb'), 'wd_caption', GREY) +
            p.image(SW - 96, 40, 56, 56, p.MEDIA + 'avatar_s.png', BLUE, seen(cross)) + p.image(SW - 96, 40, 56, 56, p.MEDIA + 'avatar_s.png', 'FF2C2C2E', seen('!' + cross)) +
            '<control type="button" id="%d"><left>%d</left><top>40</top><width>56</width><height>56</height><label></label><texturefocus /><texturenofocus /><ondown>%d</ondown></control>'
            % (SHUT, SW - 96, STORY_BAR) + p.icon(SW - 80, 56, 24, 'xmark.png', p.WHITE))
    return ('<control type="group" id="%d">%s' % (SHEET, seen(has('sheet'))) + p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B8000000') +
            plain % (BESIDE, W, '<bottom>0</bottom>', SHUT, SHUT, SHUT, SHUT) +
            '<control type="group"><left>%d</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control></control>' % ((W - SW) // 2, SW, SH, card))


def page():
    down = '<ondown condition="%s">%d</ondown>' % (has('more'), MORE) + ''.join('<ondown condition="%s">%d</ondown>' % (has(key), i) for i, key, _ in ROWS)
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += ('<control type="grouplist" id="%d"><left>0</left><top>0</top><width>1890</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<pagecontrol>%d</pagecontrol><scrolltime tween="cubic" easing="out">300</scrolltime><usecontrolcoords>true</usecontrolcoords>%s</control>'
             % (COLUMN, BAR, head() + ''.join(row(*r) for r in ROWS)))
    body += home.scrollbar(BAR, 130, 0) + p.nav_button(BACK, 4, 16, 'chevron-left.png', [], down) + sheet()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the person page (board person-01) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (BACK, body))


def opens(ident, kind):
    """The clicks of a row of people (Starring, Crew): who it is goes to Home's properties, then the page opens. The row is named: on a film's page a bare ListItem is the film."""
    of = lambda label: '$ESCINFO[Container(%d).ListItem.%s]' % (ident, label)
    values = (('Name', of('Label')), ('Role', of('Label2')), ('Photo', of('Art(poster)')), ('Thumb', of('Art(thumb)')), ('Id', of('Property(tmdb_id)')),
              ('Unique', of('UniqueID(tmdb)')), ('Path', of('FolderPath')), ('Kind', kind), ('Row', ident), ('At', '$INFO[Container(%d).CurrentItem]' % ident))
    return (''.join('<onclick>SetProperty(KodiIOS.Person.%s,%s,Home)</onclick>' % (key, value) for key, value in values) +
            '<onclick>RunScript(service.kodi.windows.bootstrap,person)</onclick>')


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, data in pictures().items():
        (media / name).write_bytes(data)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
