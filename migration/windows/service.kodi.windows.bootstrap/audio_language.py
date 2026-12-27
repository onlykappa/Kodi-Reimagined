"""The chosen language and the track that plays (Version 1.3). Windows only; not for English, where nothing changes.

Kodi decides: its own setting (Settings > Player > Audio, locale.audiolanguage) picks the audio track as the file opens, and Kodi remembers per file a
track changed by hand. reimagined_language.apply() points that setting at the chosen language. This module adds only the two things Kodi does not do:

 * a commentary or audio-description track that is only named as one (Kodi knows the flag, not the name) gives way to the normal track;
 * subtitles: audio in the chosen language = off, except forced ones for foreign lines; audio in another language = subtitles in the chosen language,
   from the file first, then the one downloaded for this video before, then the app's own search (it asks nothing).

Subtitles are only touched while Kodi's subtitle language is still "My language": anything else was chosen by hand. A track with no language is never
guessed about. A video whose tracks someone changed by hand is left alone from then on.
"""
import json
import os
import re

import auto_subtitles
import reimagined_words
import subtitle_match
import subtitle_memory

SETTLE = 3              # ticks after our own change before a difference counts as someone's
KEEP = 200              # videos remembered as changed by hand
INDEX = 'tracks-by-hand.json'
PLAYED = 'tracks-language.json'   # the app language each video was last played in
EXTRA = re.compile(r'(?i)commentary|commentaire|commento|comentario|comentário|kommentar|descripti|audio[ ._-]*(?:descri|deskri)|hörfilm')


def wanted(setting, app):
    """The language code a Kodi language setting asks for; '' where it names none ('original', 'mediadefault', 'none'...).
    `app`: the chosen language's id (resource.language.fr_fr)."""
    value = str(setting or '').strip().lower()
    if value == 'default':
        return app.replace('resource.language.', '').split('_')[0]
    return subtitle_match.language(value)


def _normal(stream):
    return not stream.get('isimpaired') and not EXTRA.search(str(stream.get('name') or ''))


def _rank(stream):
    return (bool(stream.get('isdefault')), stream.get('channels') or 0)


def better_audio(streams, current, want):
    """The index to switch to, or None. Only away from a commentary or description track, only within the wanted language."""
    playing = next((s for s in streams if s.get('index') == current), None)
    if not want or not playing or subtitle_match.language(playing.get('language')) != want or _normal(playing):
        return None
    good = [s for s in streams if subtitle_match.language(s.get('language')) == want and _normal(s)]
    return max(good, key=_rank)['index'] if good else None


def _forced(stream):
    return bool(stream.get('isforced')) or 'forced' in str(stream.get('name') or '').lower()


def _best(streams):
    return max(streams, key=lambda s: (not s.get('isimpaired'), bool(s.get('isdefault'))))['index']


def subtitle(playing, streams, current, on, want):
    """What to do about subtitles: an index to turn on, 'off', 'missing' (wanted, and the file has none) or None (leave them).
    `playing`: the language of the audio track in use; `current`, `on`: Kodi's subtitle stream now."""
    if not want or not playing:
        return None
    if playing == want:
        forced = [s for s in streams if subtitle_match.language(s.get('language')) == want and _forced(s)]
        if not forced:
            now = next((s for s in streams if s.get('index') == current), {})
            return 'off' if on and not _forced(now) else None
        good = forced
    else:
        good = [s for s in streams if auto_subtitles.usable(s, want)]
        if not good:
            return 'missing'
    index = _best(good)
    return None if on and current == index else index


def switched_audio(streams, current, want):
    """The track to play when the app language changed since this video was last played: Kodi brings back the old one, remembered for the file.
    `want` '': no language (English) = the file's own default track. None: leave it."""
    good = [s for s in streams if want and subtitle_match.language(s.get('language')) == want and _normal(s)]
    if good:
        index = max(good, key=_rank)['index']
    else:
        usual = [s for s in streams if _normal(s)]
        index = max(usual, key=lambda s: (bool(s.get('isdefault')), -s['index']))['index'] if usual else None
    return None if index == current else index


def _load(root, name=INDEX):
    try:
        with open(os.path.join(root, name), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def by_hand(root, key):
    """None, or whether subtitles were on when the tracks of this video were last changed by hand."""
    return _load(root).get(key) if key else None


def played_in(root, key):
    """The app language this video was last played in; None when not known."""
    return _load(root, PLAYED).get(key) if key else None


def keep(root, key, on):
    _keep(root, INDEX, key, bool(on))


def _keep(root, name, key, value):
    if not key:
        return
    data = _load(root, name)
    data.pop(key, None)
    data[key] = value
    try:
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, name), 'w', encoding='utf-8') as handle:
            json.dump(dict(list(data.items())[-KEEP:]), handle)
    except OSError:
        pass


class Playback:
    """One tick a second or so. rpc(method, params) -> result, label(name) -> Kodi's info label. `root`: the subtitle folder the app downloads into.
    show(path) puts a subtitle file on, search() starts the app's search, known() -> subtitle_memory.known_from for this video."""

    def __init__(self, root, rpc, label, app, log, show, search, known=lambda: None):
        self.root, self.rpc, self.label, self.app, self.log = root, rpc, label, app, log
        self.show, self.search, self.known = show, search, known
        self.reset()

    def reset(self, file=''):
        self.file, self.key, self.seen, self.settling, self.done, self.searching, self.hand = file, '', None, 0, False, False, False

    def _setting(self, name):
        return (self.rpc('Settings.GetSettingValue', {'setting': name}) or {}).get('value')

    def _tracks(self):
        pid = next((p['playerid'] for p in self.rpc('Player.GetActivePlayers', {}) or [] if p.get('type') == 'video'), None)
        if pid is None:
            return None, {}
        return pid, self.rpc('Player.GetProperties', {'playerid': pid, 'properties': [
            'audiostreams', 'currentaudiostream', 'subtitles', 'currentsubtitle', 'subtitleenabled', 'totaltime']}) or {}

    def _state(self, p):
        audio = (p.get('currentaudiostream') or {}).get('index')
        if self.searching:              # the search adds its subtitle whenever it is ready, and may swap it: not a change by hand
            return (audio,)
        on = bool(p.get('subtitleenabled'))
        return (audio, on, (p.get('currentsubtitle') or {}).get('index') if on else None)

    def tick(self, file):
        """`file`: what is playing now, '' for nothing."""
        if file != self.file:
            self.reset(file)
        if not file or self.done:
            return
        pid, p = self._tracks()
        audio = p.get('audiostreams') or []
        if pid is None or not audio:
            return                      # not open yet
        if self.seen is None:
            self._start(pid, p, audio)
        elif self.settling:
            self.settling -= 1
            self.seen = self._state(p)  # Kodi is still taking our change
        elif self._state(p) != self.seen:
            keep(self.root, self.key, p.get('subtitleenabled'))
            self.seen = self._state(p)      # watched on: subtitles may be switched off after the audio was changed
            if not self.hand:
                self.log('audio language: tracks changed by hand; this video is left alone from now on')
            self.hand = True

    def _start(self, pid, p, audio):
        app = self.app()
        total = p.get('totaltime') or {}
        seconds = total.get('hours', 0) * 3600 + total.get('minutes', 0) * 60 + total.get('seconds', 0)
        if 0 < seconds < auto_subtitles.MIN_DURATION:   # a trailer or a clip
            self.done = True
            return
        if not seconds:
            return                      # a live channel reports none; a film will in a moment
        self.key = subtitle_memory.identity(self.label, self.file, self.known())
        before = played_in(self.root, self.key)
        changed = bool(before) and before != app
        english = app == reimagined_words.ENGLISH
        if english and not changed:     # English: nothing is changed
            _keep(self.root, PLAYED, self.key, app)
            self.done = True
            return
        self.seen, self.settling = self._state(p), SETTLE
        hand = by_hand(self.root, self.key)
        if hand is not None:
            if hand and not p.get('subtitleenabled') and not english:
                self._again(wanted('default', app))
            elif not hand and p.get('subtitleenabled'):     # switched off by hand: Kodi puts a forced line back on by itself
                self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'off'})
            return
        _keep(self.root, PLAYED, self.key, app)
        current = (p.get('currentaudiostream') or {}).get('index')
        setting = self._setting('locale.audiolanguage')
        want = wanted(setting, app)
        index = None
        if changed and (want or setting in ('mediadefault', 'original')):
            index = switched_audio(audio, current, want)
        if index is None:
            index = better_audio(audio, current, want)
        if index is not None:
            self.rpc('Player.SetAudioStream', {'playerid': pid, 'stream': index})
            self.log('audio language: another track (language changed, or commentary)')
            current = index
        language = wanted('default', app)
        if changed and p.get('subtitleenabled'):    # the old language's subtitles, remembered for this file
            now = next((s for s in p.get('subtitles') or [] if s.get('index') == (p.get('currentsubtitle') or {}).get('index')), {})
            if english or subtitle_match.language(now.get('language')) != language:
                self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'off'})
                p = dict(p, subtitleenabled=False)
        if not english and self._setting('locale.subtitlelanguage') == 'default':
            self._subtitles(pid, p, audio, current, language, seconds)

    def _again(self, want):
        """The subtitle downloaded for this video before, put back on."""
        found = subtitle_memory.recall(self.root, self.key)
        if not found or subtitle_match.language(found.get('lang')) != want:
            return False
        self.show(found['path'])
        return True

    def _subtitles(self, pid, p, audio, current, want, seconds):
        playing = subtitle_match.language(next((s for s in audio if s.get('index') == current), {}).get('language'))
        streams = p.get('subtitles') or []
        do = subtitle(playing, streams, (p.get('currentsubtitle') or {}).get('index'), bool(p.get('subtitleenabled')), want)
        if do is None:
            return
        if do == 'off':
            self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'off'})
        elif do != 'missing':
            self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': do, 'enable': True})
        elif not self._again(want):
            # the search looks in Kodi's download language: start it only when that is the one wanted
            language = (self._setting('subtitles.languages') or [''])[0]
            if subtitle_match.language(language) == want:
                started = auto_subtitles.consider(self.root, self.key, seconds, streams, want, playing, False, lambda index: None,
                                                  self.search, self.log)
                self.searching = started == 'started'
                if self.searching:
                    self.seen = self._state(p)


def watch(xbmc, xbmcgui, xbmcvfs, wait, root, log):
    def rpc(method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')

    def show(path):
        player.setSubtitles(path)
        player.showSubtitles(True)

    def read(path):
        handle = xbmcvfs.File(path)
        try:
            return handle.read()
        finally:
            handle.close()

    def known():
        try:
            import remote_media
            link = remote_media.original(player.getPlayingFile(), xbmcgui.Window(10000))
        except Exception:
            link = None
        return subtitle_memory.known_from(read, xbmc.getInfoLabel('VideoPlayer.Title'), link=link)

    player = xbmc.Player()
    playback = Playback(os.path.join(root, 'subtitles'), rpc, xbmc.getInfoLabel, lambda: reimagined_words.current(xbmc), log, show,
                        lambda: xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tracks,auto)'), known)
    while not wait(1):
        try:
            file = player.getPlayingFile() if player.isPlayingVideo() else ''
        except RuntimeError:
            file = ''
        playback.tick(file)
