"""Peer download (ISSUE-742): Download with nothing signed in, from peers, with the app's own engine and its own rows in Library status.

Before this, a Download with no AllDebrid or TorBox account handed the pick to Elementum's old /play route. That route waits 60 s for the torrent's file list on ONE swarm,
shows nothing while it waits, and when the swarm is empty it just ends: no row in Library status, no message (owner iPhone 7 logs 3fcddd6f and 13e6cf75, build 1108).

The loop here is the stream loop's idea (p2p_rules) applied to a download: the swarms are tried best first, each one gets a short, honest wait, an empty one is dropped and the
next one starts, and the person sees every step. Success is DATA ARRIVING (the engine reports progress or a download rate), never just "the engine accepted the magnet".

Everything outside Python is injected (the engine client, the clock, the state file, the log), so host tests run against a fake engine. No hash, magnet, link or release name
is ever logged: lines carry counts, qualities and class names.

States (the state file `peer-download.json`, read by notices.downloads for Library status):
  finding      a swarm is being tried: title, number of the try, how many swarms, the peers the scan found, seconds waited
  downloading  data arrives: the engine's own row takes over (notices.downloads reads /torrents/list)
  failed       nothing started: the reason, kept ten minutes so Library status can say it
"""
import source_fence  # noqa: F401  from the source folder the engine on this PC is out of reach
import os
import json
import time
import urllib.parse
from reimagined_words import t

STARTED, NONE, CANCELED, ENGINE_DOWN, UNSUPPORTED = 'started', 'none', 'canceled', 'engine_down', 'unsupported'

STATE_NAME = 'peer-download.json'
MAX_TRIES = 6              # swarms tried before "nothing started"
METADATA_WAIT = 40         # seconds for the torrent's file list (a swarm no tracker saw gets DEAD_WAIT)
DEAD_WAIT = 20
DATA_WAIT = 45             # seconds from the file list to the first byte (a VPN without inbound ports is slow to the first piece)
MORE_PEERS_WAIT = 75       # the same, when peers are connected
TOTAL_WAIT = 300           # the whole attempt, however many swarms
POLL = 2.0
FAILED_KEEP = 600          # seconds a failure stays in Library status
SILENT_ENGINE = 12         # seconds of no answer from the engine before the attempt is called "the engine is down"


def _hash(item):
    value = str((item or {}).get('torrent_hash') or '').lower()
    return value if len(value) == 40 and all(c in '0123456789abcdef' for c in value) else ''


def usable(ranked):
    """Torrent rows with a hash, in the order they should be tried: the stream loop's order (people first, p2p_rules.rank), one row per hash."""
    seen, out = set(), []
    for item in ranked or ():
        h = _hash(item)
        if h and h not in seen:
            seen.add(h)
            out.append(item)
    try:
        import p2p_rules
        return p2p_rules.rank(out)
    except Exception:
        return out


PACK_FACTOR = 3            # an episode's torrent more than 3x the usual single-episode size is a pack
PACK_FLOOR = 3 * 1024 ** 3  # never call anything under 3 GB a pack by size alone (a 4K episode can be 2-3 GB)


def looks_like_pack(name, season=None, episode=None):
    """True when a release name is a season or series pack rather than one episode. PC 2026-12-19: a search row for The Office S02E01 listed 1.1 GB and was a 23 GB
    pack in the engine; 'Add all files' would have fetched all of it."""
    import re
    text = ' %s ' % re.sub(r'[._\-\[\]()]+', ' ', str(name or '')).lower()
    if re.search(r' s\d{1,2} ?e\d{1,3} ?(?:-|to|e) ?e?\d{1,3} ', text):        # S02E01-E06, S02E01E02
        return True
    if re.search(r' s\d{1,2} ?e\d{1,3} ', text) or re.search(r' \d{1,2}x\d{2,3} ', text):
        return False                                                        # one episode named as such
    return bool(re.search(r' (complete|season|seasons|pack|collection|series) ', text) or re.search(r' s\d{1,2}(?: ?- ?s?\d{1,2})? ', text))


def pack_limit(rows):
    """Bytes above which an episode's torrent counts as a pack: PACK_FACTOR x the median size of the single-episode rows, at least PACK_FLOOR."""
    sizes = sorted(float(r.get('size') or 0) for r in rows if float(r.get('size') or 0) > 0 and not looks_like_pack(r.get('name')))
    middle = sizes[len(sizes) // 2] if sizes else 0
    return max(PACK_FLOOR, PACK_FACTOR * middle)


def for_one_episode(rows, log=None):
    """The rows an episode download may try: no pack by name, none listed bigger than pack_limit. Says how many were left out."""
    limit = pack_limit(rows)
    kept = [r for r in rows if not looks_like_pack(r.get('name')) and float(r.get('size') or 0) <= limit]
    if log and len(kept) != len(rows):
        log('peer download: %d of %d versions left out: season packs (by name, or bigger than %.1f GB)' % (len(rows) - len(kept), len(rows), limit / 1024 ** 3))
    return kept, limit


# ---- the engine ----------------------------------------------------------------------------------------------------------------------------------------------------

def _num(row, *names):
    for name in names:
        try:
            value = row.get(name)
            if value not in (None, ''):
                return float(value)
        except (TypeError, ValueError):
            continue
    return 0.0


def normal(row):
    """One /torrents/list entry -> {id, name, progress, status, rate (bytes/s), size, seeders, peers, connected}. The engine's fields, read live on the PC 2026-12-19: added_time
    download_rate (KB/s) id name peers peers_total progress ratio seed_time seed_time_limit seeders seeders_total seeding_time size size_bytes status status_code time_ratio
    total_download total_upload upload_rate. `peers` / `seeders` are the connected ones, the *_total ones those the swarm knows."""
    progress = _num(row, 'progress', 'total_progress')
    if str(row.get('status') or '').lower() in ('stalled', 'queued', 'checking', 'finding') and not _num(row, 'total_download', 'download_rate'):
        progress = 0.0      # PC 2026-12-19: a row just added reads 100 % "Stalled" before its file list is known; that is no data
    return {'id': str(row.get('id') or '').lower(), 'name': str(row.get('name') or ''), 'progress': progress,
            'status': str(row.get('status') or ''), 'rate': _num(row, 'download_rate') * 1024, 'size': _num(row, 'size_bytes', 'size'),
            'seeders': _num(row, 'seeders', 'num_seeds', 'seeds'), 'peers': _num(row, 'peers', 'num_peers'),
            'known': int(max(_num(row, 'seeders_total'), _num(row, 'peers_total'))) if 'seeders_total' in row or 'peers_total' in row else None, 'seeders_known': int(_num(row, 'seeders_total')) if 'seeders_total' in row else None,
            # 'known': the engine's peers_total already has the seeders in it when a tracker counted them (its GetConnections), so the two are not added
            'connected': _num(row, 'peers_connected', 'connected_peers', 'active_peers'), 'code': row.get('status_code')}


class Engine:
    """Elementum's own HTTP API on this phone. `get(url, timeout)` -> bytes; injected in tests."""

    def __init__(self, base, get=None, spawn=None):
        self.base = base
        self.get = get or self._get
        self.spawn = spawn or self._thread
        self.errors = []
        self.fields = None

    @staticmethod
    def _get(url, timeout):
        if not __import__('p2p_switch').windows():
            raise OSError('A phone has no P2P')      # Version 1.5: whatever asks, nothing reaches an engine
        return __import__('urllib.request').request.urlopen(url, timeout=timeout).read()

    @staticmethod
    def _thread(work):
        import threading
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        return thread

    def torrents(self):
        """-> the engine's torrents, normalised. Raises when the engine does not answer."""
        rows = json.loads(self.get(self.base + '/torrents/list', 3))
        if rows and self.fields is None:
            self.fields = sorted(rows[0].keys())
        return [normal(r) for r in rows or () if isinstance(r, dict)]

    def start(self, magnet, whole=True):
        """Add the magnet to the engine with every file wanted: /torrents/add?uri=...&all=1, what Elementum's own web page calls for "Add all files". PC 2026-12-19
        (VPN on, a live swarm): /download only answers 302 to plugin://plugin.video.elementum/play?background=true&uri=..., which urllib cannot follow, so no torrent was ever
        added and every try ended "no file list after 40 s". With /torrents/add the row was there and data arrived within 2 s. Runs beside the loop.
        whole=False: a season pack for a stream. Without `all` the engine chooses one file and loads only that: when several could be meant it asks its "Files:" question, which
        file_pick answers with the wanted episode, or with none."""
        url = self.base + '/torrents/add?uri=' + urllib.parse.quote(magnet, safe='') + ('&all=1' if whole else '')

        def work():
            try:
                self.get(url, 90)
            except Exception as error:
                self.errors.append(type(error).__name__)
        return self.spawn(work)

    def only_wanted(self, torrent, failed):
        """A season pack that was added with every file: all of them are unselected, then the engine chooses again, which asks its "Files:" question (file_pick answers with the wanted
        episode). Nothing is deleted. Runs beside the loop; `failed` gets the error's name when the engine did not do it."""
        def work():
            try:
                self.get(self.base + '/torrents/undownloadall/%s' % torrent, 10)
                self.get(self.base + '/torrents/downloadfile/%s' % torrent, 90)
            except Exception as error:
                failed.append(type(error).__name__)
        return self.spawn(work)

    def resume(self, torrent):
        try:
            self.get(self.base + '/torrents/resume/%s' % torrent, 5)
        except Exception as error:
            self.errors.append(type(error).__name__)

    def pause(self, torrent):
        try:
            self.get(self.base + '/torrents/pause/%s' % torrent, 5)
        except Exception as error:
            self.errors.append(type(error).__name__)

    def drop(self, torrent):
        try:
            self.get(self.base + '/torrents/delete/%s?files=true&torrent=true' % torrent, 5)
        except Exception as error:
            self.errors.append(type(error).__name__)


# ---- the state file ------------------------------------------------------------------------------------------------------------------------------------------------

class State:
    """The attempt, as Library status reads it. `path` is a pathlib.Path (profile/addon_data/service.kodi.ios.bootstrap/peer-download.json)."""

    def __init__(self, path, clock=time.time):
        self.path, self.clock, self.data = path, clock, {}

    def put(self, **fields):
        self.data.update(fields, updated=self.clock())
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.data), encoding='utf-8')
            tmp.replace(self.path)
        except OSError:
            pass

    def clear(self):
        self.data = {}
        for path in (self.path, cancel_path(self.path)):
            try:
                path.unlink()
            except OSError:
                pass


def read(path, clock=time.time):
    """-> the state dict for Library status, or {} (none, stale, or a finished one). A finding state that stopped updating 30 s ago is dead (the app was closed)."""
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    age = clock() - float(data.get('updated') or 0)
    if data.get('stage') == 'finding' and age > 30:
        return {}
    if data.get('stage') == 'failed' and age > FAILED_KEEP:
        return {}
    return data if data.get('stage') in ('finding', 'failed') else {}


ADDED_NAME = 'peer-downloads-added.json'
ADDED_KEEP = 200


def added_path(state_path):
    return state_path.parent / ADDED_NAME


def remember_added(path, info_hash):
    """The info hashes of the peer downloads this app started (newest last, at most ADDED_KEEP). Kept on the PC only, never logged."""
    if not info_hash:
        return
    hashes = [h for h in added(path) if h != info_hash] + [info_hash]
    try:
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(hashes[-ADDED_KEEP:]), encoding='utf-8')
        tmp.replace(path)
    except OSError:
        pass


def added(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [str(h).lower() for h in data if isinstance(h, str)] if isinstance(data, list) else []


def cancel_path(path):
    return path.with_suffix('.cancel')


def request_cancel(path):
    """Library status > Cancel on a "finding peers" row: the loop sees the marker on its next poll."""
    try:
        cancel_path(path).write_text('1', encoding='utf-8')
    except OSError:
        pass


def cancel_requested(path):
    return cancel_path(path).exists()


def line_of(data):
    """(title, line, speed) for Library status."""
    if data.get('stage') == 'failed':
        return data.get('title', ''), data.get('why') or t("Couldn't find anyone sharing it"), t('Tap to try again')
    number, total = int(data.get('number') or 1), int(data.get('of') or 1)
    peers = int(data.get('peers') or 0)
    waited = int(data.get('waited') or 0)
    line = t('Finding peers · version %d of %d') % (number, total)
    if data.get('step') == 'data':
        line = t('Connecting to peers · version %d of %d') % (number, total)
    speed = t('%d peer found · %d s' if peers == 1 else '%d peers found · %d s') % (peers, waited) if peers else t('Looking for peers · %d s') % waited
    return data.get('title', ''), line, speed


# ---- the loop ------------------------------------------------------------------------------------------------------------------------------------------------------

def watch(engine, found, began, clock, sleep, cancel, patience, state=None, log=None, most=0):
    """Wait on one swarm. -> STARTED (data arrives), NONE (nothing in time), CANCELED or ENGINE_DOWN, and a one-word reason. With `most` (bytes, an episode), a torrent the
    engine says is bigger is a pack whatever its name or listed size said: NONE at once, before it is called started (the caller drops it with its files)."""
    meta_at = None
    last_answer = clock()
    while True:
        now = clock()
        if cancel():
            return CANCELED, 'canceled'
        try:
            rows = engine.torrents()
            last_answer = now
        except Exception:
            rows = None
            if now - last_answer >= SILENT_ENGINE:
                return ENGINE_DOWN, 'the engine stopped answering'
        row = next((r for r in rows or () if r['id'] == found), None) if rows is not None else None
        waited = now - began
        if row is not None:
            if meta_at is None:
                meta_at = now
            if most and row['size'] > most:
                return NONE, 'a season pack (%.1f GB) for one episode' % (row['size'] / 1024 ** 3)
            if row['progress'] > 0 or row['rate'] > 0:
                return STARTED, 'data arriving'
        if state is not None:
            state.put(waited=int(waited), step='data' if row is not None else 'meta',
                      peers=max(int(state.data.get('peers') or 0), int(row['connected'] or row['peers'] or 0) if row else 0))
        if row is None and waited >= patience['meta']:
            return NONE, 'no file list after %d s' % waited
        if row is not None:
            limit = MORE_PEERS_WAIT if (row['connected'] or row['seeders']) else DATA_WAIT
            if now - meta_at >= limit:
                return NONE, 'no data %d s after the file list' % (now - meta_at)
        sleep(POLL)


def _already(engine, found):
    """Whether the engine has this torrent before it is asked for (then it is not this attempt's to remove): True, False, 'paused' (it was paused on its own, by the person
    or by the VPN guard; asked for again, so it is resumed: waking the session does not start it) or None when the engine does not say."""
    try:
        row = next((r for r in engine.torrents() if r['id'] == found), None)
    except Exception:
        return None
    if row is None:
        return False
    if row.get('code') == 8 and getattr(engine, 'resume', None):
        engine.resume(found)
        return 'paused'
    return True


def _row(engine, found):
    try:
        return next((r for r in engine.torrents() if r['id'] == found), None)
    except Exception:
        return None


def _give_up(engine, found, had, kept, older, began):
    """A swarm this download leaves. Its torrent goes with its files only when this attempt added it and nothing of it was on the disk before; one that was running before is
    left as it is; anything else is stopped and keeps its files."""
    if had is True:
        return
    if had is False and not kept and not (older and older(found, began, _row(engine, found))):
        engine.drop(found)
    elif getattr(engine, 'pause', None):
        engine.pause(found)


def run(candidates, engine, state, magnet_of, cancel=lambda: False, clock=time.monotonic, sleep=time.sleep, log=None, title='', note=None, most=0, keep=None, older=None):
    """Try the swarms in order. -> (kind, item): STARTED with the row whose data arrives, else NONE / CANCELED / ENGINE_DOWN / UNSUPPORTED.
    `magnet_of(item)` -> the magnet text (trackers included). `state` is a State; `note(text)` is the one-line log. `keep(hash)` -> True when files of it are on the disk already, or that cannot be told; `older(hash, since, row)` -> the same for files of its list made before `since`."""
    rows = list(candidates or ())[:MAX_TRIES]
    if not rows:
        return UNSUPPORTED, None
    started = clock()
    try:
        cancel_path(state.path).unlink()       # a Cancel left over from an earlier attempt
    except OSError:
        pass
    why = 'nothing started'
    last = NONE
    for number, item in enumerate(rows, 1):
        if cancel():
            last = CANCELED
            break
        if clock() - started >= TOTAL_WAIT:
            why = 'time ran out'
            break
        found = _hash(item)
        live = item.get('live') or ()
        peers = int(live[0]) if live else int(item.get('seeders') or 0)
        state.put(stage='finding', title=title, number=number, of=len(rows), quality=str(item.get('quality') or ''), peers=peers, waited=0, step='meta', id=found)
        patience = {'meta': DEAD_WAIT if item.get('dead') else METADATA_WAIT}
        began = clock()
        had, kept = _already(engine, found), bool(keep and keep(found))      # both asked before the engine adds it
        asked = time.time()
        engine.start(magnet_of(item))
        kind, reason = watch(engine, found, began, clock, sleep, lambda: cancel() or cancel_requested(state.path), patience, state, log, most)
        if note:
            note('peer download: try %d of %d (%s) %s: %s' % (number, len(rows), item.get('quality') or '?', kind, reason))
        if kind == STARTED:
            if note and engine.fields:
                note('peer download: engine fields ' + ' '.join(engine.fields))
            state.clear()           # the engine's own row (notices.downloads) is the one Library status shows from here
            remember_added(added_path(state.path), found)   # a stream never deletes these (p2p_streams.theirs); Windows also answers "Keep downloading?" Yes for them
            return STARTED, item
        _give_up(engine, found, had, kept, older, asked)
        last, why = kind, reason
        if kind in (CANCELED, ENGINE_DOWN):
            break
    if last == CANCELED:
        state.clear()
    else:
        state.put(stage='failed', why=_failed_words(last, why))
        try:
            cancel_path(state.path).unlink()
        except OSError:
            pass
    return last, None


def _failed_words(kind, why):
    if kind == ENGINE_DOWN:
        return t('The download engine did not answer. Try again in a moment.')
    device = 'PC' if os.name == 'nt' else 'phone'      # PC 2026-12-20: the toast on Windows said "this phone"
    return t("Couldn't find anyone sharing it. A VPN can block people from reaching this %s: try another version, or sign in to AllDebrid.") % device


# ---- the phone: Download with nothing signed in -------------------------------------------------------------------------------------------------------------------

def state_path(profile=None):
    from pathlib import Path
    if profile is None:
        import xbmcvfs
        profile = xbmcvfs.translatePath('special://profile/')
    return Path(profile) / 'addon_data/service.kodi.ios.bootstrap' / STATE_NAME


def wanted():
    """True when a Download should go to peers: no streaming service is signed in at all (a signed-in one keeps the debrid route, even when it is slow). A phone: never."""
    try:
        import p2p_switch
        if not p2p_switch.windows():
            return False
        import debrid_pick
        import debrid_token
        return not debrid_pick.services(alldebrid_token=debrid_token.get())
    except Exception:
        return False


def for_library(path=None, clock=time.time):
    """-> the rows notices.downloads adds while a swarm is being tried: [{id, title, progress, line, speed, finding}]."""
    try:
        data = read(path or state_path(), clock)
    except Exception:
        return []
    if data.get('stage') != 'finding':
        return []
    title, line, speed = line_of(data)
    row = {'id': data.get('id', ''), 'title': title, 'progress': 0, 'paused': False, 'sent': 0, 'total': 0, 'rate': 0, 'eta_s': 0, 'line': line, 'speed': speed, 'finding': True}
    try:
        import peer_view
        if peer_view.windows():
            row['peer_line'] = peer_view.finding_line(data)      # Windows board: 'Finding peers · version 2 of 5 · 6 found so far'
    except Exception:
        pass
    return [row]


def start_one(values, deps=None):
    """One movie or episode from the Download button, signed out (download.py). `values`: type (movie|episode), title, year, tmdb, season, episode.
    -> True when this route handled it (started, cancelled, or said why it could not); False to carry on with the old route (an unsupported title, an error before anything started)."""
    deps = dict(deps or {})
    log = deps.get('log')
    import own_download
    import own_pipeline
    if 'search' not in deps:
        import hosted_download
        if hosted_download.first():      # P2P is off: free hosted files are asked first (own_download), and only when they have nothing the card about P2P follows
            return own_download.start_one(values, deps)
    try:
        choose, close, how = own_download._chooser(values, deps, verb='peers' if os.name == 'nt' else 'download')
    except Exception as error:
        own_pipeline.line(log, 'peer download card: not opened (%s)' % type(error).__name__)
        choose, close, how = None, (lambda: None), {'sheet': None}
    outcome = None
    try:
        import own_play
        request = deps['request'] if 'request' in deps else own_pipeline.request_from_params(
            values, enrich=own_play.tv_details if values.get('type') == 'episode' else None, offset=own_play.season_offset)
        if request is None:
            own_pipeline.line(log, 'peer download result=unsupported')
            return False
        stop = deps.get('cancel') or (lambda: False)

        def cancel():
            sheet = how.get('sheet')
            return bool(stop() or (sheet is not None and getattr(sheet, 'cancelled', lambda: False)()))
        if own_download._closed(deps, []):      # P2P off or the VPN not confirmed: the card says so and nothing is searched
            own_pipeline.line(log, 'peer download result=not_searched why=gate')
            return True
        ranked, why = own_download.survey(request, own_download._search(deps), [], cancel=cancel, log=log, fit=deps.get('fit'))
        rows = own_download.downloadable(ranked)
        if not rows and own_download._closed(deps, []):      # the VPN went during the search: never "no version found"
            return True
        if not rows:
            own_pipeline.line(log, 'peer download result=none why=%s' % (why or 'no_torrent'))
            if 'search' not in deps and not cancel():
                close()
                return own_download.hosted_or(values, deps, lambda: _tell(NONE, t('No version of this title was found.'), values, deps))
            outcome = (NONE, t('No version of this title was found.'))
        else:
            count = _counter(deps, how, log) if choose else None
            counted = count(ranked, request, cancel) if count else None
            try:
                if cancel():
                    own_pipeline.line(log, 'peer download result=canceled at=count')
                    return True
                shown = counted.offered() if counted else ranked
                wanted_quality = own_download._ask(choose, shown, log) if shown else own_pipeline.NOBODY
                shown = (counted.offered() if counted else None) or shown      # with what a late count said meanwhile
            finally:
                if counted:
                    counted.stop()
            if wanted_quality == own_pipeline.NOBODY and not cancel():
                own_pipeline.line(log, 'peer download result=none why=no_peers')
                if 'search' not in deps:
                    close()
                    return own_download.hosted_or(values, deps, lambda: _tell(NONE, t('Nobody is sharing this title right now'), values, deps))
                return _tell(NONE, t('Nobody is sharing this title right now'), values, deps)
            if wanted_quality == own_pipeline.CANCEL or cancel():
                own_pipeline.line(log, 'peer download result=canceled at=quality')
                return True
            item, bucket, dropped = own_download.pick_for(shown, wanted_quality, (request or {}).get('media_type') == 'episode', request)
            order = usable([item] + [r for r in rows if r is not item and own_pipeline.bucket_of(r.get('quality')) == bucket]) \
                + usable([r for r in rows if r is not item and own_pipeline.bucket_of(r.get('quality')) != bucket])
            order = [item] + [r for r in order if r is not item]
            outcome = _download(order, request, values, deps, cancel, log)
    except Exception as error:
        own_pipeline.line(log, 'peer download result=failed why=error:%s' % type(error).__name__)
        return False
    finally:
        close()
    kind, text = outcome
    return _tell(kind, text, values, deps)


def _counter(deps, how, log):
    """Windows: who can send is counted before the quality card offers anything, as for a stream (p2p_offer). Off when a test supplies its own search or engine."""
    if 'count' in deps:
        return deps['count']
    if os.name != 'nt' or 'search' in deps or 'engine' in deps:
        return None
    import p2p_offer
    return p2p_offer.for_play(log=log, say=lambda text: how['sheet'].note_line(t(text)) if how.get('sheet') is not None else None, download=True)


def _download(order, request, values, deps, cancel, log):
    import own_pipeline
    import direct_stream
    import elementum_download
    gate = deps.get('gate') or elementum_download._torrent_gate
    try:
        gate()
    except Exception as error:
        if type(error).__name__ in ('Canceled', 'Cancelled'):
            own_pipeline.line(log, 'peer download result=canceled at=prompt')
            return CANCELED, ''
        raise
    engine = deps.get('engine') or Engine(elementum_download.ENGINE)
    if 'engine' not in deps:
        import elementum_engine
        if not elementum_engine.ensure_here(cancel=cancel):
            return ENGINE_DOWN, _failed_words(ENGINE_DOWN, '')
        import engine_want
        asked = cancel
        cancel = lambda: asked() or engine_want.off()      # P2P switched off while it looks for people: it ends quietly, p2p_held keeps the download
    title = _label(request, values)
    state = deps.get('state') or State(state_path())
    limit = 0
    if request.get('media_type') == 'episode':      # one episode never fetches a season: packs are left out, and one the engine shows is too big is dropped
        order, limit = for_one_episode(order, log=lambda text: own_pipeline.line(log, text))
        if not order:
            own_pipeline.line(log, 'peer download result=none why=only_packs')
            return NONE, t('Only whole-season versions were found, not this episode on its own.')
    real = 'engine' not in deps
    if real:
        import p2p_engine_rest
    wake = deps.get('wake') or (p2p_engine_rest.wake if real else None)
    if wake:      # an engine paused after an earlier stream finds nobody: resumed now that the question has said yes
        wake(log=lambda text: own_pipeline.line(log, text))
    keep, older = (_on_disk, _older) if real else (None, None)
    kind, item = run(order, engine, state, lambda it: direct_stream.magnet_with_trackers(_hash(it), it), cancel=cancel, keep=deps.get('keep_files') or keep, older=deps.get('older_files') or older,
                     clock=deps.get('clock') or time.monotonic, sleep=deps.get('sleep') or time.sleep, note=lambda text: own_pipeline.line(log, text), title=title, most=limit)
    own_pipeline.line(log, 'peer download result=%s' % kind)
    rest = deps.get('rest') or (p2p_engine_rest.rest_if_idle if real else None)
    if kind != STARTED and rest:
        rest(log=lambda text: own_pipeline.line(log, text))
    if kind == STARTED:
        return STARTED, t('Downloading from peers')
    if kind == CANCELED:
        return CANCELED, ''
    data = read(state.path)
    return kind, data.get('why') or _failed_words(kind, '')


def _folders():
    import xbmcaddon
    import xbmcvfs
    import p2p_streams
    return p2p_streams.engine_folders(xbmcaddon.Addon('plugin.video.elementum').getSetting, xbmcvfs.translatePath)


def _on_disk(found):
    """True when data of this torrent was kept on the disk before (a finished download the engine no longer lists), or that cannot be told."""
    try:
        import p2p_streams
        return any(os.path.exists(mark) for mark in p2p_streams.marks(found, _folders()))
    except Exception:
        return True


def _older(found, since, row):
    """True when a file this torrent names was there before `since` (an older film whose torrent is long gone leaves no other sign), or that cannot be told."""
    try:
        import p2p_files
        return p2p_files.older_data(_folders(), found, since, row)
    except Exception:
        return True


def _label(request, values):
    title = (values.get('title') or request.get('show_title') or request.get('title') or t('Download'))
    season, episode = str(values.get('season') or ''), str(values.get('episode') or '')
    if values.get('type') == 'episode' and season.isdigit() and episode.isdigit():
        return '%s · S%02d E%02d' % (title, int(season), int(episode))
    return str(title)


def _tell(kind, text, values, deps):
    """Say what happened, in words, on the screen (never a blank page): True when this route handled it."""
    if kind == CANCELED:
        return True
    if kind == STARTED:
        note = deps.get('notice')
        try:
            (note or __import__('notices').note)('download', t('Downloading from peers'), t('%s · see Library status') % values.get('title', ''))
        except Exception:
            pass
        return True
    ok = deps.get('ok')
    try:
        if ok is None:
            import xbmcgui
            ok = __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok   # Windows: the approved card
        ok(t('Download'), text)
        (deps.get('notice') or __import__('notices').note)('download', t('Not downloaded'), text)
    except Exception:
        pass
    return True
