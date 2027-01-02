"""A site that failed twice in a row, in two separate checks, is repaired quietly (repair system part 4, 1.4). Python 3.8, no Kodi.

The caller (the Windows service's provider_autocheck loop) holds the rules of when: one at a time, only while Home is left alone, never while something plays,
searches or downloads. Here is what: every saved check is counted once; after one failure the site is checked once more, an hour later at the soonest; after two
failures in a row it is repaired. Only failures another address can help with count (no answer while others answered, or a changed page): never a refusal, a
"wait", or a silent internet. At most one quiet check and one quiet repair per site and day. An off provider is left alone. A small file in the app's data folder
remembers it: provider keys, numbers and times. `profile` is the Kodi profile folder, `folder` the app's data folder inside it."""
import json
import os
import time

import check_verdict
import hosted_providers as hp
import own_providers as op
import provider_repair
import provider_results
import stream_providers as sp
import title_log

FILE = 'provider-selfrepair.json'
CONFIRM = 3600          # seconds between a failed check and the quiet second one
EVERY = 86400           # seconds between two quiet checks, and between two quiet repairs, of one site


def adapters():
    """The P2P and debrid sites another address can be looked for."""
    import independent_sites
    return {a.name: a for a in independent_sites.SIMPLE + (independent_sites.Leet(),)}


def sports_extractors():
    import own_sources
    return {e.key: e for e in (cls() for cls in own_sources.EXTRACTORS) if e.key in own_sources.SITE_OF}


def sites():
    """[(section, key)] of the providers that have a way to be repaired."""
    return [('debrid', k) for k in sorted(adapters())] + [('hosted', k) for k in hp.KEYS if k not in ('archive', '111477')] + [('sports', k) for k in sorted(sports_extractors())]


def _load(folder):
    try:
        with open(os.path.join(folder, FILE), encoding='utf-8') as handle:
            data = json.loads(handle.read(131072))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: {n: v for n, v in row.items() if isinstance(v, (int, float))} for k, row in data.items() if isinstance(row, dict)}


def _save(folder, data):
    from file_lock import replace
    os.makedirs(folder, exist_ok=True)
    where = os.path.join(folder, FILE)
    with open(where + '.tmp', 'w', encoding='utf-8') as handle:
        json.dump(data, handle, separators=(',', ':'))
    replace(where + '.tmp', where)


def failing(record):
    """True: a failure another address may mend. False: it did not fail that way. None: not judged yet."""
    if record.get('hint') == title_log.HINT:       # it answers, and gives nothing where it gave many (part 6)
        return True
    if record.get('state') not in provider_results.TROUBLE:
        return False
    verdict = record.get('verdict')
    if verdict == check_verdict.NO_ANSWER:
        return None if 'alone' not in record else not record['alone']
    return verdict == check_verdict.CHANGED


def observe(profile, data, asked):
    """Count each saved check once, into `data`. True when something was new."""
    changed = False
    for section, key in asked:
        record = provider_results.stored(profile, section, key)
        at = None if record.get('starter') else record.get('at')      # a result that came with the build is not a failure here
        row = data.setdefault('%s:%s' % (section, key), {})
        if not at or at == row.get('seen'):
            continue
        bad = failing(record)
        if bad is None:
            continue
        row['seen'], row['fails'] = at, row.get('fails', 0) + 1 if bad else 0
        changed = True
    return changed


def usable(profile, section, key, now):
    """Not switched off, and not asked to wait."""
    record = provider_results.stored(profile, section, key)
    if record.get('off') or (section == 'debrid' and sp.is_off(record, key)):
        return False
    if section == 'debrid':
        return not sp.asked_until(str(profile), key, record, now)
    return not (section == 'hosted' and hp.waiting(record, now))


def due(profile, data, asked, now):
    """[(what, section, key)] of the quiet actions that are due, repairs before second checks."""
    out = []
    for want in ('repair', 'check'):
        for section, key in asked:
            row = data.get('%s:%s' % (section, key), {})
            fails = row.get('fails', 0)
            if want == 'repair':
                ready = fails >= 2 and now - row.get('repaired', 0) >= EVERY
            else:
                ready = fails == 1 and now - row.get('seen', 0) >= CONFIRM and now - row.get('checked', 0) >= EVERY
            if ready and usable(profile, section, key, now):
                out.append((want, section, key))
    return out


def act(profile, what, section, key, stop=lambda: False):
    """One check or repair, the same as the page's. `stop()` -> true when it has to end now; what was saved then stays. -> False when nothing could be sent."""
    folder = provider_results.folder_of(profile)
    repair = what == 'repair'
    if repair:      # new reader rules may be what the site needs (reader_rules.py; off until it has an address and a key)
        import reader_rules
        reader_rules.tick(folder, str(profile), every=3600)
    if section == 'debrid':
        import independent_search
        import provider_checks
        import torrent_gate
        if not torrent_gate.may_search(folder):      # the VPN rule as ever
            return False
        provider_checks.check(str(profile), key, adapters()[key], independent_search.default_fetch, cancel=stop, repair=repair)
    elif section == 'hosted':
        why, _record = (provider_repair.free_files if repair else hp.check)(folder, key, stop=stop)
        if why:
            return False
    else:
        import own_sources
        own_sources.resolver()
        fetch = lambda url, headers=None: own_sources.real_fetch(url, headers, own_sources.STEP)  # noqa: E731
        (provider_repair.sports if repair else provider_repair.check_sports)(str(profile), key, sports_extractors()[key], fetch, stop=stop)
    return True


def step(profile, quiet, log, now=None, do=act):
    """One look: at most one action that sends something. `quiet()` -> may something be sent now, and may it go on? -> the (what, section, key) done, else None."""
    now = time.time() if now is None else now
    folder = provider_results.folder_of(profile)
    asked, data = sites(), _load(folder)
    if observe(profile, data, asked):
        _save(folder, data)
    for what, section, key in due(profile, data, asked, now):
        if not quiet():                             # also: somebody pressed Play while the one before could not be sent
            return None
        stamp = 'repaired' if what == 'repair' else 'checked'
        row = data['%s:%s' % (section, key)]
        before = provider_results.stored(profile, section, key)
        had, row[stamp] = row.get(stamp), now
        _save(folder, data)                         # first: a crash in the middle does not ask again
        if not do(profile, what, section, key, stop=lambda: not quiet()):     # nothing was sent: not counted, and the next one has its turn
            row.pop(stamp) if had is None else row.update({stamp: had})
            _save(folder, data)
            continue
        provider_results.conclude(str(profile), [(section, key)], log=lambda k, r: log(check_verdict.line(k, r)))
        provider_results.finish(str(profile), {(section, key): before}, [(section, key)], 'repair' if what == 'repair' else 'check', now=now, run=False)
        if observe(profile, data, [(section, key)]):
            _save(folder, data)
        log('Kodi providers: %s %s by itself: %s' % (key, 'repaired' if what == 'repair' else 'checked again',
                                                     provider_results.stored(profile, section, key).get('state') or 'no result'))
        return what, section, key
    return None
