"""How long the rows under a show's episodes take to fill (owner, build 1336: "all the pages below episodes took time to populate and was not instant"; the log had no timing).

step() runs on the housekeeping thread every second. While the Videos window shows a show (seasons or episodes) it notes when the page opened, when the seasons list
gave the show's TMDb id (the rows cannot start before it), and when each of Starring, Crew, More Like This and Videos & Trailers got its first item. Every second while it fills, one line says what the page holds (second N: page, list sizes, TMDb id, each row's items and whether it is still loading). One summary line says all of it
once everything has filled or after GIVE_UP seconds ("not shown": the add-on gave nothing). Resolution is one second. Pure apart from the callables it is given."""
import time

GIVE_UP = 45.0
ROWS = ((5301, 'Starring'), (5302, 'Crew'), (5305, 'More Like This'), (5306, 'Videos & Trailers'))


class ShowTimes:
    def __init__(self, info, cond, log, clock=time.monotonic):
        self.info, self.cond, self.log, self.clock = info, cond, log, clock
        self.page = None

    def _reset(self, folder):
        self.page = {'folder': folder, 'start': self.clock(), 'id': None, 'rows': {}, 'said': False}

    def _state(self):
        """What the page holds right now: page and seasons list still loading or not, the show's TMDb id, and for each row its item count and whether it is still loading."""
        page = self.page
        out = ['page %s' % ('loading' if self.cond('Container.IsUpdating') else 'loaded'),
               'seasons %s' % self.info('Container(50).NumItems') if self.cond('Container.Content(seasons)') else 'episodes %s' % self.info('Container(52).NumItems'),
               'TMDb id %s' % ('yes' if page['id'] is not None else 'no')]
        for control, name in ROWS:
            out.append('%s %s%s' % (name, self.info('Container(%d).NumItems' % control) or '0', ' (loading)' if self.cond('Container(%d).IsUpdating' % control) else ''))
        return out

    def step(self):
        try:
            if not (self.cond('Window.IsActive(videos)') and (self.cond('Container.Content(seasons)') or self.cond('Container.Content(episodes)'))):
                self.page = None
                return 1
            folder = self.info('Container.FolderPath')
            if self.page is None or self.page['folder'] != folder:
                self._reset(folder)
            page = self.page
            if page['said']:
                return 1
            now = self.clock() - page['start']
            if page['id'] is None:
                if self.info('Container(50).ListItem.Property(tvshow.tmdb_id)') or self.info('Container(52).ListItem.Property(tvshow.tmdb_id)'):
                    page['id'] = now
            for control, name in ROWS:
                if name not in page['rows'] and self.cond('Integer.IsGreater(Container(%d).NumItems,0)' % control):
                    page['rows'][name] = now
            self.log('Kodi iOS show page second %d: %s' % (int(now), '; '.join(self._state())))
            if len(page['rows']) == len(ROWS) or now > GIVE_UP:
                page['said'] = True
                shown = ', '.join('%s %.1f s' % (name, page['rows'][name]) if name in page['rows'] else '%s not shown' % name for _, name in ROWS)
                self.log('Kodi iOS show page timing: the show\'s TMDb id %s; %s (seconds after the page opened)' % (
                    'after %.1f s' % page['id'] if page['id'] is not None else 'never arrived', shown))
        except Exception:
            self.page = None
        return 1
