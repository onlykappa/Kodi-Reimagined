"""What each Providers screen shows (boards settings-27 and settings-29, approved by Sir 2026-12-27). No Kodi window here: screen() gives a plain description that
providers_clean.py draws, so every number can be tested against the rows it opens.

A provider is in one of three groups: green working, red needs a recheck, yellow not checked (never checked, no game on, or switched off); blue while it is checked.
Keys: '' home; 'list:<debrid|hosted|sports|all>:<g|r|y|>'; 'live'; 'p:<section>:<key>'; 'links:<section>:<key>:<filter>'; 'history'; 'all:<filter>';
'link:<title>|<link>'; 'repair'; 'repairs:<section>:<key>'.
Actions (what a press means): 'go:<key>', 'here:<key>' (the same page, filtered), 'check', 'recheck', 'stop', 'checkone', 'repair', 'switch', 'live:<key>',
'checklinks', 'checklink', 'remove', 'film', 'done'."""
import time

import providers_page as pp
import provider_results
import backup_links
from reimagined_words import t

CHECKED = ('debrid', 'sports', 'hosted')      # the order of the rows (board v1.5 mobile-10); the keys stay, so saved results and switches do too
NAMES = {'debrid': 'Torrent providers', 'sports': 'Sports providers', 'hosted': 'Hosted file providers', 'live': 'Live TV providers', 'all': 'All providers'}
PROBLEM = pp.PROBLEMS + ('vpn', 'resting', 'setup')
LINK_TONE = {'working': 'g', 'broken': 'r', '': 'y'}
LINK_WORD = {'g': 'Working', 'r': 'Broken', 'y': 'Not checked'}
FILTER_STATE = {'g': 'working', 'r': 'broken', 'y': ''}
ICONS = {'g': 'shield', 'r': 'no', 'bl': 'spin', 'y': 'ball', 'gy': 'shield'}


def name_of(section):
    """A section's title: the same on every device (board v1.5/mobile-10, which renamed the phone's "Debrid" too)."""
    return NAMES[section]


def icon_of(section):
    import p2p_switch
    if section == 'debrid':
        return 'arrows' if p2p_switch.windows() else 'bolt'
    return {'hosted': 'film', 'sports': 'ball', 'live': 'tv'}[section]


def bucket(section, row, now, doing=None, state_of=None):
    """'g', 'r', 'y' or 'bl'."""
    if doing == (section, row['key']):
        return 'bl'
    current = state_of(section, row, now)
    if current == 'working':
        return 'g'
    return 'r' if current in PROBLEM else 'y'


def word(tone, current, record):
    """The one or two words at the end of a provider's row."""
    if tone == 'bl':
        return t('Checking')
    if tone == 'g':
        return t('Working')
    if current == 'off':
        return t('Off')
    if tone == 'y':
        return t('No games') if current == 'listing' else t('No match') if current == 'unmatched' else t('Not checked')
    if current == 'setup':
        return t('Needs setup')
    if current in ('blocked', 'vpn') or record.get('verdict') == 'refuses':
        return t('Blocked')
    if current == 'resting':
        return t('Resting')
    if record.get('kind') == 'time-limit':
        return t('Too slow')
    return {'changed': t('Site changed'), 'no-seeders': t('No seeders')}.get(record.get('verdict'), t('Failed'))


def providers(world, section):
    """[(section, row, tone)] of one section, or of all of them."""
    sections = CHECKED if section == 'all' else (section,)
    state = world['state']
    doing = state['doing'].get('id')
    return [(s, row, bucket(s, row, world['now'], doing, world['state_of'])) for s in sections for row in world['data'][s]]


def count(found, tone):
    return sum(1 for _, _, x in found if x == tone)


def when(records, now):
    stamps = [r.get('at') or 0 for r in records]
    if stamps and max(stamps):
        newest = max((r for r in records if r.get('at')), key=lambda r: r['at'])
        if newest.get('starter'):
            return pp.checked_when(newest, now)
        said = pp.ago(max(stamps), now)      # 'Today, ...' reads on as 'today, ...'; a month keeps its capital
        return t('Last checked %s') % (said[:1].lower() + said[1:] if said.startswith(t('Today, ')) else said)
    return t('Nothing has been checked yet.')


def _item(action, tone, label, sub, word_=''):
    return {'action': action, 'tone': tone, 'label': label, 'sub': sub, 'word': word_}


def _menu(action, label, n='', tone='', selected=False):
    return {'action': action, 'tone': tone, 'label': label, 'sub': str(n), 'word': '1' if selected else ''}


def screen(key, **more):
    out = {'title': '', 'tone': 'gy', 'icon': 'shield', 'head': '', 'sub': '', 'bar': '', 'menu': [], 'button': None, 'rows': [], 'items': [], 'total': 0,
           'cap': '', 'facts': [], 'factcap': '', 'view': None, 'note': '', 'tiles': [], 'key': key}
    out.update(more)
    return out


def _line(found, listing=()):
    """'21 working · 11 recheck' as (words, count, tone) parts, the ones that are nought left out."""
    games = sum(1 for _, row, tone in found if tone == 'y' and row.get('state') == 'listing')
    unmatched = sum(1 for _, row, tone in found if tone == 'y' and row.get('state') == 'unmatched')
    parts = [(t('%d working'), count(found, 'g'), 'g'), (t('%d recheck'), count(found, 'r'), 'r'), (t('%d not checked'), count(found, 'y') - games - unmatched, 'y'),
             (t('%d no match'), unmatched, 'y'), (t('%d no games'), games, 'y')]
    colour = {'g': 'FF30D158', 'r': 'FFFF453A', 'y': 'FFFFD60A'}
    return ' \u00b7 '.join('[COLOR %s]%s[/COLOR]' % (colour[tone], words % n) for words, n, tone in parts if n)


def _checking(world, out):
    """The blue card while a check or a repair runs."""
    state = world['state']
    doing = state['doing']
    found = providers(world, 'all')
    n, of = doing.get('n', 1), doing.get('of', 1)
    out.update(tone='bl', icon='spin', head=t('Checking %s') % doing.get('name', '') if doing.get('name') else t('Checking'), sub=t('%d of %d') % (n, of),
               bar=str(max(1, min(10, int(round(10.0 * n / max(1, of)))))), button=('stop', t('Stop')))
    out['menu'] = [_menu('', t('Working'), count(found, 'g'), 'g'), _menu('', t('Needs recheck'), count(found, 'r'), 'r'), _menu('', t('Not checked'), count(found, 'y'), 'y'),
                   _menu('', t('Checking'), count(found, 'bl'), 'bl')]


def home(world):
    import link_history
    found = providers(world, 'all')
    records = [row['record'] for _, row, _ in found]
    working = count(found, 'g')
    said = t('%d providers working') % working if any(r.get('at') for r in records) else t('%d providers checked') % 0      # before a first check nothing is known to work or not
    out = screen('', title=t('Providers'), tone='g' if working else 'gy', head=said, sub=when(records, world['now']), button=('check', t('Check all')))
    out['menu'] = [_menu('go:list:all:g', t('Working'), working, 'g'), _menu('go:list:all:r', t('Needs recheck'), count(found, 'r'), 'r'),
                   _menu('go:list:all:y', t('Not checked'), count(found, 'y'), 'y'), _menu('go:list:all:', t('All providers'), len(found))]
    if world.get('own_repairs'):
        out['sub'] = t('Kodi repaired %d on its own today') % world['own_repairs']
    if world.get('repaired'):
        out['menu'].append(_menu('go:repair', t('Last repair')))
    if world['state']['running'] not in ('', 'link', 'links'):
        _checking(world, out)
    for section in CHECKED:
        here = [x for x in found if x[0] == section]
        busy = world['state']['doing'].get('id', ('',))[0] == section
        line = '[COLOR FF64B5FF]%s[/COLOR]' % t('Checking now') if busy else _line(here)
        # A section with sites still to come in this run says so (board settings-27, screen 2); one the run does not ask stays as it was.
        if not busy and world['state']['running'] not in ('', 'link', 'links') and any(s == section for s, _ in world['state'].get('left') or ()):
            line = '[COLOR FFFFD60A]%s[/COLOR]' % t('Waiting')
        out['rows'].append(_item('go:list:%s:' % section, 'bl' if busy else 'gy', t(name_of(section)), line, icon_of(section)))
    out['rows'].append(_item('go:live', 'gy', t(NAMES['live']), t('%d channel lists on') % sum(1 for r in world['data']['live'] if not r['off']), 'tv'))
    folder = world['folder']
    out['tiles'] = [('go:all:g', 'g', str(backup_links.page(folder, count=0, state='working')[0]), t('working links')),
                    ('go:history', 'gy', str(link_history.total(folder)), t('link history'))]
    out['tiles'] += _saved_links_tile(world)      # boards settings-34 and mobile-19: the Saved links card, beside them or under them
    return out


def _saved_links_tile(world):
    """[how many links are saved, and where]; [] when that cannot be read, never a broken Providers page."""
    try:
        import links_data
        from reimagined_words import thousands
        saved = links_data.saved_state(world['profile'])
        on_drive = saved.get('has_google_drive_account') and saved.get('save_to_drive') and saved.get('last_successful_save')
        said = t('saved links \u00b7 also on Google Drive') if on_drive else t('saved links \u00b7 on this phone') if world.get('phone') else t('saved links \u00b7 on this device')
        return [('go:saved_links', 'bl', thousands(int(saved.get('unique_links') or 0)), said)]
    except Exception as error:      # noqa: BLE001
        import quiet
        quiet.note('saved links card', error)
        return []


def _sorted(found, now):
    order = {'bl': 0, 'r': 1, 'g': 2, 'y': 3}
    return sorted(found, key=lambda x: order[x[2]])


def listing(world, section, chosen):
    found = providers(world, section)
    shown = [x for x in found if not chosen or x[2] == chosen or (x[2] == 'bl' and chosen == 'r')]
    titles = {'g': t('%d working'), 'r': t('%d need a recheck'), 'y': t('%d not checked'), '': t('%d providers')}
    head = titles[chosen] % len(shown)
    out = screen('list:%s:%s' % (section, chosen), title=t(name_of(section)), tone={'r': 'r', 'y': 'y', 'g': 'g'}.get(chosen, 'gy'), icon={'r': 'no', 'g': 'shield'}.get(chosen, 'shield'),
                 head=head, sub=t('%d providers') % len(found))
    if section == 'all' and not chosen:
        out['sub'] = ' \u00b7 '.join(titles[c] % count(found, c) for c in ('g', 'r', 'y'))
    if section == 'sports':
        out['icon'] = 'ball'
        idle = sum(1 for _, row, tone in found if tone == 'y' and row.get('state') == 'listing')
        if chosen == 'y' and idle and idle == len(shown):
            out.update(head=t('No games right now'), sub=t('%d of %d sites') % (idle, len(found)))
    base = 'here:list:%s:' % section
    label_y = t('No games') if section == 'sports' else t('Not checked')
    out['menu'] = [_menu(base + 'g', t('Working'), count(found, 'g'), 'g', chosen == 'g'), _menu(base + 'r', t('Needs recheck'), count(found, 'r'), 'r', chosen == 'r'),
                   _menu(base + 'y', label_y, count(found, 'y'), 'y', chosen == 'y'), _menu(base, t('All'), len(found), '', not chosen)]
    out['button'] = ('recheck', t('Recheck these')) if chosen == 'r' and shown else ('check', t('Check all') if not chosen else t('Check again'))
    for s, row, tone in _sorted(shown, world['now']):
        current = world['state_of'](s, row, world['now'])
        if section == 'all':
            sub = t(name_of(s))
        elif current == 'listing':
            sub = t('No live games now, try again later \u00b7 %s') % pp.clock_of(row['record'].get('at', 0))
        else:
            sub = world['row_line'](s, row)
        out['items'].append(_item('go:p:%s:%s' % (s, row['key']), tone, row['name'], sub, word(tone, current, row['record'])))
    skipped = sum(1 for i in out['items'] if i['sub'] == t('Only used without a debrid service'))
    if section == 'hosted' and not chosen and skipped:
        out.update(head=t('%d sites not asked') % skipped, sub=t('%d sites') % len(found))
    if world['state']['running'] not in ('', 'link', 'links'):
        _checking(world, out)
    out['total'] = len(out['items'])
    if not out['items']:
        out['note'] = t('Nothing to show here.')
    return out


def live(world):
    rows = world['data']['live']
    on = sum(1 for r in rows if not r['off'])
    out = screen('live', title=t(NAMES['live']), icon='tv', head=t('%d channel lists on') % on, sub=t('There is no check for them yet, so this page says nothing about whether they work.'))
    out['items'] = [_item('live:%s' % r['key'], 'gy' if r['off'] else 'g', r['name'], world['row_line']('live', r), t('Off') if r['off'] else t('On')) for r in rows]
    out['total'] = len(rows)
    return out


def _find(world, section, key):
    return next((r for r in world['data'].get(section, []) if r['key'] == key), None)


def _link_counts(folder, provider=None):
    return {tone: backup_links.page(folder, count=0, provider=provider, state=state)[0] for tone, state in FILTER_STATE.items()}


def provider(world, section, key):
    row = _find(world, section, key)
    if row is None:
        return None
    state, record = world['state'], row['record']
    tone = bucket(section, row, world['now'], state['doing'].get('id'), world['state_of'])
    current = world['state_of'](section, row, world['now'])
    out = screen('p:%s:%s' % (section, key), title=row['name'], tone=tone if tone != 'y' else 'y', icon={'g': 'shield', 'r': 'no', 'bl': 'spin'}.get(tone, 'shield'),
                 head=word(tone, current, record), sub=world['covers'](section, row), button=('checkone', t('Check again')))
    out['menu'] = [_menu('switch', t('Use for streaming'), t('Off') if row['off'] else t('On')), _menu('repair', t('Repair'))]
    past = provider_results.repairs(world['profile'], section, key)
    if past:
        out['menu'].append(_menu('go:repairs:%s:%s' % (section, key), t('Repair history'), len(past)))
    if state['running'] and state['doing'].get('id') == (section, key):
        out['button'] = ('stop', t('Stop'))
    counts = _link_counts(world['folder'], key)
    total = sum(counts.values())
    if state.get('note') and not state['running']:      # what the last press came to, where it can be seen
        out['sub'] = state['note']
    if total:
        out['cap'] = t('ITS LINKS')
        for tone_, label, sub in (('g', t('%d working'), t('Seen in the last check')), ('r', t('%d broken'), t('No longer found when checked')), ('y', t('%d not checked'), t('Found earlier'))):
            out['items'].append(_item('go:links:%s:%s:%s' % (section, key, tone_), tone_, label % counts[tone_], sub))
        if total > 1:      # the row of a single link leads to it already
            out['view'] = ('go:links:%s:%s:' % (section, key), t('View all %d links') % total)
    else:
        out['note'] = world['what'](section, row)
    if record.get('at'):
        if record.get('test_title') or record.get('title'):
            out['facts'].append((t('Tested with'), record.get('test_title') or record.get('title')))
        number = record.get('found', record.get('listed'))
        if number is not None:
            out['facts'].append((t('Results'), str(number)))
        out['facts'].append((t('Checked'), pp.checked_when(record, world['now'], short=bool(world.get('phone')))))
        out['factcap'] = t('LAST CHECK')
    out['total'] = len(out['items'])
    return out


def _link_item(row):
    tone = LINK_TONE.get(row.get('state') or '', 'y')
    name = row['title_name'] or row['name']
    parts = row['title'].split(':')
    if parts[0] == 'episode':
        name = t('%s \u00b7 S%s E%s') % (name, parts[2], parts[3])
    elif row['year']:
        name = '%s (%s)' % (name, row['year'])
    size = row['size'] or 0
    used = len(row['providers'])
    sub = ' \u00b7 '.join(x for x in (_quality(row['quality']), '%.1f GB' % (size / float(1 << 30) if size > 1 << 20 else size) if size else '',
                                        t('Used by 1 provider') if used == 1 else t('Used by %d providers') % used) if x)
    return _item('go:link:%s|%s' % (row['title'], row['link']), tone, name, sub, t(LINK_WORD[tone]))


def link_rows(folder, offset, count_, provider_=None, chosen=''):
    """(total, the items of one page): for the long lists, read as the ring gets near the end."""
    total, rows = backup_links.page(folder, offset, count_, provider_, FILTER_STATE.get(chosen))
    return total, [_link_item(r) for r in rows]


def links(world, key, section='', provider_='', chosen=''):
    """A provider's links, or all of them."""
    folder = world['folder']
    row = _find(world, section, provider_) if provider_ else None
    counts = _link_counts(folder, provider_ or None)
    total = sum(counts.values())
    name = row['name'] if row else ''
    out = screen(key, title=t('%s \u00b7 links') % name if name else t('All links'), tone='g' if name else 'gy', icon='link' if name else 'clock', head=t('%d links') % total,
                 sub=t('Each link shown once'))
    base = 'here:links:%s:%s:' % (section, provider_) if provider_ else 'here:all:'
    out['menu'] = [_menu(base, t('All'), total, '', not chosen)] + [_menu(base + tone, t(LINK_WORD[tone]), counts[tone], tone, chosen == tone) for tone in ('g', 'r', 'y')]
    if total:
        out['button'] = ('checklinks', t('Check links'))
    out['total'], out['items'] = link_rows(folder, 0, backup_links.PAGE, provider_ or None, chosen)
    out['pager'] = (provider_ or None, chosen)
    if not out['items']:
        out['note'] = t('Nothing to show here.')
    return _job(world, out)


def _job(world, out):
    """While links are checked, the card says how far it is."""
    state = world['state']
    if state['running'] == 'links':
        doing = state['doing']
        out.update(tone='bl', icon='spin', head=t('Checking links'), sub=t('%d of %d') % (doing.get('n', 1), doing.get('of', 1)), button=('stop', t('Stop')))
    elif state.get('links_left') is not None:
        out['sub'] = (t('1 title still waiting') if state['links_left'] == 1 else t('%d titles still waiting') % state['links_left']) if state['links_left'] else t('Every link has been checked today.')
    return out


def older_links(folder):
    """Links remembered before they were kept with a name."""
    import link_history
    return max(0, len(link_history.load(folder)) - backup_links.page(folder, count=0)[0])


def history(world):
    folder = world['folder']
    counts = _link_counts(folder)
    total = sum(counts.values())      # the saved links: the ones that can be opened
    size = backup_links.size(folder)
    import link_history
    ever = link_history.total(folder)
    out = screen('history', title=t('Link history'), icon='clock', head=t('%d links') % ever if ever else t('No named links yet'),
                 sub='[CR]'.join((t('%d can be opened') % total, t('Room for %s \u00b7 %d KB') % ('{:,}'.format(backup_links.LIMIT), size // 1024))))
    out['menu'] = [_menu('go:all:', t('All'), total, '', True)] + [_menu('go:all:' + tone, t(LINK_WORD[tone]), counts[tone], tone) for tone in ('g', 'r', 'y')]
    newest = link_rows(folder, 0, 5)[1]
    if newest:
        out['cap'] = t('NEWEST %d OF %d') % (len(newest), total)
        out['items'], out['total'] = newest, len(newest)
        if total > len(newest):      # else all of them stand here
            out['view'] = ('go:all:', t('View all %d links') % total)
        out['button'] = ('checklinks', t('Check links'))
    elif older_links(folder):
        out['note'] = t('%d older links without a name are not shown.') % older_links(folder)
    else:
        out['note'] = t('Nothing to show here.')
    return _job(world, out)


def one_link(world, title, link):
    full = backup_links.one(world['folder'], title, link)
    if full is None:
        return None
    tone = LINK_TONE.get(full['state'] or '', 'y')
    parts = title.split(':')
    size = full['size'] or 0
    out = screen('link:%s|%s' % (title, link), title=full['title_name'] or full['name'], tone=tone, icon='link',
                 head={'g': t('Working link'), 'r': t('Broken link'), 'y': t('Not checked')}[tone],
                 sub=' \u00b7 '.join(x for x in (full['year'] if parts[0] == 'movie' else t('S%s E%s') % (parts[2], parts[3]), _quality(full['quality']),
                                                  '%.1f GB' % (size / float(1 << 30) if size > 1 << 20 else size) if size else '') if x),
                 button=('checklink', t('Check this link')))
    out['menu'] = [_menu('film', t('Open the film page') if parts[0] == 'movie' else t('Open the show page')), _menu('remove', t('Remove from history'))]
    names = world['names']
    found = full['providers']
    out['cap'] = t('FOUND BY 1 PROVIDER') if len(found) == 1 else t('FOUND BY %d PROVIDERS') % len(found)
    for p in found:
        section = next((s for s in CHECKED if _find(world, s, p['name'])), '')
        out['items'].append(_item('go:p:%s:%s' % (section, p['name']) if section else '', tone, names.get(p['name'], p['name']),
                                  t('Seen %s') % pp.ago(p['last'], world['now']).replace(t('Today, '), t('Today, ').lower(), 1), t(LINK_WORD[tone])))
    out['factcap'] = t('HISTORY')
    out['facts'] = [(t('First found'), time.strftime('%d.%m.%Y', time.localtime(full['first']))), (t('Last seen'), pp.ago(full['last'], world['now'])),
                    (t('Times seen'), str(max([p['times'] for p in found] or [1])))]
    out['total'] = len(out['items'])
    state = world['state']
    if state['running'] == 'link':
        out.update(tone='bl', icon='spin', head=t('Checking'), button=('stop', t('Stop')))
    elif state.get('note'):
        out['sub'] = state['note']
    return out


def repair(world):
    """The repair while it runs, and what it came to."""
    state = world['state']
    names = world['names']
    if state['running'] and state.get('repairing'):
        doing = state['doing']
        n, of = doing.get('n', 1), doing.get('of', 1)
        items = state['repairing']
        done = dict(state.get('outcomes') or {})
        done.pop(doing.get('id'), None)      # a silent site asked once more is being checked again, not done
        fixed = sum(1 for v in done.values() if v)
        out = screen('repair', title=t('Repair'), tone='bl', icon='spin', head=t('Repairing %s') % doing.get('name', ''), sub=t('%d of %d \u00b7 one at a time') % (n, of),
                     bar=str(max(1, min(10, int(round(10.0 * n / max(1, of)))))), button=('stop', t('Stop')))
        out['menu'] = [_menu('', t('Fixed'), fixed, 'g'), _menu('', t('Still down'), len(done) - fixed, 'r'), _menu('', t('Checking'), 1, 'bl'),
                       _menu('', t('Waiting'), max(0, len(items) - len(done) - 1), 'y')]
        for s, k in items:
            name = names.get(k, k)
            if (s, k) in done:
                row = _find(world, s, k)
                out['items'].append(_item('', 'g' if done[(s, k)] else 'r', name, world['row_line'](s, row) if row else '', t('Fixed') if done[(s, k)] else t('Down', 'site')))
            elif doing.get('id') == (s, k):
                out['items'].append(_item('', 'bl', name, t('Looking for a new address'), t('Checking')))
            else:
                out['items'].append(_item('', 'y', name, t('Next'), t('Waiting')))
        out['total'] = len(out['items'])
        return out
    done = provider_results.done(world['profile'])
    groups = {'fixed': [k for k, v in done.items() if v in ('fixed', 'works')], 'refuses': [k for k, v in done.items() if v == 'refuses']}
    groups['down'] = [k for k in done if k not in groups['fixed'] and k not in groups['refuses']]
    out = screen('repair', title=t('Repair'), tone='g' if groups['fixed'] else 'r', icon='wrench' if done else 'shield',
                 head=t('%d fixed, %d down, %d refuse us') % (len(groups['fixed']), len(groups['down']), len(groups['refuses'])) if done else t('Nothing has been repaired yet.'),
                 sub=t('%d sites') % len(done) if done else '', button=('done', t('Done')))
    at = provider_results.last_run(world['profile']).get('at')
    if done and at:
        out['sub'] += ' \u00b7 ' + pp.ago(at, world['now']).replace(t('Today, '), t('Today, ').lower(), 1)
    out['menu'] = [_menu('', t('Fixed'), len(groups['fixed']), 'g'), _menu('', t('Still down'), len(groups['down']), 'r'), _menu('', t('Refuse us'), len(groups['refuses']), 'r')]
    for kind, tone, label in (('fixed', 'g', t('Fixed')), ('down', 'r', t('Down', 'site')), ('refuses', 'r', t('Blocked'))):
        for name in groups[kind]:
            section, _, key = name.partition(':')
            row = _find(world, section, key)
            word_ = t('Needs setup') if row and world['state_of'](section, row, world['now']) == 'setup' else label
            out['items'].append(_item('go:p:%s:%s' % (section, key), tone, names.get(key, key), world['row_line'](section, row) if row else '', word_))
    out['total'] = len(out['items'])
    return out


HOW = {'again': 'Checked again', 'moved': 'Went to its new address', 'back': 'Went back to the last good address', 'own': 'Went back to its own address',
       'none': 'No new address found', 'offline': 'Could not look'}


def repairs(world, section, key):
    row = _find(world, section, key)
    if row is None:
        return None
    current = world['state_of'](section, row, world['now'])
    tone = bucket(section, row, world['now'], None, world['state_of'])
    out = screen('repairs:%s:%s' % (section, key), title=row['name'], tone=tone, icon='no' if tone == 'r' else 'shield', head=t('Down', 'site') if tone == 'r' else word(tone, current, row['record']),
                 sub=when([row['record']], world['now']), button=('repair', t('Repair now')), cap=t('REPAIR HISTORY'))
    past = provider_results.repairs(world['profile'], section, key)
    out['menu'] = [_menu('switch', t('Use for streaming'), t('Off') if row['off'] else t('On')), _menu('', t('Repair history'), len(past))]
    for at, how, outcome in past:
        good = outcome in ('fixed', 'works')
        out['items'].append(_item('', 'g' if good else 'r', pp.ago(at, world['now']), t(HOW[how]), t('Fixed') if good else t('Down', 'site')))
    out['total'] = len(out['items'])
    return out


def build(world, key):
    """The screen for a key; None when what it names is gone."""
    screen_ = _build(world, key)
    if screen_ and world['state'].get('elsewhere') and (not key or key.startswith(('list:', 'p:'))):      # a check left running by an earlier window
        screen_.update(sub=t('A check is still running'), button=('halt', t('Stop')))
    return screen_


def _quality(said):
    return {'4k': '4K', 'sd': 'SD'}.get(said, said)


def _build(world, key):
    kind, _, rest = key.partition(':')
    if not kind:
        return home(world)
    if kind == 'list':
        section, _, chosen = rest.partition(':')
        return listing(world, section, chosen)
    if kind == 'live':
        return live(world)
    if kind == 'p':
        return provider(world, *rest.split(':', 1))
    if kind == 'links':
        section, name, chosen = rest.split(':', 2)
        return links(world, key, section, name, chosen)
    if kind == 'all':
        return links(world, key, chosen=rest)
    if kind == 'history':
        return history(world)
    if kind == 'link':
        title, _, link = rest.partition('|')
        return one_link(world, title, link)
    if kind == 'repair':
        return repair(world)
    if kind == 'repairs':
        return repairs(world, *rest.split(':', 1))
    return None
