"""RunScript(service.kodi.ios.bootstrap,providers_page[,<scraper key>]): Settings > Providers (IOSProviders.xml, IOSProvider.xml in settings_page.py). With no key: our own scrapers as rows (tile, name,
what they covered or found, status), the totals and Check all; with a key: that scraper (on/off, check it, the numbers of its last check). Every number comes from
own_providers: the scraper list is own_sources.EXTRACTORS, the results are the stored results of checks the owner started, and the switch is the one the Sports
search reads. A check runs only when asked. Built on IOSSkinList.xml (title / switch / button rows), the same page Skin Settings uses.
Mockup: docs/design/providers-mockups.html (the page here is the plain list version of it: no capsules yet, see docs/PROGRESS.md)."""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import device_words
import own_providers as op
import stream_providers as sp
from reimagined_words import day_month, t

BACK = (9, 10, 92, 110)
LIST = 9310
PAUSE = 1.5          # seconds between two sites in Check all
LABELS = {'working': 'Working', 'unmatched': 'No match', 'listing': 'Listing works', 'broken': 'No stream', 'blocked': 'Blocked', 'failed': 'Needs a look',
          'unchecked': 'Not checked', 'setup': 'Needs setup', 'off': 'Off', 'checking': 'Checking', 'waiting': 'Waiting'}


MONTH_NAMES = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')


def checked_when(record, now, short=False):
    """'5 min ago'; for a result that came with the build, that it was checked before release, with the date. `short`: the phone's narrow facts."""
    if record.get('starter'):
        year, month, day = (int(n) for n in str(record['starter']).split('-'))
        if short:
            return t('Before release, %s') % day_month(time.struct_time((year, month, day, 12, 0, 0, 0, 1, -1)))
        return t('Checked before release, on %s') % ('%d %s %d' % (day, t(MONTH_NAMES[month - 1]), year))
    return ago(record['at'], now)


def ago(then, now):
    """'Today, 4:12 PM' style words for the last check; the clock is the phone's."""
    if not then:
        return t('Never')
    when = time.localtime(then)
    import ends_at
    clock = ends_at.device_clock(when)
    if time.strftime('%Y%m%d', when) == time.strftime('%Y%m%d', time.localtime(now)):
        return t('Today, ') + clock
    day = day_month(when)
    return (time.strftime('%b %d', when).replace(' 0', ' ') if day.endswith(time.strftime(' %b', when)) else day) + ', ' + clock      # English keeps 'Mar 4'


def line_of(row, now):
    """The second line of a row: what the last check really found, or nothing to claim."""
    record, state = row['record'], row['check']
    if state == 'unchecked':
        return t('Not checked yet')
    if state in ('broken', 'blocked', 'failed') and verdict_line(record):
        return verdict_line(record)
    base = {'working': t('%d of %d gave a stream') % (record.get('playable', 0), record.get('tried', 0)),
            'listing': t('%d listed, none on now') % record.get('listed', 0),
            'broken': t('%d on now, no stream') % record.get('on', 0)}.get(state, '')
    return base or checked_when(record, now)       # the time is in the totals line and on the provider's own page: a long line here is cut off by the status


def summary(listed, now):
    tot = op.totals(listed)
    stamps = [r['record'].get('at') for r in listed if r['record'].get('at')]
    parts = [t('%d working') % tot['working'], t('%d need a look') % tot['attention'], t('%d not checked') % tot['unchecked']]
    if tot['listing']:
        parts.insert(1, t('%d listed only') % tot['listing'])
    if tot['off']:
        parts.append(t('%d off') % tot['off'])
    last = (t('Last check: %s.') % ago(max(stamps), now)) if stamps else t('Nothing has been checked yet.')
    return t('%d provider: %s. %s Checks run only when you tap Check.' if tot['all'] == 1 else '%d providers: %s. %s Checks run only when you tap Check.') % (tot['all'], ', '.join(parts), last)


TINTS = ('FF2F6FDE', 'FF8E55E0', 'FFC73B3B', 'FF1F8F5A', 'FFC27A1C', 'FF2A93A8', 'FF6E6E73', 'FFB0486B')
TONE = {'working': 'ok', 'unmatched': 'dim', 'listing': 'dim', 'broken': 'warn', 'blocked': 'warn', 'failed': 'warn', 'setup': 'warn', 'unchecked': 'dim', 'off': 'dim'}
SLOTS = 36      # 32 main providers and their three group headings
FACTS = 5


def initials(name):
    """Two letters for the tile: the capitals of the name (StreamsCenter -> SC), else its first two letters."""
    caps = ''.join(c for c in name if c.isupper())
    return (caps[:2] if len(caps) >= 2 else name[:2]).upper()


def tint_of(key):
    return TINTS[sum(ord(c) for c in key) % len(TINTS)]


def covers_of(record):
    """What the site was seen to list at the last check (the leagues its games named); '' before any check."""
    out = ''
    for league in record.get('leagues') or []:      # short names first come, as many as fit one line (a long one would be cut off)
        if len(league) <= 12 and not any(c.isdigit() or c == ':' for c in league) and len(out) + len(league) + 2 <= 24:
            out += (', ' if out else '') + league
    return out


def positions(count):
    return ['only'] if count == 1 else ['first'] + ['mid'] * (count - 2) + ['last']


# ---- film and TV providers: the approved board settings-22 (Sir, 2026-12-27) --------------------------------------------------------------------------------------
PROBLEMS = ('blocked', 'broken', 'failed', 'setup')
DOTS = {'ok': 'FF30D158', 'warn': 'FFFF9F0A', 'dim': 'FF8E8E93', 'busy': 'FF4FA8FF'}
CHIPS = 5


def clock_of(when):
    import ends_at
    return ends_at.device_clock(time.localtime(when))


def covers(key):
    return t(sp.COVERS.get(key, 'Films and shows'))


def results(n):
    return t('1 result') if n == 1 else t('%d results') % n


def files(record):
    """'26+ files for Heat': one check asks for one title, and reads at most so many of the site's rows before the filter ('+': there may be more)."""
    found = record.get('found', 0)
    title = record.get('test_title') or dict(sp.SAMPLES).get(record.get('sample'), {}).get('title')
    if not title:
        return results(found)
    if record.get('limited'):
        return t('%d+ files for %s') % (found, title)
    return t('1 file for %s') % title if found == 1 else t('%d files for %s') % (found, title)


def sites_seen(n):
    """How many site names a search service has shown so far (never its whole list)."""
    return t('1 site seen so far · open to browse') if n == 1 else t('%d sites seen so far · open to browse') % n


def waiting(row, now):
    """Until when the site asked us to wait, or 0."""
    until = row.get('wait') or 0
    return until if until > now else 0


def stream_state(row, now):
    if row['state'] == 'off':
        return 'off'
    return 'blocked' if waiting(row, now) else row['state']


def verdict_line(record):
    """A few words for a row; '' when the check gave no verdict."""
    import check_verdict
    if record.get('check_version') == 2 and record.get('result') in check_verdict.CHECK_RESULTS:
        return t(record['result'])
    verdict = record.get('verdict')
    if verdict == 'no-answer':
        return t('No answer: internet or VPN?') if record.get('alone', True) else t('Site did not answer')
    words = {'refuses': 'Site refuses us', 'changed': 'Site changed', 'empty': 'Nothing read from it', 'no-match': 'Works, test titles not there',
             'no-seeders': 'Works, no seeders', 'uncounted': 'Works, names no seeders', 'no-stream': 'Works, no game gave a stream'}
    return t(words[verdict]) if verdict in words else ''


def verdict_text(name, record):
    """What the verdict means and what one can do; '' when there is none."""
    if record.get('check_version') == 2:
        return t(record.get('reason') or record.get('recent_note') or '')
    verdict = record.get('verdict')
    if verdict == 'no-answer':
        if record.get('alone', True):
            return t('%s did not answer. There were not two recently working sites to compare it with. The cause is uncertain.') % name
        return t('%s did not answer, while other sites did. It may be down. Check again later, or turn it off.') % name
    words = {'refuses': '%s refuses us. This often happens when a VPN is on, or when a site limits how often it can be asked. Check again later, or turn it off.',
             'changed': '%s answered, but not in the form Kodi reads. The site has probably changed, and Kodi\u2019s reader needs work.',
             'empty': '%s answered, but Kodi could read nothing from the answer.',
             'no-match': '%s works, but did not have the test titles.',
             'no-seeders': '%s works and had the test titles, but nobody is sharing them right now.',
             'uncounted': '%s works and had the test title. It does not say how many people share a link, so Kodi uses one only when your debrid service already has it.',
             'no-stream': '%s listed games, but none of those tried gave a stream.'}
    return t(words[verdict]) % name if verdict in words else ''


RUN_WORDS = (('fixed', '1 fixed', '%d fixed'), ('down', '1 down', '%d down'), ('internet', '1 without an answer', '%d without an answer'), ('refuses', '1 refuses us', '%d refuse us'),
             ('changed', '1 changed', '%d changed'), ('look', '1 still needs a look', '%d still need a look'))


def run_line(run):
    """'2 fixed, 3 down, 1 refuses us' for the last run (provider_results.last_run); '' when there was none."""
    counts = (run or {}).get('counts') or {}
    parts = [t(one) if counts[key] == 1 else t(many) % counts[key] for key, one, many in RUN_WORDS if counts.get(key)]
    works = counts.get('works', 0)
    if works:
        parts.insert(1 if counts.get('fixed') else 0, t('1 works') if works == 1 else t('%d work') % works)
    return ', '.join(parts)


REPAIR_WORDS = {'again': 'Kodi checked it again.', 'moved': 'Kodi found its new address and uses it now.', 'back': 'Kodi went back to an address that worked before.',
                'own': 'Its own address answers again, so Kodi uses that one.', 'none': 'Kodi looked for another address and found none that works.',
                'offline': 'Kodi could not look for another address: the VPN or the connection was not ready.'}


def repair_text(record):
    """What the last repair of this provider did, one sentence; '' when the last check was not a repair."""
    return t(REPAIR_WORDS[record['repair']]) if record.get('repair') in REPAIR_WORDS else ''


def problem_line(row, now):
    """A few words for the row: what stood in the way. '' when nothing did."""
    rec, state = row['record'], stream_state(row, now)
    if waiting(row, now):
        return t(device_words.here('Asked this PC to wait until %s')) % clock_of(waiting(row, now))
    if state == 'failed' and rec.get('hint') == 'fewer':
        return t('Finds nothing where it found many')
    if state not in ('setup', 'off', 'unchecked', 'working') and verdict_line(rec):
        return verdict_line(rec)
    if state == 'blocked':
        return t(device_words.here('Refused this PC'))
    if state == 'setup':
        return t('Needs setup')
    if state == 'broken':
        return t('Nothing for the test film') if rec.get('sample') == 'movie' else t('Nothing for the test title')
    if state == 'failed':
        return t({'timeout': 'Did not answer in time', 'unsupported': 'Its answer could not be read', 'account-required': 'Asks for a sign-in'}.get(rec.get('kind'), 'Could not be reached'))
    return ''


def stream_line(row, now):
    rec, state = row['record'], stream_state(row, now)
    if state == 'off':
        return t('Not used for streaming')
    if state == 'unchecked':
        return t('Not checked yet')
    if state == 'working':
        if rec.get('check_version') == 2:
            return verdict_line(rec)
        parts = [covers(row['key']), files(rec)]
        if rec.get('first'):
            parts.append('%.1f s' % rec['first'])
        return ' \u00b7 '.join(parts)
    return problem_line(row, now)


def problem_text(row, now):
    """What happened, in plain words, and what one can do."""
    name, state = row['name'], stream_state(row, now)
    if waiting(row, now):
        return t(device_words.here('%s asked this PC to wait. It can be checked again at %s.')) % (name, clock_of(waiting(row, now)))
    if state == 'failed' and row['record'].get('hint') == 'fewer':
        return t('%s answers, but it used to find many files for a test title and now finds none. It may have changed. Check again later, or turn it off.') % name
    if state in ('broken', 'blocked', 'failed') and verdict_text(name, row['record']):
        return ' '.join(x for x in (verdict_text(name, row['record']), repair_text(row['record'])) if x)
    if state == 'setup':
        return t('%s needs your own configuration before it can be asked. Add it under Sites and addresses, or turn it off.') % name
    if state == 'blocked':
        return t(device_words.here('%s refused this PC. This often happens when a VPN is on, or when a site limits how often it can be asked. Try Check again, try Repair, or turn it off.')) % name
    if state == 'broken':
        tried = row['record'].get('tried') or 1
        if tried > 1:
            return t('It answered, but had nothing for any of the %d test titles. It may be down or changed. Check again, or turn it off.') % tried
        return t('It answered, but had nothing for the test title. It may be down or changed. Check again, or turn it off.')
    kind = row['record'].get('kind')
    if kind == 'time-limit':
        return t('The check ran out of time before it could try everything.')
    if kind == 'cut-short':
        return t('It answered at first, then a later try got no answer. Check again.')
    if kind == 'timeout':
        return t('%s did not answer in time. It may be busy or down. Try Check again, try Repair, or turn it off.') % name
    if kind == 'unsupported':
        return t('%s answered in a way Kodi could not read. The site may have changed. Try Check again later, or turn it off.') % name
    if kind == 'account-required':
        return t('%s asks for a sign-in, and Kodi has none for it. Turn it off.') % name
    return t('%s could not be reached. It may be down, or the internet connection is weak. Try Check again, try Repair, or turn it off.') % name


def ordered(rows, now, frozen=()):
    """Group by group, the ones that need a look first. While a check runs the order stays as it was when it began, so no row moves under the ring."""
    groups = []
    for r in rows:
        if r['group'] not in groups:
            groups.append(r['group'])
    if frozen:
        return sorted(rows, key=lambda r: frozen.index(r['key']) if r['key'] in frozen else len(frozen))
    return sorted(rows, key=lambda r: (groups.index(r['group']), stream_state(r, now) not in PROBLEMS))


def stream_list_properties(rows, now, state):
    """What the film and TV list shows beyond the shared properties: the numbers, who needs a look, the one line under them, and each row's dot and sources word."""
    states = [stream_state(r, now) for r in rows]
    on = [s for s in states if s != 'off']
    troubled = [r for r in rows if stream_state(r, now) in PROBLEMS]
    services = sum(1 for r in rows if r['key'] in sp.services())
    running, offline = bool(state['running']), bool(state.get('offline'))
    props = {'lead': '', 'n.total': str(len(rows)), 'n.sources': str(len(rows) - services), 'n.working': str(states.count('working')), 'n.attention': str(len(troubled)),
             'n.unchecked': str(states.count('unchecked')), 'n.off': str(states.count('off')), 'offline': '1' if offline else '',
             'sum.note': t('%d search services look through many more sites. Kodi cannot count those, so they are not in the sources number.') % services,
             'foot': t('Providers are checked only when you press Check. Nothing runs on its own.'), 'banner': '', 'banner.tone': '',
             'attn.lead': '', 'attn.more': ''}
    if troubled and not running:
        props['attn.lead'] = t('1 needs a look first:') if len(troubled) == 1 else t('%d need a look first:') % len(troubled)
        if len(troubled) > CHIPS:
            props['attn.more'] = t('and %d more') % (len(troubled) - CHIPS)
    for n in range(1, CHIPS + 1):
        r = troubled[n - 1] if n <= len(troubled) and not running else None
        props['attn.%d' % n] = '%s \u00b7 %s' % (r['name'], t(LABELS.get(stream_state(r, now), 'Needs a look'))) if r else ''
    if not running:
        if offline:
            props['banner'], props['banner.tone'] = t('No internet. Nothing can be checked now. The results below are from the last check.'), 'dim'
        elif on and all(s in ('unchecked', 'setup') for s in on):      # one that needs setup is not a check
            props['banner'], props['banner.tone'] = t('Nothing has been checked yet. Press Check all to see which providers work. It checks one at a time.'), 'dim'
        elif on and all(s == 'working' for s in on):
            off = len(states) - len(on)
            props['banner'] = t('All %d providers that are on are working. %d are turned off.') % (len(on), off) if off else t('All %d providers are working.') % len(on)
            props['banner.tone'] = 'ok'
    return props


def stream_row_properties(row, now, checking):
    state = stream_state(row, now)
    tone = 'dim' if checking else TONE.get(state, 'warn')
    service = row['key'] in sp.services()
    return {'sub': stream_line(row, now), 'status': t('Checking') if checking else t(LABELS.get(state, 'Needs a look')), 'tone': tone,
            'dot': DOTS['busy' if checking else tone], 'busy': '1' if checking else '', 'src': t('Many sites') if service else t('1 source')}


def slots_of(rows, tab):
    """[(heading, None) | (None, row)] in page order: streaming rows come under their group heading, sports rows are one list."""
    if tab != 'streaming':
        return [(None, r) for r in rows]
    out, seen = [], None
    for r in rows:
        if r['group'] != seen:
            seen = r['group']
            out.append((seen.upper(), None))
        out.append((None, r))
    return out


def list_properties(rows, now, state, tab='sports'):
    """Window properties for IOSProviders.xml: only what is known."""
    streaming = tab == 'streaming'
    if streaming:
        rows = ordered(rows, now, state.get('order') or ())
    tot = (sp if streaming else op).totals(rows)
    stamps = [r['record'].get('at') for r in rows if r['record'].get('at')]
    foot = (t('Last full check: %s. ') % ago(max(stamps), now).lower() if stamps else t('Nothing has been checked yet. ')) + t('Providers are checked only when you tap Check. Nothing runs on its own.')
    if tot['off']:
        foot = t('%d turned off. ') % tot['off'] + foot
    props = {'tab': tab, 'list.title': t('FOR MOVIES AND TV') if streaming else t('BUILT IN'),
             'lead': t('Where Kodi looks for streams and downloads.') if streaming else t('Where Kodi looks for live sports.'), 'n.total': str(tot['all']), 'n.working': str(tot['working']), 'n.attention': str(tot['attention']),
             'n.unchecked': str(tot['unchecked'] + tot['listing']), 'foot': foot, 'count': str(len(rows)),
             'running': '1' if state['running'] else '', 'run.title': '', 'run.note': '', 'run.bar': ''}
    doing = state['doing']
    if state['running']:
        props['run.title'] = t('Checking %d of %d') % (doing.get('n', 1), doing.get('of', 1)) if doing else t('Checking')
        if streaming and doing.get('key'):
            props['run.title'] += '  ' + sp.name_of(doing['key'])
        props['run.note'] = t('One at a time, with a short pause between sites, so none of them is hammered. You can leave this page; the check carries on.')
        props['run.bar'] = str(max(1, min(10, int(round(10.0 * doing.get('n', 1) / max(1, doing.get('of', 1)))))))
    slots = slots_of(rows, tab)
    shapes, run = {}, []
    for i, (head, r) in enumerate(slots + [(1, None)]):         # a heading (or the end) closes the run of rows before it
        if r is not None:
            run.append(i)
            continue
        for j, pos in zip(run, positions(len(run)) if run else []):
            shapes[j] = pos
        run = []
    for n in range(1, SLOTS + 1):
        head, r = slots[n - 1] if n <= len(slots) else (None, None)
        k = 'prov.%d.' % n
        props[k + 'head'] = t(head.title()).upper() if head and t(head.title()) != head.title() else head or ''
        props[k + 'hint'] = ''
        if streaming and head:
            names = [x for x in rows if x['group'].upper() == head]
            props[k + 'head'] = '%s \u00b7 %d' % (t(names[0]['group']).upper(), len(names))
            props[k + 'hint'] = t('each looks through many sites') if names[0]['key'] in sp.services() else t('each is one source')
        if r is None:
            for name in ('name', 'sub', 'initial', 'tint', 'status', 'tone', 'pos', 'dot', 'busy', 'src'):
                props[k + name] = ''
            continue
        checking = doing.get('key') == r['key']
        if streaming:
            sub = stream_line(r, now)
        else:
            covers = covers_of(r['record']) if r['state'] in ('working', 'listing') else ''
            sub = t('Kodi does not ask it') if r['state'] == 'off' else (covers or line_of(r, now))
        props.update({k + 'name': r['name'], k + 'initial': initials(r['name']), k + 'tint': tint_of(r['key']), k + 'pos': shapes[n - 1], k + 'sub': sub,
                      k + 'status': t('Checking') if checking else t(LABELS.get(r['state'], 'Needs a look')), k + 'tone': 'dim' if checking else TONE.get(r['state'], 'warn'),
                      k + 'dot': '', k + 'busy': '', k + 'src': ''})
        if streaming:
            props.update({k + name: value for name, value in stream_row_properties(r, now, checking).items()})
    if streaming:
        props.update(stream_list_properties(rows, now, state))
    return props


def stream_detail_properties(row, now, state, key):
    """A film and TV provider's own page: what happened, its sources, the last check. The switch decides whether streaming asks it."""
    rec, current = row['record'], stream_state(row, now)
    busy = state['running'] in (key, 'all')
    service, problem = row['key'] in sp.services(), current in PROBLEMS
    tone = TONE.get(current, 'warn')
    props = {'name': row['name'], 'initial': initials(row['name']), 'tint': tint_of(row['key']), 'head.status': t('Checking') if busy else t(LABELS.get(current, 'Needs a look')),
             'head.tone': 'dim' if busy else tone, 'head.dot': DOTS['busy' if busy else tone], 'covers': covers(row['key']), 'on': '' if row['off'] else '1',
             'switch.label': t('Use for streaming'), 'busy': '1' if busy else '', 'offline': '1' if state.get('offline') else '',
             'when': checked_when(rec, now).upper() if rec.get('at') else '', 'note': ''}
    what = ('', '', '')
    event = row.get('recovery') or {}
    if problem:
        what = (t('What happened'), problem_text(row, now), 'warn')
    elif current == 'unchecked':
        what = (t('Not checked yet'), t('A check asks it for one well-known title, like a browser would, and stops. Nothing runs on its own.'), 'info')
    elif service:
        what = (t('Searches many sites'), t('Reported sites appear below when available. The list may be incomplete. Results count matching releases, not sites.'), 'info')
    if rec.get('check_version') == 2 and current not in ('off', 'unchecked'):
        what = (verdict_line(rec), verdict_text(row['name'], rec), 'warn' if problem else 'info')
        if waiting(row, now):
            what = (verdict_line(rec), problem_text(row, now), 'warn')
    if not problem and current != 'off' and event.get('event') in ('offline', 'account', 'parser', 'waiting', 'expired') and event.get('at', 0) > (rec.get('at') or 0) and now - event['at'] < 86400:
        what = (t('What happened'), t('A search at %s had trouble with it. Press Check again to see how it is now.') % clock_of(event['at']), 'warn')
    if state.get('repaired') == key and not busy:      # Repair says what it found
        if waiting(row, now) or problem:
            what = (t('Repair'), problem_text(row, now), 'warn')
        elif current == 'working':
            what = (t('Repair'), t('Checked again: it answers.'), 'info')
    if state.get('note_for') == key and state.get('note') and not busy:
        what = (t('Address check'), state['note'], 'info')
    props['what.title'], props['what.text'], props['what.tone'] = what
    if current == 'unchecked':                        # the phone page has one note line
        props['note'] = t('Not checked yet. A check asks the provider for one well-known title, like a browser would, and stops. It never runs by itself.')
    elif problem:
        props['note'] = what[1]
    if service:
        src = {'title': t('SOURCES'), 'unknown': '1', 'name': t('Not known'), 'sub': t('A search service does not tell us its sites.'), 'status': '', 'tone': 'dim', 'dot': ''}
    else:
        line = t('Not checked yet')
        if rec.get('at') and current != 'off':
            found = rec.get('found', 0)
            line = ' \u00b7 '.join(x for x in (problem_line(row, now), files(rec) if found else t('no results'), (checked_when(rec, now) if rec.get('starter') else t('checked %s') % ago(rec['at'], now))) if x)
        elif current == 'off':
            line = t('Not used for streaming')
        src = {'title': t('SOURCES \u00b7 1'), 'unknown': '', 'name': '%s \u00b7 %s' % (row['name'], t('the site itself')), 'sub': line,
               'status': t(LABELS.get(current, 'Needs a look')), 'tone': tone, 'dot': DOTS[tone]}
    props.update({'src.' + name: value for name, value in src.items()})
    # Keep the approved card/control and open the searchable address registry.
    import provider_upstreams
    reported = provider_upstreams.reported_names(op.profile_dir(), row['key'], rec) if service else []
    if service:
        title = t('SOURCES') + (' · %d %s' % (len(reported), t('REPORTED')) if reported else '')
        label = reported[0] if len(reported) == 1 else (t('%s + %d more') % (reported[0], len(reported) - 1) if reported else t('Not known'))
        props.update({'src.unknown': '', 'src.name': label,
                      'src.sub': sites_seen(len(reported)) if reported else t('Open sites and addresses'),
                      'src.title': title, 'src.status': '', 'src.dot': ''})
    facts = []
    if rec.get('at'):
        sample = dict(sp.SAMPLES).get(rec.get('sample'), {})
        kind = t({'movie': 'A film', 'episode': 'A TV episode', 'anime': 'An anime episode'}.get(rec.get('sample'), 'A title'))
        title = rec.get('test_title') or sample.get('title')
        facts.append((t('Tested with'), '%s: %s' % (kind, title) if title else kind))
        facts.append((t('Results'), files(rec)))
        facts.append((t('First result in'), '%.1f s' % rec['first'] if rec.get('first') else '\u2014'))
        facts.append((t('Checked'), checked_when(rec, now)))
        if service and current == 'working':
            import source_provenance
            facts.append((t('Reported sites'), (t('%d named · open Sources') % len(reported)) if reported else t('Not reported')))
    props['facts'] = str(len(facts)) if facts else ''
    for n in range(1, FACTS + 1):
        label, value = facts[n - 1] if n <= len(facts) else ('', '')
        props['fact.%d.label' % n], props['fact.%d.value' % n] = label, value
    return props


def detail_properties(row, now, state, key):
    rec = row['record']
    props = {'name': row['name'], 'initial': initials(row['name']), 'tint': tint_of(row['key']), 'head.status': t(LABELS.get(row['state'], 'Needs a look')),
             'head.tone': TONE.get(row['state'], 'warn'), 'covers': covers_of(rec), 'on': '' if row['off'] else '1', 'switch.label': t('Use this provider'), 'busy': '1' if state['running'] in (key, 'all') else '',
             'when': checked_when(rec, now).upper() if rec.get('at') else '', 'note': t(rec.get('reason', '')) if row['state'] != 'working' and rec.get('reason') else ''}
    facts = []
    if rec.get('at'):
        facts.append((t('Games'), t('%d listed%s') % (rec.get('listed', 0), t(', %d on now') % rec.get('on', 0) if rec.get('dated', True) else '')))
        if rec.get('tried'):
            facts.append((t('Playable'), t('%d of %d tried') % (rec.get('playable', 0), rec['tried'])))
        if rec.get('first'):
            facts.append((t('First stream in'), '%.1f s' % rec['first']))
    props['facts'] = str(len(facts)) if facts else ''
    for n in range(1, FACTS + 1):
        label, value = facts[n - 1] if n <= len(facts) else ('', '')
        props['fact.%d.label' % n], props['fact.%d.value' % n] = label, value
    if not rec.get('at'):
        props['note'] = t('Not checked yet. A check opens the site a few times, like a browser would, and stops. It never runs by itself.')
    return props


def online(connect=None):
    """Is there internet at all? Only a connection to where the rows come from is opened; nothing is sent and no provider is asked."""
    import socket
    try:
        (connect or socket.create_connection)(('api.themoviedb.org', 443), 4).close()
        return True
    except OSError:
        return False


def make_fetch():
    import own_sources
    return lambda url, headers=None: own_sources.real_fetch(url, headers, own_sources.STEP)


def run_check(extractor, fetch, profile, now=None):
    """Check one scraper and store what came back. Never raises."""
    record = op.check(extractor, fetch, now=now)
    data = op.load(profile)
    off = sp.is_off(data.get(extractor.key, {}), extractor.key)
    record['off'] = off
    data[extractor.key] = record
    op.save(profile, data)
    return record


def run(key=''):
    import xbmc
    import xbmcgui
    import own_sources
    import xbmcvfs

    if key == 'stream:uindex' and os.name == 'nt':      # the phone's UIndex page waits for its own board
        import uindex_browse
        if not uindex_browse.run():
            return

    if xbmcvfs.exists('special://skin/1080i/IOSProvidersHome.xml') or xbmcvfs.exists('special://skin/portrait/IOSProvidersPage.xml'):      # Windows: the sectioned board settings-23; phone: v1.5/mobile-01
        import providers_board
        return providers_board.run(key)
    profile = op.profile_dir()
    extractors = [e() for e in own_sources.EXTRACTORS]
    stream = key.startswith('stream:')
    key = key[7:] if stream else key
    state = {'running': '', 'stop': False, 'doing': {}, 'tab': 'streaming' if not key else 'sports', 'offline': False, 'order': (), 'repaired': ''}

    def adapters():
        import independent_sites
        return {a.name: a for a in independent_sites.SIMPLE + (independent_sites.Leet(),)}

    def listed(tab=None):
        return sp.rows(profile) if (tab or state['tab']) == 'streaming' else op.rows(extractors, profile)

    def start(keys, tab, repair=False, order=()):
        """Check these providers one at a time in a background thread; the page refreshes as each finishes."""
        if state['running'] or not keys:
            return
        if repair and tab == 'streaming':
            import torrent_gate
            if not torrent_gate.ask():      # Repair of a torrent site stays behind the gate: the P2P or VPN card, and no repair
                return
        state['running'], state['stop'], state['order'], state['repaired'] = 'all' if len(keys) > 1 else keys[0], False, tuple(order), ''

        def work():
            import torrent_gate
            fetch = make_fetch()
            try:
                for n, k in enumerate(keys):
                    if state['stop']:
                        break
                    state['doing'] = {'key': k, 'n': n + 1, 'of': len(keys)}
                    if tab == 'streaming':
                        allowed = torrent_gate.may_search if repair else torrent_gate.may_ask_site
                        if not allowed():      # the VPN went: the earlier results stay as they are
                            break
                        if repair:
                            sp.repair(profile, k, adapters()[k], independent_fetch())
                            state['repaired'] = k
                        else:
                            sp.run_check(profile, k, adapters()[k], independent_fetch())
                    else:
                        run_check(next(e for e in extractors if e.key == k), fetch, profile)
                    if len(keys) > 1 and n + 1 < len(keys):
                        time.sleep(PAUSE)
            finally:
                state['running'], state['doing'], state['order'] = '', {}, ()

        def marked():      # as providers_board.py: a pressed check asks the torrent sites whatever debrid, P2P or the VPN say; Repair does not
            if repair:
                return work()
            import torrent_gate
            with torrent_gate.pressed():
                work()

        threading.Thread(target=marked, daemon=True).start()

    def look_for_internet():
        state['offline'] = not online()

    window = 'IOSProvider.xml' if key else 'IOSProviders.xml'
    if key and stream:
        import xbmcvfs
        if xbmcvfs.exists('special://skin/1080i/IOSStreamProvider.xml'):
            window = 'IOSStreamProvider.xml'
    store = lambda: sp.file_stamp(profile) if state['tab'] == 'streaming' or stream else op.path(profile)

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.stopped = False
            self.shown = {}
            self.rows = []
            self.slots = []
            self.troubled = []
            self.fill()
            threading.Thread(target=self.watch, daemon=True).start()

        def watch(self):
            """Redraw while a check runs and once more when it ends, so rows show results as they arrive."""
            seen, looked = None, 0
            while not self.stopped:
                if (state['tab'] == 'streaming' or stream) and time.monotonic() - looked > 20:
                    looked = time.monotonic()
                    threading.Thread(target=look_for_internet, daemon=True).start()
                target = store()
                stamp = os.path.getmtime(target) if os.path.exists(target) else 0
                snapshot = (state['running'], tuple(sorted(state['doing'].items())), stamp, state['tab'], state['offline'])
                if snapshot != seen:
                    seen = snapshot
                    try:
                        self.fill()
                    except Exception:
                        pass
                # PC #119 T129 (Windows only): the rows are invisible until fill() has written their properties, so the default control (9611) could not take focus when the page opened,
                # no control held focus, and Up, Down and the wheel (mapped to them) did nothing. Focus goes to the first row as soon as there is one and nothing is focused.
                try:
                    if __import__('wide_page').wide() and not self.stopped and self.getFocusId() == 0:
                        first = 9611 if key else next((9611 + i for i, k in enumerate(self.slots) if k), None)
                        if first and (key or self.shown.get('prov.%d.name' % (first - 9610))):
                            self.setFocusId(first)
                except Exception:
                    pass
                xbmc.sleep(500)

        def fill(self):
            now = time.time()
            if key:
                rows = sp.rows(profile) if stream else op.rows(extractors, profile)
                row = next((r for r in rows if r['key'] == key), None)
                if row is None:
                    self.close()
                    return
                props = (stream_detail_properties if stream else detail_properties)(row, now, state, key)
            else:
                rows = listed()
                if state['tab'] == 'streaming':
                    rows = ordered(rows, now, state['order'])
                props = list_properties(rows, now, state, state['tab'])
                self.troubled = [r['key'] for r in rows if state['tab'] == 'streaming' and stream_state(r, now) in PROBLEMS][:CHIPS]
            slots = [] if key else [r['key'] if r else None for _, r in slots_of(rows, state['tab'])]
            held = self.ringed() if not key else None
            for name, value in props.items():
                if self.shown.get(name) != value:         # a property is written only when it changed (each write takes Kodi's graphics lock)
                    self.setProperty(name, value)
            self.shown = props
            self.rows = rows
            self.slots = slots
            if held and held in slots and self.ringed() != held:       # the rows were put in a new order: the ring goes with its provider
                self.setFocusId(9611 + slots.index(held))

        def ringed(self):
            """The provider whose row holds the ring, or None."""
            try:
                n = self.getFocusId() - 9611
            except Exception:
                return None
            return self.slots[n] if 0 <= n < len(self.slots) else None

        def onAction(self, action):
            if action.getId() in BACK:
                self.stopped = True
                self.close()

        def onClick(self, control):
            if control == 9001:
                self.stopped = True
                self.close()
            elif not key and control in (9101, 9102):
                state['tab'] = 'streaming' if control == 9101 else 'sports'
                self.fill()
            elif not key and control == 9690:
                start([r['key'] for r in self.rows if not r['off']], state['tab'], order=[r['key'] for r in self.rows])
            elif not key and 9701 <= control < 9701 + len(self.troubled):
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,providers_page,stream:%s)' % self.troubled[control - 9701])
            elif not key and control == 9691:
                state['stop'] = True
            elif not key and 9611 <= control <= 9610 + len(self.slots) and self.slots[control - 9611]:
                prefix = 'stream:' if state['tab'] == 'streaming' else ''
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,providers_page,%s%s)' % (prefix, self.slots[control - 9611]))
            elif key and control == 9611:
                row = next(x for x in (sp.rows(profile) if stream else op.rows(extractors, profile)) if x['key'] == key)
                (sp if stream else op).set_off(profile, key, not row['off'])
                self.fill()
            elif key and control == 9612:
                if not (stream and state['offline']):
                    start([key], 'streaming' if stream else 'sports')
            elif key and stream and control == 9614:
                if not state['offline']:
                    start([key], 'streaming', repair=True)

    page = Page(window, HERE, 'Default', '1080i')
    page.doModal()
    del page


def independent_fetch():
    import independent_search
    return independent_search.default_fetch


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '')
