"""Skip intro (Sir, 2026-12-30; board v1.5/player-02-skip-intro, approved, keys as in way A): a button while the opening of an episode plays. One press goes to its end.
Nothing skips by itself, and no known end means no button.

Where the end comes from: 1. a chapter of the file itself that is named Intro or Opening. 2. IntroDB (introdb.app), a free service whose terms allow media players and ask for no key or
account (read 2026-12-30). It sees the show's IMDb number, the season and the episode, nothing else; asked once per episode, in the background, and the answer is kept.

This file only says where the jump goes, in the Home property PLACE: 'chapter' (the next chapter) or a percentage of the video. The skin draws the button while it is set and jumps
with Kodi's own command, so no script starts at a press. tick() is called about once a second."""
from file_lock import replace as atomic_replace
import json
import os
import re
import threading
import time

PLACE = 'KodiIOS.SkipIntro'
OFF = 'Stream.NoSkipIntro'
DONE = 'KodiIOS.SkipIntroDone'      # set for 2 seconds after a jump, for the note
BUTTON, PLAY = 7161, 7112
URL = 'https://api.introdb.app/segments?imdb_id=%s&season=%d&episode=%d'
STORE = 'skip_intro.json'
KEPT = 400                   # episodes
ASK_AGAIN = 7 * 86400        # seconds until an episode nobody had timed is asked about again
TRIES, PAUSE = 5, 2          # what plays is noted by Continue Watching a moment after the start: asked again so often, after so many seconds
LAST_SECONDS = 10            # the corner belongs to Up next
NAMED = re.compile(r'(the )?(intro|opening|opening (credits|theme|titles?|song)|op|title sequence|main titles?)( \d)?', re.I)


def named(chapter):
    return bool(NAMED.fullmatch(str(chapter or '').strip()))


def clicks():
    """[(condition or '', command)] of a press, the same on every device. The button is gone with the first press, so a second one does nothing."""
    chapter = 'String.IsEqual(Window(Home).Property(%s),chapter)' % PLACE
    return [('', 'SetProperty(%s,1,home)' % DONE), ('', 'AlarmClock(skipintro,ClearProperty(%s,home),00:02,silent)' % DONE), (chapter, 'Action(ChapterOrBigStepForward)'),
            ('!' + chapter, 'PlayerControl(SeekPercentage($INFO[Window(Home).Property(%s)]))' % PLACE), ('', 'ClearProperty(%s,home)' % PLACE)]


def times_of(answer):
    """(start, end) in seconds from IntroDB's answer; None: nobody has timed it, or it is no opening."""
    try:
        intro = answer.get('intro') or {}
        start, end = float(intro['start_sec']), float(intro['end_sec'])
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    return (start, end) if start >= 0 and 5 <= end - start <= 300 else None


def fetch(imdb, season, episode):
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(URL % (imdb, season, episode), headers={'User-Agent': 'KodiReimagined', 'Accept': 'application/json'}), timeout=8) as reply:
        return json.loads(reply.read(65536).decode('utf-8'))


def imdb_of(tmdb):
    import stremio_source
    return stremio_source.imdb_from_tmdb({'media_type': 'episode', 'tmdb': tmdb})


class Store(object):
    """{'tmdb:season:episode': [start, end, when]}; [0, 0, when]: nobody had timed it."""
    def __init__(self, folder):
        self.path = os.path.join(folder, STORE)

    def read(self):
        try:
            with open(self.path, encoding='utf-8') as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def keep(self, key, times):
        data = self.read()
        data[key] = list(times or (0, 0)) + [int(time.time())]
        newest = sorted(data, key=lambda k: data[k][2], reverse=True)[:KEPT]
        with open(self.path + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump({k: data[k] for k in newest}, handle)
        atomic_replace(self.path + '.tmp', self.path)


class Skip(object):
    """episode() -> (tmdb, season, episode) of what plays, or None; on_tv() -> True while it plays on a TV."""
    def __init__(self, xbmc, home, folder, episode, on_tv=lambda: False, log=lambda text: None, ask=fetch, number=imdb_of):
        self.xbmc, self.home, self.store = xbmc, home, Store(folder)
        self.episode, self.on_tv, self.log, self.ask, self.number = episode, on_tv, log, ask, number
        self.file, self.times, self.shown = '', None, ''
        self.known, self.chapter = False, False      # the episode is known; a chapter of this file is named as the opening

    def which(self, file):
        for left in range(TRIES - 1, -1, -1):
            try:
                who = self.episode()
            except Exception:      # noqa: BLE001 - its record is being written
                who = None
            if who or not left or self.file != file:
                return who
            time.sleep(PAUSE)

    def look(self, file):
        try:
            who = self.which(file)
            if not who or self.file != file:
                return
            self.known = True
            tmdb, season, episode = who
            key = '%s:%d:%d' % who
            old = self.store.read().get(key)
            if old and (old[1] or time.time() - old[2] < ASK_AGAIN):
                times = tuple(old[:2]) if old[1] else None
            else:
                imdb = self.number(tmdb)
                if not imdb:
                    return
                times = times_of(self.ask(imdb, season, episode))
                self.store.keep(key, times)
            if self.file == file:
                self.times = times
            self.log('skip intro: %s' % ('the opening ends at %d s' % times[1] if times else 'no times for this episode'))
        except Exception as error:      # noqa: BLE001 - no answer is no button
            self.log('skip intro: not known (%s)' % type(error).__name__)

    def place(self):
        """Where a press goes now; '' for no button."""
        x = self.xbmc
        if not x.getCondVisibility('Player.HasVideo') or x.getCondVisibility('Skin.HasSetting(%s) | VideoPlayer.Content(livetv)' % OFF):
            self.file = ''
            return ''
        player = x.Player()
        file, at, total = player.getPlayingFile(), player.getTime(), player.getTotalTime()
        if file != self.file:
            self.file, self.times, self.known, self.chapter = file, None, False, False
            threading.Thread(target=self.look, args=(file,), daemon=True).start()
        opening = named(x.getInfoLabel('Player.ChapterName'))
        self.chapter = self.chapter or opening      # the file says it itself: the other times would bring the button back after the jump, and a second press skips story
        if not self.known or total <= 0 or at > total - LAST_SECONDS or self.on_tv():      # a film may have a chapter named Opening too
            return ''
        if opening and x.getCondVisibility('Integer.IsLess(Player.Chapter,Player.ChapterCount)'):
            return 'chapter'
        if self.times and not self.chapter and self.times[0] <= at < self.times[1] - 1 and self.times[1] < total - LAST_SECONDS:      # an end behind the video's own is from another cut
            return '%.4f' % (100.0 * self.times[1] / total)
        return ''

    def tick(self):
        try:
            now = self.place()
        except Exception:      # noqa: BLE001 - the video ended between two questions
            now = ''
        if now == self.shown:
            return
        if not now and self.xbmc.getCondVisibility('Window.IsActive(videoosd) + Control.HasFocus(%d)' % BUTTON):
            self.xbmc.executebuiltin('SetFocus(%d)' % PLAY)      # the ring does not go away with the button
        self.shown = now
        self.home.setProperty(PLACE, now) if now else self.home.clearProperty(PLACE)


def in_kodi(xbmc, xbmcgui, xbmcvfs, rpc, log, on_tv=lambda: False):
    """The episode is Continue Watching's entry for what plays, as the Next Episode button finds it: the player must name the same season and episode."""
    def episode():
        import binge
        import next_episode
        handle = xbmcvfs.File(next_episode.CONTINUE_STORE)
        try:
            data = json.loads(handle.read() or '{}')
        finally:
            handle.close()
        players = [p['playerid'] for p in (rpc('Player.GetActivePlayers', {}).get('result') or []) if p.get('type') == 'video']
        entry = next_episode.current_entry(data, binge.playing_item(rpc, players[0], binge.PROPS)) if players else None
        return (str(entry['tmdb_id']), int(entry['season']), int(entry['episode'])) if entry else None
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    return Skip(xbmc, xbmcgui.Window(10000), folder, episode, on_tv, log)
