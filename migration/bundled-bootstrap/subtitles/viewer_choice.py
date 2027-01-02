"""What the person chose for this film or show: the one record everything that switches sound or subtitles by itself reads first (Sir, 2026-12-30: "off stays off").

Only a press writes here: our menus, the keys of the PC, Kodi's own pages (audio_language.Playback sees those, with Kodi's clock of the last press). A download the
app fetched, a track it took off, Kodi's own idea at a new link: never.

One entry per film or whole show (subtitle_memory.choice_key), so a fresh link after a lost stream and the next episode find it without being told:
  {'subtitle': {'off': true} | {'language', 'name', 'index', 'kind', 'file'}, 'audio': {'language', 'name', 'index', 'kind'}, 'video', 'rev', 'at'}
In the same video the very track comes back; in the next episode or behind another link the language and the kind count, never the number alone."""
import json
import os
import re
import time

import subtitle_match
from file_lock import replace as atomic_replace

INDEX = 'viewer-choice.json'
KEEP = 2000
SPECIAL = re.compile(r'(?i)commentary|commentaire|commento|comentario|comentário|kommentar|descripti|audio[ ._-]*(?:descri|deskri)|hörfilm')


def _load(root):
    try:
        with open(os.path.join(root, INDEX), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def of(root, key):
    entry = _load(root).get(key) if root and key else None
    return entry if isinstance(entry, dict) else {}


def revision(root, key):
    """Another number after every press: a search that took a while compares it before it puts anything on."""
    return of(root, key).get('rev', 0)


def _write(root, key, what, value, video, now):
    if not root or not key:
        return
    data = _load(root)
    entry = data.pop(key, None)
    entry = entry if isinstance(entry, dict) else {}
    if value is None:
        entry.pop(what, None)
    else:
        entry[what] = value
    entry.update(rev=entry.get('rev', 0) + 1, at=int(now()))
    if video:
        entry[what + '_video'] = video
    data[key] = entry
    try:
        os.makedirs(root, exist_ok=True)
        temp = os.path.join(root, INDEX + '.tmp')
        with open(temp, 'w', encoding='utf-8') as handle:
            json.dump(dict(list(data.items())[-KEEP:]), handle, separators=(',', ':'))
        atomic_replace(temp, os.path.join(root, INDEX))
    except OSError:
        pass


def _kind(stream, sound):
    if sound:
        return 'special' if stream.get('isimpaired') or SPECIAL.search(str(stream.get('name') or '')) else ''
    return 'forced' if subtitle_match.forced(stream) else 'impaired' if subtitle_match.impaired(stream) else ''


def _record(stream, sound=False):
    return {'language': str(stream.get('language') or ''), 'name': str(stream.get('name') or ''), 'index': stream.get('index'), 'kind': _kind(stream, sound)}


def subtitle_off(root, key, video='', now=time.time):
    _write(root, key, 'subtitle', {'off': True}, video, now)


def subtitle_on(root, key, video='', now=time.time):
    """Subtitles were switched on and nobody can say which: only the Off goes."""
    if of(root, key).get('subtitle', {}).get('off'):
        _write(root, key, 'subtitle', None, video, now)


def subtitle(root, key, stream, video='', file=None, now=time.time):
    """`stream`: Kodi's entry of the chosen track; `file`: the file behind it when it lies outside the film."""
    _write(root, key, 'subtitle', dict(_record(stream), **({'file': file} if file else {})), video, now)


def audio(root, key, stream, video='', now=time.time):
    _write(root, key, 'audio', _record(stream, True), video, now)


def forget(root, key):
    """The chosen subtitle was removed from the menu."""
    if (of(root, key).get('subtitle') or {'off': True}).get('off') is None:
        _write(root, key, 'subtitle', None, '', time.time)


def forget_file(root, key, file):
    """The chosen file was removed: no choice is left."""
    chosen = of(root, key).get('subtitle') or {}
    if file and os.path.basename(str(chosen.get('file') or '')) == os.path.basename(file):
        _write(root, key, 'subtitle', None, '', time.time)


def _find(chosen, streams, same_video, sound):
    """The chosen track among these, or None."""
    if same_video:
        for stream in streams:
            if stream.get('index') == chosen.get('index') and _record(stream, sound) == {k: chosen.get(k) for k in ('language', 'name', 'index', 'kind')}:
                return stream
    code = subtitle_match.language(chosen.get('language'))
    if not code:
        return None      # nobody knows its language: only the very same track is it
    good = [s for s in streams if subtitle_match.base(s.get('language')) == subtitle_match.base(code) and (sound or not subtitle_match.other_country(s, code))]
    alike = [s for s in good if _kind(s, sound) == chosen.get('kind')]
    if not alike and chosen.get('kind') != 'forced':      # the normal one for the hard-of-hearing one and the other way round; never signs for the dialogue
        alike = [s for s in good if _kind(s, sound) not in ('forced', 'special')]
    return max(alike, key=lambda s: (bool(chosen.get('name')) and s.get('name') == chosen.get('name'), subtitle_match.language(s.get('language')) == code,
                                     bool(s.get('isdefault'))), default=None)


def audio_index(entry, streams, video=''):
    """The sound track to play for the person's choice; None when there is no choice or this film has none like it."""
    chosen = entry.get('audio')
    found = _find(chosen, streams or [], bool(video) and entry.get('audio_video') == video, True) if chosen else None
    return found.get('index') if found else None


def subtitle_plan(entry, streams, video='', shows=lambda stream: True):
    """What the person's choice means for what plays now: None (no choice), ('off',), ('track', index), ('file', path) or ('missing', language).
    `shows(stream)`: False for a track of another video that would show nothing; the person's own track in the same video is never judged."""
    chosen = entry.get('subtitle')
    if not chosen:
        return None
    if chosen.get('off'):
        return ('off',)
    same = bool(video) and entry.get('subtitle_video') == video
    if same and chosen.get('file') and os.path.isfile(chosen['file']):
        return 'file', chosen['file']
    streams = [s for s in streams or [] if not s.get('match_rejected') or same]
    found = _find(chosen, streams, same and not chosen.get('file'), False)
    if found and not same and not shows(found):
        found = _find(chosen, [s for s in streams if s is not found], False, False)
    return ('track', found.get('index')) if found else ('missing', subtitle_match.language(chosen.get('language')))
