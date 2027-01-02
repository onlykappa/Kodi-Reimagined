"""The opening of the last Umbrella stream, kept on the phone so Continue starts from disk (owner, build 623 log 8c570737: a second Continue of the same episode
took 10.7 s, the first 11.3 s: 1.9 s connecting to the debrid server, 5.4 s reading the file's start at about 0.5 MB/s, 3.4 s for the first picture).

When an Umbrella stream stops, the service reads a few blocks of it into this folder (the file's start, its last block, and the blocks around where the person
stopped; Wi-Fi only) and Continue's cache source starts with them in memory, so Kodi's opening reads and its resume seek are answered at once while everything
else is fetched from the link as before. The last TITLES streams (about 144 MiB at most, Continue Watching's first rows), at most MAX_BLOCKS blocks each; the oldest is wiped when another is saved. The link itself is never
written down: the folder is named by a hash of it. If the folder has nothing for a link, nothing changes: Continue plays the link directly.
"""
import hashlib
import json
import os
import shutil
import threading
import time

BLOCK = 4 * 1024 * 1024        # remote_media.BLOCK: blocks are saved as that cache holds them
HEAD_BLOCKS = 8               # what Kodi's open of an MKV reads: build 639 log aec66fce had it read blocks 0, 2, 3 and 5 (offsets 0, 9 MB, 13 MB, 22 MB) before the first picture; two kept blocks left it waiting 2.9 s on the server for the rest
AROUND = 3                    # remote_media.RESUME_BLOCKS: the block at the resume point and its neighbours
MAX_BLOCKS = 12
LIGHT_BLOCKS = 6               # mobile data: the opening (0, 1, last) and the resume point's neighbours
TITLES = 3                    # titles kept at once (the last three that stopped): at most TITLES x MAX_BLOCKS x 4 MiB = 144 MiB; the oldest goes when a fourth is saved
KEEP_SECONDS = 72 * 3600      # a kept opening older than this is dropped (the link behind it is no longer remembered)
CAPTURE_LIMIT = 240           # seconds a capture may take (it waits for the person to stop touching the screen, so it can take a while)
WORKERS = 2                   # blocks read at the same time. Owner log d78de521: ten threads reading at once took the phone's Python for ten seconds, and Sports opened in 1.2 s instead of 0.15 s, the Home list scrolled at 16 fps
IDLE_SECONDS = 6              # a block is started only after this long without a touch (xbmc.getGlobalIdleTime)
_lock = threading.Lock()
_busy = [False]


def folder():
    """Where the blocks live (None outside Kodi unless KODI_IOS_RESUME_CACHE names a folder: tests)."""
    override = os.environ.get('KODI_IOS_RESUME_CACHE')
    if override:
        return override
    try:
        import xbmcvfs
        return os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap'), 'umbrella-opening')
    except Exception:
        return None


def key(link):
    """A name for a link that gives nothing of it away."""
    return hashlib.sha256(('kodi-ios-opening:' + str(link or '')).encode()).hexdigest()[:24]


OBSERVED_MAX = 16             # blocks Kodi's own opening of a link may name (the log of 2026-12-14 showed ten: 0, 4, 5, 10, 14, 15, 16, the last and the resume region)


def _observed_path(link, root=None):
    """The list of blocks Kodi read while it opened `link`, in a folder NEXT TO the blocks (a sibling: `_prune` clears loose files and unknown folders inside the blocks' own folder)."""
    base = root or folder()
    if not base:
        return None
    return os.path.join(str(base).rstrip('/\\') + '-observed', key(str(link).partition('|')[0]) + '.json')


def observe(link, blocks, root=None, now=time.time):
    """Remember which blocks Kodi's own opening of `link` read (owner log 2026-12-14: two Continue opens of one 4K episode read the same blocks 4, 5, 10, 14, 15, 16, 426 and 427 cold, 1.5-2.9 s
    each, because the capture kept a guess from the resume time instead of what Kodi really asks for). The list replaces the last one. Never the link itself, only a hash and block numbers."""
    path = _observed_path(link, root)
    if not path:
        return False
    try:
        keep = list(dict.fromkeys(int(i) for i in blocks if int(i) >= 0))[:OBSERVED_MAX]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as out:
            json.dump({'blocks': keep, 'at': int(now())}, out)
        folder_ = os.path.dirname(path)
        names = sorted(os.listdir(folder_), key=lambda n: os.path.getmtime(os.path.join(folder_, n)), reverse=True)
        for old in names[TITLES * 4:]:
            os.remove(os.path.join(folder_, old))
        return True
    except (OSError, ValueError, TypeError):
        return False


def observed(link, root=None, now=time.time):
    """The block numbers Kodi read at its last opening of `link`, in the order it asked (empty: none known, or older than KEEP_SECONDS)."""
    path = _observed_path(link, root)
    if not path:
        return []
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        if now() - float(data.get('at') or 0) > KEEP_SECONDS:
            return []
        return [int(i) for i in data.get('blocks') or [] if int(i) >= 0][:OBSERVED_MAX]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def plan(size, fraction, block=BLOCK, cue_offset=None, head_blocks=None, limit=None, observed=None):
    """The block indexes worth keeping for a file of `size` bytes resumed at `fraction`: its start, its last block and the blocks at the resume point. `cue_offset` is the byte Kodi
    will seek to (link_warm.resume_offset reads it from the Matroska Cues); without it the point is a guess from time, which a variable bitrate throws a few blocks off (owner log
    94a6a00c: Kodi read block 97, the guess had kept others, and the first picture waited 3 s for it). Never more than MAX_BLOCKS: the resume point and the end are kept first."""
    if size <= 0:
        return []
    last = (size - 1) // block
    head = list(range(min(HEAD_BLOCKS if head_blocks is None else head_blocks, last + 1)))
    resume = []
    if cue_offset is not None and 0 <= cue_offset < size:
        at = int(cue_offset) // block
        resume = [i for i in (at, at + 1) if 0 <= i <= last]
    else:
        try:
            fraction = float(fraction)
        except (TypeError, ValueError):
            fraction = 0.0
        if 0 < fraction < 1:
            at = int(fraction * size) // block
            resume = [i for i in range(at - 1, at - 1 + AROUND) if 0 <= i <= last]
    seen = [i for i in (observed or ()) if 0 <= i <= last]   # what Kodi really read the last time it opened this link comes before a guessed run of the file's start
    order = []
    for i in [0, last] + resume + seen + head:
        if i not in order:
            order.append(i)
    return sorted(order[:MAX_BLOCKS if limit is None else limit])


def _meta(path):
    try:
        with open(os.path.join(path, 'meta.json'), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _dir(root, link):
    """The folder of one link's blocks, named by its hash."""
    return os.path.join(root, key(link))


def _prune(root, keep_dir, now):
    """Leave at most TITLES folders (the newest, `keep_dir` among them), none older than KEEP_SECONDS; the one-title layout of builds 623-669 (files straight in root) goes."""
    try:
        names = os.listdir(root)
    except OSError:
        return
    found = []
    for name in names:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            try:
                os.remove(path)   # old layout
            except OSError:
                pass
            continue
        meta = _meta(path)
        found.append((float((meta or {}).get('at') or 0) if path != keep_dir else now, path))
    found.sort(reverse=True)
    for index, (at, path) in enumerate(found):
        if path != keep_dir and (index >= TITLES or now - at > KEEP_SECONDS):
            shutil.rmtree(path, ignore_errors=True)


def ready(link, root=None):
    """True when blocks for exactly this link are on the phone (cheap: one small file)."""
    root = root or folder()
    if not root:
        return False
    meta = _meta(_dir(root, link))
    import film_index
    import link_page
    if meta and film_index.few_requests(link, meta.get('site')):      # kept by an older version: the cache would read on with several connections
        return False
    return bool(meta and meta.get('key') == key(link) and meta.get('size', 0) > 0 and link_page.is_film(meta['size']) and meta.get('blocks') and meta.get('block') == BLOCK)


def store(link, size, blocks, fraction=None, root=None, now=time.time, site=''):
    """Replace what is kept with these blocks ({index: bytes}) of `link`. Incomplete blocks are not kept. Returns how many were saved."""
    root = root or folder()
    if not root or size <= 0:
        return 0
    import link_page
    if not link_page.is_film(size, blocks.get(0)):      # an error page of the debrid service, not the film
        return 0
    good = {i: b for i, b in blocks.items() if len(b) == min(BLOCK, size - i * BLOCK) and 0 <= i * BLOCK < size}
    if not good:
        return 0
    with _lock:
        mine = _dir(root, link)
        shutil.rmtree(mine, ignore_errors=True)
        try:
            os.makedirs(mine, exist_ok=True)
            for index, data in good.items():
                with open(os.path.join(mine, '%d.blk' % index), 'wb') as out:
                    out.write(data)
            with open(os.path.join(mine, 'meta.json'), 'w', encoding='utf-8') as out:   # last: a folder without it is nothing
                json.dump({'key': key(link), 'size': size, 'block': BLOCK, 'blocks': sorted(good), 'fraction': fraction, 'at': int(now()), 'site': site}, out)
        except OSError:
            shutil.rmtree(mine, ignore_errors=True)
            return 0
        _prune(root, mine, now())
    return len(good)


def load(link, root=None):
    """(size, {index: bytes}) kept for this link, with every block checked against its length; None when there is nothing usable."""
    root = root or folder()
    if not root or not ready(link, root):
        return None
    mine = _dir(root, link)
    meta = _meta(mine)
    size = int(meta['size'])
    blocks = {}
    for index in meta['blocks']:
        try:
            with open(os.path.join(mine, '%d.blk' % int(index)), 'rb') as handle:
                data = handle.read()
        except (OSError, ValueError):
            continue
        if len(data) == min(BLOCK, size - int(index) * BLOCK):
            blocks[int(index)] = data
    return (size, blocks) if blocks else None


def seed(source, link, root=None):
    """Put the kept blocks into a remote_media.Foreground cache source before Kodi reads from it. Returns how many blocks went in."""
    found = load(link, root)
    if not found or getattr(source, 'block_size', BLOCK) != BLOCK:
        return 0
    size, blocks = found
    cache = source.blocks
    with cache.lock:
        cache.sizes['media'] = size
        for index, data in blocks.items():
            cache.data[('media', index)] = data
    try:
        source.answered_size = size
    except AttributeError:
        pass
    return len(blocks)


class _Stopped(Exception):
    """capture(): a video is opening, so the reading stops."""


def capture(link, fraction, make_source, root=None, log=lambda text: None, clock=time.monotonic, stop=lambda: False, poll=0.2, idle=lambda: True, seconds=None, light=False, site=''):
    """Read the plan's blocks of `link` through a cache source (`make_source(link)` -> remote_media.Foreground, several connections at once) and keep
    them. One capture at a time; returns how many blocks were kept (0: busy, nothing to keep, or it failed). `stop()` true (a new video is opening: owner, build
    639 log 9f7b4ab2, the capture's six connections were still reading the debrid server when Continue's own check of the same link timed out, and the title
    opened the slow way in 22 s): the capture lets go at once and keeps the blocks it already has. `idle()` false (the person is touching the screen): no new block is started until it is
    true again, and only WORKERS blocks are read at a time (owner log d78de521: the capture ran while Sports was tapped and slowed it eight-fold). `site`: where a free film came from."""
    import film_index
    if film_index.few_requests(link, site):      # Sir's iPhone, 2026-12-31: a dozen reads after Stop used up 111477's limit, and it refused everything for 21 minutes
        log('resume cache: not kept (this server allows few requests)')
        return 0
    with _lock:
        if _busy[0]:
            return 0
        _busy[0] = True
    began = clock()
    source = None
    try:
        source = make_source(link)
        source.background = True      # a server that says "too many requests" is asked nothing more
        cache = source.blocks

        def reach(index):
            # Owner log 3e2d4309 (build 1122): the first two reads of a capture (the file's start, then its end for the Cues) ran on this thread and never looked at
            # stop(): they took 11.7 s and 7.7 s from a slow debrid server, straight through the person's tap on the same title, so Kodi's own open waited behind them
            # (the open took 9 s). They now run beside this thread, which checks stop() every `poll`; on stop the caller's `finally` closes the source and the read ends.
            outcome = {}

            def run():
                try:
                    cache.get('media', index)
                except Exception as error:
                    outcome['error'] = error
            reader = threading.Thread(target=run, daemon=True)
            reader.start()
            while reader.is_alive():
                if stop() or clock() - began >= CAPTURE_LIMIT:
                    raise _Stopped()
                reader.join(poll)
            if 'error' in outcome:
                raise outcome['error']
        reach(0)
        size = int(cache.sizes.get('media') or 0)
        cue = None
        if seconds and size > 0:
            # Kodi seeks to the cue before the resume time: found from the file's own index (start and end of the file), so the right block is kept
            try:
                import link_warm
                last_index = (size - 1) // BLOCK
                reach(last_index)
                with cache.lock:
                    head, tail = cache.data.get(('media', 0), b''), cache.data.get(('media', last_index), b'')
                cue = link_warm.resume_offset(head, tail, size, float(seconds))
            except _Stopped:
                raise
            except Exception:
                cue = None
        seen = observed(link, root)
        wanted = plan(size, fraction, cue_offset=cue, observed=seen)
        if light and size > 0:
            # Mobile data (owner, 2026-12-07, log ee23c441: on cellular nothing was kept, the cache missed its 4 s and the open took 25 s): the two leading blocks and the last (what the cache needs before it
            # hands Kodi the link, remote_media.OPEN_BLOCKS) and, for a stopped video, the blocks at the resume point: 6 blocks, 24 MiB at most, not the 48 MiB of a Wi-Fi capture.
            wanted = plan(size, fraction, cue_offset=cue, head_blocks=2, limit=LIGHT_BLOCKS, observed=seen)
        base = root or folder()
        meta = _meta(_dir(base, link)) if base else None
        if meta and meta.get('key') == key(link) and meta.get('size') == size and set(wanted) <= set(meta.get('blocks') or ()):
            return 0   # already kept (the same stream stopped again near the same place)

        # The start, the end and the resume point first: if the capture is cut short, those are what Continue needs most.
        last = (size - 1) // BLOCK
        queue = [i for i in (0, last) if i in wanted]
        queue += [i for i in wanted if i >= HEAD_BLOCKS and i not in queue]   # the blocks around the resume point
        queue += [i for i in wanted if i not in queue]                         # the rest of the file's start
        gate = threading.Lock()
        flags = {'stopped': False}
        yielded = False

        def worker():
            while True:
                with gate:
                    if not queue:
                        return
                    index = queue.pop(0)
                while not stop() and not idle() and clock() - began < CAPTURE_LIMIT:
                    time.sleep(poll)
                if stop() or clock() - began >= CAPTURE_LIMIT:
                    if stop():
                        flags['stopped'] = True
                    return
                try:
                    cache.get('media', index)
                except Exception:
                    pass
        threads = [threading.Thread(target=worker, daemon=True) for _ in range(WORKERS)]
        for thread in threads:
            thread.start()
        while any(t.is_alive() for t in threads) and clock() - began < CAPTURE_LIMIT:
            if stop():
                yielded = True
                with gate:
                    del queue[:]
                break
            time.sleep(poll)
        yielded = yielded or flags['stopped']
        with cache.lock:
            have = {i: cache.data.get(('media', i), b'') for i in wanted}
        saved = store(link, size, have, fraction, root, site=site)
        log('resume cache: kept %d of %d blocks (%d MiB) in %.1f s%s%s' % (saved, len(wanted), saved * BLOCK // (1024 * 1024), clock() - began, ' (opening only, mobile data)' if light else '', ' (stopped early: a video is opening)' if yielded else ''))
        return saved
    except _Stopped:
        log('resume cache: not kept (stopped early: a video is opening)')
        return 0
    except Exception as error:
        log('resume cache: not kept (%s)' % type(error).__name__)
        return 0
    finally:
        with _lock:
            _busy[0] = False
        if source is not None:
            try:
                source.close()
            except Exception:
                pass


def capture_later(entry, make_source, wifi=lambda: True, log=lambda text: None, root=None, stop=lambda: False, idle=lambda: True, kind=None):
    """From the progress tracker when a title stops: if it was an Umbrella or own-source stream with a place to resume, keep its opening, in a thread, on Wi-Fi only."""
    try:
        stream = (entry or {}).get('stream') or {}
        link = str(stream.get('url') or '')
        position, total = float((entry or {}).get('position') or 0), float((entry or {}).get('total') or 0)
        if (entry or {}).get('player') not in ('umbrella', 'own') or not link.startswith(('http://', 'https://')) or link.startswith(('http://127.0.0.1', 'http://localhost')) or position < 5 or total <= 0 or position >= 0.92 * total:
            return None
        link_kind = kind() if kind else ('wifi' if wifi() else 'other')
        if link_kind not in ('wifi', 'cellular'):
            log('resume cache: not kept (no usable connection type)')
            return None
        light = link_kind == 'cellular'     # mobile data keeps only the opening and the resume point (24 MiB at most), so the next Continue is instant there too
        thread = threading.Thread(target=capture, args=(link, position / total, make_source, root, log, time.monotonic, stop, 0.2, idle, position, light, stream.get('site') or ''), daemon=True)
        thread.start()
        return thread
    except Exception:
        return None
