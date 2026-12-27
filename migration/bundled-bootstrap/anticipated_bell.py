"""The show page's bell (owner-approved mockup docs/design/anticipated-bell-mockups.html, 2026-11-29): one sheet with the show's upcoming episodes and the two switches for this show.
Tap a switch to flip it (saved at once); Done closes. RunScript(service.kodi.ios.bootstrap,anticipated_bell,tmdb=...,title=...). Logic is resources/lib/anticipated.py;
the window is pages.bell_sheet (IOSBellSheet.xml)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import anticipated as bell
from reimagined_words import t

WINDOW = 'IOSBellSheet.xml'
WAITING = 'IOSBellWaiting.xml'
LIST, ALERT, AUTO, OUT = 9770, 9771, 9772, 9774
PLAY = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=%s&season=%s&episode=%s'   # what Watch plays: the add-on's own episode route


def window_name(pages_names, rows, wait, out):
    """The sheet's window for what is to come and what is out (pages.bell_name)."""
    return pages_names('list' if rows else 'wait' if wait else 'none', min(len(out), 2), len(rows) or 4)


def props(title, info, state, rows, wait=None, out=()):
    """The window's properties: the show, its line, the two switches ('on'/'off'), and whether there is a list to show.
    `wait` ({'season': n}): a season announced with nothing dated, so the sheet shows the waiting card (waittitle, waitbody) instead of a list."""
    got = {'title': title or t('This show'), 'sub': t('New episodes') if out else t('Upcoming episodes') if rows or wait else t('No new episodes announced'),
           'alert': 'on' if state['alert'] else 'off', 'auto': 'on' if state['auto'] else 'off', 'rows': 'true' if rows else ''}
    if wait:
        got['waittitle'], got['waitbody'] = bell.waiting_texts(wait)
    return got


def run(xbmc=None, xbmcgui=None, xbmcvfs=None, argv=None):
    if xbmc is None:
        import xbmc
        import xbmcgui
        import xbmcvfs
    import episode_watch
    import source_match
    args = dict(a.split('=', 1) for a in (sys.argv[1:] if argv is None else argv) if '=' in a)
    tmdb, title = args.get('tmdb', '').strip(), args.get('title', '').strip()
    profile = xbmcvfs.translatePath('special://profile/')
    info, episodes, wait, out = None, [], None, []
    sample = os.environ.get('KODI_IOS_BELL_SAMPLE') or ''   # the rig cannot reach TMDb: a saved answer ({"info": ..., "episodes": [...]}) stands in
    if not sample and os.path.exists(os.path.join(profile, 'bell_sample.json')):
        sample = os.path.join(profile, 'bell_sample.json')
    if sample:
        import json
        with open(sample, encoding='utf-8') as handle:
            saved = json.load(handle)
        info, episodes, wait, out = saved.get('info'), saved.get('episodes') or [], saved.get('waiting'), saved.get('out') or []
    try:
        if sample:
            raise LookupError('sample')
        key = source_match.tmdb_key()
        lookup = bell.Lookup(key) if key and tmdb.isdigit() else None
        info = lookup.upcoming(tmdb) if lookup else None
        episodes = lookup.episodes(tmdb) if lookup and info else []
        wait = lookup.waiting(tmdb) if lookup and not info else None
        out = lookup.released(tmdb) if lookup else []
    except LookupError:
        pass
    except Exception as error:
        xbmc.log('Kodi iOS bell: lookup failed (%s)' % type(error).__name__, xbmc.LOGWARNING)
    if not info and not wait and not out:
        __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('New episodes'), t('There is no upcoming episode for this show right now.'))
        return None
    if info and not episodes:
        episodes = [info]   # the season's list did not answer: the next episode alone
    rows = bell.sheet_rows(episodes) if info else []
    out_rows = bell.out_rows(out)[:2]
    if out_rows:   # looking at the sheet is seeing them: the red dot goes
        bell.mark_seen(profile, tmdb, [r['key'] for r in out_rows])
        _home = xbmcgui.Window(10000)
        if _home.getProperty(bell.PROP_TMDB) == tmdb:
            _home.clearProperty(bell.PROP_DOT)
    start = info or {'season': wait['season'], 'episode': 1}   # what following starts from
    home = xbmcgui.Window(10000)

    def toggle(which):
        state = bell.switches(profile, tmdb)
        preference = None
        if which == 'auto' and not state['auto']:
            try:
                preference = episode_watch.library_preference(profile, title)
            except Exception:
                preference = {'quality': '1080p'}
        state = bell.flip(profile, tmdb, title, which, start, preference, waiting=bool(wait and not info))
        if which == 'alert' and info:   # the dated episodes as real iPhone notifications (or cancelled)
            try:
                bell.schedule_alerts(tmdb, title, episodes, state['alert'])
            except Exception:
                pass
        if home.getProperty(bell.PROP_TMDB) == tmdb:
            home.setProperty(bell.PROP_ON, 'true' if state['on'] else '')
            # the red dot is about unseen episodes that are out, not about the switches
        return state

    class Sheet(xbmcgui.WindowXMLDialog):
        def fill(self, state):
            for k, v in props(title, info, state, rows, wait if not info else None, out_rows).items():
                self.setProperty(k, v)

        def onInit(self):
            self.fill(bell.switches(profile, tmdb))
            if out_rows:
                shown = self.getControl(OUT)
                shown.reset()
                shown.addItems([self.item(r, ('sub', 'season', 'episode', 'key'), n == len(out_rows) - 1) for n, r in enumerate(out_rows)])
            lst = self.getControl(LIST) if rows else None
            if lst is None:
                return self.focus()
            lst.reset()
            lst.addItems([self.item(r, ('day', 'month', 'sub', 'chip', 'soon'), n == len(rows) - 1) for n, r in enumerate(rows)])
            self.focus()

        def item(self, row, keys, last=False):
            li = xbmcgui.ListItem(row['title'])
            for k in keys:
                li.setProperty(k, row[k])
            if last:
                li.setProperty('last', '1')   # the skin draws no line under it
            return li

        def focus(self):
            try:
                self.setFocusId(ALERT)
            except Exception:
                pass

        def onClick(self, control):
            if control == OUT:   # Watch: the episode plays from here
                row = out_rows[self.getControl(OUT).getSelectedPosition()]
                xbmc.log('Kodi iOS bell: watch S%sE%s' % (row['season'], row['episode']), xbmc.LOGINFO)
                self.close()
                __import__('p2p_leave').first(xbmc)
                xbmc.executebuiltin('PlayMedia("%s")' % (PLAY % (tmdb, row['season'], row['episode'])))
            elif control in (ALERT, AUTO):
                self.fill(toggle('alert' if control == ALERT else 'auto'))

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 216, 247, 257, 275, 61467, 61448):
                self.close()

    import pages
    name = window_name(pages.bell_name, rows, wait if not info else None, out_rows)
    try:
        sheet = Sheet(name, HERE, 'Default', '1080i')
    except RuntimeError:   # a window file made since Kodi loaded the skin: listing the folder makes Kodi pick it up (as the opening card does)
        xbmcvfs.listdir(xbmcvfs.translatePath('special://skin/portrait/'))
        sheet = Sheet(name, HERE, 'Default', '1080i')
    try:
        sheet.doModal()
    finally:
        del sheet
    return rows


if __name__ == '__main__':
    run()
