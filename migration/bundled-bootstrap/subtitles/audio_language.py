"""The chosen language and the track that plays (Version 1.3). In English the sound track is left alone, but for a riff and a dub.

On a phone (`subtitles=False`) only the audio track is looked after: its own subtitle memory (subtitle_memory.at_start, auto_subtitles) runs as a video starts, and
two hands on the subtitles would undo each other. There is no language row on a phone, so follow_kodi() does for the audio setting what that row does on the PC.

Kodi decides: its own setting (Settings > Player > Audio, locale.audiolanguage) picks the audio track as the file opens, and Kodi remembers per file a
track changed by hand. reimagined_language.apply() points that setting at the chosen language. This module adds only the things Kodi does not do:

 * a commentary or audio-description track that is only named as one (Kodi knows the flag, not the name) gives way to the normal track;
 * a riff (RiffTrax: a comedy commentary over the film) gives way too, in English as well;
 * a dub nobody asked for gives way to the title's own sound: a file whose Italian track is marked default played an English show in Italian (own_audio);
 * subtitles: audio in the chosen language = off, except forced ones for foreign lines; audio in another language = subtitles in the chosen language,
   from the file first, then the one downloaded for this video before, then the app's own search (it asks nothing);
 * sound that names no language, and English: auto_subtitles.pick() chooses among the file's own subtitles, so no other language ever shows.

Subtitles are only touched while Kodi's subtitle language is still "My language" (in English also while it is as Kodi comes, "original"): anything else was
chosen by hand. What a person chose for this film or show (viewer_choice.py) comes before all of this, in English too.
"""
import json
import os
import re

import auto_subtitles
import reimagined_words
import subtitle_match
import subtitle_memory
import viewer_choice

SETTLE = 3              # ticks after our own change before a difference counts as someone's
KEEP = 200              # videos remembered as changed by hand
INDEX = 'tracks-by-hand.json'
PLAYED = 'tracks-language.json'   # the app language each video was last played in
FOLLOWED = 'audio-language-set.json'   # a phone: what follow_kodi() set, and what was there before
AUDIO = 'locale.audiolanguage'
FACTS = 'special://profile/addon_data/service.kodi.ios.bootstrap/drive-library-art.json'
PRESSED = 4             # seconds since the last press (Kodi's own clock): a change seen now is a person's
REST = 3                # seconds between looks at a phone's film once its tracks are settled
RIFF = r'(?<![^\W_])riff(?:[ ._-]?trax)?(?![^\W_])'      # a comedy commentary spoken over the film; whole words only (not Sheriff)
EXTRA = re.compile(r'(?i)commentary|commentaire|commento|comentario|comentário|kommentar|descripti|audio[ ._-]*(?:descri|deskri)|hörfilm|' + RIFF)


def wanted(setting, app):
    """The language code a Kodi language setting asks for; '' where it names none ('original', 'mediadefault', 'none'...).
    `app`: the chosen language's id (resource.language.fr_fr)."""
    value = str(setting or '').strip().lower()
    if value == 'default':
        return app.replace('resource.language.', '').split('_')[0]
    return subtitle_match.base(value)


def _normal(stream):
    return not stream.get('isimpaired') and not EXTRA.search(str(stream.get('name') or ''))


def _rank(stream):
    return (bool(stream.get('isdefault')), stream.get('channels') or 0)


def better_audio(streams, current, want):
    """The index to switch to, or None. Only away from a commentary or description track, only within the wanted language."""
    playing = next((s for s in streams if s.get('index') == current), None)
    if not want or not playing or subtitle_match.base(playing.get('language')) != want or _normal(playing):
        return None
    good = [s for s in streams if subtitle_match.base(s.get('language')) == want and _normal(s)]
    return max(good, key=_rank)['index'] if good else None


def without_riff(streams, current):
    """The index to switch to, or None. A riff (people joking over the film) is never what somebody means by the film, in English neither and whatever Kodi's setting says:
    the normal track of the same language plays (Sir, 2027-01-01: marked as default and first in the file, it played). No such track: it stays."""
    playing = next((s for s in streams if s.get('index') == current), {})
    if not re.search(RIFF, str(playing.get('name') or ''), re.I):
        return None
    language = subtitle_match.base(playing.get('language'))
    good = [s for s in streams if subtitle_match.base(s.get('language')) == language and _normal(s)]
    return max(good, key=_rank)['index'] if good else None


def own_audio(streams, current, want, spoken):
    """The index to switch to, or None. What plays is neither the person's language nor the title's own (`spoken`, TMDb's original_language): the file only marks it as default
    (Laptop tester 2026-12-30: Breaking Bad in Italian, its English track unused). Then the title's own sound, else the person's language. A dub in the person's language stays."""
    base = subtitle_match.base
    playing = base(next((s for s in streams if s.get('index') == current), {}).get('language'))
    if not spoken or not playing or playing in (base(want), base(spoken)):
        return None
    for language in (base(spoken), base(want)):
        good = [s for s in streams if language and base(s.get('language')) == language and _normal(s)]
        if good:
            return max(good, key=_rank)['index']
    return None


def spoken_in(read, label):
    """The own language of the title that plays, from its saved TMDb facts (own_play.info_for); '' when it is not known or something else plays. Nothing is asked online."""
    try:
        data = json.loads(read(subtitle_memory.STORE) or '{}')
        entry = (data.get('items') or {}).get(data.get('current')) or {}
        film = entry.get('kind') == 'movie'
        name = str(entry.get('title' if film else 'tvshowtitle') or '').strip().lower()
        if not name or name != label('VideoPlayer.Title' if film else 'VideoPlayer.TVShowTitle').strip().lower():
            return ''
        facts = json.loads(read(FACTS) or '{}').get(('film:' if film else 'show:') + str(entry.get('tmdb_id') or '')) or {}
        return str(facts.get('spoken') or '')
    except Exception:
        return ''


def _forced(stream):
    return subtitle_match.forced(stream)


def _best(streams):
    return max(streams, key=lambda s: (not s.get('isimpaired'), bool(s.get('isdefault'))))['index']


def subtitle(playing, streams, current, on, want):
    """What to do about subtitles: an index to turn on, 'off', 'missing' (wanted, and the file has none) or None (leave them).
    `playing`: the language of the audio track in use; `current`, `on`: Kodi's subtitle stream now."""
    if not want or not playing:
        return None
    if playing == want:
        forced = [s for s in streams if subtitle_match.base(s.get('language')) == want and _forced(s)]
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
    good = [s for s in streams if want and subtitle_match.base(s.get('language')) == want and _normal(s)]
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
    """From Version 1.3 and 1.4, before viewer_choice.py: None, or whether subtitles were on when the tracks of this video were last changed by hand."""
    return _load(root).get(key) if key else None


def played_in(root, key):
    """The app language this video was last played in; None when not known."""
    return _load(root, PLAYED).get(key) if key else None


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

    def __init__(self, root, rpc, label, app, log, show, search, known=lambda: None, subtitles=True, by_app=lambda: False, pressed=lambda: True, spoken=lambda: ''):
        self.by_app, self.pressed, self.spoken = by_app, pressed, spoken
        self.root, self.rpc, self.label, self.app, self.log = root, rpc, label, app, log
        self.show, self.search, self.known, self.subtitles = show, search, known, subtitles
        self.opens = 0
        self.reset()

    def reset(self, file=''):
        self.file, self.key, self.choice, self.seen, self.settling, self.done, self.changing = file, '', '', None, 0, False, {}

    def _setting(self, name):
        return (self.rpc('Settings.GetSettingValue', {'setting': name}) or {}).get('value')

    def _tracks(self):
        pid = next((p['playerid'] for p in self.rpc('Player.GetActivePlayers', {}) or [] if p.get('type') == 'video'), None)
        if pid is None:
            return None, {}
        return pid, self.rpc('Player.GetProperties', {'playerid': pid, 'properties': [
            'audiostreams', 'currentaudiostream', 'subtitles', 'currentsubtitle', 'subtitleenabled', 'totaltime']}) or {}

    def _state(self, p):
        audio, on = (p.get('currentaudiostream') or {}).get('index'), bool(p.get('subtitleenabled'))
        return {'audio': audio, 'subtitle': (on, (p.get('currentsubtitle') or {}).get('index') if on else None) if self.subtitles else None}

    def tick(self, file, opens=0):
        """`file`: what is playing now, '' for nothing. `opens`: how often Kodi opened something; the same link opened again is a new start."""
        if file != self.file or opens != self.opens:
            self.opens = opens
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
        else:
            self._watch(pid, p)

    def _watch(self, pid, p):
        """A track changed by a key or on one of Kodi's pages is the person's choice; without a press it is not. Seen twice, so a closing stream is no choice."""
        for what, now in self._state(p).items():
            if now == self.seen[what]:
                self.changing.pop(what, None)
                continue
            before, pressed = self.changing.get(what, (None, False))
            pressed = bool(pressed or self.pressed())
            if before != now:
                self.changing[what] = (now, pressed)
                continue
            del self.changing[what]
            self.seen[what] = now
            if what == 'audio':
                if pressed:
                    viewer_choice.audio(self.root, self.choice, self._stream(p, 'audiostreams', now), self.key)
                    self.log('audio language: the sound track was chosen by hand; kept for this film or show')
            elif pressed and not self.by_app():      # what the app puts on or takes off by itself changes no choice
                if now[0]:
                    stream = self._stream(p, 'subtitles', now[1])
                    viewer_choice.subtitle(self.root, self.choice, stream, self.key, subtitle_memory.file_of(self.root, stream.get('name')))
                else:
                    viewer_choice.subtitle_off(self.root, self.choice, self.key)
            elif now[0] and subtitle_memory.is_off(self.root, self.choice):
                self._off(pid)
                self.log('subtitles: came on by themselves; switched off here before, so off again')
                self.settling = SETTLE

    def _stream(self, p, name, index):
        return next((s for s in p.get(name) or [] if s.get('index') == index), {'index': index})

    def _off(self, pid):
        self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'off'})

    def _start(self, pid, p, audio):
        app = self.app()
        total = p.get('totaltime') or {}
        seconds = total.get('hours', 0) * 3600 + total.get('minutes', 0) * 60 + total.get('seconds', 0)
        if 0 < seconds < auto_subtitles.MIN_DURATION:   # a trailer or a clip
            self.done = True
            return
        if not seconds:
            return                      # a live channel reports none; a film will in a moment
        known = self.known()
        self.key = subtitle_memory.identity(self.label, self.file, known)
        self.video = dict(subtitle_memory.video_of(self.label, known), duration=seconds, filename=os.path.basename(str(self.file).split('|')[0].split('?')[0]))
        self.choice = subtitle_memory.choice_key(self.label, self.file, known)
        self.seen, self.settling = self._state(p), SETTLE
        chosen = viewer_choice.of(self.root, self.choice)
        current = (p.get('currentaudiostream') or {}).get('index')
        before = played_in(self.root, self.key)
        changed = bool(before) and before != app
        english = app == reimagined_words.ENGLISH
        hand = by_hand(self.root, self.key) if not chosen else None
        _keep(self.root, PLAYED, self.key, app)
        index = None
        if chosen.get('audio'):
            index = viewer_choice.audio_index(chosen, audio, self.key)
        elif hand is None and (changed or not english):     # English: nothing is changed
            setting = self._setting('locale.audiolanguage')
            want = wanted(setting, app)
            if changed and (want or setting in ('mediadefault', 'original')):
                index = switched_audio(audio, current, want)
            if index is None:
                index = better_audio(audio, current, want)
        if index is None and hand is None and not chosen.get('audio'):
            index = without_riff(audio, current)
        if index is not None and index != current:
            self.rpc('Player.SetAudioStream', {'playerid': pid, 'stream': index})
            self.log('audio language: another track (chosen before, language changed, or commentary)')
            current = index
        if not chosen.get('audio') and hand is None:
            own = own_audio(audio, current, wanted(self._setting(AUDIO), app) or wanted('default', app), self.spoken())
            if own is not None:
                self.rpc('Player.SetAudioStream', {'playerid': pid, 'stream': own})
                self.log("audio language: the title's own sound; the file marks a dub as its default")
                current = own
        if self.subtitles and not self._chosen(pid, p, seconds):
            self._automatic(pid, p, audio, current, seconds, app, changed, english, hand, bool(chosen.get('audio')))

    def _chosen(self, pid, p, seconds):
        """The subtitle the person chose for this film or show, or its Off; True when there is a choice."""
        what = subtitle_memory.plan(self.root, self.choice, self.key, p.get('subtitles'), self.video)
        if what is None:
            return False
        on = self._state(p)['subtitle']
        if what[0] == 'off':
            if on[0]:
                self._off(pid)
                self.log('subtitles: switched off here before; they stay off')
        elif what[0] == 'track':
            if on != (True, what[1]):
                self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': what[1], 'enable': True})
        elif what[0] == 'file':
            self.show(what[1])
        elif what[1] and not self._again(what[1]):      # this episode has none in the language chosen for the show
            self._fetch(what[1], seconds, p.get('subtitles') or [], '', True)
        return True

    def _automatic(self, pid, p, audio, current, seconds, app, changed, english, hand, picked=False):
        """Nobody chose anything here."""
        if hand is not None:
            if hand and not p.get('subtitleenabled') and not english:
                self._again(wanted('default', app))
            elif not hand and p.get('subtitleenabled'):     # switched off by hand: Kodi puts a forced line back on by itself
                self._off(pid)
            return
        language = wanted('default', app)
        setting = self._setting('locale.subtitlelanguage')
        if setting != 'default' and not (english and setting == 'original'):      # 'original' is how Kodi comes: nobody chose it
            if wanted(setting, app):    # a language chosen by hand in the settings: wanted all the time
                self._missing(wanted(setting, app), seconds, p, audio, current, True)
            return
        if changed and p.get('subtitleenabled'):    # the old language's subtitles, remembered for this file
            now = self._stream(p, 'subtitles', (p.get('currentsubtitle') or {}).get('index'))
            if english or subtitle_match.base(now.get('language')) != language:
                self._off(pid)
                p = dict(p, subtitleenabled=False)
        if english:
            self._own(pid, p, audio, current, language, picked)
            self._missing(language, seconds, p, audio, current, False)
        else:
            self._subtitles(pid, p, audio, current, language, seconds)

    def _own(self, pid, p, audio, current, want, picked=False):
        """One of the file's own subtitles, or off (auto_subtitles.pick)."""
        streams = [subtitle_match.annotate(s, self.video) for s in p.get('subtitles') or []]
        sound = auto_subtitles.spoken(next((s for s in audio if s.get('index') == current), {}))
        do = auto_subtitles.pick(streams, sound, (p.get('currentsubtitle') or {}).get('index'), bool(p.get('subtitleenabled')), want, picked=picked)
        if do == 'off':
            self._off(pid)
        elif do is not None:
            self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': do, 'enable': True})
        if do is not None:
            self.log('subtitles: %s (sound: %s, wanted: %s, %d in the file)' % ('off, the one Kodi took does not belong to this sound' if do == 'off' else '#%s goes on' % do, sound or 'not known', want, len(streams)))

    def _missing(self, want, seconds, p, audio, current, always):
        """None in the wanted language that can be read, and the sound is in another one (or they are wanted always): fetched, as on the phones."""
        streams = [subtitle_match.annotate(s, self.video) for s in p.get('subtitles') or []]
        playing = auto_subtitles.spoken(next((s for s in audio if s.get('index') == current), {}))
        if auto_subtitles.needed(streams, want, playing, always)[0] and not self._again(want):
            self._fetch(want, seconds, streams, playing, always)

    def _again(self, want):
        """The subtitle downloaded for this video before, put back on."""
        found = subtitle_memory.recall(self.root, self.key, self.video)
        if not found or subtitle_match.base(found.get('lang')) != subtitle_match.base(want):
            return False
        self.show(found['path'])
        return True

    def _subtitles(self, pid, p, audio, current, want, seconds):
        playing = auto_subtitles.spoken(next((s for s in audio if s.get('index') == current), {}))
        if not playing:
            return self._own(pid, p, audio, current, want)
        streams = [subtitle_match.annotate(s, self.video) for s in p.get('subtitles') or []]
        do = subtitle(playing, streams, (p.get('currentsubtitle') or {}).get('index'), bool(p.get('subtitleenabled')), want)
        if do is None:
            return
        if do == 'off':
            self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'off'})
        elif do != 'missing':
            self.rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': do, 'enable': True})
        elif not self._again(want):
            self._fetch(want, seconds, streams, playing, False)

    def _fetch(self, want, seconds, streams, playing, always):
        """The app's own search. It looks in Kodi's download language: start it only when that is the one wanted."""
        language = (self._setting('subtitles.languages') or [''])[0]
        if subtitle_match.base(language) == subtitle_match.base(want):
            auto_subtitles.consider(self.root, self.key, seconds, streams, language if always else want, playing, always, lambda index: None, self.search, self.log)


def follow_kodi(root, rpc, app):
    """A phone: Kodi's audio setting follows Kodi's language ("My language") while nobody chose another one, and English gives back what was there."""
    now = (rpc('Settings.GetSettingValue', {'setting': AUDIO}) or {}).get('value')
    before = _load(root, FOLLOWED).get('before')
    if now is None:
        return False
    if app == reimagined_words.ENGLISH:
        if not before:
            return False
        value, before = (before if now == 'default' else None), None      # chosen by hand meanwhile: it stays
    elif now == 'mediadefault' and not before:      # with a record it was put back by hand
        value, before = 'default', now
    else:
        return False
    if value and rpc('Settings.SetSettingValue', {'setting': AUDIO, 'value': value}) is not True:
        return False
    try:
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, FOLLOWED), 'w', encoding='utf-8') as handle:
            json.dump({'before': before} if before else {}, handle)
    except OSError:
        pass
    return bool(value)


def watch(xbmc, xbmcgui, xbmcvfs, wait, root, log, subtitles=True):
    def rpc(method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')

    def show(path):
        subtitle_memory.by_app(xbmcgui.Window(10000))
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

    class Opened(xbmc.Player):
        count = 0

        def onAVStarted(self):
            self.count += 1

    player = Opened()
    playback = Playback(os.path.join(root, 'subtitles'), rpc, xbmc.getInfoLabel, lambda: reimagined_words.current(xbmc), log, show,
                        lambda: xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tracks,auto)'), known, subtitles,
                        lambda: subtitle_memory.was_by_app(xbmcgui.Window(10000)),
                        lambda: xbmc.getGlobalIdleTime() <= PRESSED, lambda: spoken_in(read, xbmc.getInfoLabel))
    seen = None
    while not wait(1 if subtitles or not playback.file or playback.seen is None or playback.settling else REST):
        try:
            file = player.getPlayingFile() if player.isPlayingVideo() else ''
        except RuntimeError:
            file = ''
        if not subtitles and not file:
            language = xbmc.getInfoLabel('System.Language')
            if language != seen and follow_kodi(playback.root, rpc, reimagined_words.current(xbmc)):
                log('audio language: the audio setting follows the language')
            seen = language
        playback.tick(file, player.count)
