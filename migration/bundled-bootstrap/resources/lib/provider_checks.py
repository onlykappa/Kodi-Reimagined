"""One manual health check plus bounded address recovery; the page owns its queue."""
import source_contract as contract
import stream_providers as providers
from reimagined_words import t

RECOVERABLE = (contract.OFFLINE, contract.TIMEOUT, contract.EXPIRED, contract.UNSUPPORTED)


def log(key, phase, state=''):
    # No addresses, titles, configuration, exception text or account values.
    try:
        import xbmc
        xbmc.log('Kodi provider check: site=%s phase=%s state=%s' % (key, phase, state), xbmc.LOGINFO)
    except ImportError:
        pass


def done(profile, key, record, how):
    """What a repair did is kept with the check it led to (provider_results.HOWS)."""
    record['repair'] = how
    data = providers.load(profile)
    if data.get(key, {}).get('at') and data[key]['at'] == record.get('at'):
        data[key]['repair'] = how
        providers.save(profile, data)
    return record


def check(profile, key, adapter, fetch, cancel=lambda: False, repair=False, say=log):
    """Called sequentially by Check/Check all/Repair, always behind the torrent gate.

    Empty results are not a broken address. Refusals, accounts and server waits
    never trigger discovery. No candidate, or Stop, keeps the current route.
    """
    import provider_addresses
    old = providers.load(profile).get(key, {})
    if key not in providers.NAMES:
        return old, ''
    if cancel():
        say(key, 'stopped')
        return old, ''
    if key in providers.off_keys(profile):
        say(key, 'off')
        return old, t('It is off, so it was not checked.')
    if providers.asked_until(profile, key, old):
        say(key, 'waiting')
        return old, t('The site asked us to wait. Its address was kept.')
    say(key, 'health-start')
    if repair:
        _until, record = providers.repair(profile, key, adapter, fetch, cancel=cancel)
    else:
        record = providers.run_check(profile, key, adapter, fetch, cancel=cancel)
    if cancel():
        say(key, 'stopped')
        return record, ''
    say(key, 'health-result', record.get('state', ''))
    if record.get('state') == 'working':
        used = provider_addresses.current(key, profile)
        if used:
            provider_addresses.settle(key, profile, used)
    if record.get('check_version') == 2 and not repair:
        # The bounded health check owns its four requests / twenty seconds.
        # Address discovery is an explicit Repair operation, never hidden work
        # appended after an otherwise finished check or a refusal.
        return record, ''
    silent = record.get('state') == 'failed' and record.get('kind') in RECOVERABLE
    sent_on = record.get('state') == 'working' and bool((record.get('evidence') or {}).get('moved'))      # it works because the old address still sends us on: keep the new one while that lasts
    if (not (silent or sent_on or record.get('verdict') == 'changed') or record.get('verdict') == 'refuses'      # never after a refusal, a wait or an account question
            or providers.asked_until(profile, key, record)):
        return done(profile, key, record, 'again') if repair and record else record, ''
    say(key, 'address-start')
    try:
        result = provider_addresses.repair(profile, key, adapter, cancel=cancel)
    except Exception as error:
        outcome = contract.classify(error)
        say(key, 'address-stopped' if outcome == contract.CANCELED else 'address-failed', outcome)
        return record, '' if outcome == contract.CANCELED or sent_on else t('No verified new address found. The current address is kept.')
    say(key, 'address-result', result.get('status', ''))       # one word: known-working, new-address-found, not-found, waiting, offline, off
    if cancel():
        say(key, 'stopped')
        return record, ''
    if not result.get('applied'):
        say(key, 'address-kept')
        if sent_on:
            return record, ''
        done(profile, key, record, {'not-found': 'none', 'offline': 'offline', 'known-working': 'own'}.get(result.get('status'), 'again'))
        words = {'not-found': t('No new address was found. The current address is kept.'),
                 'offline': t('The address search could not run: the VPN or the connection is not ready.'),
                 'waiting': t('The site asked us to wait. Its address was kept.'),
                 'off': t('It is off, so it was not checked.')}
        return record, words.get(result.get('status'), t('The current address is kept. No replacement was applied.'))
    say(key, 'address-applied')
    record = providers.run_check(profile, key, adapter, fetch, cancel=cancel)
    if cancel():
        say(key, 'stopped')
        return record, ''
    say(key, 'recheck-result', record.get('state', ''))
    own = result.get('status') == 'known-working'
    done(profile, key, record, 'own' if own else 'back' if result.get('evidence') == 'proven' else 'moved')
    if own:
        return record, t('Its own address answers again, so Kodi uses that one.')
    note = t('A new address was saved. The provider answers.') if record.get('state') == 'working' else t('A new address was saved. The recheck still needs a look.')
    return record, note
