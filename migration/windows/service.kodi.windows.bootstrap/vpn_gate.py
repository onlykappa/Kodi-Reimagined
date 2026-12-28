"""VPN reminder for torrent add-ons (board addon-windows-08), the part that runs inside the add-on's own program.

Kodi gives a page no say when a title is pressed, so vpn_remind.py puts a few lines at the start of a torrent add-on's program; they run this file (runpy) and stop the program
when the answer is no. Kodi runs that program for every menu too, so it asks only when what was pressed is a film, a show, a source or a search, never for the add-on's menus.
The card itself is our own script (vpn_remind.py); this waits for its answer. Anything that goes wrong lets the add-on carry on: it is a reminder, not a lock. Python 3.8."""
import json
import os
import re
import sys
import time

CHAIN = 'kr.vpn.chain'          # Window(10000): {add-on id: {'at': when it was answered, 'urls': [...]}}
OPEN, ANSWER = 'kr.vpn.open.', 'kr.vpn.answer.'
FOLLOWS = 60                    # seconds: an add-on that goes on by itself after the answer (not from a press) is the same video
NOT_OPENED = 20                 # seconds for the card to appear before the add-on carries on without it
TITLES = ('movie', 'tvshow', 'season', 'episode', 'musicvideo')
PLAYS = re.compile(r'(?:^|[/?&=_])(?:play|resolve)(?:[/?&=_]|$)|magnet|btih|info_?hash', re.I)
SEARCHES = re.compile(r'search', re.I)


def url_of(argv):
    return argv[0] + (argv[2] if len(argv) > 2 else '')


def pressed(url, info):
    """True when the item with the focus is this very address: the person pressed it."""
    return url in (info('ListItem.FileNameAndPath'), info('ListItem.FolderPath'))


def wants_sources(url, info):
    """True when running this address looks for, or plays, a video. The rest of the address after the add-on's own id is looked at, never the id (it may say "torrent")."""
    rest = url.split('://', 1)[-1].partition('/')[2]
    if not pressed(url, info):              # a widget, a favourite, another add-on: only an address that plays
        return bool(PLAYS.search(rest))
    if info('ListItem.Property(IsPlayable)').lower() == 'true' or info('ListItem.DBTYPE') in TITLES:
        return True
    if info('ListItem.Year') or info('ListItem.Duration'):
        return True
    return bool(PLAYS.search(rest) or SEARCHES.search(rest))


def chain(window):
    try:
        found = json.loads(window.getProperty(CHAIN) or '{}')
        return found if isinstance(found, dict) else {}
    except ValueError:
        return {}


def follows(window, addon, url, info, now):
    """True when this belongs to the video already answered for: something pressed inside that title's own list, or the add-on going on by itself just after. The same
    title pressed again from where it was is "next time", and is asked about again."""
    entry = chain(window).get(addon) or {}
    if info('Container.FolderPath') in (entry.get('urls') or []):
        return True
    return not pressed(url, info) and now - float(entry.get('at') or 0) < FOLLOWS


def remember(window, addon, url, now, start=False):
    found = chain(window)
    entry = found.get(addon) or {}
    urls = [] if start else list(entry.get('urls') or [])
    if url not in urls:
        urls.append(url)
    found[addon] = {'at': now if start else entry.get('at') or now, 'urls': urls[-20:]}
    window.setProperty(CHAIN, json.dumps(found))


def vpn_seen():
    """The network adapters show a VPN. Nothing is asked over the internet."""
    import xbmcaddon
    import xbmcvfs
    lib = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.append(lib)
    import vpn_check
    return vpn_check.assess('', '', vpn_check.adapters(), '')['vpn'] is True


def ask(xbmc, window, addon, playing, clock=time.monotonic):
    """Opens the card and waits. -> True to carry on."""
    token = '%d' % int(time.time() * 1000)
    xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,vpn_gate,%s,%s,%s)' % (addon, token, 'play' if playing else 'list'))
    monitor, began = xbmc.Monitor(), clock()
    try:
        while True:
            answer = window.getProperty(ANSWER + token)
            if answer:
                return answer == 'go'
            if monitor.waitForAbort(0.2):
                return False
            if not window.getProperty(OPEN + token) and clock() - began > NOT_OPENED:
                return True
    finally:
        window.clearProperty(ANSWER + token)
        window.clearProperty(OPEN + token)


def refuse(argv):
    """Tells Kodi nothing comes of this run, so the person stays where they were."""
    try:
        import xbmcgui
        import xbmcplugin
        handle = int(argv[1])
        if handle >= 0:
            xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
    except Exception:
        pass


def allow(addon, argv=None, seen=vpn_seen, now=None):
    """True: the add-on carries on. False: the person said no, and its program stops."""
    argv = sys.argv if argv is None else argv
    if not argv or not argv[0].startswith('plugin://%s/' % addon):
        return True
    import xbmc
    import xbmcgui
    info = xbmc.getInfoLabel
    url = url_of(argv)
    if not wants_sources(url, info):
        return True
    try:
        if seen():
            return True
    except Exception:
        pass                    # the adapters cannot be read: not seen, as the waiting card takes it, so the card shows
    window, now = xbmcgui.Window(10000), time.time() if now is None else now
    if follows(window, addon, url, info, now):
        remember(window, addon, url, now)
        return True
    playing = info('ListItem.Property(IsPlayable)').lower() == 'true' or bool(PLAYS.search(url.split('://', 1)[-1].partition('/')[2]))
    if ask(xbmc, window, addon, playing):
        remember(window, addon, url, time.time(), start=True)
        return True
    refuse(argv)
    return False
