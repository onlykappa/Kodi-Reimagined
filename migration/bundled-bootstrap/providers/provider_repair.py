"""Repair for the sports sites and 4KHDHub: check again, and when the address is the trouble look for another one (1.4). Python 3.8, no Kodi.

The P2P and debrid sites have their own way (provider_checks.check, provider_addresses.repair). Here the finders these sites already use for normal work are asked to
look again (own_domains.py), and what they find is used only after a real check through our own reader. A refusal, a wait or a stop never starts a search.
`profile` is the Kodi profile folder, `folder` the app's data folder inside it."""
import check_verdict
import own_domains
import own_providers as op
import own_sources
import proven_addresses

from provider_results import folder_of

ADDRESS = (check_verdict.NO_ANSWER, check_verdict.CHANGED)      # the verdicts another address can help with


def look_again(domains, site):
    """The address that serves `site` now, asked afresh -> (host, what to call when it does not prove itself)."""
    before = domains.state['good'].get(site)
    found = domains.resolve(site, force=True)

    def undo():
        with domains.lock:
            domains.state['good'].pop(site, None)
            if before:
                domains.state['good'][site] = before
            if found:
                domains.state['bad'][found] = domains.clock()
            domains.save()
    return found, undo


def was_proven(folder, key, host):
    return host in [h for h, _ in proven_addresses.known(folder, key)]


def note_sports(profile, key, extractor, record):
    """Keep the address of a sports site whose check showed that our reader works there."""
    site = own_sources.SITE_OF.get(key, '')
    if site and proven_sports(record):
        proven_addresses.note(folder_of(profile), 'sports:' + site, own_domains.host_of(extractor.BASE))


def proven_sports(record):
    """A check that shows our reader works on this address: it named games. What is on now does not matter."""
    return record.get('listed', 0) > 0 and record.get('verdict') not in ADDRESS + (check_verdict.REFUSES,)


def sports(profile, key, extractor, fetch, stop=None, checking=op.check):
    """-> the stored record."""
    stop = stop or (lambda: False)
    data = op.load(profile)
    old = data.get(key, {})
    off = bool(old.get('off'))
    data[key] = {'off': off}                 # the stale result goes, the switch stays
    op.save(profile, data)
    domains, site = own_sources.resolver(), own_sources.SITE_OF.get(key, '')
    record = checking(extractor, fetch, stop=stop)
    how = 'again'
    if site and record.get('verdict') in ADDRESS and record.get('kind') != 'canceled' and not stop():
        used = own_domains.host_of(extractor.BASE)
        host, undo = look_again(domains, site)
        how = 'none'
        if host and host != used and not stop():
            second = checking(extractor, fetch, stop=stop)
            if proven_sports(second):
                record, how = second, 'back' if was_proven(folder_of(profile), 'sports:' + site, host) else 'moved'
            else:
                undo()
    if record.get('kind') == 'canceled':
        record = old
    else:
        record['repair'] = how
        note_sports(profile, key, extractor, record)
    record['off'] = off
    data = op.load(profile)
    data[key] = record
    op.save(profile, data)
    return record


def free_files(folder, key, stop=None, fetch=None):
    """Repair of a free file site. -> (why nothing was sent or '', record)"""
    import hosted_providers as hp
    import hosted_sources as hs
    stop = stop or (lambda: False)
    why, record = hp.repair(folder, key, fetch=fetch, stop=stop)
    if why or stop() or not record.get('at'):
        return why, record
    how = 'again'
    if key == '4khdhub' and record.get('verdict') in ADDRESS:       # the only one that has other addresses
        inner = fetch or hs.default_fetch
        used, how = hs.site_base(inner), 'none'
        host, undo = look_again(hs._domains['d'], '4khdhub') if hs._domains else ('', None)
        before = was_proven(folder, 'free:4khdhub', host)
        if host and 'https://' + host != used and not stop():
            _why, second = hp.check(folder, key, fetch=fetch, stop=stop)
            if second.get('state') == 'working':
                record, how = second, 'back' if before else 'moved'
            else:
                undo()
                if second.get('at') != record.get('at') or second != record:
                    hp._update(folder, key, lambda current: dict(dict(current, **record),
                        off=current.get('off', False), until=max(current.get('until') or 0, record.get('until') or 0)))
    hp._update(folder, key, lambda current: dict(current, repair=how)
               if current.get('at') == record.get('at') else current)
    record = hp.load(folder).get(key, record)
    return '', record


def check_sports(profile, key, extractor, fetch, stop=None):
    record = op.check(extractor, fetch, stop=stop)
    if record.get('kind') == 'canceled':
        return
    note_sports(profile, key, extractor, record)
    data = op.load(profile)
    record['off'] = bool(data.get(key, {}).get('off'))
    data[key] = record
    op.save(profile, data)
