"""Windows-only landscape title details (the page opened by a click on a movie or show).

Replaces Fuse's stock Video info dialog in this skin copy only. Keeps the shared page's contract: Play is control 8,
Episodes (shows) 9010, Close 9001, and the Info Page rows are the lists 5101+ filled from the shared
Portrait_Info_* variables (copied into a Windows include, because landscape does not read the portrait includes).
Reuses portrait.py tokens and helpers and home.py's desktop fonts. No new colour, radius or button style.

An item of an OUTSIDE add-on (Version 1.2: not the library, not an add-on the app ships) gets the same page with its own controls, shown on $EXP[Windows_Outside]:
only what works for it. Its ids: Play 8201, Episodes 8202, Open 8203, Favourite 8204, cast 50 (Kodi fills that list from the item itself). None of them is 8: Kodi's own
code also acts on a press of 8. Every other control on the page is hidden for it, and all of these are hidden for our own titles.
"""
from pathlib import Path
import importlib.util
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import home
from reimagined_wordsui import X, maybe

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
FAVOURITE = ('RunScript(service.kodi.windows.bootstrap,favourite,kind=media,$ESCINFO[ListItem.Title,title=],'
             '$ESCINFO[ListItem.FileNameAndPath,path=],$ESCINFO[ListItem.Art(poster),thumb=])')
ONLY_ICON = 'String.IsEmpty(ListItem.Art(poster)) + String.IsEmpty(ListItem.Art(thumb)) + !String.IsEmpty(ListItem.Icon) + !String.StartsWith(ListItem.Icon,Default)'      # some lists give a person's photo as the icon alone
PERSON = 210         # the movie page's round cast and crew portraits
MOVIE_VIDEO = (344, 194)
# ---- outside add-ons
_spec = importlib.util.spec_from_file_location('windows_addon_browse', str(HERE.parent / 'service.kodi.windows.bootstrap/addon_browse.py'))
_browse = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_browse)
OWN = _browse.OWN                       # every add-on the app ships that can list folders: one list for the browsing pages and this page
EXPRESSION = 'Windows_Outside'
OUT = '$EXP[%s]' % EXPRESSION
PLAY_OUT, EPISODES_OUT, OPEN_OUT, STAR_OUT, CAST_OUT = 8201, 8202, 8203, 8204, 50
OUT_BUTTONS = (PLAY_OUT, EPISODES_OUT, OPEN_OUT, STAR_OUT)
SEASONED = '[String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season)]'
# The add-on said this entry is not a video but something it runs itself (its own source list, a message): Kodi runs such an entry on a click, so Play does too.
RUNS = ('!ListItem.IsFolder + String.StartsWith(ListItem.FileNameAndPath,plugin://) + [String.IsEmpty(ListItem.Property(IsPlayable)) | '
        'String.IsEqual(ListItem.Property(IsPlayable),false) | String.IsEqual(ListItem.Property(IsPlayable),0)]')
CLOSE_PAGE = 'Dialog.Close(movieinformation)'
SHOWN = {PLAY_OUT: '!ListItem.IsFolder', EPISODES_OUT: 'ListItem.IsFolder + ' + SEASONED, OPEN_OUT: 'ListItem.IsFolder + !' + SEASONED, STAR_OUT: '[ListItem.IsFolder | ![%s]]' % RUNS}


def outside_expression():
    """True for an item of an add-on the app does not ship. The item's own address decides, wherever it is shown; an add-on that lists plain web addresses is known by the
    folder the page was opened from. A library title (it has a database id) is always ours, whatever file it points at."""
    ours = ' | '.join('String.StartsWith(ListItem.FolderPath,plugin://%s/)' % name for name in OWN)
    listed = ' | '.join('String.IsEqual(Container.PluginName,%s)' % name for name in OWN)
    plugin = 'String.StartsWith(ListItem.FolderPath,plugin://)'
    return ('String.IsEmpty(ListItem.DBID) + [[%s + ![%s]] | [!%s + !String.IsEmpty(ListItem.FolderPath) + !String.IsEmpty(Container.PluginName) + ![%s]]]' % (plugin, ours, plugin, listed))


SHOW_PAGE = 'ActivateWindow(Videos,$ESCINFO[ListItem.FolderPath],return)'
SHOW_PATH = 'kw.show.path'


def show_page():
    """Episodes. Kodi refuses to open a window while this page, a dialog of its, is up ("refused because there are active modal dialogs"), so the button did
    nothing (2026-12-24): the address is noted first, because the item is gone once the page is closed."""
    path = '$ESCINFO[Window(Home).Property(%s)]' % SHOW_PATH
    return [('', 'SetProperty(%s,$ESCINFO[ListItem.FolderPath],Home)' % SHOW_PATH), ('', 'Dialog.Close(movieinformation,true)'),
            ('Window.IsActive(videos)', 'Container.Update(%s)' % path), ('!Window.IsActive(videos)', 'ActivateWindow(Videos,%s,return)' % path)]
DOWNLOAD = ('RunScript(service.kodi.ios.bootstrap,download,kind=movie,tmdb=$INFO[ListItem.UniqueID(tmdb)],'
            '$ESCINFO[ListItem.Title,title=],year=$INFO[ListItem.Year],$ESCINFO[ListItem.FolderPath,path=])')   # the right-click menu's Download row (bundled download.py)


def meta():
    green = '[COLOR %s]$INFO[ListItem.Rating,★ ,  ][/COLOR]' % p.GREEN
    return green + '$INFO[ListItem.Year]$INFO[ListItem.Genre,  ·  ]$INFO[ListItem.Duration(mins),  ·  ,m]$INFO[ListItem.MPAA,  ·  ]'


def outside_play():
    """The add-on's own entry, exactly as Kodi would start it: played, or run when the add-on said it is not a video. The page closes behind it, as Kodi's own Play does."""
    return [('![%s]' % RUNS, 'PlayMedia($ESCINFO[ListItem.FileNameAndPath])'), (RUNS, 'RunPlugin($ESCINFO[ListItem.FileNameAndPath])'), ('', CLOSE_PAGE)]


def outside_open():
    """The add-on's own list. Inside the Videos window Container.Update keeps the list we came from in the history, so Back returns to the same row (ActivateWindow on the
    window that is already open would drop it); from any other window (a favourite on Home) the Videos window opens on it and Back leaves it again."""
    videos = 'Window.IsActive(videos)'
    return [(videos, 'Container.Update($ESCINFO[ListItem.FolderPath])'), ('!' + videos, SHOW_PAGE), ('', CLOSE_PAGE)]


def outside_star():
    """Kodi's favourite of the entry: a folder opens, a video plays. An entry the add-on runs itself cannot be a favourite that plays, so it has no star (SHOWN)."""
    call = 'RunScript(service.kodi.windows.bootstrap,favourite,%s$ESCVAR[Windows_Outside_Title,title=],$ESCINFO[%s,path=],$ESCVAR[Windows_Outside_Thumb,thumb=])'
    return [('ListItem.IsFolder', call % ('', 'ListItem.FolderPath')), ('!ListItem.IsFolder', call % ('kind=media,', 'ListItem.FileNameAndPath'))]


def clicks(xml, ident, actions):
    """The shared button helpers take one action: give the button its conditional ones."""
    one = '<onclick>%d</onclick>' % ident
    if xml.count(one) != 1:
        raise ValueError('button %d' % ident)
    return xml.replace(one, ''.join('<onclick%s>%s</onclick>' % (' condition="%s"' % p.e(c) if c else '', p.e(a)) for c, a in actions))


RING = 'wd_focus_72.png'


def keys(xml, ident, left=(), right=()):
    """Left and Right for a button of the actions row, and a blue outline while it has focus. Each button sits in its own group, so Kodi's row never chained them: from
    Play the arrows did nothing and Download, Watched, Favourite and Source could not be reached (2026-12-24). The outline is the boards' focus (blue ring, black gap),
    drawn inside the button's own 72 px: the row clips whatever stands outside it. left / right: [(condition, id)]."""
    start = xml.index('<control type="button" id="%d">' % ident)
    end = xml.index('</control>', start)
    moves = ''.join('<%s%s>%d</%s>' % (tag, ' condition="%s"' % p.e(c) if c else '', i, tag) for tag, pairs in (('onleft', left), ('onright', right)) for c, i in pairs)
    xml = xml[:end] + moves + xml[end:]
    button = xml[start:end]
    w, h = (int(button.split('<%s>' % k)[1].split('<')[0]) for k in ('width', 'height'))
    ring = p.image(0, 0, w, h, p.MEDIA + RING, p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident, border=h // 2)
    last = xml.rindex('</control>')
    return xml[:last] + ring + xml[last:]


def ring_picture(size=72):
    """A capsule's focus (72 px unless a control is another height): 6 px blue, 6 px black, clear inside. Stretched with border 36 it stays a capsule at any width."""
    gap, blue = 6, (0x0A, 0x84, 0xFF)

    def pixel(x, y):
        outer, middle, inner = (p.coverage(x, y, size, size, size / 2, inset) for inset in (0, gap, 2 * gap))
        alpha = max(outer - inner, 0.0)
        share = max(outer - middle, 0.0) / alpha if alpha else 0.0
        return tuple(int(c * share) for c in blue) + (int(255 * alpha),)
    return p.png(size, size, pixel)


def outside_first():
    """From the cast or Close back to the one main button this item has."""
    return ''.join('<onup condition="%s + %s">%d</onup>' % (OUT, SHOWN[i], i) for i in (PLAY_OUT, EPISODES_OUT, OPEN_OUT))


def outside_actions():
    extra = lambda ident: '<onup>9001</onup><ondown condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown><visible>%s</visible>' % (CAST_OUT, CAST_OUT, SHOWN[ident])
    # keys() puts the ring at the end of what it is given, so each button goes through it alone: given all four, every ring landed in the star's group and
    # the star sat in a long empty pill (2026-12-24).
    buttons = ''.join(keys(button, ident, right=[('', STAR_OUT)]) for ident, button in (
        (PLAY_OUT, clicks(home.button(PLAY_OUT, 0, 0, 240, X('Play'), str(PLAY_OUT), True, extra(PLAY_OUT), glyph=p.MEDIA + 'play.png'), PLAY_OUT, outside_play())),
        (EPISODES_OUT, clicks(home.button(EPISODES_OUT, 0, 0, 300, X('Episodes'), str(EPISODES_OUT), True, extra(EPISODES_OUT), glyph='tv.png'), EPISODES_OUT, outside_open())),
        (OPEN_OUT, clicks(home.button(OPEN_OUT, 0, 0, 240, X('Open'), str(OPEN_OUT), True, extra(OPEN_OUT), glyph='folder.png'), OPEN_OUT, outside_open()))))
    star = clicks(p.circle_button(STAR_OUT, 0, 0, 72, 'star.png', str(STAR_OUT), extra(STAR_OUT)).replace('p_btn', 'wd_button'), STAR_OUT, outside_star())
    buttons += keys(star, STAR_OUT, left=[(SHOWN[i], i) for i in (PLAY_OUT, EPISODES_OUT, OPEN_OUT)])
    return ('<control type="grouplist"><left>%d</left><width>900</width><height>72</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
            '<visible>%s</visible>%s</control>' % (LEFT, OUT, buttons))


T = lambda name: 'Window(home).Property(AB.T.%s)' % name       # addon_meta.py: TMDb's facts for this entry, for what the add-on leaves out


def outside_text():
    """The lines that name the item: its label when the add-on gave no title, the show an episode belongs to, and the facts there are (nothing for a missing one)."""
    show = 'String.IsEmpty(ListItem.TVShowTitle)'
    return ('<control type="textbox"><left>%d</left><width>%d</width><height max="330">auto</height><font>wd_title</font><textcolor>%s</textcolor><label>$INFO[ListItem.Label]</label>'
            '<visible>%s + String.IsEmpty(ListItem.Title) + String.IsEmpty(ListItem.Art(clearlogo))</visible></control>' % (LEFT, COLUMN, p.WHITE, OUT) +
            home.label(LEFT, 0, COLUMN, 40, '$INFO[ListItem.TVShowTitle]$INFO[ListItem.Season,  ·  S]$INFO[ListItem.Episode, E]', 'wd_body', p.WHITE,
                       '<visible>%s + !%s + [String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,episode)]</visible>' % (OUT, show)) +
            home.label(LEFT, 0, COLUMN, 40, ''.join('$VAR[Windows_Outside_%s]' % name for name, _, _, _ in FACTS), 'wd_body', p.GREY,
                       '<visible>%s + [%s]</visible>' % (OUT, ' | '.join('!String.IsEmpty(%s)' % i for name, info, _, _ in FACTS for i in sources(name, info)))) +
            '<control type="textbox"><left>%d</left><width>%d</width><height>auto</height><font>wd_body</font><textcolor>%s</textcolor><label>$INFO[%s]</label><visible>%s</visible></control>'
            % (LEFT, COLUMN, p.GREY, T('Plot'), '%s + String.IsEmpty(ListItem.Plot) + !String.IsEmpty(%s)' % (OUT, T('Plot'))))


def sources(name, info):
    """Where a fact can come from: the add-on, then TMDb."""
    return (info,) if name == 'Mpaa' else (info, T(name))


FACTS = (('Rating', 'ListItem.Rating', '[COLOR %s]★ ' % p.GREEN, '[/COLOR]'), ('Year', 'ListItem.Year', '', ''), ('Genre', 'ListItem.Genre', '', ''),
         ('Length', 'ListItem.Duration(mins)', '', 'm'), ('Mpaa', 'ListItem.MPAA', '', ''))


def outside_art():
    """Poster at the right for every kind of item; the entry's own picture when it has no poster; nothing at all (no empty box) when it has neither. The page darkens for the cast."""
    focus = 'Control.HasFocus(%d)' % CAST_OUT
    fade = '<animation effect="fade" start="100" end="0" time="200" condition="%s">Conditional</animation>' % focus
    poster = p.image(1380, 150, 392, 588, '$INFO[ListItem.Art(poster)]', p.WHITE, '<visible>%s + !String.IsEmpty(ListItem.Art(poster))</visible>%s' % (OUT, fade),
                     '>scale', p.MEDIA + 'poster_mask.png', background=True)
    thumb = 'ListItem.Art(thumb)'
    poster += p.image(1132, 150, 640, 360, '$INFO[%s]' % thumb, p.WHITE,
                      '<visible>%s + String.IsEmpty(ListItem.Art(poster)) + String.IsEmpty(%s) + !String.IsEmpty(%s) + !String.StartsWith(%s,Default)</visible>%s' % (OUT, T('Poster'), thumb, thumb, fade),
                      ' align="right" aligny="top">keep', background=True)
    poster += p.image(1380, 150, 392, 588, '$INFO[%s]' % T('Poster'), p.WHITE, '<visible>%s + String.IsEmpty(ListItem.Art(poster)) + !String.IsEmpty(%s)</visible>%s' % (OUT, T('Poster'), fade),
                      '>scale', p.MEDIA + 'poster_mask.png', background=True)
    return poster + p.image(0, 0, W, H, p.MEDIA + 'white.png', 'D9000000', '<visible>%s + %s</visible>' % (OUT, focus))


def outside_cast():
    """The cast the add-on itself gave (Kodi fills list 50), drawn like the movie page's Starring row; no row when it gave none. Nothing is looked up anywhere."""
    xml = row(0, 'cast', 'Starring', False, outside_first(), '', movie=True, ident=CAST_OUT, where=OUT)
    return xml.replace('<content target="videos">$VAR[Portrait_Info_cast]</content>', '')


def row(n, key, title, landscape, up='', down='', movie=False, ident=None, source=None, where=None):
    """One shared Info row. movie=True draws the movie page's version (its own id, 5201 + n): the same content, a movie-sized card."""
    ident = ident or (MOVIE_ID if movie else p.INFO_ID) + n
    person = movie and key in ('cast', 'crew')
    w, h = MOVIE_VIDEO if movie and landscape else (PERSON, PERSON) if person else POSTER if movie else (320, 180) if landscape else CARD
    mask = 'thumb_mask.png' if landscape else 'avatar_s.png' if person else 'poster_mask.png'
    art = 'thumb' if landscape else 'poster'
    # A round portrait cuts its 2:3 photo to the square first and lays the circle on that (as on the actor page). Without scalediffuse="false" the circle covers the whole
    # photo before the cut, and its top and bottom come out flat.
    fit = ' aligny="top" scalediffuse="false">scale' if person else '>scale'

    def item(focused):
        zoom = '<animation effect="zoom" start="100" end="104" time="160" center="auto">Focus</animation>' if focused else ''
        return ('<control type="group"><left>0</left><top>8</top>%s' % zoom +
                p.image(0, 0, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + mask) +
                (p.image(0, 0, w, h, p.MEDIA + 'show_person.png', p.WHITE) if person else '') +      # no photo: the show page's quiet figure, not an empty circle
                p.image(0, 0, w, h, '$INFO[ListItem.Art(%s)]' % art, p.WHITE, '', fit, p.MEDIA + mask, background=True) +
                ('' if landscape else p.image(0, 0, w, h, '$INFO[ListItem.Art(thumb)]', p.WHITE,
                                              '<visible>String.IsEmpty(ListItem.Art(poster))</visible>', fit, p.MEDIA + mask, background=True)) +
                (p.image(0, 0, w, h, '$INFO[ListItem.Icon]', p.WHITE, '<visible>%s</visible>' % ONLY_ICON, fit, p.MEDIA + mask, background=True) if person else '') +
                (home.label(0, h + 8, w, 32, '$INFO[ListItem.Label]', 'wd_caption', p.WHITE) + home.label(0, h + 42, w, 32, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY) if person else
                 home.label(0, h + 8, w, 32, '$INFO[ListItem.Label]', 'wd_caption', p.WHITE, '<wrapmultiline>true</wrapmultiline><aligny>top</aligny>').replace('<height>32</height>', '<height>64</height>')) +
                '</control>')
    shown = 'Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating' % (ident, ident)
    # A movie shows only its own rows and every other title only the shared ones: a hidden row is never asked for, so a title never loads its cast twice.
    shown = '[%s] + %s' % (shown, where or (MOVIE if movie else NOT_MOVIE))
    gap = 24 if not person else 36
    # A video in the row plays in the skin's trailer window, on top of this page: left to Kodi it played underneath the page, sound and no picture (2026-12-23).
    opens = __import__('trailer').opens(ident) if key == 'videos' else __import__('person').opens(ident, key) if key in ('cast', 'crew') else ''     # our own pages on top of this one
    rows_h = h + 8 + 64 + 8 + (30 if person else 0)
    return ('<control type="group"><visible>%s</visible><height>%d</height>' % (shown, 54 + rows_h) +
            # The heading shows only once the row has items: the group stays shown while the row loads (Kodi must keep loading it), and "Starring" over an empty row
            # sat there for about a second (PC test).
            home.label(LEFT, 0, 1200, 46, maybe(title), 'wd_heading', p.WHITE, '<visible>Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating</visible>' % (ident, ident)) +
            ('<control type="list" id="%d"><left>%d</left><top>54</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
             # Owner 2026-12-21: the page is kept in memory, so a row showed the last title's cast for ~5 s while this title's loaded (Dune after Night of the Living Dead).
             # A fade, not <visible>: Kodi does not load a hidden list.
             '<animation effect="fade" start="100" end="0" time="0" condition="Container(%d).IsUpdating">Conditional</animation>'
             '%s%s<scrolltime tween="cubic" easing="out">300</scrolltime>'
             '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>'
             '<content target="videos">$VAR[%s]</content></control>') % (
                 ident, LEFT, W - LEFT, rows_h, ident, up + down, opens, w + gap, rows_h, item(False), w + gap, rows_h, item(True), source or 'Portrait_Info_%s' % key) +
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
                home.label(LEFT, 0, 200, 34, maybe(name), 'wd_caption', p.GREY) +
                home.label(LEFT + 200, 0, COLUMN - 200, 34, '$INFO[%s]' % info, 'wd_caption', p.WHITE) + '</control>')
    return out


def chips():
    """Quality chips from what Kodi really knows of the file (library items and resolved streams); a title with no stream data has none, and none is invented."""
    def chip(x, w, text, condition):
        return ('<control type="group"><left>%d</left><top>0</top><width>%d</width><height>44</height><visible>%s</visible>' % (x, w, condition) +
                '<control type="image"><left>0</left><top>0</top><width>%d</width><height>44</height><texture border="22" colordiffuse="%s">%sround_s.png</texture></control>' % (w, p.SURFACE2, p.MEDIA) +
                '<control type="label"><left>0</left><top>0</top><width>%d</width><height>44</height><font>wd_caption</font><textcolor>%s</textcolor><align>center</align>'
                '<aligny>center</aligny><label>%s</label></control></control>' % (w, p.WHITE, p.e(text)))
    resolution = chip(LEFT, 110, '$VAR[Windows_Movie_Resolution]', HAS_RESOLUTION)      # the page's own margin, as the title above and Play below
    hdr = chip(LEFT + 122, 90, 'HDR', '!String.IsEmpty(ListItem.HdrType)')
    shown = '%s + [%s | !String.IsEmpty(ListItem.HdrType)]' % (MOVIE, HAS_RESOLUTION)
    return '<control type="group"><height>44</height><visible>%s</visible>%s%s</control>' % (shown, resolution, hdr)


def info_xml(original='', outside=True):
    """The page. outside=False leaves out everything for outside add-ons: the page as our own titles have it (the tests compare the two)."""
    own = (lambda cond: '%s + !%s' % (cond, OUT)) if outside else (lambda cond: cond)
    only_own = '<visible>!%s</visible>' % OUT if outside else ''
    # The column is a vertical grouplist, which does not walk down to a row list by itself (rig, review 2026-12-10: Down from Play did nothing, the
    # cast row could not be reached from the keyboard), so every row names the row above and below it, and Play / Episodes name the first row.
    ids = [p.INFO_ID + n for n in range(len(p.INFO_ROWS))]
    back = '<onup condition="String.IsEqual(ListItem.DBType,tvshow)">9010</onup><onup>8</onup>'   # a show has Episodes where a movie has Play
    rows = ''.join(row(n, key, title, land, _toward('onup', ids[:n][::-1], back), _toward('ondown', ids[n + 1:], 0), where=own(NOT_MOVIE))
                   for n, (key, title, _, _, _, land) in enumerate(p.INFO_ROWS))
    first = _toward('ondown', ids, 0)
    # The movie page (approved board 2 and 3, 2026-12-11): its own rows, the same Info Page content. A movie goes Up from a row to the one above it, or to Play.
    movie_rows = [(n, r) for n, r in enumerate(p.INFO_ROWS) if r[4] != 'tvshow']
    movie_ids = [MOVIE_ID + n for n, _ in movie_rows]
    rows += ''.join(row(n, key, title, land,
                        ''.join('<onup condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</onup>' % (i, i) for i in movie_ids[:k][::-1]) + '<onup>8</onup>',
                        ''.join('<ondown condition="Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown>' % (i, i) for i in movie_ids[k + 1:]), movie=True, where=own(MOVIE))
                    for k, (n, (key, title, _, _, _, land)) in enumerate(movie_rows))
    movie_first = _first(movie_ids)
    art = p.image(0, 0, W, H, '$INFO[ListItem.Art(fanart)]', p.WHITE, '', '>scale', background=True)
    if outside:
        art += p.image(0, 0, W, H, '$INFO[%s]' % T('Fanart'), p.WHITE, '<visible>%s + String.IsEmpty(ListItem.Art(fanart)) + !String.IsEmpty(%s)</visible>' % (OUT, T('Fanart')), '>scale', background=True)
    art += p.image(0, 0, 1250, H, 'special://skin/extras/windows/hero_left.png')
    art += p.image(0, 0, 1000, H, 'special://skin/extras/windows/hero_left.png')   # a second pass keeps the text column readable over bright art
    art += p.image(0, 520, W, 560, p.MEDIA + 'hero_fade.png')
    # The movie's poster stands at the right, as board 2 has it (and a long row scrolls past it with the column).
    # The poster and the bright art belong to the top of the page: once the focus is in a row below, the art darkens and the poster leaves (board 3 has neither).
    top = '[Control.HasFocus(8) | Control.HasFocus(9001) | Control.HasFocus(8101) | Control.HasFocus(8102) | Control.HasFocus(8103)]'
    fade_out = '<animation effect="fade" start="100" end="0" time="200" condition="!%s">Conditional</animation>' % top
    poster = p.image(1380, 150, 392, 588, '$INFO[ListItem.Art(poster)]', p.WHITE, '<visible>%s</visible>%s' % (own(MOVIE), fade_out),
                     '>scale', p.MEDIA + 'poster_mask.png', background=True)
    below = ' | '.join('Control.HasFocus(%d)' % i for i in movie_ids)
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'D9000000',
                  '<visible>%s + [%s]</visible>' % (MOVIE, below))
    poster += dim + (outside_art() if outside else '')
    # An add-on's own item has neither Play (8) nor Episodes (9010): the page starts on the one main button it has, and Down from Close goes there.
    outside_start = ''.join('<onfocus condition="%s">SetFocus(%d)</onfocus>' % (p.e('%s + %s' % (OUT, SHOWN[i])), i) for i in (PLAY_OUT, EPISODES_OUT, OPEN_OUT)) if outside else ''
    close = p.circle_button(9001, LEFT, 26, 72, 'xmark.png', X('Close'), (outside_first().replace('onup', 'ondown') if outside else '') + '<ondown condition="%s">9010</ondown><ondown>8</ondown>' % p.e(own('String.IsEqual(ListItem.DBType,tvshow)'))).replace('p_btn', 'wd_button')
    close = keys(close, 9001)
    # One vertical list: a long title or plot pushes the controls below it down instead of overlapping them, and the
    # whole column scrolls with the wheel. Kodi sizes a textbox with <height>auto</height>.
    auto = lambda ident, font, colour, text, visible='', maximum='': (
        '<control type="textbox"%s><left>%d</left><width>%d</width><height%s>auto</height><font>%s</font><textcolor>%s</textcolor>'
        '<label>%s</label>%s</control>' % (ident, LEFT, COLUMN, maximum, font, colour, p.e(text), visible))
    logo = ('<control type="image"><left>%d</left><width>760</width><height>200</height>'
            '<aspectratio aligny="bottom" align="left">keep</aspectratio><texture>$INFO[ListItem.Art(clearlogo)]</texture>'
            '<visible>!String.IsEmpty(ListItem.Art(clearlogo))</visible></control>' % LEFT)
    title = auto('', 'wd_title', p.WHITE, '$INFO[ListItem.Title]', '<visible>String.IsEmpty(ListItem.Art(clearlogo))%s</visible>' % (' + ![%s + String.IsEmpty(ListItem.Title)]' % OUT if outside else ''), ' max="330"')
    meta_line = home.label(LEFT, 0, COLUMN, 40, meta(), 'wd_body', p.GREY, only_own) + (outside_text() if outside else '')
    # Home's capsule, same sizes: one primary action per view.
    up = '<onup>9001</onup>'
    # Control 8 is Kodi's own Play of this window: it closes the page and starts the film by itself. A PlayMedia here as well started it a second time, right after the first had
    # opened (laptop, 2026-12-31: a kept link was opened twice, Kodi stood still for 7 s and the link failed).
    play = home.button(8, 0, 0, 240, X('Play'), 'noop', True,
                       # A movie's hidden show rows can hold items too, and Kodi takes the first Down that fits: Down did nothing (2026-12-24). Episodes and seasons only.
                       up + first.replace('condition="', 'condition="%s + ' % NOT_MOVIE) + movie_first +
                       '<onfocus condition="%s">SetFocus(9010)</onfocus>' % p.e(own('String.IsEqual(ListItem.DBType,tvshow)')) +
                       outside_start, glyph=p.MEDIA + 'play.png')
    # The buttons beside Play do what the right-click menu's rows do: Download (the bundled download script, the menu's own row), Queue and Mark as watched
    # (Kodi's own actions on the item), and More, which is that menu itself (Add to library, Add to favourites, Choose source, Select player and the rest).
    movie_only = '<visible>%s</visible>' % MOVIE
    download = home.button(8101, 0, 0, 330, X('Download'), DOWNLOAD, False, up + movie_first + '<visible>%s + %s</visible>' % (MOVIE, p.DOWNLOAD_ONE_SHOWN), glyph='download.png')
    def round_button(ident, glyph, action):
        return p.circle_button(ident, 0, 0, 72, glyph, action, up + movie_first + movie_only).replace('p_btn', 'wd_button')
    # Owner 2026-12-12: only Watched, Favourite and Source (Favourites is the list, so no add-to-list button).
    favourite = round_button(8103, 'star.png', FAVOURITE)
    watched = round_button(8102, 'circle-check.png', 'Action(ToggleWatched)')
    # No "..." button: Kodi opens no right-click menu over its video information window, so Action(ContextMenu) there did nothing (2026-12-24, twice by hand).
    movie_download = MOVIE + ' + ' + p.DOWNLOAD_ONE_SHOWN      # hidden: the arrows step from Play to Watched and back
    play = keys(play, 8, right=[(movie_download, 8101), (MOVIE, 8102)])
    download = keys(download, 8101, [('', 8)], [('', 8102)])
    watched = keys(watched, 8102, [(p.DOWNLOAD_ONE_SHOWN, 8101), ('', 8)], [('', 8103)])
    favourite = keys(favourite, 8103, [('', 8102)])
    # A show has no details page: the page that Details or Info opens for a show hands straight on to its page with the episodes, the place a click goes (window
    # onload cannot do it: the item is not set yet then). Focus lands on Episodes, so its focus is the hand-off.
    episodes = clicks(home.button(9010, LEFT, 0, 300, X('Episodes'), '9010', True, up + first, glyph='tv.png'), 9010, show_page())
    episodes = keys(episodes, 9010)
    actions = ('<control type="grouplist"><left>%d</left><width>%d</width><height>72</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
               '<visible>%s</visible>%s%s%s%s</control>'
               '<control type="group"><height>72</height><visible>%s</visible>%s</control>') % (
                   LEFT, 900, own('!String.IsEqual(ListItem.DBType,tvshow)'), play, download, watched, favourite, own('String.IsEqual(ListItem.DBType,tvshow)'), episodes)
    if outside:
        actions += outside_actions()
    plot = auto(' id="4"', 'wd_body', p.GREY, '$INFO[ListItem.Plot]', '<visible>![%s + String.IsEmpty(ListItem.Plot)]</visible>' % OUT if outside else '')
    director = home.label(LEFT, 0, COLUMN, 40, '$INFO[ListItem.Director,%s: ]' % X('Director'), 'wd_caption', p.GREY, '<visible>%s%s</visible>' % (NOT_MOVIE, ' + ![%s + String.IsEmpty(ListItem.Director)]' % OUT if outside else ''))
    if outside:
        rows = outside_cast() + rows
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
    out = '<expression name="%s">%s</expression>' % (EXPRESSION, outside_expression())
    before = []
    for name, info, prefix, suffix in FACTS:       # "  ·  " only between two facts that are there; the rating stands apart by its colour, as on our own page
        earlier = ' | '.join('!String.IsEmpty(%s)' % i for i in before)
        out += ('<variable name="Windows_Outside_%s">' % name +
                ''.join(('<value condition="!String.IsEmpty(%s) + [%s]">  ·  %s$INFO[%s]%s</value>' % (i, earlier, prefix, i, suffix) if before else '') +
                        '<value condition="!String.IsEmpty(%s)">%s$INFO[%s]%s</value>' % (i, prefix, i, suffix) for i in sources(name, info)) + '<value></value></variable>')
        before.extend(sources(name, info))
    out += ('<variable name="Windows_Outside_Title"><value condition="!String.IsEmpty(ListItem.Title)">$INFO[ListItem.Title]</value><value>$INFO[ListItem.Label]</value></variable>'
            '<variable name="Windows_Outside_Thumb"><value condition="!String.IsEmpty(ListItem.Art(poster))">$INFO[ListItem.Art(poster)]</value><value>$INFO[ListItem.Art(thumb)]</value></variable>')
    return '<?xml version="1.0" encoding="UTF-8"?>\n<includes>%s%s%s</includes>\n' % (p.info_variables(lambda key, setting: '!Skin.HasSetting(%s)' % setting), resolution, out)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    (media / RING).write_bytes(ring_picture())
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
