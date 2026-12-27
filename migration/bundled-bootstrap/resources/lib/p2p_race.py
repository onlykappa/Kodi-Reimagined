"""Windows: several versions of the picked quality are started together and the one that can START first is played (the Advisor's design, 2026-12-26: we reach few of the
listed people, and late, so one version at a time waits half a minute on each empty one; and the engine needs whole pieces before the picture, so a version with 524 kB pieces
starts long before a faster one with 8 MB pieces). Plain Python; the engine, the gate and the clock are injected.

Nothing starts before the person picked: the caller runs the gate first. Only versions that look like the one episode or film take part, and one whose .torrent then shows
several videos is taken out again and remembered. One season pack with far more people than any of them (strong_pack) races too, with only the wanted episode's file loading;
its speed climbs slowly, so it gets PACK_FAIR seconds of loading before another one may win on time alone. The engine's list is read every second, never /info. Whatever ends the race, a
winner, Back, Cancel, an engine the VPN watch stopped or an error, every other torrent added here is removed again, and each one was noted as the stream's before it was added.

/torrents/add does not return until the torrent's details arrive, but the torrent is in the engine's list before that wait: a loser is removed as soon as it is listed, on its
own thread, so the winner is not held up by it.
"""
import json
import os
import re
import threading
import time

import source_contract

SIDE_BY_SIDE = 5              # we are short of people, not of bandwidth
WELL = 150 * 1024             # bytes a second: from GOOD_FROM a version receiving this much is gone on with, the rest are left (Sir, 2026-12-26)
SOLO, SOLO_MOST = 12, 20      # a strong pack is added first and by itself for SOLO seconds, to SOLO_MOST while it receives WELL (rounds 7 and 8: 2 senders beside four others, 73 alone)
MOST = 6                      # never more torrents than this in the engine
AT_ONCE = 5                   # seconds to start: a version this near is taken at once
GOOD_FROM, GOOD = 8, 15       # from 8 s into the race the best at 15 s to start or less
WIDEN_AT, WIDEN_OVER = 15, 25 # at 15 s, if the best still needs more than 25 s, the next ones are added beside it
TAKE_BEST = 25                # seconds: then the best there is
SILENT_LIST = 5               # readings the engine did not answer before the race is left to the usual tries
SAY_EVERY = 5
ABOUT_AS_SOON = 5             # seconds
LEAD_BY = 2                   # seconds sooner before the card names another version as the one in front
START_NOW, PACK_FAIR_FIRST = 12, 4      # with first_pieces: from here on a version slower than it plays may win too; a pack is waited for this long after its details
PACK_FAIR = 12                # seconds a strong pack may load before another version wins on time alone (its speed climbs for 20 s: PC 2026-12-26, 0 to 592 kB/s)
RESUME_EVERY = 3              # seconds between two wake-ups of a version that reads as paused
UNLISTED_LIMIT = 100          # readings waited for a torrent that is not listed while its add has not ended
_REMOVING = {}                # hash -> the thread still removing it


def eligible(rows, request, quality):
    """The rows that may be added whole (`all=1` takes every file): the picked quality, no pack by name or size, and for an episode its own number in the name."""
    import peer_download
    limit = peer_download.pack_limit(rows)
    season, episode = request.get('season'), request.get('episode')
    wanted = None
    if str(request.get('media_type') or '') == 'episode':
        if not (str(season or '').isdigit() and str(episode or '').isdigit()):
            return []
        wanted = re.compile(r'(?i)(?<![a-z0-9])(?:s0*%d[ ._-]?e0*%d|0*%dx0*%d)(?![0-9])' % (int(season), int(episode), int(season), int(episode)))
    out, names = [], set()
    for row in rows:
        name, size = str(row.get('name') or ''), float(row.get('size') or 0)
        if str(row.get('quality') or '').lower() != quality or not 0 < size <= limit or row.get('dead'):
            continue
        if peer_download.looks_like_pack(name, season, episode) or (wanted is not None and not wanted.search(name)):
            continue
        plain = re.sub(r'[^a-z0-9]+', '', name.lower())
        if plain in names:      # the same release from two places would write the same file at once: only the first takes part
            continue
        names.add(plain)
        out.append(row)
    return out


def _ident(row):
    return str(row.get('torrent_hash') or '').lower()


PACKS = 'p2p-packs.json'      # hashes seen to hold several videos: never raced again


def packs(state_dir):
    try:
        with open(os.path.join(state_dir, PACKS), encoding='utf-8') as handle:
            return {str(h).lower() for h in json.load(handle)}
    except (OSError, ValueError, TypeError):
        return set()


def remember_pack(state_dir, row):
    try:
        os.makedirs(state_dir, exist_ok=True)
        have = sorted(packs(state_dir) | {_ident(row)})[-500:]      # read first: opening for writing empties the file (only the newest pack was ever remembered)
        with open(os.path.join(state_dir, PACKS), 'w', encoding='utf-8') as handle:
            json.dump(have, handle)
    except OSError:
        pass


QUIET = 'p2p-quiet.json'      # hash -> until when: gave no details in QUIET_AFTER seconds, so it takes a race place only when no other is left
QUIET_AFTER, QUIET_FOR = 20, 6 * 3600
HALTED_BY_US = 'p2p-halted.json'      # hashes we stopped ourselves and left in the engine: resumed when tried again, unlike a person's paused download
STRONG_SEEDS = 10


def _read(state_dir, name, empty):
    try:
        with open(os.path.join(state_dir, name), encoding='utf-8') as handle:
            got = json.load(handle)
        return got if type(got) is type(empty) else empty
    except (OSError, ValueError, TypeError):
        return empty


def _write(state_dir, name, value):
    try:
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, name), 'w', encoding='utf-8') as handle:
            json.dump(value, handle)
    except OSError:
        pass


def quiet(state_dir, now=None):
    now = time.time() if now is None else now
    return {h for h, until in _read(state_dir, QUIET, {}).items() if until > now}


def remember_quiet(state_dir, row, now=None):
    now = time.time() if now is None else now
    kept = {h: until for h, until in _read(state_dir, QUIET, {}).items() if until > now}
    kept[_ident(row)] = now + QUIET_FOR
    _write(state_dir, QUIET, kept)


def halted(state_dir):
    return set(_read(state_dir, HALTED_BY_US, []))


def set_halted(state_dir, ident, on):
    have = halted(state_dir)
    have.add(ident) if on else have.discard(ident)
    _write(state_dir, HALTED_BY_US, sorted(have)[-200:])


def pack_fits(name, season, episode):
    """Could a torrent with this name hold that episode: its season, a range over it, the whole series, or the episode itself (listed too big for one)."""
    try:
        season, episode = int(season), int(episode)
    except (TypeError, ValueError):
        return False
    text = ' %s ' % re.sub(r'[._\-\[\]()]+', ' ', str(name or '')).lower()
    one = re.search(r' s(\d{1,2}) ?e(\d{1,3})(?: ?(?:to )?e?(\d{1,3}))? ', text)
    if one:
        first, last = int(one.group(2)), int(one.group(3) or one.group(2))
        return int(one.group(1)) == season and first <= episode <= last
    over = re.search(r' (?:s|seasons? )(\d{1,2}) (?:to |e )?(?:s|season )?(\d{1,2}) ', text)
    if over:
        return int(over.group(1)) <= season <= int(over.group(2))
    named = [int(n) for n in re.findall(r' (?:s|seasons? )(\d{1,2}) ', text)]
    if named:
        return season in named
    return bool(re.search(r' (complete|collection|series|pack|seasons) ', text))


def strong_pack(singles, packed):
    """The pack that races beside the single versions: the one with the most people, when that is clearly more than the best single version has (twice as many, and 10 seeds or more), or when
    nobody at all is seen sending a single version: then any pack with a sender."""
    def seeds(row):
        live = row.get('live')
        return int(live[0]) if live else 0
    best = max(packed, key=seeds, default=None)
    single = max((seeds(r) for r in singles), default=0)
    return best if best is not None and seeds(best) >= (STRONG_SEEDS if single else 1) and seeds(best) >= 2 * single else None


def settle(*hashes, timeout=15):
    """Waits for removals that are still running: of these hashes, or of all. Before one is added again, and before the engine is rested."""
    deadline = time.monotonic() + timeout      # one wait for all of them together
    for ident in list(hashes or _REMOVING):
        thread = _REMOVING.get(str(ident).lower())
        if thread is not None:
            thread.join(max(0.0, deadline - time.monotonic()))


def _remove(row, adding, engine, removed, pause):
    """Takes one torrent out as soon as the engine lists it. Not listed: looked for again until its add has ended, then once more. An engine that does not answer is not waited for."""
    try:
        for _n in range(UNLISTED_LIMIT):
            ended = adding is None or not adding.is_alive()
            try:
                listed = any(r['id'] == _ident(row) for r in engine.torrents())
            except Exception:
                break
            if listed or ended:
                break
            pause(1.0)
        removed(row)
    except Exception:
        pass
    finally:
        _REMOVING.pop(_ident(row), None)


AFTER_PICTURE, BETWEEN = 15, 2      # seconds from the picture to the first removal, and between two removals


class Aside:
    """The versions that lost: each is stopped at once and taken out later, one at a time (PC, 2026-12-26: the engine stood still for 6 to 23 s with torrents being removed in the
    middle of a race and at Stop; what in it blocks is not proven). stop(row): it stops loading and sharing. remove(row): takes it out. taken(row): a newer try has it now."""
    def __init__(self, stop, remove, taken=lambda row: False, sleep=time.sleep):
        self.stop, self.remove, self.taken, self.sleep = stop, remove, taken, sleep
        self.rows, self.lock, self.stopping = {}, threading.Lock(), threading.Lock()

    def put(self, row):
        with self.stopping:      # one stop at a time too
            try:
                self.stop(row)
            except Exception:
                pass
        with self.lock:
            self.rows[_ident(row)] = row

    def take_back(self, row):
        """The version is wanted again. -> True when it is still in the engine. Waits for a removal that is under way."""
        with self.lock:
            return self.rows.pop(_ident(row), None) is not None

    def clear(self):
        first = True
        while True:
            if not first:
                self.sleep(BETWEEN)
            with self.lock:
                if not self.rows:
                    return
                row = self.rows.pop(next(iter(self.rows)))
                try:
                    if not self.taken(row):
                        self.remove(row)
                except Exception:
                    pass
            first = False

    def later(self, after=0):
        """Beside whoever asked: once the race's stops are through, and `after` seconds more, they are taken out."""
        def work():
            settle()
            if not self.rows:
                return
            if after:
                self.sleep(after)
            self.clear()
        threading.Thread(target=work, name='p2p-aside', daemon=True).start()


def time_to_start(detail, got, rates):
    """Seconds until the engine has what it waits for, at the average of the last readings. No details yet: never."""
    if not detail:
        return float('inf')
    done = min(got['progress'] / 100.0 * detail['size'], detail['head'])      # it loads from the front, so the end piece is never among what is there
    if done >= detail['need']:
        return 0.0
    speed = sum(rates) / len(rates) if rates else 0
    return (detail['need'] - done) / speed if speed > 0 else float('inf')


def run(rows, magnet, engine, noted, removed, details, pack=lambda row: None, cancel=None, clock=time.monotonic, sleep=time.sleep, time_left=lambda: 1e9, mark=lambda text, **more: None,
        beat=lambda: None, confirmed=lambda: True, pause=time.sleep, silent_one=lambda row: None, resume=lambda row: None, seen=lambda people, waited: None, strong=None, seconds=0, first_pieces=False,
        there=None, clear=lambda: None, state=lambda now: None, lost=lambda row, code: None, own=lambda row: False):
    """rows: the eligible versions, best first. magnet(row) -> the link to add. noted(row): called before the engine adds it. removed(row): takes it out again, files and all.
    details(row) -> p2p_files.details of its .torrent, None while there is none. pack(row): remember that it holds several videos. confirmed(): the VPN, looked at before
    anything is added. strong: the row that is a pack, added with only the wanted file. seconds: how long the film or episode runs; a version slower than it plays does not win
    before TAKE_BEST (0: not known, no such rule). there(detail) -> the bytes of the opening really on the disk (p2p_files.Present): the engine's own figure counts only so far. first_pieces: the film opens from its first pieces and builds while it plays (p2p_direct), so both holds
    end sooner. state(now): for the card, once a second: {'racing', 'people', 'speed' (all of them together), 'lead': None or the version in front with its own numbers}. lost(row, code): it ended without
    winning: 'nopeers', 'silent' (people, no start) or 'pack'. own(row): the torrent is the stream's to choose files in; a pack whose details say it holds the wanted episode
    ('episode') then races with only that file loading. -> (the winner or None, the rows that were tried and did not load, False when the VPN was not confirmed)."""
    waiting, tried, active, winner, front = list(rows), [], [], None, None
    started_at = clock()
    if len(waiting) < 2 and not any(row is strong for row in waiting):
        return None, tried, True
    try:
        others = len(engine.torrents())
    except Exception:
        others = 0
    room = MOST - others
    slow_from, fair = (START_NOW, PACK_FAIR_FIRST) if first_pieces else (TAKE_BEST, PACK_FAIR)

    def add(limit):
        """Adds the next ones until `limit` are running. False when the VPN is not confirmed."""
        if len(active) >= limit or not waiting:
            return True
        if not confirmed():
            return False
        while waiting and len(active) < limit:
            if cancel and cancel():
                raise source_contract.Outcome(source_contract.CANCELED)
            row = waiting.pop(0)
            settle(_ident(row))
            removing = _REMOVING.get(_ident(row))
            if removing is not None and removing.is_alive():      # an earlier try is still taking it out
                continue
            noted(row)
            one = {'row': row, 'adding': None, 'rates': [], 'tts': float('inf'), 'speed': 0, 'need': 0, 'size': 0, 'loaded': 0, 'people': 0, 'known': None, 'moved': False, 'had': False}
            ready = None if row is strong else details(row)      # its .torrent is there from before: a pack is added with only the wanted file from the start
            one['alone'] = row is strong or bool(ready and ready.get('episode') and own(row))
            active.append(one)
            one['adding'] = engine.start(magnet(row), whole=False) if one['alone'] else engine.start(magnet(row))
        return True

    def take_out(one):
        active.remove(one)
        thread = threading.Thread(target=_remove, args=(one['row'], one['adding'], engine, removed, pause), name='p2p-race-remove', daemon=True)
        _REMOVING[_ident(one['row'])] = thread
        thread.start()

    def on_disk(row):
        detail = details(row) if there else None
        return bool(detail) and not detail.get('missing') and there(detail) >= detail['need']

    # A strong pack goes first and by itself; not when another version is already there on the disk and would start at once.
    solo = bool(first_pieces and strong is not None and len(waiting) > 1 and any(row is strong for row in waiting)
                and not any(on_disk(row) for row in waiting if row is not strong))
    if solo:
        waiting.sort(key=lambda row: row is not strong)
    try:
        while waiting and room >= 1 and time_left() > TAKE_BEST:
            if not add(1 if solo else min(SIDE_BY_SIDE, room)):
                return None, tried, False
            mark('together', versions=len(active))
            began, silent, widened, said = clock(), 0, False, 0
            while active:
                if cancel and cancel():
                    raise source_contract.Outcome(source_contract.CANCELED)
                sleep(1.0)
                beat()                              # the delayed rest of an earlier film must not pause the engine under the race
                elapsed = clock() - began
                try:
                    listed = {row['id']: row for row in engine.torrents()}
                    silent = 0
                except Exception:
                    listed, silent = {}, silent + 1
                    if silent >= SILENT_LIST:
                        return None, tried, True
                seen(sum(int((listed.get(_ident(o['row'])) or {}).get(k) or 0) for o in active for k in ('seeders', 'peers')), int(clock() - started_at))
                for one in list(active):
                    detail = details(one['row'])
                    if not detail and elapsed >= QUIET_AFTER and not one.get('quiet'):
                        one['quiet'] = True
                        silent_one(one['row'])
                    if detail and detail.get('missing'):
                        mark('pack without the episode', hash=_ident(one['row'])[:8], videos=detail['videos'])
                        tried.append(one['row'])
                        lost(one['row'], 'pack')
                        take_out(one)
                        if not add(len(active) + 1):
                            return None, tried, False
                        continue
                    if detail and detail['videos'] > 1 and not one['alone']:
                        if not detail.get('episode') or one.get('failed') or not own(one['row']):
                            mark('pack left out', hash=_ident(one['row'])[:8], videos=detail['videos'])
                            pack(one['row'])
                            take_out(one)
                            if not add(len(active) + 1):
                                return None, tried, False
                            continue
                        if 'narrowing' not in one:
                            if one['adding'] is None or not one['adding'].is_alive():      # while the add runs, it still selects every file
                                mark('pack narrowed', hash=_ident(one['row'])[:8], videos=detail['videos'])
                                one['failed'] = []
                                one['narrowing'] = engine.only_wanted(_ident(one['row']), one['failed'])
                            continue
                        if one['narrowing'].is_alive():      # until then its numbers are the whole pack's
                            continue
                    got = listed.get(_ident(one['row']))
                    if got is None or not got.get('size', 1):      # no file chosen in it yet: its "100 %" is of nothing
                        continue
                    if detail and there and got['progress'] > 0:      # old resume data can show a film that is not there as loaded
                        got = dict(got, progress=min(got['progress'], 100.0 * there(detail) / detail['size']))
                    if detail and 'known_at' not in one:
                        one['known_at'] = elapsed
                    paused = str(got.get('status') or '').lower() == 'paused' or got.get('code') == 8
                    if paused and elapsed - one.get('resumed_at', -RESUME_EVERY) >= RESUME_EVERY:
                        one['resumed_at'] = elapsed      # an earlier stop stays through a new add, and a stray one may come at any time
                        resume(one['row'])
                    if paused and not one.get('paused'):
                        mark('paused by the engine', hash=_ident(one['row'])[:8])
                    one['paused'] = paused
                    one['rates'] = (one['rates'] + [got['rate']])[-3:]
                    one['tts'] = time_to_start(detail, got, one['rates'])
                    one['speed'], one['need'] = sum(one['rates']) / len(one['rates']), (detail or {}).get('need', 0)
                    one['size'] = (detail or {}).get('size', 0)
                    one['loaded'], one['people'] = got['progress'] / 100.0 * one['size'], int(got.get('seeders', 0) + got.get('peers', 0))
                    one['known'] = got.get('known')
                    one['met'] = one.get('met') or one['people'] > 0
                    one['moved'] = one['moved'] or got['rate'] > 0
                    # Enough there with nothing ever received: data from an earlier stream, ready as it is (the end piece among it)
                    one['had'] = bool(one['need']) and one['loaded'] >= one['need'] and not one['moved']
                    if one['had']:
                        one['tts'] = 0.0
                if solo:
                    lone = next((o for o in active if o['row'] is strong), None)
                    if lone is None or (elapsed >= SOLO and not (elapsed < SOLO_MOST and lone['speed'] >= WELL)):
                        solo = False
                        mark('the others join', after_s=int(elapsed))
                        if not add(min(SIDE_BY_SIDE, room)):
                            return None, tried, False
                if int(elapsed // SAY_EVERY) > said:
                    said = int(elapsed // SAY_EVERY)
                    for one in active:
                        mark('racing', hash=_ident(one['row'])[:8], known=bool(one['need']), need_mb=round(one['need'] / 1e6, 1), loaded_mb=round(one.get('loaded', 0) / 1e6, 1), people=one.get('people', 0), kbps=int(one['speed'] / 1024), starts_in=int(min(one['tts'], 999)))
                # Data from before with nobody there would start and stop at once: it wins only when nothing else starts within 15 s
                dry = [o for o in active if o['had'] and not o['people']]
                soonest = min((o['tts'] for o in active if o not in dry), default=None)
                # Fast enough to keep playing: its speed against the file's size over its length. Until slow_from only such a one can win
                keeps = [o for o in active if o not in dry and (not seconds or elapsed >= slow_from or o['had'] or o['speed'] * seconds >= o['size'])]
                best = min(keeps, key=lambda o: o['tts'], default=None)
                nearest = min((o for o in active if o['need'] and o['tts'] < float('inf') and o not in dry), key=lambda o: o['tts'], default=None)
                if front not in active or (nearest and nearest['tts'] + LEAD_BY < front['tts']):      # a little sooner is no overtaking: the card would jump to and fro
                    front = nearest
                state({'racing': len(active), 'people': sum(o['people'] for o in active), 'speed': sum(o['rates'][-1] for o in active if o['rates']) if any(o['rates'] for o in active) else None,
                       'lead': None if front is None else {'row': front['row'], 'size': front['size'], 'need': front['need'], 'loaded': min(front['loaded'], front['need']), 'connected': front['people'],
                                                           'speed': front['speed'] if len(front['rates']) == 3 else None, 'known': front['known']}})
                if dry and elapsed >= GOOD_FROM + 7 and (soonest is None or soonest > GOOD):
                    best, dry = dry[0], []
                big = next((o for o in active if o['row'] is strong and o is not best), None)
                if best and big and best['tts'] > AT_ONCE and elapsed < min(slow_from, big.get('known_at', 0) + fair):
                    continue      # the pack's speed is still climbing; the best one loads on meanwhile
                on_pace = lambda o: not seconds or o['speed'] * seconds >= o['size']      # it loads as fast as it plays
                well = first_pieces and best is not None and elapsed >= GOOD_FROM and best['speed'] >= WELL and on_pace(best) and best['tts'] < float('inf')
                if best and (well or best['tts'] <= AT_ONCE or (elapsed >= GOOD_FROM and best['tts'] <= GOOD) or (elapsed >= TAKE_BEST and best['tts'] < float('inf'))):
                    # Of those that start about as soon, the one that can best keep playing: speed against the file's size.
                    # None of them can keep up: the one nearest to it (the smaller file, as a rule), not merely the one that starts first.
                    near = [o for o in keeps if o['tts'] <= best['tts'] + ABOUT_AS_SOON] if best in keeps else [best]
                    if first_pieces and not any(on_pace(o) for o in keeps):
                        near = [o for o in keeps if o['tts'] < float('inf')] or near
                    best = max(near, key=lambda o: (o['speed'] > 0, o['speed'] / o['size'] if o['size'] else 0, o['people']))
                    # A version that cannot keep up with its own film does not win while the strong pack has people: the pack gets the line to itself (rounds 7 and 8).
                    lone = next((o for o in active if o['row'] is strong), None)
                    if first_pieces and lone is not None and best is not lone and lone.get('met') and not best['had'] and not on_pace(best):
                        if lone['need']:
                            best = lone
                        elif elapsed < TAKE_BEST:
                            continue      # its details are not there yet
                    winner = best['row']
                    mark('loads', hash=_ident(winner)[:8], pack=int(winner is strong), starts_in=int(min(best['tts'], 999)), adds_open=sum(1 for o in active if o['adding'] is not None and o['adding'].is_alive()))
                    return winner, tried, True
                if elapsed >= TAKE_BEST:
                    break
                if soonest is not None and not widened and elapsed >= WIDEN_AT and soonest > WIDEN_OVER:
                    widened = True
                    if not add(room):
                        return None, tried, False
            tried.extend(one['row'] for one in active)
            for one in active:
                lost(one['row'], 'late' if one['moved'] else 'silent' if one.get('met') else 'nopeers')
            for one in list(active):
                take_out(one)
            settle()
            clear()      # nothing loaded, so there is no picture to wait for: the engine has room again before the next ones
        return None, tried, True
    finally:
        for one in list(active):
            if one['row'] is not winner:
                take_out(one)
        if winner is None and not (cancel and cancel()):
            settle()          # nothing is waiting to play: each one is dealt with before the engine is rested. After Stop nothing waits: the engine is shut already
