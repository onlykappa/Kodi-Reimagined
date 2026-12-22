"""Show pages whose Episodes list stays empty (PC #102, NCIS: the season chips showed, the episodes never did, and no listing was logged).

The episode list (control 60) is fed by Kodi itself from the selected season's folder (`$INFO[Container(50).ListItem.FolderPath]`). When that does not fill, this watcher asks the same
folder through JSON-RPC, logs how many items came back and how long it took (counts only, no addresses), and, when the folder does hold episodes, opens that season as the page itself
(the way a tapped season already opens) so the episodes show whatever stopped the list. Compatible with Kodi's embedded Python 3.8.
"""
import json
import time

WINDOW = 10025          # Videos (MyVideoNav.xml)
WAIT = 8.0             # seconds the list gets after the seasons are there (PC #122: 3 s made a slow big season, 830 episodes, be fetched twice: 15 s instead of 7.5 s; PC #133: the season folder answers in 0.5 s but list 60 stayed empty, so 20 s was a 20 s wait for nothing)
LIMIT = 200
EARLY = 2.0            # seconds a SMALL season gets: its folder answers in 0.2-0.5 s, so the 8 s wait was 8 s of nothing (rerun of build 152: Severance and Game of Thrones episode list 10-11 s)
SMALL = 60             # episodes in the season (the season row's own count); above this the full WAIT stays, a big season fetched twice at once took twice as long (PC #122)


def decide(seen_for, seasons, episodes, updating, tried, count=0):
    """'wait', 'recover' or 'ok' from what the page shows. tried: this season folder was already recovered once."""
    if episodes > 0:
        return 'ok'
    if seasons <= 0 or updating or tried:
        return 'wait'
    return 'recover' if seen_for >= (EARLY if 0 < count <= SMALL else WAIT) else 'wait'


def run(xbmc, monitor, log, clock=time.monotonic):
    """Runs for the life of Kodi on its own thread. Never raises."""
    state = {'since': None, 'tried': ''}

    def number(label):
        try:
            return int(xbmc.getInfoLabel(label) or 0)
        except ValueError:
            return 0

    def rpc(method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}

    last_state = [0.0]
    while not monitor.waitForAbort(1.0):
        try:
            # PC #105: this watcher never logged anything, so its test (the page's content being "seasons" from a service thread) was never true. It now looks at the two lists
            # by id, whichever container Kodi counts as the current one, and says what it sees every 10 s while a show page is open (counts and flags only).
            if not xbmc.getCondVisibility('Window.IsActive(videos)'):
                state['since'] = None
                continue
            seasons, episodes = number('Container(50).NumItems'), number('Container(60).NumItems')
            if episodes > 0 and not xbmc.getCondVisibility('Control.IsVisible(60)'):
                episodes = 0        # the list has items but nothing shows them: the same as empty for the person looking
            if seasons <= 0:
                state['since'] = None
                continue
            updating = xbmc.getCondVisibility('Container.IsUpdating')
            if state['since'] is None:
                state['since'] = clock()
            if clock() - last_state[0] >= 10:
                last_state[0] = clock()
                import re
                kind = re.search(r'info=(\w+)', xbmc.getInfoLabel('Container.FolderPath') or '')
                log('Kodi Windows show page state: %d seasons, %d episodes in list 60, list 60 visible %s, list 52 %d items, updating %s, %.0f s on this page, listing kind %s' % (
                    seasons, episodes, xbmc.getCondVisibility('Control.IsVisible(60)'), number('Container(52).NumItems'), updating, clock() - state['since'], kind.group(1) if kind else '-'))
                # PC #139: the page stayed blank with a visible list. Which of the page's own parts are drawn (flags and counts only; 9002 is Play, 9003 Download)
                log('Kodi Windows show page parts: play %s, download %s, list 50 visible %s, list 52 visible %s, title set %s, poster set %s, focus %s' % (
                    xbmc.getCondVisibility('Control.IsVisible(9002)'), xbmc.getCondVisibility('Control.IsVisible(9003)'), xbmc.getCondVisibility('Control.IsVisible(50)'),
                    xbmc.getCondVisibility('Control.IsVisible(52)'), bool(xbmc.getInfoLabel('Container.ShowTitle') or xbmc.getInfoLabel('ListItem.TVShowTitle')),
                    bool(xbmc.getInfoLabel('Container(50).ListItem.Art(poster)') or xbmc.getInfoLabel('ListItem.Art(poster)')), xbmc.getInfoLabel('System.CurrentControlID') or '-'))
            path = xbmc.getInfoLabel('Container(50).ListItem.FolderPath')
            verdict = decide(clock() - state['since'], seasons, episodes, updating, path == state['tried'], number('Container(50).ListItem.Episode'))
            if verdict != 'recover' or not path:
                continue
            state['tried'] = path
            began = clock()
            files = rpc('Files.GetDirectory', {'directory': path, 'media': 'video', 'limits': {'start': 0, 'end': LIMIT}}).get('files') or []
            log('Kodi Windows show page: %d seasons, the episode list is empty; the season folder returned %d items in %.1f s' % (seasons, len(files), clock() - began))
            # PC #119 T169: kodi.exe crashed (0xc0000409) 25 s after two Backs on a loading show page, about when this call returns. The folder takes up to 20 s, so the person may
            # have left; the page is only replaced when the same season is still the one on screen.
            if files and (not xbmc.getCondVisibility('Window.IsActive(videos)') or xbmc.getInfoLabel('Container(50).ListItem.FolderPath') != path):
                log('Kodi Windows show page: the page was left while the season folder loaded, nothing opened')
                continue
            if files:
                xbmc.executebuiltin('Container.Update(%s,replace)' % path)
                log('Kodi Windows show page: opened the season as the page itself')
        except Exception as error:
            log('Kodi Windows show page watcher: ' + type(error).__name__)



ON_EPISODES = 'Window.IsActive(videos) + Control.HasFocus(60) + Integer.IsGreater(Container(60).NumItems,0) + !System.HasActiveModalDialog'
ON_HEADER = 'Control.HasFocus(9001) | Control.HasFocus(9002) | Control.HasFocus(9003) | Control.HasFocus(9111) | Control.HasFocus(9112) | Control.HasFocus(9005) | Control.HasFocus(61)'


def open_top(xbmc, monitor, log, poll=0.1, step=0.05):
    """Owner 2026-12-15 (photo): a show page opened with the first episode at the top of the screen and no Play button until the person scrolled up. Kodi puts focus on the episode list once its
    folder has loaded (3 to 15 s), and the page scrolls to the focused list; the timed jump to Play (3 s and 4 s after the window opens) is long over by then. A page that has just opened (its folder path is
    new) and whose focus has not yet been on the title block is sent to Back and then Play the moment focus first lands on the episodes: the page scrolls to its top. After that, or once the person has
    moved to the title block themselves, nothing is touched. Runs for the life of Kodi. Never raises."""
    path, fresh = None, False
    while not monitor.waitForAbort(poll):
        try:
            now = xbmc.getInfoLabel('Container.FolderPath') if xbmc.getCondVisibility('Window.IsActive(videos)') else path
            if now != path:
                path, fresh = now, bool(now)
            if not fresh:
                continue
            if xbmc.getCondVisibility(ON_HEADER):
                fresh = False
            elif xbmc.getCondVisibility(ON_EPISODES):
                fresh = False
                xbmc.executebuiltin('SetFocus(9001)')
                if monitor.waitForAbort(step):
                    return
                xbmc.executebuiltin('SetFocus(9002)')
                log('Kodi Windows show page: opened on the episodes, moved to the title block')
        except Exception:
            fresh = False


STUCK = 'Window.IsActive(videos) + Control.HasFocus(50) + Control.IsVisible(60) + Integer.IsGreater(Container(60).NumItems,0) + !System.HasActiveModalDialog'   # only once the episodes are on screen: while the page loads focus sits on 50 and must be left alone


def top_guard(xbmc, monitor, log, poll=0.1, step=0.05):
    """Owner 2026-12-15: on a show page the wheel (Up) from the first episode landed on the page's hidden one pixel season list (50) and stopped there: nothing above the episode list
    could be reached, so the title picture, Play and Download stayed scrolled away. Up from list 50 goes nowhere. When focus rests on 50 (two checks 0.1 s apart, and only while the episode list is showing) it is moved to Back and then Play,
    the same two steps the page takes when it opens (the grouplist only scrolls when focus moves into it from outside): the page scrolls to its top and the wheel carries on from there.
    A season chip click puts focus on 50 for a moment only, so it is never caught. Runs for the life of Kodi. Never raises."""
    held, fixed = 0, 0
    while not monitor.waitForAbort(poll):
        try:
            if xbmc.getCondVisibility(STUCK):
                held += 1
                if held >= 2:
                    held = 0
                    xbmc.executebuiltin('SetFocus(9001)')
                    if monitor.waitForAbort(step):
                        return
                    xbmc.executebuiltin('SetFocus(9002)')
                    fixed += 1
                    if fixed <= 3 or fixed % 20 == 0:
                        log('Kodi Windows show page: focus left on the hidden season list, moved to the title block (%d)' % fixed)
            else:
                held = 0
        except Exception:
            held = 0
