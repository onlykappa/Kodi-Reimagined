"""The season selector's menu (owner-approved option A, 2026-11-28; replaces the sideways season pills, whose partly shown last pill mis-tapped on every show).

The show page's "Season 3 ⌄" link at the right of the Episodes heading runs this page (RunScript(service.kodi.ios.bootstrap, season_menu, mode=..., path=..., ...)): it lists the
show's seasons from the same folder the pills read, first season at the top, and opens IOSSeasonMenu.xml (pages.season_menu_sheet): a sheet whose list scrolls (One Pace has 38 seasons),
opens with the shown season ticked and in view, and picks on a tap.
  mode=seasons  the show's own seasons page: `path` is its folder, `index` the 1-based position of the shown season; a pick moves that page's season list to it (the episodes below follow)
  mode=tmdb | library  an episodes page: `path` is the seasons folder, `season` the shown season's number; a pick goes up one page and into the season tapped (One Pace: straight into it,
                       because its parent folder reloads late and wins, ISSUE-507)"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
from reimagined_words import t

WINDOW = 'IOSSeasonMenu.xml'
LIST = 9760
CLOSE_MS = 500


def parse(argv):
    """{'mode': ..., 'path': ...} from the key=value arguments RunScript passes."""
    return dict(a.split('=', 1) for a in argv if '=' in a)


def rows(answer):
    """[{'label', 'path', 'season'}] from a Files.GetDirectory answer, in the folder's order (first season first); an item with no path is left out."""
    out = []
    for f in ((answer or {}).get('result') or {}).get('files') or []:
        path, label = str(f.get('file') or ''), str(f.get('label') or f.get('title') or '').strip()
        if path and label:
            try:
                season = int(f.get('season'))
            except (TypeError, ValueError):
                season = None
            out.append({'label': label, 'path': path, 'season': season})
    return out


def shown(items, mode, index='', season=''):
    """The index of the season the page shows: the 1-based `index` of the page's own list on a seasons page, the season number on an episodes page; 0 when it cannot be told."""
    try:
        if mode == 'seasons':
            return max(0, min(len(items) - 1, int(index) - 1))
        want = int(season)
    except (TypeError, ValueError):
        return 0
    return next((n for n, r in enumerate(items) if r['season'] == want), 0)


def after(mode, items, n):
    """The builtins that open season n of the page the menu was opened from."""
    row = items[n]
    if mode == 'seasons':
        return ['SetFocus(50,%d,absolute)' % (n + 1), 'Control.Move(50,-1)']   # the pinned row's pair: SetFocus is 0-based, CurrentItem 1-based
    update = 'Container.Update("%s")' % row['path']
    return [update] if 'action=onepace' in row['path'] else ['Action(ParentDir)', update]


def context(mode, info):
    """The page's own answers for what the skin could not hand over (an infolabel such as Container(50).FolderPath is empty inside a skin action; it is not for the script, which asks Kodi
    itself): (path, index, season). `info` is xbmc.getInfoLabel."""
    if mode == 'seasons':
        return info('Container(50).FolderPath'), info('Container(50).CurrentItem'), ''
    season = info('Container(52).ListItem.Season')
    if mode == 'library':
        return info('Container(52).ListItem.Property(KodiIOS.SeasonsPath)'), '', season
    tmdb = info('Container(52).ListItem.Property(tvshow.tmdb_id)')
    return ('plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=%s' % tmdb if tmdb else ''), '', season


def title_of(count):
    return t('Seasons') if count != 1 else t('Season')


def run(argv=None, xbmc=None, xbmcgui=None):
    if xbmc is None:
        import xbmc
        import xbmcgui
    args = parse(sys.argv[1:] if argv is None else argv)
    mode = args.get('mode', '')
    if mode not in ('seasons', 'tmdb', 'library'):
        return None
    path, index, season = context(mode, xbmc.getInfoLabel)
    path, index, season = args.get('path') or path, args.get('index') or index, args.get('season') or season
    if not path:
        xbmc.log('Kodi iOS season menu: no folder for %s' % mode, xbmc.LOGINFO)
        return None
    try:
        answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
                                                          'params': {'directory': path, 'media': 'video', 'properties': ['title', 'season', 'file']}})))
    except Exception as error:
        xbmc.log('Kodi iOS season menu: listing failed (%s)' % type(error).__name__, xbmc.LOGINFO)
        return None
    items = rows(answer)
    if len(items) < 2:
        return None
    here = shown(items, mode, index, season)
    picked = {}

    class Menu(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.setProperty('title', title_of(len(items)))
            lst = self.getControl(LIST)
            lst.reset()
            made = []
            for n, r in enumerate(items):
                li = xbmcgui.ListItem(r['label'])
                if n == here:
                    li.setProperty('on', 'true')
                made.append(li)
            lst.addItems(made)
            try:
                lst.selectItem(here)   # the shown season is in view, however far down it is
                self.setFocusId(LIST)
            except Exception:
                pass

        def onClick(self, control):
            if control == LIST:
                n = self.getControl(LIST).getSelectedPosition()
                xbmc.log('Kodi iOS season menu: row %d of %d tapped (shown %d)' % (n, len(items), here), xbmc.LOGINFO)
                if 0 <= n < len(items):
                    picked['n'] = n
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 216, 247, 257, 275, 61467, 61448):
                self.close()

    try:
        menu = Menu(WINDOW, HERE, 'Default', '1080i')
    except RuntimeError:   # a window file made since Kodi loaded the skin: listing the folder makes Kodi pick it up
        import xbmcvfs
        xbmcvfs.listdir(xbmcvfs.translatePath('special://skin/portrait/'))
        menu = Menu(WINDOW, HERE, 'Default', '1080i')
    try:
        menu.doModal()
    finally:
        del menu
    n = picked.get('n')
    if n is not None and n != here:
        xbmc.sleep(CLOSE_MS)   # the sheet slides away first: a builtin sent while it is still the active window does not reach the page (desktop rig)
        for builtin in after(mode, items, n):
            xbmc.executebuiltin(builtin)
        return items[n]
    return None


if __name__ == '__main__':
    run()
