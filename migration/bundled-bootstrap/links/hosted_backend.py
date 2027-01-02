"""Hosted-source facts and actions for a future board; no Kodi window code."""
import math
import time

from reimagined_words import t

REASONS = {'working': 'Working', 'file-host-refused': 'File host refused',
           'no-test-title': 'Nothing for the test title', 'timeout': 'Did not answer in time',
           'unsupported': 'Answer could not be read', 'account-required': 'Asks for a sign-in',
           'resting': 'Resting', 'off': 'Off', 'not-checked': 'Not checked', 'checking': 'Checking',
           'no-answer': 'No answer'}


def current_address(profile, key):
    import hosted_providers as providers
    import hosted_service_address
    if key == 'sootio' or key in providers.EXTRA_HTTP:
        return hosted_service_address.base(profile)
    if key == '4khdhub':
        import hosted_sources
        return hosted_sources.site_base(hosted_sources.default_fetch)
    if key == 'archive':
        return 'https://archive.org'
    if key == '111477':
        from urllib.parse import urlsplit
        import stremio_111477
        value = urlsplit(stremio_111477.ENDPOINT[0])
        return value.scheme + '://' + value.netloc
    return ''


def facts(key, record, profile=None, now=None, checking=False):
    import hosted_providers as providers
    now = time.time() if now is None else now
    own_enabled = key not in providers.off_keys(profile)
    effective = providers.is_on(key, profile)
    until = providers.rest_until(profile, key, record, now)
    rest = min(86400, max(0, int(math.ceil(until - now)))) if until else 0
    state = record.get('state', 'unchecked') if record.get('at') else 'unchecked'
    kind = str(record.get('kind', '')).lower()
    evidence = record.get('evidence') if isinstance(record.get('evidence'), dict) else {}
    http = record.get('http', evidence.get('http', 0))
    if not effective:
        reason = 'off'
    elif rest:
        reason = 'resting'
    elif checking or state == 'checking':
        reason = 'checking'
    elif not record.get('at'):
        reason = 'not-checked'
    elif state == 'working':
        reason = 'working'
    elif kind == 'account-required':
        reason = 'account-required'
    elif record.get('verdict') in ('refuses', 'blocked') or state == 'blocked' or http in (403, 429):
        reason = 'file-host-refused'
    elif kind in ('time-limit', 'timeout', 'no-answer'):
        reason = 'timeout'
    elif record.get('verdict') == 'no-answer':
        reason = 'no-answer'
    elif kind in ('unsupported', 'layout', 'site-changed') or record.get('verdict') == 'changed':
        reason = 'unsupported'
    else:
        reason = 'no-test-title'
    dual = key in ('4khdhub', 'archive', '111477')
    return {'own_enabled': own_enabled, 'effective_enabled': effective,
            'asked': effective and not rest and not providers.not_asked_because(key, profile),
            'reason_code': reason, 'reason': t(REASONS[reason]), 'rest_seconds': rest, 'rest_until': min(until, now + 86400) if rest else 0, 'used_up': providers.day_used_up(key, until),
            'rest_text': t('%d seconds remaining') % rest if rest else '',
            'two_ways': dual, 'routes': ['native', 'sootio'] if dual else ['sootio'],
            'last_check': {'test_type': record.get('type', ''), 'title': record.get('title', ''),
                           'files_found': record.get('found', 0), 'seconds_to_first_file': record.get('first', 0),
                           'checked_at': record.get('at', 0)}}


def get_state(profile=None, now=None, checking=()):
    import hosted_providers as providers
    import hosted_service_address
    now = time.time() if now is None else now
    rows = providers.rows(profile, now)
    counts = {'working': 0, 'need_a_look': 0, 'not_checked': 0, 'off': 0,
              'sources': len(providers.EXTRA_HTTP)}
    for row in rows:
        row.update(facts(row['key'], row['record'], profile, now, row['key'] in checking))
        if not row['effective_enabled']:
            row['state'] = 'off'
        elif row['rest_seconds']:
            row['state'] = 'resting'
        elif row['reason_code'] == 'checking':
            row['state'] = 'checking'
        if not row['effective_enabled']:
            bucket = 'off'
        elif row['rest_seconds'] or row['reason_code'] in ('not-checked', 'checking'):
            bucket = 'not_checked'
        elif row['record'].get('state') == 'working':
            bucket = 'working'
        else:
            bucket = 'need_a_look'
        counts[bucket] += 1
    return {'rows': rows, 'counts': counts, 'sootio_address': hosted_service_address.base(profile)}


def repair(profile, key, fetch=None, now=None, stop=None):
    import hosted_providers as providers
    import hosted_service_address
    previous = current_address(profile, key)
    old = providers.load(profile).get(key, {})
    resting = providers.rest_until(profile, key, old, now)
    if resting or providers.not_asked_because(key, profile):
        return {'outcome': 'failed', 'message': t('Repair failed'), 'record': old,
                'address': previous, 'stopped': bool(stop and stop()),
                'reason': t('Resting') if resting else t('Off')}
    why, record = providers.repair(profile, key, fetch=fetch, now=now, stop=stop)
    outcome = record.get('repair_outcome', 'failed')
    if providers.waiting(record, now) and record.get('repair_at') == old.get('repair_at'):
        outcome = 'failed'
        why = t('Resting')
    stopped = bool(stop and stop())
    if stopped or why:
        outcome = 'failed'
    words = {'repaired': 'Repaired', 'not-trusted': 'Not trusted', 'failed': 'Repair failed'}
    return {'outcome': outcome, 'message': t(words[outcome]), 'record': record,
            'address': current_address(profile, key), 'previous_address': previous,
            'address_changed': previous != current_address(profile, key),
            'stopped': stopped, 'reason': why}
