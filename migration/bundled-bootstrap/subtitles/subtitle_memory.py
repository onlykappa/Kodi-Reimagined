"""A subtitle the viewer downloaded stays on for that video (owner, build 634 log f75957fe: "if i have them on and exit the show and go back in it says they
are on but they are not ... they dont work unless i press download and apply").

Two parts. The menu keeps what it downloads in the profile (special://temp is emptied at every start) and writes, per video, which file is the viewer's
(`remember`). When a video starts, the service asks `at_start`: a remembered file is put on again; otherwise, when Kodi came up on an embedded track whose cues
have no length (mp4_tracks.zero_length: it reports "on" and draws nothing), subtitles are turned off, so the menu and the CC button say what is true. The identity
of a video is its show, season and episode, or its title and year, or its file's name: whatever Kodi's own labels give, the same in the menu and in the service.

What the viewer chose (Off, a track, a file) stands in viewer_choice.py and comes before every downloaded file kept here (Sir, 2026-12-30)."""
import glob
import json
import os
import re
import time
import zlib

KEEP = 60
INDEX = 'subtitle-memory.json'
UNASKED = '|unasked'
SAME_LENGTH = 15      # seconds two copies of one cut may differ: another studio logo, never a missing scene
EVERYDAY = re.compile(r'(?i)^(?:video|movie|film|episode|stream|index|file|master|playlist|play|download|output|media|\d+)[ ._-]*\d*(?:\.\w+)?$')


STORE = 'special://profile/addon_data/plugin.video.kodi.ios.watch/continue.json'


def _same_link(a, b):
    a, b = str(a or '').split('|')[0], str(b or '').split('|')[0]
    return bool(a) and a == b


def known_from(read, title, now=time.time, link=None):
    """The show, season and episode Continue Watching holds for the video playing now ({} when it does not agree): Kodi's own labels for an Umbrella stream say
    only 'Episode 8', so a subtitle downloaded for it was filed under the stream's link and lost when the link changed (build 646 log d8f39741)."""
    try:
        data = json.loads(read(STORE) or '{}')
        entry = (data.get('items') or {}).get(data.get('current')) or {}
        if entry.get('kind') == 'movie' or now() - float(entry.get('played') or 0) > 6 * 3600:
            return {}
        # The title agrees, or the video playing is read from the very link Continue Watching remembers (build 653 log d63069c3: a Continue's item is built from the
        # entry and its title need not be the one Kodi shows; the cache route's own address is turned back into the link by remote_media.original).
        same_title = bool(str(title or '').strip()) and str(entry.get('title') or '').strip().lower() == str(title).strip().lower()
        if not (same_title or _same_link(link, (entry.get('stream') or {}).get('url'))) or not entry.get('tvshowtitle'):
            return {}
        return {'show': str(entry['tvshowtitle']), 'season': str(entry['season'] if entry.get('season') is not None else ''), 'episode': str(entry.get('episode') or '')}
    except Exception:
        return {}


def identity(label, playing_file='', known=None):
    """A key for the video playing, from Kodi's info labels (label(name) -> text); '' when nothing identifies it. `known`: known_from() for a stream whose labels
    lack the show."""
    show, season, episode = label('VideoPlayer.TVShowTitle').strip(), label('VideoPlayer.Season').strip(), label('VideoPlayer.Episode').strip()
    agrees = known and all(not said or said == str(known.get(what) or '').strip() for said, what in ((season, 'season'), (episode, 'episode')))
    if not (show and season and episode) and agrees and known.get('show') and known.get('season') and known.get('episode'):
        show, season, episode = known['show'].strip(), known['season'].strip(), known['episode'].strip()
    if show and season and episode:
        return 'tv|%s|%s|%s' % (show.lower(), season, episode)
    title, year = label('VideoPlayer.Title').strip(), label('VideoPlayer.Year').strip()
    if title and year:
        return 'film|%s|%s' % (title.lower(), year)
    path = str(playing_file or '').split('|')[0].split('?')[0]
    name = os.path.basename(path)
    if EVERYDAY.match(name):      # 'video.mp4' says nothing: the folders it lies in belong to it (never the server, which changes)
        name = '%08x|%s' % (zlib.crc32(re.sub(r'^\w+://[^/]*', '', path).encode('utf-8', 'replace')), name)
    return 'file|' + name.lower() if name else ''


def video_of(label, known=None):
    """{'season', 'episode'} of the video playing, for subtitle_match.assess; {} for a film."""
    key = identity(label, '', known).split('|')
    return {'season': int(key[-2]), 'episode': int(key[-1])} if key[0] == 'tv' and key[-2].isdigit() and key[-1].isdigit() else {}


def choice_key(label, playing_file='', known=None):
    """What an Off is kept for: the whole show, or the film. A stream that opens again has a new link, so the title counts before the file's name."""
    key = identity(label, playing_file, known)
    if key.startswith('tv|'):
        return key.rsplit('|', 2)[0]
    if key.startswith('film|'):
        return key
    name = os.path.basename(str(playing_file or '').split('|')[0].split('?')[0])
    title = label('VideoPlayer.Title').strip()
    for text in (name, title):
        show = re.match(r'(?i)^(?:\[[^\]]*\]\s*)?(.+?)[ ._-]+s\d{1,2}[ ._-]?e\d{1,3}\b', text)
        if show:
            return 'tv|' + re.sub(r'[ ._]+', ' ', show.group(1)).strip(' -').lower()
    if title and (title.isdigit() or not EVERYDAY.match(title)) and not re.match(r'(?i)^(?:episode|ep\.?|e|part|chapter)\s*\d+$', title):
        return 'title|' + title.lower()
    return key


def set_off(root, key, off, now=time.time):
    """The viewer switched subtitles off (or on again) for `key`."""
    import viewer_choice
    (viewer_choice.subtitle_off if off else viewer_choice.subtitle_on)(root, key, now=now)


def is_off(root, key):
    import viewer_choice
    return bool(viewer_choice.of(root, key).get('subtitle', {}).get('off'))


BY_APP = 'KodiIOS.SubsByApp'


def by_app(home, now=time.time):
    """The app itself switches subtitles off now (a removed or a wrong subtitle): no choice of the viewer."""
    home.setProperty(BY_APP, str(now()))


def was_by_app(home, now=time.time):
    try:
        return 0 <= now() - float(home.getProperty(BY_APP) or 0) < 10
    except (TypeError, ValueError):
        return False


def known_now(xbmc, xbmcgui, xbmcvfs):
    """known_from for the video playing now: the same in the menu, the pages and the service."""
    def read(path):
        handle = xbmcvfs.File(path)
        try:
            return handle.read()
        finally:
            handle.close()
    try:
        import remote_media
        link = remote_media.original(xbmc.Player().getPlayingFile(), xbmcgui.Window(10000))
    except Exception:
        link = None
    return known_from(read, xbmc.getInfoLabel('VideoPlayer.Title'), link=link)


def playing(xbmc, xbmcgui, xbmcvfs):
    """(folder, choice_key) for the video playing now; ('', '') when nothing plays."""
    try:
        file = xbmc.Player().getPlayingFile()
        return (xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/subtitles/'),
                choice_key(xbmc.getInfoLabel, file, known_now(xbmc, xbmcgui, xbmcvfs)))
    except Exception:
        return '', ''


def video_now(xbmc, xbmcgui, xbmcvfs):
    try:
        return identity(xbmc.getInfoLabel, xbmc.Player().getPlayingFile(), known_now(xbmc, xbmcgui, xbmcvfs))
    except Exception:
        return ''


def viewer(xbmc, xbmcgui, xbmcvfs, off, stream=None, file=None):
    """The viewer pressed Off, or a subtitle (`stream`: Kodi's entry; `file`: the file behind it), for the video playing now."""
    import viewer_choice
    root, key = playing(xbmc, xbmcgui, xbmcvfs)
    video = video_now(xbmc, xbmcgui, xbmcvfs) if root else ''
    if off:
        viewer_choice.subtitle_off(root, key, video)
    elif stream or file:
        viewer_choice.subtitle(root, key, stream or {}, video, file)
    else:
        viewer_choice.subtitle_on(root, key, video)


def viewer_sound(xbmc, xbmcgui, xbmcvfs, stream):
    import viewer_choice
    root, key = playing(xbmc, xbmcgui, xbmcvfs)
    if root and stream:
        viewer_choice.audio(root, key, stream, video_now(xbmc, xbmcgui, xbmcvfs))


def viewer_entry(xbmc, xbmcgui, xbmcvfs):
    """What the viewer chose for the video playing now (viewer_choice.py); {} for nothing."""
    import viewer_choice
    return viewer_choice.of(*playing(xbmc, xbmcgui, xbmcvfs))


def viewer_off(xbmc, xbmcgui, xbmcvfs):
    root, key = playing(xbmc, xbmcgui, xbmcvfs)
    return bool(root) and is_off(root, key)


def plan(root, key, video_id, streams, video=None, shows=lambda stream: True):
    """viewer_choice.subtitle_plan for what plays now; a chosen file only where it still fits (another cut of the film has other times), then by its language."""
    import subtitle_match
    import viewer_choice
    entry = viewer_choice.of(root, key)
    if video:
        streams = [subtitle_match.annotate(stream, dict(video, language='')) for stream in streams or []]
    what = viewer_choice.subtitle_plan(entry, streams, video_id, shows)
    if what and what[0] == 'file' and video:
        kept = next((e for e in _load(root).values() if isinstance(e, dict) and e.get('path') == what[1]), {})
        if not fits(dict(kept, path=what[1]), video):
            what = viewer_choice.subtitle_plan(dict(entry, subtitle=dict(entry['subtitle'], file=None)), streams, '', shows)
    return what


def file_of(root, name):
    """The file this app downloaded for Kodi's '<number> (External)' track (it is '<number>.<language>.<ending>'), or None."""
    stem = str(name or '').replace('(External)', '').strip()
    if not stem.isdigit():
        return None
    found = sorted(glob.glob(os.path.join(root, stem + '.*')))
    return found[0] if found else None


def _load(root, name=INDEX):
    try:
        with open(os.path.join(root, name), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(root, key, path, name='', lang='', now=time.time, video=None, unasked=False):
    """Keep `path` (a subtitle file under `root`) as this video's subtitle, with the length and cut of `video` it fits. The oldest entries and their files
    beyond KEEP go. `unasked`: the app fetched it by itself; it has a place of its own and never takes the viewer's."""
    key = key + UNASKED if key and unasked else key
    if not key or not path or not os.path.isfile(path):
        return False
    data = _load(root)
    data[key] = {'path': path, 'name': name, 'lang': lang, 'at': int(now())}
    if video:
        import subtitle_match
        data[key].update(duration=int(video.get('duration') or 0), cut=subtitle_match.cut(video.get('filename')))
    if len(data) > KEEP:
        for old in sorted(data, key=lambda k: (not k.endswith(UNASKED), data[k].get('at', 0)))[:len(data) - KEEP]:
            gone = data.pop(old)
            if not any(e.get('path') == gone.get('path') for e in data.values()):
                try:
                    os.remove(gone.get('path', ''))
                except OSError:
                    pass
    try:
        os.makedirs(root, exist_ok=True)
        temp = os.path.join(root, INDEX + '.tmp')
        with open(temp, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, separators=(',', ':'))
        os.replace(temp, os.path.join(root, INDEX))
    except OSError:
        return False
    return True


def fits(entry, video):
    """False when the remembered subtitle was chosen for another length or cut of this title, or its own times do not fit what plays now."""
    import subtitle_match
    before, now = float(entry.get('duration') or 0), float(video.get('duration') or 0)
    if before and now and abs(before - now) > SAME_LENGTH:
        return False
    if video.get('filename') and entry.get('cut') is not None and entry['cut'] != subtitle_match.cut(video['filename']):
        return False
    try:
        with open(entry['path'], 'rb') as handle:
            data = handle.read(8 * 1024 * 1024)
    except OSError:
        return False
    return not subtitle_match.wrong(subtitle_match.annotate({'filename': os.path.basename(entry['path']), 'data': data}, {'duration': now}))


def recall(root, key, video=None):
    """The remembered subtitle for this video: {'path', 'name', 'lang'} when its file is still there and fits `video`, else None."""
    data = _load(root) if key else {}
    for entry in (data.get(key), data.get(key + UNASKED)):      # the viewer's own first
        if isinstance(entry, dict) and os.path.isfile(str(entry.get('path') or '')) and (not video or fits(entry, video)):
            return entry
    return None



def forget(root, key):
    _drop(root, key, key + UNASKED)


def _drop(root, *keys):
    data = _load(root)
    if any(key in data for key in keys):
        for key in keys:
            data.pop(key, None)
        try:
            with open(os.path.join(root, INDEX), 'w', encoding='utf-8') as handle:
                json.dump(data, handle, separators=(',', ':'))
        except OSError:
            pass


def at_start(root, label, playing_file, set_subtitles, show_subtitles, current, zero_length, log, known=None, video=None, streams=None, choose=None):
    """What to do when a video starts. current() -> (enabled, index of Kodi's current subtitle stream, external?); zero_length() -> True when that embedded
    stream's cues have no length, False when they have, None when unknown. `streams`: the subtitles Kodi offers, choose(index) puts one on.
    Returns 'kept off', 'chosen', 'remembered', 'missing <language>' (chosen for the show, not in this episode), 'off' or 'left'."""
    import subtitle_match
    key = identity(label, playing_file, known)
    what = plan(root, choice_key(label, playing_file, known), key, streams, video, lambda stream: zero_length(stream.get('index')) is not True)
    if what == ('off',):
        if current()[0]:
            show_subtitles(False)
        log('subtitle memory: subtitles were switched off here; they stay off')
        return 'kept off'
    if what and what[0] == 'track' and choose:
        if current()[:2] != (True, what[1]):
            choose(what[1])
        log('subtitle memory: the subtitles chosen for this film or show are on')
        return 'chosen'
    found = {'path': what[1]} if what and what[0] == 'file' else recall(root, key, video)
    if what and what[0] == 'missing' and streams is not None and not (found and subtitle_match.base(found.get('lang')) == subtitle_match.base(what[1])):
        log('subtitle memory: this one has no subtitles in the language chosen for the show (%s)' % what[1])
        return 'missing ' + what[1]
    if found:
        set_subtitles(found['path'])
        show_subtitles(True)
        log('subtitle memory: the subtitles you downloaded for this video are on again')
        return 'remembered'
    enabled, index, external = current()
    if enabled and not external and zero_length(index):
        show_subtitles(False)
        log('subtitle memory: the video came up on an embedded subtitle whose cues have no length (nothing would show); subtitles turned off')
        return 'off'
    return 'left'
