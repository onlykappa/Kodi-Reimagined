"""Windows-only landscape title details (the page opened by a click on a movie or show).

Replaces Fuse's stock Video info dialog in this skin copy only. Keeps the shared page's contract: Play is control 8,
Episodes (shows) 9010, Close 9001, and the Info Page rows are the lists 5101+ filled from the shared
Portrait_Info_* variables (copied into a Windows include, because landscape does not read the portrait includes).
Reuses portrait.py tokens and helpers and home.py's desktop fonts. No new colour, radius or button style.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import home

W, H = 1920, 1080
LEFT, COLUMN = 72, 780
TOP = 300            # the art leads: the text block starts below the top third, as the phone page's logo sits low on its art
ROW_H = 330          # title line + poster/thumb + two text lines
CARD = (150, 225)    # cast and similar posters; trailers are landscape thumbs below
# The movie page is every title that is not a show, a season or an episode (a movie, and an item Kodi gave no type): the old page does not appear for a film any more.
OTHER = '[String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,episode)]'
MOVIE = '!' + OTHER
# `$VAR[...]` cannot be used inside a <visible> condition (Kodi does not expand it: two parse errors in the log per movie page, PC test 2026-12-12), so this repeats the
# resolutions the Windows_Movie_Resolution variable maps.
HAS_RESOLUTION = '[' + ' | '.join('String.IsEqual(ListItem.VideoResolution,%s)' % r for r in ('4k', '1080', '720', '480', '540', '576')) + ']'
NOT_MOVIE = OTHER
MOVIE_ID = 5201      # the movie page's own rows (5201 + n for the shared row n): posters 232 x 348 like Home, round cast portraits with a name and a role
POSTER = (232, 348)  # the movie page's "More like this" and "Collection" posters
FAVOURITE = ('RunScript(service.kodi.windows.bootstrap,favourite,kind=media,title=$ESCINFO[ListItem.Title],'
             'path=$ESCINFO[ListItem.FileNameAndPath],thumb=$ESCINFO[ListItem.Art(poster)])')
PERSON = 210         # the movie page's round cast and crew portraits
MOVIE_VIDEO = (344, 194)
SHOW_PAGE = 'ActivateWindow(Videos,$ESCINFO[ListItem.FolderPath],return)'
DOWNLOAD = ('RunScript(service.kodi.ios.bootstrap,download,kind=movie,tmdb=$INFO[ListItem.UniqueID(tmdb)],'
            'title=$ESCINFO[ListItem.Title],year=$INFO[ListItem.Year],path=$ESCINFO[ListItem.FolderPath])')   # the right-click menu's Download row (bundled download.py)


def meta():
    green = '[COLOR %s]$INFO[ListItem.Rating,★ ,  ][/COLOR]' % p.GREEN
    return green + '$INFO[ListItem.Year]$INFO[ListItem.Genre,  ·  ]$INFO[ListItem.Duration(mins),  ·  ,m]$INFO[ListItem.MPAA,  ·  ]'


def row(n, key, title, landscape, up='', down='', movie=False, ident=None, source=None, where=None):
    """One shared Info row. movie=True draws the movie page's version (its own id, 5201 + n): the same content, a movie-sized card."""
    ident = ident or (MOVIE_ID if movie else p.INFO_ID) + n
    person = movie and key in ('cast', 'crew')
    w, h = MOVIE_VIDEO if movie and landscape else (PERSON, PERSON) if person else POSTER if movie else (320, 180) if landscape else CARD
    mask = 'thumb_mask.png' if landscape else 'avatar_s.png' if person else 'poster_mask.png'
    art = 'thumb' if landscape else 'poster'

    def item(focused):
        zoom = '<animation effect="zoom" start="100" end="104" time="160" center="auto">Focus</animation>' if focused else ''
        return ('<control type="group"><left>0</left><top>8</top>%s' % zoom +
                p.image(0, 0, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + mask) +
                p.image(0, 0, w, h, '$INFO[ListItem.Art(%s)]' % art, p.WHITE, '', '>scale', p.MEDIA + mask, background=True) +
                ('' if landscape else p.image(0, 0, w, h, '$INFO[ListItem.Art(thumb)]', p.WHITE,
                                              '<visible>String.IsEmpty(ListItem.Art(poster))</visible>', '>scale', p.MEDIA + mask, background=True)) +
                (home.label(0, h + 8, w, 32, '$INFO[ListItem.Label]', 'wd_caption', p.WHITE) + home.label(0, h + 42, w, 32, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY) if person else
                 home.label(0, h + 8, w, 32, '$INFO[ListItem.Label]', 'wd_caption', p.WHITE, '<wrapmultiline>true</wrapmultiline><aligny>top</aligny>').replace('<height>32</height>', '<height>64</height>')) +
                '</control>')
    shown = 'Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating' % (ident, ident)
    # A movie shows only its own rows and every other title only the shared ones: a hidden row is never asked for, so a title never loads its cast twice.
    shown = '[%s] + %s' % (shown, where or (MOVIE if movie else NOT_MOVIE))
    gap = 24 if not person else 36
    rows_h = h + 8 + 64 + 8 + (30 if person else 0)
    return ('<control type="group"><visible>%s</visible><height>%d</height>' % (shown, 54 + rows_h) +
            # The heading shows only once the row has items: the group stays shown while the row loads (Kodi must keep loading it), and "Starring" over an empty row
            # sat there for about a second (PC test).
            home.label(LEFT, 0, 1200, 46, title, 'wd_heading', p.WHITE, '<visible>Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating</visible>' % (ident, ident)) +
            ('<control type="list" id="%d"><left>%d</left><top>54</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
             # Owner 2026-12-21: the page is kept in memory, so a row showed the last title's cast for ~5 s while this title's loaded (Dune after Night of the Living Dead).
             # A fade, not <visible>: Kodi does not load a hidden list.
             '<animation effect="fade" start="100" end="0" time="0" condition="Container(%d).IsUpdating">Conditional</animation>'
             '%s<scrolltime tween="cubic" easing="out">300</scrolltime>'
             '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>'
             '<content target="videos">$VAR[%s]</content></control>') % (
                 ident, LEFT, W - LEFT, rows_h, ident, up + down, w + gap, rows_h, item(False), w + gap, rows_h, item(True), source or 'Portrait_Info_%s' % key) +
            '</control>')


def _toward(tag, order, end):
    """The first of these rows that has something in it, else `end`: a row with nothing in it is hidden and skipped."""
    nodes = ''.join('<%s condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</%s>' % (tag, i, i, tag) for i in order)
    return nodes + (end if isinstance(end, str) else '<%s>%d</%s>' % (tag, end, tag) if end else '')


def _first(ids):
    """Down from a button: the first of the movie rows that has something in it (a movie only); else nothing, so Down on the last control stays put."""
    return ''.join('<ondown condition="%s + Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown>' % (MOVIE, i, i) for i in ids)


def details_grid():
    """Director, Writers, Studio and Released as the approved board 2 has them: a quiet label, the value beside it; a line with no value is not drawn."""
    lines = (('Director', 'ListItem.Director'), ('Writers', 'ListItem.Writer'), ('Studio', 'ListItem.Studio'), ('Released', 'ListItem.Premiered'))
    out = ''
    for name, info in lines:
        # One group per line straight in the column (a grouplist inside it would not shrink with its lines): a line with no value takes no room.
        out += ('<control type="group"><height>34</height><visible>%s + !String.IsEmpty(%s)</visible>' % (MOVIE, info) +
                home.label(LEFT, 0, 200, 34, name, 'wd_caption', p.GREY) +
                home.label(LEFT + 200, 0, COLUMN - 200, 34, '$INFO[%s]' % info, 'wd_caption', p.WHITE) + '</control>')
    return out


def chips():
    """Quality chips from what Kodi really knows of the file (library items and resolved streams); a title with no stream data has none, and none is invented."""
    def chip(x, w, text, condition):
        return ('<control type="group"><left>%d</left><top>0</top><width>%d</width><height>44</height><visible>%s</visible>' % (x, w, condition) +
                '<control type="image"><left>0</left><top>0</top><width>%d</width><height>44</height><texture border="22" colordiffuse="%s">%sround_s.png</texture></control>' % (w, p.SURFACE2, p.MEDIA) +
                '<control type="label"><left>0</left><top>0</top><width>%d</width><height>44</height><font>wd_caption</font><textcolor>%s</textcolor><align>center</align>'
                '<aligny>center</aligny><label>%s</label></control></control>' % (w, p.WHITE, p.e(text)))
    resolution = chip(0, 110, '$VAR[Windows_Movie_Resolution]', HAS_RESOLUTION)
    hdr = chip(122, 90, 'HDR', '!String.IsEmpty(ListItem.HdrType)')
    shown = '%s + [%s | !String.IsEmpty(ListItem.HdrType)]' % (MOVIE, HAS_RESOLUTION)
    return '<control type="group"><height>44</height><visible>%s</visible>%s%s</control>' % (shown, resolution, hdr)


def info_xml(original=''):
    # The column is a vertical grouplist, which does not walk down to a row list by itself (rig, review 2026-12-10: Down from Play did nothing, the
    # cast row could not be reached from the keyboard), so every row names the row above and below it, and Play / Episodes name the first row.
    ids = [p.INFO_ID + n for n in range(len(p.INFO_ROWS))]
    back = '<onup condition="String.IsEqual(ListItem.DBType,tvshow)">9010</onup><onup>8</onup>'   # a show has Episodes where a movie has Play
    rows = ''.join(row(n, key, title, land, _toward('onup', ids[:n][::-1], back), _toward('ondown', ids[n + 1:], 0))
                   for n, (key, title, _, _, _, land) in enumerate(p.INFO_ROWS))
    first = _toward('ondown', ids, 0)
    # The movie page (approved board 2 and 3, 2026-12-11): its own rows, the same Info Page content. A movie goes Up from a row to the one above it, or to Play.
    movie_rows = [(n, r) for n, r in enumerate(p.INFO_ROWS) if r[4] != 'tvshow']
    movie_ids = [MOVIE_ID + n for n, _ in movie_rows]
    rows += ''.join(row(n, key, title, land,
                        ''.join('<onup condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</onup>' % (i, i) for i in movie_ids[:k][::-1]) + '<onup>8</onup>',
                        ''.join('<ondown condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown>' % (i, i) for i in movie_ids[k + 1:]), movie=True)
                    for k, (n, (key, title, _, _, _, land)) in enumerate(movie_rows))
    movie_first = _first(movie_ids)
    art = p.image(0, 0, W, H, '$INFO[ListItem.Art(fanart)]', p.WHITE, '', '>scale', background=True)
    art += p.image(0, 0, 1250, H, 'special://skin/extras/windows/hero_left.png')
    art += p.image(0, 0, 1000, H, 'special://skin/extras/windows/hero_left.png')   # a second pass keeps the text column readable over bright art
    art += p.image(0, 520, W, 560, p.MEDIA + 'hero_fade.png')
    # The movie's poster stands at the right, as board 2 has it (and a long row scrolls past it with the column).
    # The poster and the bright art belong to the top of the page: once the focus is in a row below, the art darkens and the poster leaves (board 3 has neither).
    top = '[Control.HasFocus(8) | Control.HasFocus(9001) | Control.HasFocus(8101) | Control.HasFocus(8102) | Control.HasFocus(8103) | Control.HasFocus(8104)]'
    fade_out = '<animation effect="fade" start="100" end="0" time="200" condition="!%s">Conditional</animation>' % top
    poster = p.image(1380, 150, 392, 588, '$INFO[ListItem.Art(poster)]', p.WHITE, '<visible>%s</visible>%s' % (MOVIE, fade_out),
                     '>scale', p.MEDIA + 'poster_mask.png', background=True)
    below = ' | '.join('Control.HasFocus(%d)' % i for i in movie_ids)
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'D9000000',
                  '<visible>%s + [%s]</visible>' % (MOVIE, below))
    poster += dim
    close = p.circle_button(9001, LEFT, 26, 72, 'xmark.png', 'Close', '<ondown>8</ondown>').replace('p_btn', 'wd_button')
    # One vertical list: a long title or plot pushes the controls below it down instead of overlapping them, and the
    # whole column scrolls with the wheel. Kodi sizes a textbox with <height>auto</height>.
    auto = lambda ident, font, colour, text, visible='', maximum='': (
        '<control type="textbox"%s><left>%d</left><width>%d</width><height%s>auto</height><font>%s</font><textcolor>%s</textcolor>'
        '<label>%s</label>%s</control>' % (ident, LEFT, COLUMN, maximum, font, colour, p.e(text), visible))
    logo = ('<control type="image"><left>%d</left><width>760</width><height>200</height>'
            '<aspectratio aligny="bottom" align="left">keep</aspectratio><texture>$INFO[ListItem.Art(clearlogo)]</texture>'
            '<visible>!String.IsEmpty(ListItem.Art(clearlogo))</visible></control>' % LEFT)
    title = auto('', 'wd_title', p.WHITE, '$INFO[ListItem.Title]', '<visible>String.IsEmpty(ListItem.Art(clearlogo))</visible>', ' max="330"')
    meta_line = home.label(LEFT, 0, COLUMN, 40, meta(), 'wd_body', p.GREY)
    # Home's capsule, same sizes: one primary action per view.
    up = '<onup>9001</onup>'
    play = home.button(8, 0, 0, 240, 'Play', 'PlayMedia($ESCINFO[ListItem.FileNameAndPath])', True, up + first + movie_first, glyph=p.MEDIA + 'play.png')
    # The buttons beside Play do what the right-click menu's rows do: Download (the bundled download script, the menu's own row), Queue and Mark as watched
    # (Kodi's own actions on the item), and More, which is that menu itself (Add to library, Add to favourites, Choose source, Select player and the rest).
    movie_only = '<visible>%s</visible>' % MOVIE
    download = home.button(8101, 0, 0, 330, 'Download', DOWNLOAD, False, up + movie_first + movie_only, glyph='download.png')
    def round_button(ident, glyph, action):
        return p.circle_button(ident, 0, 0, 72, glyph, action, up + movie_first + movie_only).replace('p_btn', 'wd_button')
    # Owner 2026-12-12: only Watched, Favourite and Source (Favourites is the list, so no add-to-list button).
    favourite = round_button(8103, 'star.png', FAVOURITE)
    watched = round_button(8102, 'circle-check.png', 'Action(ToggleWatched)')
    more = round_button(8104, 'ellipsis.png', 'Action(ContextMenu)')   # Source: the right-click menu (Choose source, Select player)
    # A show has no details page: the page that Details or Info opens for a show hands straight on to its page with the episodes, the place a click goes (window
    # onload cannot do it: the item is not set yet then). Focus lands on Episodes, so its focus is the hand-off.
    episodes = home.button(9010, LEFT, 0, 300, 'Episodes', SHOW_PAGE, True, up + first + '<onfocus>%s</onfocus>' % SHOW_PAGE, glyph='tv.png')
    actions = ('<control type="grouplist"><left>%d</left><width>%d</width><height>72</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
               '<visible>!String.IsEqual(ListItem.DBType,tvshow)</visible>%s%s%s%s%s</control>'
               '<control type="group"><height>72</height><visible>String.IsEqual(ListItem.DBType,tvshow)</visible>%s</control>') % (
                   LEFT, 900, play, download, watched, favourite, more, episodes)
    plot = auto(' id="4"', 'wd_body', p.GREY, '$INFO[ListItem.Plot]')
    director = home.label(LEFT, 0, COLUMN, 40, '$INFO[ListItem.Director,Director: ]', 'wd_caption', p.GREY, '<visible>%s</visible>' % NOT_MOVIE)
    column = ('<control type="grouplist" id="5100"><left>0</left><top>%d</top><width>%d</width><bottom>0</bottom>'
              '<orientation>vertical</orientation><itemgap>18</itemgap><usecontrolcoords>true</usecontrolcoords>'
              '<scrolltime tween="cubic" easing="out">250</scrolltime><control type="image"><height>%d</height><texture /></control>%s%s%s%s%s%s%s%s%s<control type="image"><height>120</height><texture /></control></control>') % (
                  0, W, TOP, logo, title, meta_line, chips(), actions, plot, details_grid(), director, rows)
    body = ('<controls>' + p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + art + poster + column + close + '</controls>')
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows desktop title details -->\n<window><defaultcontrol always="true">8</defaultcontrol>'
           '<animation effect="fade" start="0" end="100" time="180" tween="sine" easing="out">WindowOpen</animation>'
           '<animation effect="fade" start="100" end="0" time="120" tween="sine" easing="in">WindowClose</animation>' + body + '</window>')
    ET.fromstring(xml)
    return xml


def variables_include():
    """The shared Info Page variables, which only the portrait includes carry."""
    resolution = ('<variable name="Windows_Movie_Resolution"><value condition="String.IsEqual(ListItem.VideoResolution,4k)">4K</value>'
                  '<value condition="String.IsEqual(ListItem.VideoResolution,1080)">1080p</value><value condition="String.IsEqual(ListItem.VideoResolution,720)">720p</value>'
                  '<value condition="String.IsEqual(ListItem.VideoResolution,480) | String.IsEqual(ListItem.VideoResolution,540) | String.IsEqual(ListItem.VideoResolution,576)">SD</value>'
                  '<value></value></variable>')
    return '<?xml version="1.0" encoding="UTF-8"?>\n<includes>%s%s</includes>\n' % (p.info_variables(), resolution)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    original = target / 'DialogVideoInfo.xml'
    backup = skin / 'windows-original-DialogVideoInfo.xml'
    if original.exists() and not backup.exists():
        backup.write_bytes(original.read_bytes())
    (target / 'DialogVideoInfo.xml').write_text(info_xml(), encoding='utf-8')
    (target / 'Includes_Windows.xml').write_text(variables_include(), encoding='utf-8')
    includes = ET.parse(target / 'Includes.xml')
    root = includes.getroot()
    if not any(n.tag == 'include' and n.get('file') == 'Includes_Windows.xml' for n in root):
        root.insert(0, ET.Element('include', {'file': 'Includes_Windows.xml'}))
        includes.write(target / 'Includes.xml', encoding='utf-8', xml_declaration=True)
    return ['DialogVideoInfo.xml', 'Includes_Windows.xml']
