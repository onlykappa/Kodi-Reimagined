"""Settings > Providers on Windows as the approved board settings-23 (Sir, 2026-12-27): an overview with one card per section (Debrid / P2P, Free hosted files, Sports,
Live TV), a page per section, a "needs a look" page, and a page per provider. providers_page.run() comes here when the skin has IOSProvidersHome.xml; the phone keeps
its own page. Every number comes from a real list or a stored check; nothing is checked unless the owner presses Check.

Keys (the RunScript argument): '' overview; 'section:<debrid|hosted|sports|live|attention>'; 'stream:<key>', 'hosted:<key>', 'sports:<key>' one provider."""
import os
import threading
import time

import backup_providers as bp
import hosted_providers as hp
import own_providers as op
import stream_providers as sp
import providers_page as pp
from reimagined_words import t

SECTIONS = ('debrid', 'hosted', 'sports', 'live')
TITLES = {'debrid': 'Debrid / P2P', 'hosted': 'Free hosted files', 'sports': 'Sports', 'live': 'Live TV', 'attention': 'Needs a look'}
PREFIX = {'debrid': 'stream', 'hosted': 'hosted', 'sports': 'sports', 'live': 'live'}
LABELS = dict(pp.LABELS, resting='Resting', vpn='Refused VPN')
TONE = dict(pp.TONE, resting='dim', vpn='warn')
PROBLEMS = pp.PROBLEMS + ('vpn',)
CHIPS = 4
SLOTS = pp.SLOTS + 16     # Debrid / P2P also lists the backup add-ons and the sites only they search


# ---- what there is ------------------------------------------------------------------------------------------------------------------------------------------------
def folder_of(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')


def live_rows(folder):
    import live_providers
    import live_tv
    data = live_tv.load(folder)
    on = {} if data.get('providers_all_off') else live_providers.enabled(data)
    return [{'key': p['id'], 'name': p['name'], 'off': not on.get(p['id']), 'state': 'live', 'record': {}} for p in live_providers.PROVIDERS]


def set_live(folder, key, on):
    import live_providers
    import live_tv
    data = live_tv.load(folder)
    off = set(live_providers.IDS) if data.pop('providers_all_off', False) else set(data.get('providers_off', []))
    data['providers_off'] = sorted(off - {key} if on else off | {key})
    live_tv.save(folder, data)


def gather(profile, extractors):
    folder = folder_of(profile)
    return {'debrid': sp.rows(profile) + bp.rows(profile) + bp.listed_rows(profile), 'hosted': hp.rows(folder), 'sports': op.rows(extractors, profile), 'live': live_rows(folder)}


def context(profile):
    """Who is signed in and how P2P is set: {'service': name or '', 'p2p': 'on' | 'off' | 'unknown'}. service None: it cannot be told."""
    import free_http
    import p2p_switch
    folder = folder_of(profile)
    try:
        service = p2p_switch.debrid_name(folder)
    except Exception:      # noqa: BLE001
        service = None
    return {'service': service, 'p2p': free_http.p2p_state(folder)}


def state_of(section, row, now):
    if section == 'debrid':
        return pp.stream_state(row, now)
    if section == 'hosted' and not row['off'] and row.get('wait'):
        return 'resting' if row['state'] != 'vpn' else 'vpn'
    return row['state']


def counts(section, rows, now):
    states = [state_of(section, r, now) for r in rows if not r.get('shown')]      # a listed site is nothing to check or switch
    working, attention, off = states.count('working'), sum(1 for s in states if s in PROBLEMS), states.count('off')
    return {'all': len(states), 'working': working, 'attention': attention, 'off': off, 'unchecked': len(states) - working - attention - off}


def known_sources(section, rows):
    """How many places we can count. A search service and the two hosted services do not tell us theirs."""
    if section == 'debrid':
        return sum(1 for r in rows if r['key'] not in sp.services() and not r.get('backup'))
    if section == 'hosted':
        return sum(1 for r in rows if r['key'] in hp.ONE_SOURCE)
    return len(rows) if section == 'sports' else 0


# ---- when a section is used ----------------------------------------------------------------------------------------------------------------------------------------
def used(section, rows, ctx):
    """-> (tone, chip, line). tone 'use' | 'standby' | 'none'. The words of board screens 1a, 3a and 3b."""
    service, p2p = ctx['service'], ctx['p2p']
    off = all(r['off'] for r in rows)
    turned = ('none', t('Not in use'), t('All of them are turned off.'))
    in_use = lambda name: t('In use \u00b7 %s') % name
    if section == 'sports':
        return turned if off else ('use', in_use(t('Sports')), t('Where Kodi looks for live sports.'))
    if section == 'live':
        return turned if off else ('use', in_use(t('Live TV')), t('Free live channels. A check does not exist for these yet.'))
    if service is None or p2p == 'unknown':
        return turned if off else ('standby', t('Standing by'), t('Kodi cannot tell right now how it is signed in.'))
    if section == 'debrid':
        if service:
            return turned if off else ('use', in_use(service), t('Find torrents. Used with %s.') % service)
        if p2p == 'on':
            return turned if off else ('use', in_use('P2P'), t('Used with P2P, when no free file is found.'))
        return ('none', t('Not in use'), t('Needs a debrid service or P2P. Nothing is wrong.'))
    if off:
        return turned
    if service:
        return ('standby', t('Standing by'), t('Free files, no account. Used if %s finds nothing. Usually not over a VPN.') % service)
    if p2p == 'on':
        return ('use', in_use(t('tried first')), t('Free files, no account. Tried first, before P2P. Usually not over a VPN.'))
    return ('use', in_use(t('first choice')), t('Free files, no account. First choice, nobody is signed in. Usually not over a VPN.'))


def order_of(ctx):
    """With nobody signed in and P2P off the free files are the first choice, so their card is first (board 3a)."""
    if ctx['service'] == '' and ctx['p2p'] != 'unknown':
        return ('hosted', 'debrid', 'sports', 'live')
    return SECTIONS


def count_line(section, rows, now):
    if section == 'live':
        return t('%d free playlists \u00b7 on or off only') % len(rows)
    c, shown = counts(section, rows, now), sum(1 for r in rows if r.get('shown'))
    own = sum(1 for r in rows if not r.get('backup'))
    parts = [t('%d providers + %d backup') % (own, shown) if shown else t('%d providers') % c['all'], t('%d working') % c['working']]
    for key, words in (('attention', '%d need a look'), ('unchecked', '%d not checked'), ('off', '%d off')):
        if c[key]:
            parts.append(t(words) % c[key])
    return ' \u00b7 '.join(parts)


def troubled(data, ctx, now):
    """[(section, row)] that need a look, only in sections that are in use or standing by (board 1c, 3a)."""
    return [(s, r) for s in order_of(ctx) if s != 'live' and used(s, data[s], ctx)[0] != 'none' for r in data[s] if state_of(s, r, now) in PROBLEMS]


def checkable(data, ctx):
    """[(section, key)] for Check all on the overview: what is on, in sections that are in use or standing by."""
    return [(s, r['key']) for s in order_of(ctx) if s != 'live' and used(s, data[s], ctx)[0] != 'none' for r in data[s] if not r['off'] and not r.get('shown')]


def totals(data, sections, now):
    out = {'all': 0, 'working': 0, 'attention': 0, 'unchecked': 0, 'off': 0, 'sources': 0, 'own': 0, 'brought': 0}
    for section in sections:
        for key, value in counts(section, data[section], now).items():
            out[key] += value
        out['sources'] += known_sources(section, data[section])
        out['own'] += sum(1 for r in data[section] if not r.get('backup'))
        out['brought'] += sum(1 for r in data[section] if r.get('shown'))
    return out


def _numbers(c):
    return {'n.total': '%d + %d' % (c['own'], c['brought']) if c['brought'] else str(c['all']), 'n.sources': str(c['sources']), 'n.working': str(c['working']), 'n.attention': str(c['attention']),
            'n.unchecked': str(c['unchecked']), 'n.off': str(c['off'])}


def _running(props, state):
    doing = state['doing']
    props.update({'running': '1' if state['running'] else '', 'offline': '1' if state.get('offline') else '', 'run.title': '', 'run.note': '', 'run.bar': ''})
    if state['running']:
        props['run.title'] = t('Checking %d of %d') % (doing.get('n', 1), doing.get('of', 1)) if doing else t('Checking')
        if doing.get('name'):
            props['run.title'] += '  ' + doing['name']
        props['run.note'] = t('One at a time, with a short pause between sites, so none of them is hammered. You can leave this page; the check carries on.')
        props['run.bar'] = str(max(1, min(10, int(round(10.0 * doing.get('n', 1) / max(1, doing.get('of', 1)))))))


def home_properties(data, ctx, now, state):
    checked = ('debrid', 'hosted', 'sports')
    props = dict(_numbers(totals(data, checked, now)), title=t('Providers'))
    props['sum.note'] = t('Sources Kodi cannot count are left out of that number. Live TV has no check yet and is not counted here.')
    bad = [] if state['running'] else troubled(data, ctx, now)
    props['attn.lead'] = '' if not bad else t('1 needs a look first:') if len(bad) == 1 else t('%d need a look first:') % len(bad)
    for n in range(1, CHIPS + 1):
        props['attn.%d' % n] = '%s \u00b7 %s' % (bad[n - 1][1]['name'], t(LABELS[state_of(bad[n - 1][0], bad[n - 1][1], now)])) if n <= len(bad) else ''
    props['attn.more'] = t('and %d more') % (len(bad) - CHIPS) if len(bad) > CHIPS else ''
    for n, section in enumerate(order_of(ctx), 1):
        tone, chip, line = used(section, data[section], ctx)
        props.update({'card.%d.name' % n: t(TITLES[section]), 'card.%d.count' % n: count_line(section, data[section], now), 'card.%d.line' % n: line,
                      'card.%d.chip' % n: chip, 'card.%d.tone' % n: tone})
    _running(props, state)
    if state.get('offline') and not state['running']:
        props['attn.lead'] = props['attn.more'] = ''
        for n in range(1, CHIPS + 1):
            props['attn.%d' % n] = ''
    return props


# ---- one section's page, and "needs a look" -------------------------------------------------------------------------------------------------------------------------
def live_line(row):
    if row['key'] == 'stations':
        return t('Reads the stations of your area')
    return t('Free news stream') if row['key'] in ('abcnews', 'cbsn') else t('Free playlist')


def row_line(section, row, ctx, now):
    state, record = state_of(section, row, now), row['record']
    if row.get('shown'):
        names = tuple(bp.NAMES[a] for a in row['through'])
        return t('Backup, through %s and %s') % names if len(names) == 2 else t('Backup, through %s') % names
    if section == 'debrid':
        if row.get('backup') and state == 'off':
            return t('Not used as a backup')
        if row.get('backup') and state == 'failed' and record.get('kind') == 'unconfigured':
            return t('The add-on is turned off in Kodi')
        return pp.stream_line(row, now)
    if section == 'live':
        return live_line(row)
    if section == 'hosted':
        kind = t(hp.KINDS[row['key']])
        if state == 'off':
            return t('%s \u00b7 turned off') % kind
        said = {'unchecked': t('not checked yet'), 'working': t('1 file found') if record.get('found') == 1 else t('%d files found') % record.get('found', 0),
                'broken': t('no file for the test film'), 'blocked': t('refused this PC'), 'vpn': t('refused the VPN'), 'resting': t('asks again later'),
                'failed': t('could not be reached')}
        return '%s \u00b7 %s' % (kind, said.get(state, said['failed']))
    if state == 'off':
        return t('Kodi does not ask it')
    return (pp.covers_of(record) if state in ('working', 'listing') else '') or pp.line_of(row, now)


def source_words(section, row):
    if row.get('shown'):
        return ''
    if row.get('backup'):
        return t('List not known')
    if section == 'debrid':
        return t('Many sites') if row['key'] in sp.services() else t('1 source')
    if section == 'hosted':
        return t('1 source') if row['key'] in hp.ONE_SOURCE else t('List not known')
    return t('1 site') if section == 'sports' else ''


def slots_for(name, data, ctx, now, frozen=()):
    """[(heading, hint) | (section, row)] in page order."""
    if name == 'attention':
        out, last = [], None
        for section, row in troubled(data, ctx, now):
            if section != last:
                last = section
                out.append(('%s \u00b7 %d' % (t(TITLES[section]).upper(), sum(1 for s, _ in troubled(data, ctx, now) if s == section)), ''))
            out.append((section, row))
        return out
    rows = data[name]
    if name == 'debrid':
        rows = pp.ordered(rows, now, frozen)
        out, last = [], None
        for row in rows:
            if row['group'] != last:
                last = row['group']
                hint = 'not searched by Stream' if row.get('shown') else 'for downloads and Library Repair' if row.get('backup') else 'each looks through many sites' if row['key'] in sp.services() else 'each is one source'
                out.append(('%s \u00b7 %d' % (t(last).upper(), sum(1 for r in rows if r['group'] == last)), t(hint)))
            out.append((name, row))
        return out
    head = [('%s \u00b7 %d' % (t('BUILT IN'), len(rows)), t('for live sports'))] if name == 'sports' else []
    return head + [(name, row) for row in rows]


def section_properties(name, data, ctx, now, state):
    slots = slots_for(name, data, ctx, now, state.get('order') or ())
    props = {'title': t(TITLES[name]), 'kind': name, 'sum.note': '', 'banner': '', 'banner.tone': '', 'attn.lead': '', 'lead': ''}
    if name == 'attention':
        total = sum(1 for _, r in slots if isinstance(r, dict))
        props['lead'] = t('%d providers across all sections. Opening one goes to its own page.') % total
    elif name == 'live':
        props['lead'] = t('%d free live playlists') % len(data['live'])
        props['banner'], props['banner.tone'] = t('They can be turned on or off. There is no check for them yet, so this page says nothing about whether they work.'), 'dim'
    else:
        props.update(_numbers(totals(data, (name,), now)))
        props['sum.note'] = {'debrid': t('The number after + is sites only the backup add-ons search. Stream does not. They are not in the sources number.'),
                             'hosted': t('Sootio and 111477 read places Kodi cannot count, so they are not in the sources number.'),
                             'sports': t('Not checked includes sites that list games but had none on, so nothing could be tried.')}[name]
    run, shapes = [], {}
    for i, (kind, _) in enumerate(slots + [('end', None)]):
        if i < len(slots) and isinstance(slots[i][1], dict):
            run.append(i)
            continue
        for j, pos in zip(run, pp.positions(len(run)) if run else []):
            shapes[j] = pos
        run = []
    for n in range(1, SLOTS + 1):
        head, row = slots[n - 1] if n <= len(slots) else ('', None)
        k = 'prov.%d.' % n
        values = dict.fromkeys(('head', 'hint', 'name', 'sub', 'status', 'tone', 'pos', 'dot', 'busy', 'src', 'switch', 'initial', 'tint'), '')
        if isinstance(row, dict):
            section = head
            values.update(name=row['name'], sub=row_line(section, row, ctx, now), pos=shapes.get(n - 1, ''), src=source_words(section, row))
            if section == 'live':
                values['switch'] = 'off' if row['off'] else 'on'
            else:
                current = state_of(section, row, now)
                checking = state['doing'].get('id') == (section, row['key'])
                tone = 'dim' if checking else TONE.get(current, 'warn')
                values.update(status=t('Checking') if checking else t(LABELS.get(current, 'Needs a look')), tone=tone, busy='1' if checking else '',
                              dot=pp.DOTS['busy' if checking else tone])
                if row.get('shown'):
                    values.update(status=t('Off') if row['off'] else '', tone='dim', dot=pp.DOTS['dim'])
        else:
            values.update(head=head, hint=row or '')
        props.update({k + key: value for key, value in values.items()})
    _running(props, state)
    if state.get('offline') and not state['running'] and name != 'live':
        props['banner'], props['banner.tone'] = t('No internet. Nothing can be checked now. The results below are from the last check.'), 'dim'
    return props


# ---- one hosted or sports provider ------------------------------------------------------------------------------------------------------------------------------
def hosted_used(key):
    if key in hp.ONE_SOURCE:
        return t('When nobody is signed in to debrid, or debrid finds nothing. First, if P2P is on.')
    if key == 'sootio':
        return t('Only when nobody is signed in to debrid and P2P is off.')
    return t('Only when nobody is signed in to debrid. First, if P2P is on.')


def hosted_what(row, now, note=''):
    """-> (title, text, tone) of the card about what happened."""
    name, state, record = row['name'], state_of('hosted', row, now), row['record']
    if note:
        return t('Nothing was sent'), note, 'info'
    if state == 'resting':
        left = max(1, int(row['wait'] - now + 59) // 60)
        return t('Resting'), t('%s showed a check page or asked to wait. Kodi does not work around it, so it asks again in %d minutes. Nothing is wrong on your side.') % (name, left), 'info'
    if state == 'vpn':
        return t('Refused the VPN'), t("Free hosted files don't work over a VPN. Turn it off, then Check again. P2P still needs your VPN on."), 'warn'
    if state == 'blocked':
        return t('What happened'), t('%s refused this PC. This often happens when a VPN is on, or when a site limits how often it can be asked. Try Check again, try Repair, or turn it off.') % name, 'warn'
    if state == 'broken':
        return t('What happened'), t('It answered, but had no file for the test film. It may be down or changed, or it may not carry that film.'), 'warn'
    if state == 'failed':
        return t('What happened'), t('%s could not be reached. It may be down, or the internet connection is weak. Try Check again, try Repair, or turn it off.') % name, 'warn'
    if state == 'unchecked':
        return t('Not checked yet'), t('A check looks for one public-domain film and reads one byte of the file, then stops. Nothing runs on its own.'), 'info'
    return '', '', ''


def detail_properties(section, row, now, state, key, note=''):
    """For IOSStreamProvider.xml: a hosted provider (board 4a, 4b) or a sports site (4c, 4d)."""
    rec, current = row['record'], state_of(section, row, now)
    busy = state['running'] in (key, 'all')
    tone = TONE.get(current, 'warn')
    props = {'name': row['name'], 'head.status': t('Checking') if busy else t(LABELS.get(current, 'Needs a look')), 'head.tone': 'dim' if busy else tone,
             'head.dot': pp.DOTS['busy' if busy else tone], 'on': '' if row['off'] else '1', 'busy': '1' if busy else '', 'offline': '1' if state.get('offline') else '',
             'src.title': '', 'src.unknown': '', 'src.name': '', 'src.sub': '', 'src.status': '', 'src.tone': '', 'src.dot': ''}
    facts, about = [], []
    if section == 'hosted':
        props['covers'] = '%s \u00b7 %s' % (t('Free hosted files'), t(row['kind']))
        props['switch.label'] = t('Use for streaming')
        what = hosted_what(row, now, note)
        if key not in hp.ONE_SOURCE:
            props.update({'src.title': t('SOURCES'), 'src.unknown': '1', 'src.name': t('Not known'), 'src.sub': t('This service does not tell us which places it reads.')})
        about = [(t('Kind'), t('%s \u00b7 one source') % t(row['kind']) if key in hp.ONE_SOURCE else t('%s \u00b7 list not known') % t(row['kind'])),
                 (t('Used'), hosted_used(key)), (t('VPN'), t('Usually does not work over a VPN'))]
        if rec.get('at'):
            facts.append((t('Result'), t(LABELS.get(row['check'], 'Needs a look'))))
            facts.append((t('Tested with'), t('A film: %s') % rec.get('title', '')))
            if rec.get('found'):
                facts.append((t('Files found'), str(rec['found'])))
            if rec.get('first'):
                facts.append((t('First file in'), '%.1f s' % rec['first']))
            facts.append((t('Checked'), pp.ago(rec['at'], now)))
    else:
        props['covers'] = ' \u00b7 '.join(x for x in (t('Sports'), pp.covers_of(rec)) if x)
        props['switch.label'] = t('Use this provider')
        if current == 'unchecked':
            what = (t('Not checked yet'), t('Not checked yet. A check opens the site a few times, like a browser would, and stops. It never runs by itself.'), 'info')
        elif current == 'listing':
            what = (t('Listing works'), t('The site answered, but no game was on right now, so no stream could be tried. This is not a failure. Check again when games are on.'), 'info')
        elif current in PROBLEMS:
            what = (t('What happened'), rec.get('reason') or t('Something went wrong. Check again, try Repair, or turn it off.'), 'warn')
        else:
            what = ('', '', '')
        if rec.get('at'):
            facts.append((t('Games'), t('%d listed%s') % (rec.get('listed', 0), t(', %d on now') % rec.get('on', 0) if rec.get('dated', True) else '')))
            if rec.get('tried'):
                facts.append((t('Playable'), t('%d of %d tried') % (rec.get('playable', 0), rec['tried'])))
            if rec.get('first'):
                facts.append((t('First stream in'), '%.1f s' % rec['first']))
            facts.append((t('Checked'), pp.ago(rec['at'], now)))
    if state.get('repaired') == key and not busy and current in ('working', 'listing'):
        what = (t('Repair'), t('Checked again: it answers.'), 'info')
    props['what.title'], props['what.text'], props['what.tone'] = what
    props['facts'] = str(len(facts)) if facts else ''
    for n in range(1, pp.FACTS + 1):
        props['fact.%d.label' % n], props['fact.%d.value' % n] = facts[n - 1] if n <= len(facts) else ('', '')
    props['about'] = '1' if about else ''
    for n in range(1, 4):
        props['about.%d.label' % n], props['about.%d.value' % n] = about[n - 1] if about else ('', '')
    return props


def backup_properties(row, now, state, key, note=''):
    """A backup add-on's page: the film and TV provider's page, saying when it is used; its sites are not known."""
    props = pp.stream_detail_properties(row, now, state, key)
    anime, unconfigured = key == 'otaku', row['record'].get('kind') == 'unconfigured' and not row['off']
    props.update({'covers': t('Backup add-on \u00b7 %s') % t('Anime only' if anime else 'Films and shows'), 'switch.label': t('Use as a backup'),
                  'src.title': t('SOURCES'), 'src.unknown': '1', 'src.name': t('Not known'), 'src.sub': t('This add-on does not tell us which places it reads.'),
                  'src.status': '', 'src.tone': 'dim', 'src.dot': '', 'about': '1'})
    if row['state'] == 'unchecked':
        said = t('A check asks this add-on to search for one well-known title, and stops. Nothing is played or saved. Nothing runs on its own.')
        props['what.text'] = props['note'] = said
    if unconfigured:
        props['what.text'] = props['note'] = t('The add-on is turned off in Kodi')
    if note:
        props['what.title'], props['what.text'], props['what.tone'] = t('Nothing was sent'), note, 'info'
    about = [(t('Kind'), t('Backup add-on \u00b7 list not known')), (t('Used'), t('Downloads our own search could not serve, and Library Repair. Not for the normal Stream button.')),
             (t('Covers'), t('Anime only' if anime else 'Films and shows'))]
    for n, (label, value) in enumerate(about, 1):
        props['about.%d.label' % n], props['about.%d.value' % n] = label, value
    return props


def repair_sports(profile, key, extractor, fetch):
    """Repair a sports site: drop the stale saved result, keep the switch, check once. No other address is looked for."""
    data = op.load(profile)
    off = bool(data.get(key, {}).get('off'))
    data[key] = {'off': off}
    op.save(profile, data)
    record = op.check(extractor, fetch)
    record['off'] = off
    data = op.load(profile)
    data[key] = record
    op.save(profile, data)


def check_sports(profile, key, extractor, fetch):
    record = op.check(extractor, fetch)
    data = op.load(profile)
    record['off'] = bool(data.get(key, {}).get('off'))
    data[key] = record
    op.save(profile, data)


# ---- the windows ------------------------------------------------------------------------------------------------------------------------------------------------
def stamp(profile):
    folder = folder_of(profile)
    out = []
    for target in (sp.path(profile), bp.path(profile), hp.path(folder), op.path(profile), os.path.join(folder, 'live_tv.json')):
        try:
            out.append(os.path.getmtime(target))
        except OSError:
            out.append(0)
    return tuple(out)


def run(key=''):
    import xbmc
    import xbmcgui
    import own_sources

    profile = op.profile_dir()
    folder = folder_of(profile)
    extractors = [e() for e in own_sources.EXTRACTORS]
    kind, _, ident = key.partition(':')
    section = ident if kind == 'section' else ''
    detail = {'stream': 'debrid', 'hosted': 'hosted', 'sports': 'sports'}.get(kind, '')
    state = {'running': '', 'stop': False, 'doing': {}, 'offline': False, 'order': (), 'repaired': '', 'note': ''}

    def adapters():
        import independent_sites
        return {a.name: a for a in independent_sites.SIMPLE + (independent_sites.Leet(),)}

    def names():
        out = {('debrid', r['key']): r['name'] for r in sp.rows(profile) + bp.rows(profile)}
        out.update({('hosted', k): hp.NAMES[k] for k in hp.KEYS})
        out.update({('sports', e.key): op.name_of(e) for e in extractors})
        return out

    def start(items, repair=False, order=()):
        """Check these (section, key) one at a time in a background thread."""
        if state['running'] or not items:
            return
        if any(s == 'debrid' for s, _ in items):
            import torrent_gate
            if not torrent_gate.ask():      # checking a torrent site is a torrent search: the P2P or VPN card
                items = [(s, k) for s, k in items if s != 'debrid']
                if not items:
                    return
        state['running'], state['stop'], state['order'], state['repaired'], state['note'] = 'all' if len(items) > 1 else items[0][1], False, tuple(order), '', ''

        def work():
            import torrent_gate
            known = names()
            try:
                for n, (s, k) in enumerate(items):
                    if state['stop']:
                        break
                    state['doing'] = {'id': (s, k), 'name': known.get((s, k), k), 'n': n + 1, 'of': len(items)}
                    if s == 'debrid':
                        if not torrent_gate.may_search():      # the VPN went: the earlier results stay as they are
                            continue
                        if k in bp.KEYS:
                            state['note'], _record = (bp.repair if repair else bp.check)(profile, k)
                        elif repair:
                            sp.repair(profile, k, adapters()[k], pp.independent_fetch())
                        else:
                            sp.run_check(profile, k, adapters()[k], pp.independent_fetch())
                    elif s == 'hosted':
                        why, _record = (hp.repair if repair else hp.check)(folder, k)
                        state['note'] = why
                    else:
                        extractor = next(e for e in extractors if e.key == k)
                        (repair_sports if repair else check_sports)(profile, k, extractor, pp.make_fetch())
                    if repair:
                        state['repaired'] = k
                    if len(items) > 1 and n + 1 < len(items):
                        time.sleep(pp.PAUSE)
            finally:
                state['running'], state['doing'], state['order'] = '', {}, ()

        threading.Thread(target=work, daemon=True).start()

    def look_for_internet():
        state['offline'] = not pp.online()

    def open_page(target):
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,providers_page,%s)' % target)

    window = 'IOSStreamProvider.xml' if detail else 'IOSProviders.xml' if section else 'IOSProvidersHome.xml'

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.stopped = False
            self.shown, self.slots, self.troubled, self.cards = {}, [], [], []
            self.data, self.ctx = None, None
            self.fill()
            threading.Thread(target=self.watch, daemon=True).start()

        def watch(self):
            seen, looked = None, 0
            while not self.stopped:
                if time.monotonic() - looked > 20:
                    looked = time.monotonic()
                    threading.Thread(target=look_for_internet, daemon=True).start()
                snapshot = (state['running'], str(state['doing'].get('id')), stamp(profile), state['offline'])
                if snapshot != seen:
                    seen = snapshot
                    try:
                        self.fill()
                    except Exception as error:      # noqa: BLE001
                        xbmc.log('providers: %s' % type(error).__name__, xbmc.LOGWARNING)
                # the rows are invisible until their properties are written, so the default control may have no focus yet
                try:
                    if not self.stopped and self.getFocusId() == 0:
                        first = 9612 if detail else 9611 if not section else next((9611 + i for i, s in enumerate(self.slots) if s), None)
                        if first:
                            self.setFocusId(first)
                except Exception:      # noqa: BLE001
                    pass
                xbmc.sleep(500)

        def fill(self):
            now = time.time()
            self.data, self.ctx = gather(profile, extractors), context(profile)
            if detail:
                row = next((r for r in self.data[detail] if r['key'] == ident), None)
                if row is None:
                    self.close()
                    return
                if row.get('backup'):
                    props = backup_properties(row, now, state, ident, state['note'])
                elif detail == 'debrid':
                    props = dict(pp.stream_detail_properties(row, now, state, ident), about='')
                else:
                    props = detail_properties(detail, row, now, state, ident, state['note'])
            elif section:
                props = section_properties(section, self.data, self.ctx, now, state)
            else:
                props = home_properties(self.data, self.ctx, now, state)
                self.cards = list(order_of(self.ctx))
                self.troubled = ['%s:%s' % (PREFIX[s], r['key']) for s, r in troubled(self.data, self.ctx, now)][:CHIPS]
            held = self.ringed() if section else None
            if section:
                self.slots = [(s, r['key']) if isinstance(r, dict) else None for s, r in slots_for(section, self.data, self.ctx, now, state['order'])][:SLOTS]
            for name, value in props.items():
                if self.shown.get(name) != value:      # each write takes Kodi's graphics lock
                    self.setProperty(name, value)
            self.shown = props
            if held and held in self.slots and self.ringed() != held:      # new order: the ring goes with its provider
                self.setFocusId(9611 + self.slots.index(held))

        def ringed(self):
            try:
                n = self.getFocusId() - 9611
            except Exception:      # noqa: BLE001
                return None
            return self.slots[n] if 0 <= n < len(self.slots) else None

        def leave(self):
            self.stopped = True
            self.close()

        def onAction(self, action):
            if action.getId() in pp.BACK:
                self.leave()

        def onClick(self, control):
            if control == 9001:
                return self.leave()
            if control == 9691:
                state['stop'] = True
                return
            if detail:
                row = next(r for r in self.data[detail] if r['key'] == ident)
                if control == 9611:
                    if row.get('backup'):
                        bp.set_off(profile, ident, not row['off'])
                        state['note'] = ''
                    elif detail == 'debrid':
                        sp.set_off(profile, ident, not row['off'])
                    elif detail == 'hosted':
                        hp.set_off(folder, ident, not row['off'])
                        state['note'] = ''
                    else:
                        op.set_off(profile, ident, not row['off'])
                    self.fill()
                elif control in (9612, 9614) and not state['offline']:
                    start([(detail, ident)], repair=control == 9614)
                return
            if control == 9690:
                if section:
                    items = [(s, k) for s, k in (x for x in self.slots if x) if not next(r for r in self.data[s] if r['key'] == k)['off']
                             and not next(r for r in self.data[s] if r['key'] == k).get('shown')]
                    start(items, order=[k for _, k in (x for x in self.slots if x)])
                else:
                    start(checkable(self.data, self.ctx))
            elif not section and 9701 <= control < 9701 + len(self.troubled):
                open_page(self.troubled[control - 9701])
            elif not section and control == 9705:
                open_page('section:attention')
            elif not section and 9611 <= control < 9611 + len(self.cards):
                open_page('section:' + self.cards[control - 9611])
            elif section and 9611 <= control < 9611 + len(self.slots) and self.slots[control - 9611]:
                s, k = self.slots[control - 9611]
                if s == 'live':
                    set_live(folder, k, next(r for r in self.data['live'] if r['key'] == k)['off'])
                    self.fill()
                else:
                    open_page('%s:%s' % (PREFIX[s], next(r for r in self.data[s] if r['key'] == k).get('page', k)))

    here = os.path.dirname(os.path.abspath(__file__))
    page = Page(window, here, 'Default', '1080i')
    page.doModal()
    del page
