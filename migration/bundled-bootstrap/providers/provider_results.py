"""The saved provider checks of all sections in one place, for whoever judges a check: the Providers pages and the background check. Python 3.8, no Kodi.

`profile` is the Kodi profile folder (userdata). A silent site is only called down when another provider answered (check_verdict.settle); a check of one site looks
at what the others answered in the last RECENT_ANSWER seconds, because one silent site cannot tell by itself whether the internet is there."""
import os
import time

import check_verdict

SECTIONS = ('debrid', 'hosted', 'sports')
RECENT_ANSWER = 120       # comparison controls must have just worked, not fifteen minutes ago


def hosted_state(profile, now=None, checking=()):
    """Board-independent hosted facts; profile is Kodi userdata, not addon_data."""
    import hosted_providers
    return hosted_providers.state(folder_of(profile), now=now, checking=checking)


def repair_hosted(profile, key, fetch=None, now=None, stop=None):
    import hosted_providers
    return hosted_providers.repair_result(folder_of(profile), key, fetch=fetch, now=now, stop=stop)


def folder_of(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')


def store(profile, section):
    """(load, save) of one section's saved checks."""
    import hosted_providers as hp
    import own_providers as op
    import stream_providers as sp
    module, where = {'debrid': (sp, profile), 'hosted': (hp, folder_of(profile)), 'sports': (op, profile)}[section]
    return (lambda: module.load(where)), (lambda data: module.save(where, data))


def stored(profile, section, key):
    return store(profile, section)[0]().get(key) or {}


def heard_lately(profile, asked, now=None):
    """The other sites' saved checks of the last RECENT_ANSWER seconds."""
    now, out = time.time() if now is None else now, {}
    for section in SECTIONS:
        for key, record in store(profile, section)[0]().items():
            if (section, key) not in asked and not record.get('starter') and 0 <= now - (record.get('at') or 0) <= RECENT_ANSWER:
                out[(section, key)] = dict(record)
    return out


def conclude(profile, asked, log=check_verdict.log):
    """The end of a run of [(section, key)]: each silent site is told apart from a silent internet, and each provider gets its one log line."""
    records = {(s, k): stored(profile, s, k) for s, k in asked}
    check_verdict.settle({**heard_lately(profile, records), **records} if len(records) == 1 else records)
    for (section, key), record in records.items():
        if record.get('verdict') == check_verdict.NO_ANSWER:
            load, save = store(profile, section)
            data = load()
            data[key] = record
            save(data)
        if record:
            log(key, record)
    return records


# ---- what a run came to -------------------------------------------------------------------------------------------------------------------------------------------
RUNS = 'provider-repairs.json'
KEEP_REPAIRS = 5                 # per provider, the newest first
TROUBLE = ('broken', 'blocked', 'failed')
# fixed: it had trouble and works now. works: it worked already, or was never checked. down: silent while others answered. internet: silent, and nobody else was heard.
# refuses, changed: the verdicts. look: everything else that did not work.
OUTCOMES = ('fixed', 'works', 'down', 'internet', 'refuses', 'changed', 'look')
HOWS = ('again', 'moved', 'back', 'own', 'none', 'offline')      # what a repair did: checked again, a new address, a proven one, its own one again, no address found, could not look


def outcome(before, after):
    """The one word for a provider, from its saved check before the run and the one after."""
    if after.get('state') not in TROUBLE + ('vpn', 'resting'):
        return 'fixed' if before.get('state') in TROUBLE + ('vpn', 'resting') else 'works'
    verdict = after.get('verdict')
    if verdict == check_verdict.NO_ANSWER:
        return 'internet' if after.get('alone', True) else 'down'
    if verdict == check_verdict.REFUSES or after.get('state') in ('blocked', 'vpn', 'resting'):
        return 'refuses'
    return 'changed' if verdict == check_verdict.CHANGED else 'look'


def _read(profile):
    import json
    try:
        with open(os.path.join(folder_of(profile), RUNS), encoding='utf-8') as handle:
            data = json.loads(handle.read(262144))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    last = data.get('last') if isinstance(data.get('last'), dict) else {}
    done = last.get('done') if isinstance(last.get('done'), dict) else {}
    log = data.get('log') if isinstance(data.get('log'), dict) else {}
    return {'last': dict(last, done={k: v for k, v in done.items() if v in OUTCOMES}),
            'own': {k: r for k, r in (data.get('own') if isinstance(data.get('own'), dict) else {}).items()
                    if isinstance(r, list) and len(r) == 2 and isinstance(r[0], (int, float)) and r[1] in OUTCOMES},
            'log': {k: [r for r in rows if isinstance(r, list) and len(r) == 3 and r[1] in HOWS and r[2] in OUTCOMES][:KEEP_REPAIRS] for k, rows in log.items() if isinstance(rows, list)}}


def finish(profile, before, asked, kind='check', now=None, run=True):
    """Write down what a run came to. `before`: {(section, key): the saved check it began with}. A provider nothing was sent to is not in it.
    run=False (the quiet repair): only each provider's own history, the line of the last Repair or Check all stays. -> {(section, key): outcome}"""
    import json
    from file_lock import exclusive, replace
    now, out, hows = int(time.time() if now is None else now), {}, {}
    for section, key in asked:
        after, old = stored(profile, section, key), before.get((section, key)) or {}
        if after.get('at') and after != old:
            out[(section, key)] = outcome(old, after)
            if after.get('repair') in HOWS:
                hows[(section, key)] = after['repair']
    if not out:
        return out
    target = os.path.join(folder_of(profile), RUNS)
    try:
        os.makedirs(folder_of(profile), exist_ok=True)
        with exclusive(target + '.lock'):
            data = _read(profile)
            if run:
                data['last'] = {'at': now, 'kind': kind, 'done': {'%s:%s' % k: v for k, v in out.items()}}
            elif kind == 'repair':      # Kodi's own repair: kept apart, so a later Check all does not take it away
                data['own'] = dict(_own(data, now), **{'%s:%s' % k: [now, v] for k, v in out.items()})
            for k, how in hows.items():
                name = '%s:%s' % k
                data['log'][name] = ([[now, how, out[k]]] + data['log'].get(name, []))[:KEEP_REPAIRS]
            with open(target + '.tmp', 'w', encoding='utf-8') as handle:
                json.dump(data, handle, separators=(',', ':'))
            replace(target + '.tmp', target)
    except OSError:
        pass
    return out


def last_run(profile, section=''):
    """{'at', 'kind', 'counts': {outcome: number}} of the last run, all of it or one section; {} when there is none."""
    last = _read(profile)['last']
    done = [v for k, v in last['done'].items() if not section or k.startswith(section + ':')]
    return {'at': last.get('at') or 0, 'kind': last.get('kind') or 'check', 'counts': {o: done.count(o) for o in OUTCOMES if o in done}} if done else {}


def done(profile, now=None):
    """{'section:key': outcome} behind "Last repair": the owner's Check all or Repair, or what Kodi's own repairs came to when those are newer."""
    now = time.time() if now is None else now
    data = _read(profile)
    own = _own(data, now)
    last = data['last']
    if own and max(at for at, _ in own.values()) > (last.get('at') or 0) if last.get('kind') == 'repair' else own:
        return {name: outcome_ for name, (_at, outcome_) in own.items()}
    return dict(last['done'])


def has_repair(profile, now=None):
    """True when there is something behind "Last repair": the owner's Repair, or one of Kodi's own of the last day."""
    data = _read(profile)
    return bool(_own(data, time.time() if now is None else now) or (data['last'].get('kind') == 'repair' and data['last'].get('done')))


def _own(data, now):
    """Kodi's own repairs of the last day."""
    return {name: row for name, row in data['own'].items() if now - row[0] < 86400}


def fixed_today(profile, now=None):
    """How many providers Kodi fixed on its own in the last day, whatever the owner has checked since."""
    now = time.time() if now is None else now
    return sum(1 for _at, result in _own(_read(profile), now).values() if result == 'fixed')


def repairs(profile, section, key):
    """[(when, what it did, what came out)] of one provider, the newest first."""
    return [tuple(row) for row in _read(profile)['log'].get('%s:%s' % (section, key), [])]
