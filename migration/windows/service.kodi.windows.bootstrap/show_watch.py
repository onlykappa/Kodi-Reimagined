"""Show pages whose Episodes list stays empty (PC #102, NCIS: the season chips showed, the episodes never did, and no listing was logged).

The episode list (control 60) is fed by Kodi itself from the selected season's folder. When it stays empty, and is no longer loading, this watcher has the same list ask again: it
sets a window property that is part of the list's address (ui/show.py EPISODES_FROM). It never opens another page: Sir 2026-12-26 "the backup version must never show" (the season
opened as its own page had no drag bar, and Up stopped at its first episode). Seen that day: 5 s after launch TMDb Helper was busy with Home's rows, and the swap came after 2 s.
Compatible with Kodi's embedded Python 3.8.
"""
import time

RELOAD = 'KodiWinReload'    # part of list 60's address (ui/show.py): a new value makes Kodi load it again
WAIT = 8.0             # seconds the list gets after the seasons are there (PC #122: 3 s made a slow big season, 830 episodes, be fetched twice: 15 s instead of 7.5 s; PC #133: the season folder answers in 0.5 s but list 60 stayed empty, so 20 s was a 20 s wait for nothing)
EARLY = 2.0            # seconds a SMALL season gets: its folder answers in 0.2-0.5 s, so the 8 s wait was 8 s of nothing (rerun of build 152: Severance and Game of Thrones episode list 10-11 s)
SMALL = 60             # episodes in the season (the season row's own count); above this the full WAIT stays, a big season fetched twice at once took twice as long (PC #122)


def decide(seen_for, seasons, episodes, updating, tried, count=0):
    """'wait', 'recover' or 'ok' from what the page shows. tried: this season folder was already recovered once."""
    if episodes > 0:
        return 'ok'
    if seasons <= 0 or updating or tried:
        return 'wait'
    return 'recover' if seen_for >= (EARLY if 0 < count <= SMALL else WAIT) else 'wait'


def shape(path, count, content):
    """What a plain list is, without any title or name in it: where it comes from (scheme and add-on only), which listing, how many rows, what kind."""
    import re
    source = re.match(r'[a-z]+://[^/?]*', path or '')
    listing = re.search(r'[?&]info=(\w+)', path or '')
    return 'from %s, listing %s, %s rows, content %s' % (source.group(0) if source else 'a folder' if path else 'nothing', listing.group(1) if listing else '-', count or '?', content or '-')


SHOWN = 'KodiWinBare'      # set on the videos window when the listing could not be put right: the list is then drawn after all, never a blank page (ui/show.py BARE)
LISTING = r'[?&]info=(seasons|episodes)(&|$)'
FIRST_ASK, NEXT_ASK = 1.0, 4.0      # seconds a listing stays bare before it is asked for, and between one asking and the next


class Bare:
    """Sir 2026-12-26: after Stop a bare "Season 1, Season 2" list stood where the show page should be. Kodi had the rows but not what kind they are, so the skin drew its plain
    list. A show's listing in that state is asked for again: first in place, then under a new address; after that it is shown as it is. One count for one listing: the loading
    in between does not start it over, and a listing that came right starts fresh."""
    def __init__(self):
        self.path, self.since, self.tries = None, None, 0

    def __call__(self, state, path, now):
        """state: 'bare' (rows of a show with no kind), 'good' (the show page), 'other' (loading, a box on top, another window). -> None, 'refresh', 'replace' or 'give_up'."""
        import re
        if state == 'other':
            self.since = None
            return None
        path = re.sub(r'&reload=\d*', '', path or '')
        if state == 'good' or path != self.path:
            self.path, self.since, self.tries = path, None, 0
            if state == 'good':
                return None
        if self.tries >= 3:
            return None
        if self.since is None:
            self.since = now
            return None
        if now - self.since < (FIRST_ASK if not self.tries else NEXT_ASK):
            return None
        self.since = now
        self.tries += 1
        return ('refresh', 'replace', 'give_up')[self.tries - 1]


def bare_state(xbmc):
    """-> ('bare' | 'good' | 'other', the listing's address)."""
    import re
    if not xbmc.getCondVisibility('Window.IsActive(videos)'):
        return 'other', ''
    path = xbmc.getInfoLabel('Container.FolderPath') or ''
    if xbmc.getCondVisibility('Container.IsUpdating | System.HasActiveModalDialog'):
        return 'other', path
    if xbmc.getCondVisibility('Container.Content(seasons) | Container.Content(episodes)'):
        return 'good', path
    if not (path.startswith('plugin://plugin.video.themoviedb.helper/') and re.search(LISTING, path)):
        return 'other', path
    rows = xbmc.getInfoLabel('Container.NumItems') or '0'
    return ('bare' if rows.isdigit() and int(rows) > 0 else 'other'), path


def mend(xbmc, bare, log, now):
    """One look; does what Bare says."""
    state, path = bare_state(xbmc)
    action = bare(state, path, now)
    if state == 'good' and xbmc.getInfoLabel('Window(videos).Property(%s)' % SHOWN):
        xbmc.executebuiltin('ClearProperty(%s,videos)' % SHOWN)
    if action is None:
        return None
    if action == 'refresh':
        xbmc.executebuiltin('Container.Refresh')
    elif action == 'replace':
        xbmc.executebuiltin('Container.Update("%s&reload=%d",replace)' % (path.split('&reload=')[0], int(now) % 100000 + 1))
    else:
        xbmc.executebuiltin('SetProperty(%s,1,videos)' % SHOWN)
    log('Kodi Windows plain list: ' + {'refresh': 'asked for the listing again', 'replace': 'opened the listing again', 'give_up': 'still plain, shown as it is'}[action])
    return action


def run(xbmc, monitor, log, clock=time.monotonic):
    """Runs for the life of Kodi on its own thread. Never raises."""
    state = {'since': None, 'tried': '', 'asked': 0}

    def number(label):
        try:
            return int(xbmc.getInfoLabel(label) or 0)
        except ValueError:
            return 0

    last_state = [0.0]
    plain, bare = '', Bare()
    while not monitor.waitForAbort(1.0):
        try:
            mend(xbmc, bare, log, clock())
            # PC #105: this watcher never logged anything, so its test (the page's content being "seasons" from a service thread) was never true. It now looks at the two lists
            # by id, whichever container Kodi counts as the current one, and says what it sees every 10 s while a show page is open (counts and flags only).
            if not xbmc.getCondVisibility('Window.IsActive(videos)'):
                state['since'], state['tried'] = None, ''      # once per opening: the same show may come up empty again
                continue
            # Sir 2026-12-26: a bare "Season 1, Season 2" list stood where the show page should be, and no log said what that list was
            if xbmc.getCondVisibility('Control.HasFocus(51)'):
                now = shape(xbmc.getInfoLabel('Container.FolderPath'), xbmc.getInfoLabel('Container.NumItems'), xbmc.getInfoLabel('Container.Content'))
                if now != plain:
                    plain = now
                    log('Kodi Windows plain list: ' + now)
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
            loading = updating or xbmc.getCondVisibility('Container(60).IsUpdating')      # still being asked for: asking again only puts it back in the queue
            verdict = decide(clock() - state['since'], seasons, episodes, loading, path == state['tried'], number('Container(50).ListItem.Episode'))
            if verdict != 'recover' or not path:
                continue
            state['tried'] = path
            state['asked'] += 1
            xbmc.executebuiltin('SetProperty(%s,%d,videos)' % (RELOAD, state['asked']))
            log('Kodi Windows show page: %d seasons, the episode list stayed empty; asked for it again in place' % seasons)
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
