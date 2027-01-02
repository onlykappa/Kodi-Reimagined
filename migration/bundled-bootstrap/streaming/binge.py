"""Auto-play the next episode (owner, 2026-12-06: "add the next episode feature and auto play").

The Next Episode button already exists (next_episode.py). This is the same thing started by the end of an episode: Kodi says `Player.OnAVStart` when a video
shows its first picture and `Player.OnStop` with {"end": true} when it ran to its natural end (a stop by the person says end false, so nothing starts). The
episode seen at the start is kept; at a natural end the next one is asked for through next_episode.play_after, so the own route, a downloaded copy and TMDb
Helper all behave as they do for the button. Switch: Settings > Customisation > Streaming > "Play the next episode automatically" (on by default, skin
setting Stream.NoAutoNext inverted). A film, a clip, a playlist that still has items and the last aired episode start nothing.
"""
import json
import threading
import time

NO_AUTO = 'Stream.NoAutoNext'
IN_A_ROW = 3             # episodes that play one after another without a touch; then the person is asked (DEC-097)
CARD_SECONDS = 5          # the Up Next card shows over the last 5 seconds of an episode (DEC-101)
AHEAD_SECONDS = 180       # the next episode is made ready this long before the end (next_ahead.py)
CALM_SECONDS = 20         # the video on screen stopped to load: the next episode is only prepared this long after it
GAP_SECONDS = 20          # two starts closer than this are one (a duplicate notification)
PROPS = ['showtitle', 'season', 'episode', 'uniqueid', 'file', 'title', 'art']


def enabled(visible):
    try:
        return not visible('Skin.HasSetting(%s)' % NO_AUTO)
    except Exception:
        return True


LABELS = {'showtitle': 'VideoPlayer.TVShowTitle', 'season': 'VideoPlayer.Season', 'episode': 'VideoPlayer.Episode', 'title': 'VideoPlayer.Title'}
ART = 'Player.Art(tvshow.fanart)', 'Player.Art(fanart)', 'Player.Art(thumb)'


def playing_item(rpc, playerid, properties):
    """Player.GetItem's item. On a PC it can say "unknown" for a video that sits outside a playlist, for as long as it plays (2026-12-30); the player's own labels
    still name the episode, so they fill it in. The labels change nothing when Kodi did answer, or when they name no episode."""
    item = ((rpc('Player.GetItem', {'playerid': playerid, 'properties': properties}).get('result')) or {}).get('item') or {}
    if item.get('showtitle') or item.get('type') not in (None, '', 'unknown'):
        return item
    labels = (rpc('XBMC.GetInfoLabels', {'labels': list(LABELS.values()) + list(ART)}).get('result')) or {}
    show, season, episode = (str(labels.get(LABELS[n]) or '').strip() for n in ('showtitle', 'season', 'episode'))
    if not (show and season.isdigit() and episode.isdigit()):
        return item
    art = {name[len('Player.Art('):-1]: labels[name] for name in ART if labels.get(name)}
    return dict(item, type='episode', showtitle=show, season=int(season), episode=int(episode), title=str(labels.get(LABELS['title']) or ''), art=art)


def announced(data):
    """The item inside Kodi's own notice (Player.OnAVStart / OnStop), {} when there is none."""
    try:
        return dict((json.loads(data) if isinstance(data, str) else data or {}).get('item') or {})
    except (TypeError, ValueError, AttributeError):
        return {}


def is_episode(item):
    item = item or {}
    try:
        return bool(str(item.get('showtitle') or '').strip()) and int(item.get('season')) >= 0 and int(item.get('episode')) >= 0
    except (TypeError, ValueError):
        return False


class Binge(object):
    """rpc(method, params) -> dict; visible = xbmc.getCondVisibility; start(item) does the play (next_episode.play_after on its own thread); log(text)."""
    def __init__(self, rpc, visible, start, log=None, clock=time.time, pause=None, card=None, early=None, ahead=None):
        self.early = early or (lambda: False)      # True when the video that just ended stopped far from its end (stream_recovery)
        self.rpc, self.visible, self.start, self.log, self.clock = rpc, visible, start, log or (lambda text: None), clock
        self.pause = pause or (lambda item: None)     # called instead of start() once IN_A_ROW episodes played without a touch
        self.card = card          # up_next.Cards: show(item, seconds, slim) / take() / hide(); None draws nothing
        self.declined = False     # Cancel on the card: this episode ends without a next one
        self.ahead = ahead        # next_ahead.start(item, length) -> the Event that ends the preparation; None prepares nothing
        self.getting, self.asked = None, False
        self.loading, self.held = float('-inf'), False      # when this video last stopped to load, and whether the log said that we wait for it
        self.item = None
        self.last = 0.0
        self.run = 0              # episodes played in this chain
        self.chained = False      # the video that just started was started by us

    def started(self, data=None):
        """A video showed its first picture: keep it when it is an episode, forget the last one otherwise. data: the notice's own text, used when Kodi's answer names nothing."""
        self.item = None
        self.declined = False
        self.getting, self.asked = None, False
        self.loading, self.held = float('-inf'), False
        self._hide()
        self.run = self.run + 1 if self.chained else 1       # a start we did not ask for is a person's: the count begins again
        self.chained = False
        try:
            players = (self.rpc('Player.GetActivePlayers', {}).get('result')) or []
            video = [p['playerid'] for p in players if p.get('type') == 'video']
            if not video:
                return
            item = playing_item(self.rpc, video[0], PROPS)
            if not is_episode(item) and is_episode(announced(data)):
                item = dict(item, **announced(data))
            props = (self.rpc('Player.GetProperties', {'playerid': video[0], 'properties': ['playlistid', 'position']}).get('result')) or {}
            more = False
            if props.get('playlistid', -1) >= 0:
                size = int(((self.rpc('Playlist.GetProperties', {'playlistid': props['playlistid'], 'properties': ['size']}).get('result')) or {}).get('size') or 0)
                more = bool(size and 0 <= int(props.get('position', -1)) < size - 1)
            if is_episode(item) and not more:
                self.item = item
        except Exception as error:
            self.log('Kodi iOS binge: could not read the video (%s)' % type(error).__name__)

    def _drop(self):
        """No next episode after all: its preparation ends."""
        getting, self.getting = self.getting, None
        if getting is not None:
            getting.set()

    def stopped(self, data):
        """Player.OnStop. -> True when the next episode was asked for."""
        asked = self._stopped(data)
        if not asked:
            self._drop()
        self.getting = None
        return asked

    def _stopped(self, data):
        try:
            ended = bool((json.loads(data) if isinstance(data, str) else data or {}).get('end'))
        except (TypeError, ValueError):
            ended = False
        item, self.item = self.item, None
        declined, self.declined = self.declined, False
        self._hide()
        if not ended or item is None or declined:
            return False
        if self.early():
            self.log('Kodi iOS binge: the video stopped early; no next episode')
            return False
        if not enabled(self.visible):
            self.log('Kodi iOS binge: the episode ended; auto-play is off')
            return False
        now = self.clock()
        if now - self.last < GAP_SECONDS:
            return False
        self.last = now
        if self.run >= IN_A_ROW:
            self.log('Kodi iOS binge: %d episodes in a row; asking if still watching' % self.run)
            self.run = 0
            self.pause(item)
            return False
        self.log('Kodi iOS binge: the episode ended; asking for the next one')
        self.chained = True
        self.start(item)
        return True

    def _hide(self):
        if self.card is not None:
            try:
                self.card.hide()
            except Exception:
                pass

    def _short(self):
        """Did the video on screen itself stop to load a moment ago? (Player.CacheLevel says nothing near the end: the rest of the file may be loaded.)"""
        if self.clock() - self.loading < CALM_SECONDS:
            if not self.held:
                self.held = True
                self.log('Kodi iOS binge: the next episode waits, this video just stopped to load')
            return True
        return False

    def tick(self, slim=False):
        """Called about once a second by the service. Shows the card over the last CARD_SECONDS of an episode, hides it on a pause or a seek back, and acts on a tap."""
        if self.card is None or self.item is None or self.declined or not enabled(self.visible):
            self._hide()
            return
        if self.run >= IN_A_ROW:
            return                # the Still watching card replaces Up Next
        try:
            players = (self.rpc('Player.GetActivePlayers', {}).get('result')) or []
            video = [p['playerid'] for p in players if p.get('type') == 'video']
            if not video:
                self._hide()
                return
            got = (self.rpc('Player.GetProperties', {'playerid': video[0], 'properties': ['time', 'totaltime', 'speed']}).get('result')) or {}
            seconds = lambda t: int(t.get('hours', 0)) * 3600 + int(t.get('minutes', 0)) * 60 + int(t.get('seconds', 0))
            left = seconds(got.get('totaltime') or {}) - seconds(got.get('time') or {})
            total = seconds(got.get('totaltime') or {})
        except Exception:
            self._hide()
            return
        tapped = self.card.take()
        if tapped == 'cancel':
            self.declined = True
            self._drop()
            self._hide()
            self.log('Kodi iOS binge: Up Next cancelled')
            return
        if tapped == 'play':
            item, self.item = self.item, None
            self._hide()
            self.last = self.clock()
            self.chained = True
            self.log('Kodi iOS binge: Play Now')
            self.start(item)
            return
        if self.ahead is not None and self.visible('Player.Caching'):
            self.loading = self.clock()
            self._drop()          # this video stops to load: the line is its own
        if self.ahead is not None and not self.asked and total > 0 and 0 <= left <= AHEAD_SECONDS and got.get('speed', 1) != 0 and not self._short():
            self.asked = True
            try:
                self.getting = self.ahead(self.item, total)
            except Exception as error:
                self.log('Kodi iOS binge: the next episode is not prepared (%s)' % type(error).__name__)
        if total <= 0 or left > CARD_SECONDS or left < 0 or got.get('speed', 1) == 0:
            self._hide()
            return
        self.card.show(self.item, max(left, 0), slim)
