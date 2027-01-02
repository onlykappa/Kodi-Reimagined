"""Ask before P2P (board v1.2/p2p-ask-01, approved 2026-12-26). Windows, streams only.

With P2P on, no debrid service in use and no hosted file, the quality card asks before anything goes to a torrent site, a tracker, the DHT or the engine. A yes is the person's
wish and nothing more: it opens no gate and stands for no VPN check. torrent_gate and elementum_download._torrent_gate look again by themselves, exactly as without it.

asking()   the switch "Ask before streaming" on the P2P page, a small file in the app's profile. No file, or one that cannot be read, is on.
first()    called once at the start of every play: must this one ask? Not when it is the P2P page's Try again for this very title, nor when Next Episode started it after a yes for
           the same show with playback not stopped since.
yes()      the person said yes to this title. Kept on Kodi's Home window, so only while Kodi runs; Next Episode is the only thing that reads it.
Python 3.8, no Kodi needed."""
import json
import os
import threading
import time
from file_lock import replace as atomic_replace

NAME = 'p2p-ask.json'
YES = 'KodiIOS.P2PYes'                 # {'tmdb', 'stamp': the Next Episode start this yes was last used for}
AGAIN = 'KodiIOS.P2PTryAgain'          # {'title', 'at'}: the P2P page's Try again was pressed for this title; read once
NEXT = 'KodiIOS.NextEpisode.At'        # next_episode.BUSY: when Next Episode (the button, or the end of an episode) last started one
STARTING = 'kodi_ios.own_play_started'  # own_play.GUARD: a play is being prepared
AGAIN_SECONDS, NEXT_SECONDS, PLAY_SECONDS = 60, 180, 600      # NEXT: closing the old video has taken 64 s (PC, 2026-12-26)


def _home():
    import xbmcgui
    return xbmcgui.Window(10000)


def path(profile=None):
    import p2p_switch
    where = p2p_switch.path(profile)
    return os.path.join(os.path.dirname(where), NAME) if where else ''


def asking(profile=None):
    try:
        with open(path(profile), encoding='utf-8') as handle:
            return json.load(handle).get('ask') is not False
    except Exception:
        return True


def write(value, profile=None):
    try:
        where = path(profile)
        if not where:
            return False
        os.makedirs(os.path.dirname(where), exist_ok=True)
        with open(where + '.part', 'w', encoding='utf-8', newline='\n') as handle:
            json.dump({'ask': bool(value)}, handle)
        atomic_replace(where + '.part', where)
        return True
    except Exception:
        return False


def holds(profile=None):
    """May nothing be searched ahead of a press? True on Windows while a stream could only come from P2P and the person wants to be asked first."""
    import p2p_switch
    if not p2p_switch.windows():
        return False
    try:
        return p2p_switch.peers(profile) and asking(profile)
    except Exception:
        return True


def _title(values):
    return '|'.join(str((values or {}).get(key) or '') for key in ('type', 'tmdb', 'season', 'episode', 'title'))


def _read(home, key):
    try:
        found = json.loads(home.getProperty(key) or 'null')
        return found if isinstance(found, dict) else {}
    except Exception:
        return {}


def _stamp(home):
    try:
        return float(home.getProperty(NEXT) or 0)
    except Exception:
        return 0.0


def again(values, home=None, clock=time.time):
    """The P2P page is about to start its waiting title again."""
    (home or _home()).setProperty(AGAIN, json.dumps({'title': _title(values), 'at': clock()}))


def first(values, home=None, clock=time.time):
    try:
        home = home or _home()
        left, before, stamp = _read(home, AGAIN), _read(home, YES), _stamp(home)
        home.clearProperty(AGAIN)
        if left and left.get('title') == _title(values) and 0 <= clock() - float(left.get('at') or 0) < AGAIN_SECONDS:
            yes(values, home)
            return False
        chained = bool(before.get('tmdb')) and values.get('type') == 'episode' and before['tmdb'] == str(values.get('tmdb') or '')
        if chained and 0 <= clock() - stamp < NEXT_SECONDS and stamp != before.get('stamp'):
            home.setProperty(YES, json.dumps(dict(before, stamp=stamp)))
            return False
        home.clearProperty(YES)      # another title, or a press of the person's own
    except Exception:
        pass
    return True


def yes(values, home=None):
    try:
        home = home or _home()
        home.setProperty(YES, json.dumps({'tmdb': str(values.get('tmdb') or ''), 'stamp': _stamp(home)}))
    except Exception:
        pass


def stopped(data, home=None, clock=time.time):
    """Player.OnStop. The person stopped the video: the next one asks again. Not at the end of an episode, not when Next Episode stops the old one, and not while a play is still
    being prepared (it stops one version to try the next)."""
    import p2p_switch
    if not p2p_switch.windows():
        return
    try:
        if (json.loads(data) if isinstance(data, str) else data or {}).get('end'):
            return
    except Exception:
        pass
    try:
        home = home or _home()
        stamp = _stamp(home)
        on_its_way = stamp != _read(home, YES).get('stamp') and 0 <= clock() - stamp < NEXT_SECONDS      # a Next Episode since the yes: this is it closing the old video, however long that took
        if on_its_way or 0 <= clock() - stamp < 10 or 0 <= clock() - float(home.getProperty(STARTING) or 0) < PLAY_SECONDS:
            return
        home.clearProperty(YES)
    except Exception:
        pass


class Look(object):
    """The quiet VPN look beside the hosted search (`look`: torrent_gate.may_search, read-only): its green answer is fresh when the card needs it. ready() looks again itself."""
    def __init__(self, look, every=8.0):
        self.look, self.ended = look, threading.Event()

        def work():
            while not self.ended.is_set():
                self.ready()
                self.ended.wait(every)
        threading.Thread(target=work, name='p2p-ask-look', daemon=True).start()

    def ready(self):
        try:
            return bool(self.look())
        except Exception:
            return False

    def stop(self):
        self.ended.set()
