"""Windows only: the Movies and TV pages' pictures go into Kodi's picture cache in the background, once Home has settled (owner 2026-12-18, fresh build:
"tv rows and movie rows are slow to load but home page is perfect apon startup").

Home is quick on a first start because the start-up screen waits for its hero and first rows. The Movies and TV pages have no such wait: their rows come from saved
copies in under half a second when the tab opens, but every picture is downloaded the first time the page is shown. Kodi never loads a list that is not visible, so
those rows hold nothing to read until the tab is opened (measured 2026-12-18: Container(15001..).IsUpdating stays true with 0 items while Home is shown).

So this reads what the rows WILL show from the same saved copies the rows are served from: the skin's row variables (Includes_Portrait.xml, Portrait_Cache_Hero_<tab>
and Portrait_Cache_Row_<tab>_<n> for list <tab base>+n) name the listing key (plugin.video.kodi.ios.watch ?action=cached&key=<key>), and the listing file
(addon_data/plugin.video.kodi.ios.watch/listings/<key>.json) holds each item's art. For each row it takes the picture the row draws (the skin's choice per row from
Home.xml: landscape, else fanart, else poster for the wide rows; the poster for the poster rows; fanart for the hero) and opens it as image://<address>/ through Kodi's
file layer. Kodi's image file opens a picture by putting it in the picture cache first (CImageFile::Open: CheckCachedImage, else CacheImage), so the page later
draws it from disk.

It never stands in front of anything: it starts only after Home has been quiet for QUIET seconds, takes one picture at a time with a pause between, stops while a video
plays, a dialog is open or Home is not on top, and stops for good at CAP pictures. Compatible with Kodi's embedded Python 3.8."""
import json
import os
import re
import time
from urllib.parse import quote

TABS = (('movies', 14000, 15000), ('tv', 24000, 25000))   # the hero's list id, and the base the rows' list ids count from (row n is base + n)
PER_ROW = 10        # the posters one screen shows, plus a few
HEROES = 5          # the hero turns through its first items
CAP = 240           # pictures a session warms at most
QUIET = 4.0         # seconds Home has been on top and still before the first picture
PAUSE = 0.15        # seconds between pictures: a low-priority trickle, never a burst
POLL = 1.0
LISTINGS = os.path.join('addon_data', 'plugin.video.kodi.ios.watch', 'listings')


def row_kinds(home_xml):
    """{list id: 'wide' | 'poster'} from the skin's Home.xml: a row whose item layout draws ListItem.Art(landscape) is wide (landscape, else fanart, else
    poster, as the layout's own visible conditions choose); one that draws only the poster is a poster row."""
    kinds = {}
    for match in re.finditer(r'<control type="(?:list|panel|fixedlist|wraplist)" id="(\d+)"', home_xml):
        start = match.end()
        end = home_xml.find('<focusedlayout', start)
        layout = home_xml[start:end if end > 0 else start + 4000]
        if 'ListItem.Art(landscape)' in layout:
            kinds[int(match.group(1))] = 'wide'
        elif 'ListItem.Art(poster)' in layout:
            kinds[int(match.group(1))] = 'poster'
    return kinds


def row_keys(includes_xml):
    """{list id: listing key} for the Movies and TV heroes and rows whose skin variable is served from a saved listing."""
    keys = {}
    for tab, hero, base in TABS:
        pattern = r'<variable name="Portrait_Cache_(Hero|Row)_%s(?:_(\d+))?">(.*?)</variable>' % tab
        for kind, number, body in re.findall(pattern, includes_xml, re.S):
            found = re.search(r'action=cached&(?:amp;)?key=([\w.]+)', body)
            if not found:
                continue
            keys[hero if kind == 'Hero' else base + int(number or 0)] = found.group(1)
    return keys


def pick(art, kind):
    """The address the row will draw, or ''."""
    if kind == 'hero':
        return art.get('fanart', '')
    if kind == 'wide':
        return art.get('landscape') or art.get('fanart') or art.get('poster') or ''
    return art.get('poster', '')


def cache_path(url):
    """Kodi's image:// form of an address (opening it puts the picture in the picture cache); an address already in that form is kept."""
    if url.startswith('image://'):
        return url
    return 'image://%s/' % quote(url, safe='')


def web(url):
    return url.startswith(('http://', 'https://', 'image://http'))


def quiet(xbmc):
    return bool(xbmc.getCondVisibility('Window.IsActive(home) + !Player.HasVideo + !System.HasActiveModalDialog'))


def read_listing(folder, key):
    try:
        with open(os.path.join(folder, key + '.json'), encoding='utf-8') as stream:
            return (json.load(stream) or {}).get('items') or []
    except (OSError, ValueError, AttributeError):
        return []


def wanted(kinds, keys, folder, per_row=PER_ROW, heroes=HEROES, read=read_listing):
    """[(tab, address)] in the order the pages show them: each tab's hero, then its rows from the top."""
    out = []
    for tab, hero, base in TABS:
        lists = [(hero, 'hero', heroes)] + [(ident, kinds[ident], per_row) for ident in sorted(keys) if base < ident < base + 1000 and ident in kinds]
        for ident, kind, limit in lists:
            if ident not in keys:
                continue
            for item in read(folder, keys[ident])[:limit]:
                url = pick(item.get('art') or {}, kind)
                if url and web(url):
                    out.append((tab, url))
    return out


def warm(open_file, url):
    """Open the picture through Kodi's image file once (that caches it); False when Kodi could not."""
    try:
        handle = open_file(cache_path(url))
        handle.close()
        return True
    except Exception:
        return False


def run(xbmc, xbmcvfs, monitor, skin_folder, profile, log, clock=time.monotonic):
    try:
        with open(os.path.join(skin_folder, 'Home.xml'), encoding='utf-8') as source:
            kinds = row_kinds(source.read())
        with open(os.path.join(skin_folder, 'Includes_Portrait.xml'), encoding='utf-8') as source:
            keys = row_keys(source.read())
    except OSError:
        log('Kodi Windows tab pictures: the skin files are not readable, nothing warmed')
        return
    folder = os.path.join(str(profile), LISTINGS)
    done, counts, began, logged, quiet_since = set(), {}, {}, set(), None
    while not monitor.abortRequested() and len(done) < CAP:
        if not quiet(xbmc):
            quiet_since = None
        else:
            quiet_since = quiet_since or clock()
            if clock() - quiet_since >= QUIET:
                todo = [(tab, url) for tab, url in wanted(kinds, keys, folder) if url not in done]
                for tab, url in todo:
                    if monitor.abortRequested() or not quiet(xbmc) or len(done) >= CAP:
                        break
                    began.setdefault(tab, clock())
                    done.add(url)
                    if warm(xbmcvfs.File, url):
                        counts[tab] = counts.get(tab, 0) + 1
                    if monitor.waitForAbort(PAUSE):
                        return
                else:   # every picture asked for so far is done: say so once per page
                    for tab in sorted(set(began) - logged):
                        logged.add(tab)
                        log('Kodi Windows tab pictures: %s, %d pictures in the picture cache in %.1f s' % (tab, counts.get(tab, 0), clock() - began[tab]))
        if monitor.waitForAbort(POLL):
            return
    if len(done) >= CAP:
        log('Kodi Windows tab pictures: stopped at %d pictures' % CAP)
