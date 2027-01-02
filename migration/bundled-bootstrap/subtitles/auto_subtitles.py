"""Subtitles that are there without asking (owner, build 646 logs: "make subtitles work reliably everytime everywhere").

Every failure in the logs came down to one situation: the video starts with no usable subtitle in the viewer's language (none at all, a track marked forced that
holds only signs and songs, or an embedded track whose cues have no length) and nothing happens until the viewer opens the menu and taps Download and apply. When
a video starts, after the service's own check of what Kodi came up on (subtitle_memory.at_start), this decides whether that is the case and, if so, starts the
same search, download and apply the menu's button does (tracks.py, mode `auto`), once per video every few hours so a provider's quota is not spent twice.

It acts only when a subtitle is wanted: the viewer asked Kodi for subtitles in a language all the time (Settings > Subtitles), or the sound is in another language
than the subtitles. Everything outside Kodi is passed in, so the rules are tested here."""
import json
import os
import time

EVERY = 6 * 3600          # seconds before the same video is tried again
MIN_DURATION = 600        # seconds: shorter things (clips, live streams that report no length) are left alone
INDEX = 'subtitle-auto.json'


def _language(value):
    import subtitle_match as sm
    return sm.base(value) or ''


def usable(stream, wanted, zero=lambda index: None):
    """True for a subtitle stream that shows the dialogue in `wanted`: that language, not marked forced (signs and songs only), cues with a length,
    and not refused by the matcher."""
    if stream.get('match_rejected'):
        return False
    if _language(stream.get('language')) != _language(wanted):
        return False
    import subtitle_match
    if subtitle_match.forced(stream) or subtitle_match.other_country(stream, wanted):
        return False
    try:
        if zero(stream.get('index')):
            return False
    except Exception:
        pass
    return True


def needed(streams, wanted, audio, always, zero=lambda index: None):
    """(True/False, why): is there no usable subtitle in `wanted` while a subtitle is wanted."""
    asked, wanted = wanted, _language(wanted)
    audio = _language(audio)
    if not wanted:
        return False, 'no subtitle language chosen'
    if not (always or (audio and audio != wanted)):
        return False, 'the sound is in the subtitle language and subtitles are not asked for all the time'
    for stream in streams or ():
        if usable(stream, asked, zero):
            return False, 'a usable %s track is there (#%s)' % (wanted, stream.get('index'))
    return True, 'no usable %s track (%d stream%s)' % (wanted, len(streams or ()), '' if len(streams or ()) == 1 else 's')


def spoken(stream):
    """The language of a sound track: what the file says, else the one its name says ("English 5.1"); '' when neither does."""
    import re

    import subtitle_match as sm
    words = re.findall(r'[a-z]{4,}', str(stream.get('name') or '').lower())
    return _language(stream.get('language')) or next((sm.LANGUAGES[word] for word in words if word in sm.LANGUAGES), '')


def pick(streams, sound, current, on, wanted, zero=lambda index: None, picked=False):
    """Nobody chose a subtitle here: which of the file's own goes on. An index, 'off', or None (leave it). For Windows and phones.

    Kodi takes the track the file marks as default when the sound names no language: a Spanish film came up with Chinese subtitles, its English ones unused (Laptop tester 2026-12-30).
    So: sound that is not known to be in the person's language = their language, the whole dialogue before a forced one. Another language is never shown; none is better.
    `picked`: the sound was chosen by hand here. In the person's own language it needs no subtitles but a forced one: what is on is Kodi's memory of the other sound
    (Laptop tester 2026-12-30: Bleach's English sound came back with English SDH)."""
    import subtitle_match as sm
    want = _language(wanted)
    if not want:
        return None
    if sound != want:
        mine = [s for s in streams or () if usable(s, wanted, zero)]
        mine = mine or [s for s in streams or () if _language(s.get('language')) == want and sm.forced(s) and not s.get('match_rejected') and not sm.other_country(s, wanted)]
        if mine:
            if on and current in [s.get('index') for s in mine]:
                return None
            return max(mine, key=lambda s: (not sm.impaired(s), bool(s.get('isdefault'))))['index']
    now = next((s for s in streams or () if s.get('index') == current), {}) if on else {}
    if picked and on and sound == want and now and not sm.forced(now):
        return 'off'
    return 'off' if _language(now.get('language')) not in ('', want) else None


def _load(root):
    try:
        with open(os.path.join(root, INDEX), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def allowed(root, key, now=time.time, record=True):
    """True when this video has not been tried in the last EVERY seconds (and notes it now)."""
    if not key:
        return False
    data = _load(root)
    at = data.get(key)
    if at is not None and 0 <= now() - float(at) < EVERY:
        return False
    if record:
        data[key] = int(now())
        for old in [k for k, v in data.items() if now() - float(v) >= EVERY]:
            del data[old]
        try:
            os.makedirs(root, exist_ok=True)
            with open(os.path.join(root, INDEX), 'w', encoding='utf-8') as out:
                json.dump(data, out, separators=(',', ':'))
        except OSError:
            pass
    return True


def consider(root, key, duration, streams, wanted, audio, always, zero, launch, log, now=time.time, video=None):
    """Called when a video has started and subtitle_memory has had its say. `video`: what plays (subtitle_match.assess). Returns 'started', or why not."""
    try:
        if float(duration or 0) < MIN_DURATION:
            return 'too short'
        if video:
            import subtitle_match
            streams = [subtitle_match.annotate(stream, video) for stream in streams or ()]
        yes, why = needed(streams, wanted, audio, always, zero)
        if not yes:
            return why
        if not allowed(root, key, now):
            return 'tried lately'
        log('auto subtitles: %s; fetching them' % why)
        launch()
        return 'started'
    except Exception as error:
        try:
            log('auto subtitles: not started (%s)' % type(error).__name__)
        except Exception:
            pass
        return 'failed'
