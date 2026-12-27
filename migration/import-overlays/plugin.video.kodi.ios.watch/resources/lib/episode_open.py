"""Windows only: a tap on an episode answers at once.

The tap reaches our code in TMDb Helper's play route (ios_watch_dialog.fast_copy). TMDb Helper then spends seconds on "Retrieving item details" before the Stream / Download card, with nothing on
screen. From the tap the app's own loading card (loading.py, board popups-03) is up: the details are fetched beside it so Back and Cancel are heard, and TMDb Helper's player step is then given
what was fetched. The card goes when the Stream / Download card (or any other card) is shown, and in every case when the play route ends.

When the tapped row itself holds everything the play needs (row_details), nothing is fetched: the player step is given the row's own data. Only that step is replaced; the players, downloaded copies,
the Stream / Download card, Continue Watching's record and the hand-over to Kodi run as before. A row that lacks a needed value is fetched as before."""
import contextlib
import os
import sys
import threading
import time

OPENING = 'KodiIOS.EpisodeOpening'   # Home window: when the sign went up; while fresh, another tap does nothing
CANCELLED = 'kr.cancelled'           # held_back.py closes Kodi's "Playback failed" box after a start the person ended
STALE = 60          # seconds: the sign takes itself down, and an old mark is not believed
LIMIT = 45          # seconds the details may take before the open is given up
TICK = 50           # milliseconds; Kodi hands Back and Cancel to this thread only inside xbmc.sleep

_sign = None


def wanted(handle, params, name=None):
    if (name or os.name) != 'nt' or params.get('tmdb_type') != 'tv':
        return False
    return all(str(params.get(key) or '').isdigit() for key in ('tmdb_id', 'season', 'episode'))


def _log(text):
    try:
        import xbmc
        xbmc.log('Kodi iOS watch: ' + text, xbmc.LOGINFO)
    except Exception:
        pass


def _card():
    """(box, heading, message): the plain loading circle (Sir, 2026-12-26: no words on an episode press), with a box of Kodi's on a skin without it."""
    import xbmcaddon
    import xbmcgui
    lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.append(lib)
    import loading
    from reimagined_words import t
    return loading.ring(xbmcgui), t('Preparing'), t('Getting this ready')


class Sign(object):
    def __init__(self, window, card=None, clock=time.time, stale=STALE):
        self.window, self.card, self.clock, self.stale = window, card or _card, clock, stale
        self.box, self.timer, self.stopped, self.closed = None, None, False, False

    def open(self):
        self.window.setProperty(OPENING, '%.3f' % self.clock())
        try:
            box, heading, message = self.card()
            box.create(heading, message)
            self.box = box
            self.timer = threading.Timer(self.stale, self.close)
            self.timer.daemon = True
            self.timer.start()
        except Exception as error:      # no card: the open goes on without one
            _log('episode tap: no loading card (%s)' % type(error).__name__)

    def cancelled(self):
        if not self.stopped and self.box is not None:
            try:
                self.stopped = bool(self.box.iscanceled())
            except Exception:
                pass
        return self.stopped

    def close(self):
        if self.closed:
            return
        self.closed = True
        box, self.box = self.box, None
        if self.timer is not None:
            self.timer.cancel()
        try:
            self.window.clearProperty(OPENING)
        except Exception:
            pass
        if box is not None:
            try:
                box.close()
            except Exception as error:
                _log('episode tap: loading card not closed (%s)' % type(error).__name__)


def held(window, now):
    try:
        return -1 <= now - float(window.getProperty(OPENING) or 0) < STALE      # -1: the mark is rounded to a millisecond
    except (TypeError, ValueError):
        return False


def stopped():
    """True when the person pressed Back or Cancel on the sign. Asked before the next card opens."""
    if _sign is None:
        return False
    if not _sign.closed:
        try:
            import xbmc
            xbmc.sleep(1)       # a press waiting to be delivered
        except Exception:
            pass
    if not _sign.cancelled():
        return False
    try:
        _sign.window.setProperty(CANCELLED, '%.3f' % time.time())
    except Exception:
        pass
    return True


def off():
    """A card of ours or a dialog is about to show: the sign goes."""
    if _sign is not None:
        _sign.close()


# The rows an episode is tapped on: the show page (60), a season opened as its own page (52), else whatever has the cursor. A row is used only when it names this very episode.
ROWS = ('Container(60).ListItem', 'Container(52).ListItem', 'ListItem')
ART = ('poster', 'fanart', 'landscape', 'thumb', 'clearlogo', 'season.poster', 'tvshow.poster', 'tvshow.fanart', 'tvshow.landscape', 'tvshow.clearlogo')
# showcache.py hands the rows small pictures; the card and Continue Watching get the sizes TMDb Helper's details would have carried.
FULL = {'poster': ('/w342/', '/w780/'), 'season.poster': ('/w342/', '/w780/'), 'tvshow.poster': ('/w342/', '/w780/'), 'thumb': ('/w300/', '/original/')}


def row_details(params, read):
    """-> (details, '') from the tapped row (`read` is xbmc.getInfoLabel), as the keyword values of a TMDb Helper ListItem, or (None, why) when the row lacks something the play needs.
    Needed: the show's name, year and IMDb id (the request), the episode's title and the show's poster (the card and Continue Watching). The TMDb id, season and episode come from the tap."""
    tmdb, season, episode = str(params['tmdb_id']), int(params['season']), int(params['episode'])

    def number(text):
        try:
            return int(text)
        except (TypeError, ValueError):
            return None
    for base in ROWS:
        def get(name, base=base):
            return read('%s.%s' % (base, name)) or ''
        if (get('DBType') == 'episode' and (get('Property(tvshow.tmdb_id)') or get('UniqueID(tvshow.tmdb)')) == tmdb
                and number(get('Season')) == season and number(get('Episode')) == episode):
            break
    else:
        return None, 'no row for this episode'
    art = {}
    for name in ART:
        url = get('Art(%s)' % name)
        if url and name in FULL and url.startswith('https://image.tmdb.org/'):
            url = url.replace(*FULL[name])
        if url:
            art[name] = url
    show, title, year, imdb = get('TVShowTitle'), get('Title'), get('Property(tvshow.year)'), get('UniqueID(tvshow.imdb)')
    missing = [name for name, ok in (('show title', show), ('episode title', title), ('show year', len(year) == 4 and year.isdigit()), ('show IMDb id', imdb.startswith('tt')),
                                      ('show poster', art.get('tvshow.poster') or art.get('poster'))) if not ok]
    if missing:
        return None, 'the row has no ' + ', '.join(missing)
    labels = {'mediatype': 'episode', 'title': title, 'tvshowtitle': show, 'season': season, 'episode': episode}
    for key, name in (('year', 'Year'), ('duration', 'Duration(secs)'), ('playcount', 'PlayCount'), ('votes', 'Votes')):
        value = number(get(name).replace(',', ''))
        if value is not None:
            labels[key] = value
    for key, name in (('plot', 'Plot'), ('mpaa', 'Mpaa'), ('imdbnumber', 'IMDBNumber')):
        if get(name):
            labels[key] = get(name)
    for key, name in (('genre', 'Genre'), ('studio', 'Studio'), ('director', 'Director'), ('writer', 'Writer')):
        if get(name):
            labels[key] = get(name).split(' / ')
    try:
        labels['rating'] = float(get('Rating'))
    except ValueError:
        pass
    ids = {'tmdb': tmdb, 'tvshow.tmdb': tmdb, 'tvshow.imdb': imdb}
    for key in ('tvshow.tvdb', 'tvdb', 'imdb'):
        if get('UniqueID(%s)' % key):
            ids[key] = get('UniqueID(%s)' % key)
    properties = {'dbtype': 'episode', 'tmdb_type': 'tv', 'tmdb_id': tmdb, 'tvshow.tmdb_id': tmdb, 'tvshow.year': year}
    for name in ('tvshow.originaltitle', 'ResumeTime', 'TotalTime'):
        if get('Property(%s)' % name):
            properties[name] = get('Property(%s)' % name)
    cast = [{'name': name, 'role': '', 'order': n, 'thumbnail': ''} for n, name in enumerate(x for x in get('Cast').split('\n') if x)]
    return {'label': get('Label') or title, 'infolabels': labels, 'infoproperties': properties, 'unique_ids': ids, 'art': art, 'cast': cast}, ''


def _build(row):
    from tmdbhelper.lib.items.listitem import ListItem
    return ListItem(**row)


def _from_row(params, read, build):
    try:
        row, why = row_details(params, read)
        if row is None:
            _log('episode tap: details are fetched, ' + why)
            return None
        details = build(row)
        _log('episode tap: details taken from the tapped row')
        return details
    except Exception as error:
        _log('episode tap: row not used (%s)' % type(error).__name__)
        return None


def _fetch(params):
    from tmdbhelper.lib.player.dialog.details import PlayerDetails
    return PlayerDetails('tv', params['tmdb_id'], params['season'], params['episode']).details


@contextlib.contextmanager
def preset(params, details, cls=None):
    """For the length of one play, TMDb Helper's player step is given `details` for this episode (not fetched again). Anything else, and a player that needs translated titles, fetches as before."""
    if details is None:
        yield
        return
    if cls is None:
        from tmdbhelper.lib.player.dialog.details import PlayerDetails as cls
    original = cls.__dict__['details']
    key = ('tv', str(params.get('tmdb_id')), str(params.get('season')), str(params.get('episode')))

    def read(self):
        if not self.translation and (self.tmdb_type, str(self.tmdb_id), str(self.season), str(self.episode)) == key:
            return details
        return original.__get__(self, cls)
    cls.details = property(read)
    try:
        yield
    finally:
        cls.details = original


def _play(handle, params):
    from tmdbhelper.lib.script.method.play_player import play_player
    play_player(handle=handle, **params)


def run(handle, params, play=None, fetch=None, card=None, cls=None, clock=time.time, limit=LIMIT, build=None):
    """The episode's open, with the sign over it. True: the tap is dealt with here. False (not inside Kodi): TMDb Helper's route carries on."""
    global _sign
    try:
        import xbmc
        import xbmcgui
        import xbmcplugin
    except ImportError:
        return False
    play, fetch = play or _play, fetch or _fetch
    window = xbmcgui.Window(10000)

    def give_up(by_person):
        if by_person:
            window.setProperty(CANCELLED, '%.3f' % time.time())
        if handle is not None:
            xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())

    if held(window, clock()):
        _log('episode tap: ignored, one is already opening')
        give_up(True)
        return True
    ready = _from_row(params, xbmc.getInfoLabel, build or _build)      # read before the sign is up: a window on top could hide the row
    _sign = sign = Sign(window, card, clock)
    try:
        sign.open()
        box = [] if ready is None else [ready]

        def work():
            try:
                box.append(fetch(params))
            except Exception as error:      # TMDb Helper's own step then runs as it always did
                _log('episode tap: details not fetched ahead (%s)' % type(error).__name__)
        worker = threading.Thread(target=work, daemon=True)
        if ready is None:
            worker.start()
        monitor, end = xbmc.Monitor(), clock() + limit
        while True:
            xbmc.sleep(TICK)
            if sign.cancelled() or monitor.abortRequested():
                _log('episode tap: stopped by Back or Cancel')
                give_up(True)
                return True
            if not worker.is_alive():
                break
            if clock() >= end:
                _log('episode tap: given up, no details after %d s' % limit)
                give_up(False)
                return True
        with preset(params, box[0] if box else None, cls):
            play(handle, params)
        return True
    finally:
        sign.close()
        _sign = None
