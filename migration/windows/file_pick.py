"""Windows: answer Elementum's "Files:" question for the user (owner 2026-12-20, build 7f0811ea: "this page should never show").

A torrent with several videos (a film with its featurettes, a season pack) makes Elementum ask which file to play. The app
already knows what was asked for (p2p_rules publishes it in IOSTorrent.Want), so the right file is picked here and the
list is never drawn:
  * an episode: only a file named with that season and episode (S01E02, 1x02);
  * a film: never a file in or named as an extra (Featurettes, Extras, Bonus, Behind the scenes, Interviews, Trailers,
    Samples ...); among the rest the file whose name is the film's title (and year) wins; size only breaks a tie.
Nothing fits: -1 (no file), so the try ends and the next version gets its turn instead of the list staying on screen.
Nothing known about the request: None, and Elementum's own list is left to Kodi.

Plain Python; the Elementum hook (rpc.py, patched by scripts/windows_payload.py) imports it from the bootstrap's lib.
"""
import json
import re
import time

PROPERTY = 'IOSTorrent.Want'
FRESH = 15 * 60
VIDEO = ('.mkv', '.mp4', '.avi', '.m4v', '.mov', '.wmv', '.ts', '.m2ts', '.webm', '.mpg', '.mpeg', '.vob', '.iso')
EXTRA_WORDS = (r'featurettes?|extras?|bonus(?:es)?|behind[ ._-]?the[ ._-]?scenes|deleted[ ._-]?scenes?|interviews?|trailers?|teasers?|'
               r'samples?|making[ ._-]?of|bloopers?|gag[ ._-]?reel|commentar(?:y|ies)|promos?|special[ ._-]?features?|extended[ ._-]?scenes?')
EXTRA_FOLDER = re.compile(r'^(?:%s)$' % EXTRA_WORDS, re.I)
EXTRA_NAME = re.compile(r'(?:^|[ ._\-\[(])(?:%s)(?:[ ._\-\])]|$)' % EXTRA_WORDS, re.I)
SIZE = re.compile(r'\s*\[\s*([\d.,]+)\s*([KMGT]?i?B)\s*\]\s*$', re.I)
UNITS = {'b': 1, 'kb': 1024, 'kib': 1024, 'mb': 1024 ** 2, 'mib': 1024 ** 2, 'gb': 1024 ** 3, 'gib': 1024 ** 3, 'tb': 1024 ** 4, 'tib': 1024 ** 4}


def _words(text):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(text or ''))
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower().replace('&', ' and ')
    text = re.sub(r"['’`]", '', text)
    words = re.findall(r'[a-z0-9]+', text)
    if len(words) > 1 and words[0] == 'the':
        words = words[1:]
    return words


def parse(label):
    """'Featurettes\\Interview - Duane Jones.mkv [254 MB]' -> ('Featurettes\\Interview - Duane Jones.mkv', 266338304)."""
    text = str(label or '').split('\n')[0]
    text = re.sub(r'\[/?(?:COLOR|B|I|UPPERCASE|LOWERCASE|CAPITALIZE|LIGHT)[^\]]*\]', '', text, flags=re.I).strip()   # Elementum: 'x.mkv [COLOR lightyellow][3.2 GB][/COLOR]'
    size = 0
    found = SIZE.search(text)
    if found:
        try:
            size = int(float(found.group(1).replace(',', '')) * UNITS.get(found.group(2).lower(), 1))
        except ValueError:
            size = 0
        text = text[:found.start()].rstrip()
    return text, size


def _episode_hit(path, season, episode):
    text = path.lower()
    return bool(re.search(r'(?<![a-z0-9])s0*%d[ ._-]?e0*%d(?!\d)' % (season, episode), text)
                or re.search(r'(?<!\d)0*%dx0*%d(?!\d)' % (season, episode), text))


def _title_hit(path, titles):
    name = ' '.join(_words(re.split(r'[\\/]', path)[-1]))
    for title in titles:
        words = _words(title)
        if words and re.search(r'(?:^| )%s(?: |$)' % re.escape(' '.join(words)), name):
            return True
    return False


def is_extra(path):
    parts = [p for p in re.split(r'[\\/]', path) if p.strip()]
    folders, name = parts[:-1], parts[-1] if parts else ''
    if any(EXTRA_FOLDER.match(f.strip()) for f in folders):
        return True
    stem = re.sub(r'\.[a-z0-9]{2,4}$', '', name, flags=re.I)
    return bool(EXTRA_NAME.search(stem))


def best(labels, want):
    """The index of the file to play in labels, -1 when none fits, None when want says nothing usable."""
    want = dict(want or {})
    kind = str(want.get('media_type') or '')
    titles = [t for t in [want.get('title'), want.get('show_title')] + list(want.get('aliases') or []) if t]
    if kind not in ('movie', 'episode') or not titles:
        return None
    try:
        season, episode = int(want.get('season')), int(want.get('episode'))
    except (TypeError, ValueError):
        season = episode = None
    if kind == 'episode' and (season is None or not episode):
        return None
    year = str(want.get('year') or '')
    scored = []
    for index, label in enumerate(labels or ()):
        path, size = parse(label)
        if not path or (re.search(r'\.[a-z0-9]{2,4}$', path, re.I) and not path.lower().endswith(VIDEO)):
            continue
        if kind == 'episode':
            if not _episode_hit(path, season, episode):
                continue
            title_hit = _title_hit(path, titles)
            scored.append(((title_hit, not is_extra(path), size), index))
            continue
        if is_extra(path) and not _title_hit(path, titles):
            continue
        title_hit = _title_hit(path, titles)
        year_hit = bool(year) and year in re.split(r'[\\/]', path)[-1]
        scored.append(((title_hit, year_hit, size), index))
    if not scored:
        return -1
    return max(scored)[1]


def is_files_question(title):
    """Elementum's file list: LOCALIZE[30560] 'Files: %s'."""
    text = str(title or '')
    return '30560' in text or text.strip().lower().startswith('files:')


def want_of(home, now=None):
    try:
        data = json.loads(home.getProperty(PROPERTY) or '{}')
    except Exception:
        return None
    if not data or (now if now is not None else time.time()) - float(data.get('at') or 0) > FRESH:
        return None
    return data


def publish(home, request, now=None):
    """p2p_rules: what the next Files question is about."""
    request = dict(request or {})
    keep = {k: request.get(k) for k in ('media_type', 'title', 'show_title', 'aliases', 'year', 'season', 'episode')}
    keep['at'] = now if now is not None else time.time()
    try:
        home.setProperty(PROPERTY, json.dumps(keep, default=str))
    except Exception:
        pass


class QuietProgress:
    """Stands in for Elementum's buffering box (xbmcgui.DialogProgress) so it never opens on Windows. The engine still asks it is-cancelled, update and close
    through rpc.py; the app's own card shows the progress and its Cancel stops the engine (it deletes the torrent). The latest line is logged now and then.
    With no box nobody can press its Cancel, so a buffer whose line has not changed for STALL seconds answers cancelled (PC 2026-12-20: stuck at 83.84 % with no peers)."""
    EVERY = 15.0
    STALL = 180.0

    def __init__(self, clock=None):
        import time
        self.clock = clock or time.monotonic
        self.text, self.logged = '', -1e9
        self.changed, self.gave_up = self.clock(), False
        self._log('opened (hidden)')

    def _log(self, what):
        try:
            import xbmc
            xbmc.log('Kodi iOS p2p: engine buffering box %s' % what, xbmc.LOGINFO)
        except Exception:
            pass

    def update(self, *args, **kwargs):
        parts = [str(a) for a in args if not isinstance(a, int)] + [str(v) for v in kwargs.values() if not isinstance(v, int)]
        text = ' | '.join(p for p in parts if p).replace('\n', ' ').replace('[CR]', ' ')
        if self.text.strip() and not text.replace('|', '').strip() and not self.gave_up:
            self.gave_up = True                      # the torrent was deleted (the app's Cancel): the engine's line goes blank and its loop waits for a Cancel press
            self._log('cancelled: the torrent is gone')
        if text.lstrip().lower().startswith('paused') and not self.gave_up:
            self.gave_up = True                      # PC 2026-12-20: Stop deleted the tried torrent and paused the engine; the box waiting on another one read "Paused (34.50%)" for good
            self._log('cancelled: the engine is paused')
        if text != self.text:
            self.text, self.changed = text, self.clock()
        if self.clock() - self.logged >= self.EVERY:
            self.logged = self.clock()
            self._log('says: ' + self.text[:200])

    def iscanceled(self, *args):
        if not self.gave_up and self.clock() - self.changed >= self.STALL:
            self.gave_up = True
            self._log('cancelled: no change for %d s' % self.STALL)
        return self.gave_up

    def close(self):
        self._log('closed')

    hide = close


KEEP_DOWNLOADING, DELETE_FILES = '30146', '30269'      # Elementum: "Keep downloading '%s'?", "Delete downloaded files '%s'?"


def confirm_answer(message, localized, names_to_ids, app_added):
    """Elementum's play-stop questions, answered by the app's rules (owner 2026-12-20: no Elementum boxes). -> 1 yes, 0 no, None for any other question.
    Keep downloading: yes only for a peer download this app started (its hash is in `app_added`); a stream, or anything the app did not start, stops.
    Delete downloaded files: always no. Streams and the app's downloads share Videos\\Kodi Downloads, so a delete could take a film the person downloaded."""
    raw, text = str(message or ''), str(localized or '')
    if DELETE_FILES in raw or text.lower().startswith('delete downloaded files'):
        return 0
    if not (KEEP_DOWNLOADING in raw or text.lower().startswith('keep downloading')):
        return None
    found = re.search(r"'(.*)'", text)
    name = found.group(1) if found else (raw.split(';;', 1)[1] if ';;' in raw else '')
    ident = names_to_ids.get(name.strip().lower(), '')
    return 1 if ident and ident in app_added else 0


def rpc_confirm(title, message, localized):
    """Elementum's Dialog_Confirm hooks: 1 / 0 to answer, None to let Kodi ask."""
    import xbmc
    raw, text = str(message or ''), str(localized or '')
    if not (KEEP_DOWNLOADING in raw or DELETE_FILES in raw or text.lower().startswith(('keep downloading', 'delete downloaded files'))):
        return None
    names = {}
    app_added = set()
    if KEEP_DOWNLOADING in raw or text.lower().startswith('keep downloading'):
        try:
            import urllib.request
            rows = json.loads(urllib.request.urlopen('http://127.0.0.1:18220/torrents/list', timeout=3).read().decode('utf-8'))
            names = {str(r.get('name') or '').strip().lower(): str(r.get('id') or '').lower() for r in rows if isinstance(r, dict)}
        except Exception:
            pass
        try:
            import xbmcvfs
            import peer_download
            from pathlib import Path
            app_added = set(peer_download.added(Path(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/' + peer_download.ADDED_NAME))))
        except Exception:
            pass
    answer = confirm_answer(raw, text, names, app_added)
    xbmc.log('Kodi iOS p2p: engine question %s answered %s' % ('delete files' if DELETE_FILES in raw or text.lower().startswith('delete') else 'keep downloading',
                                                            'yes' if answer else 'no'), xbmc.LOGINFO)
    return answer


def rpc_choice(title, items, localized=''):
    """Elementum's Dialog_Select hook: an index to answer with, or None to let Kodi show the list."""
    if not (is_files_question(title) or is_files_question(localized)):
        return None
    import xbmc
    import xbmcgui
    want = want_of(xbmcgui.Window(10000))
    if want is None:
        return None
    pick = best(items, want)
    if pick is None:
        return None
    try:
        chosen = parse(items[pick])[0] if pick >= 0 else 'none fits'
        xbmc.log('Kodi iOS p2p: file pick %s of %d files for %s: %s' % (pick + 1 if pick >= 0 else '-', len(items or ()),
                 want.get('title') or '?', chosen), xbmc.LOGINFO)
    except Exception:
        pass
    return pick
