"""What the Link history pages say (board 40 Design/Boards/v1.2/settings-36-link-history-mockups.html): each row is the link itself (file name, quality, site, size,
state), the film small after it. Plain data in, window properties and list rows out."""
import time
from reimagined_words import t

LINK_TONE = {'working': 'g', 'broken': 'r', '': 'y'}
LINK_WORD = {'g': 'Working', 'r': 'Broken', 'y': 'Not checked'}
FILTER_STATE = {'g': 'working', 'r': 'broken', 'y': ''}
FILTERS = ('', 'g', 'r', 'y')
HOME_ROWS, LIST_ROWS, PROVIDER_ROWS = 5, 7, 4      # how many rows each page shows at once
LONG_NAME = 50                                      # a file name longer than this is written smaller, on two lines
KEYS = ('lh.title', 'lh.tone', 'lh.icon', 'lh.head', 'lh.sub', 'lh.button', 'lh.button.k', 'lh.sel', 'lh.n.all', 'lh.n.g', 'lh.n.r', 'lh.n.y', 'lh.cap', 'lh.rows',
        'lh.scroll', 'lh.view', 'lh.note', 'lh.file', 'lh.long', 'lh.what', 'lh.film', 'lh.open', 'lh.found', 'lh.first', 'lh.seen', 'lh.times')


def _blank():
    return dict.fromkeys(KEYS, '')


def quality(said):
    return {'4k': '4K', 'sd': 'SD'}.get(said, said or '')


def tag_of(said):
    """(the small pill's words, how wide it is) for a quality that names a picture size; ('', '') for anything else."""
    word = quality(said)
    if word in ('4K', 'SD'):
        return word, '2'
    if word[:-1].isdigit() and word.endswith('p'):
        return word, '5' if len(word) > 4 else '4'
    return '', ''


def size_of(size):
    size = size or 0
    return '%.1f GB' % (size / float(1 << 30) if size > 1 << 20 else size) if size else ''


def film_of(row):
    """'Heat (1995)' or 'Breaking Bad · S1 E1'."""
    name = row.get('title_name') or ''
    parts = row['title'].split(':')
    if parts[0] == 'episode':
        return t('%s \u00b7 S%s E%s') % (name, parts[2], parts[3]) if name else t('S%s E%s') % (parts[2], parts[3])
    return '%s (%s)' % (name, row['year']) if name and row.get('year') else name


def item(row, names):
    """One link as a row of the lists."""
    tone = LINK_TONE.get(row.get('state') or '', 'y')
    used = [names.get(p['name'], ('', p['name']))[1] for p in row.get('providers') or []]
    site = ''
    if used:
        site = '[B][COLOR FFD1D1D6]%s%s[/COLOR][/B]' % (used[0], ' +%d' % (len(used) - 1) if len(used) > 1 else '')
    tag, width = tag_of(row.get('quality'))
    return {'label': row.get('name') or film_of(row), 'label2': ' \u00b7 '.join(x for x in (site, size_of(row.get('size')), film_of(row)) if x),
            'word': t(LINK_WORD[tone]), 'tone': tone, 'tag': tag, 'tagw': width, 'action': 'link:%s|%s' % (row['title'], row['link'])}


def cap_of(top, total, shown=LIST_ROWS):
    """'1 TO 7 OF 213 · SCROLL FOR MORE' above a list that goes on."""
    if total <= shown:
        return ''
    top = max(1, min(top, total - shown + 1))
    return t('%d TO %d OF %d') % (top, top + shown - 1, total) + ' \u00b7 ' + t('SCROLL FOR MORE')


def _job(out, state):
    """While links are checked the card says how far it is; afterwards, how many titles still wait."""
    if state.get('running') == 'links':
        doing = state.get('doing') or {}
        out.update({'lh.tone': 'bl', 'lh.icon': 'spin', 'lh.head': t('Checking links'), 'lh.sub': t('%d of %d') % (doing.get('n', 1), doing.get('of', 1)),
                    'lh.button': t('Stop'), 'lh.button.k': 'stop'})
    elif state.get('note'):
        out['lh.sub'] = state['note']
    elif state.get('links_left') is not None:
        left = state['links_left']
        out['lh.sub'] = (t('1 title still waiting') if left == 1 else t('%d titles still waiting') % left) if left else t('Every link has been checked today.')


def _menu(out, counts, chosen):
    out.update({'lh.n.all': str(sum(counts.values())), 'lh.n.g': str(counts['g']), 'lh.n.r': str(counts['r']), 'lh.n.y': str(counts['y']), 'lh.sel': chosen or 'all'})


def home(counts, ever, older, rows, names, state):
    """Link history: the newest five. counts: {'g', 'r', 'y'}; ever: every link ever known; older: links kept without a name."""
    total = sum(counts.values())
    out = _blank()
    out.update({'lh.title': t('Link history'), 'lh.tone': 'gy', 'lh.icon': 'clock', 'lh.head': t('%d links') % ever if ever else t('No named links yet'),
                'lh.sub': t('%d can be opened') % total})
    _menu(out, counts, '')
    listed = [item(row, names) for row in rows[:HOME_ROWS]]
    if listed:
        out.update({'lh.cap': t('NEWEST %d OF %d') % (len(listed), total), 'lh.rows': str(len(listed)), 'lh.view': t('View all %d links') % total if total > len(listed) else '',      # all of them stand here already ("View all 1 links", HOME PC)
                    'lh.button': t('Check links'), 'lh.button.k': 'white'})
    else:
        out['lh.note'] = t('%d older links without a name are not shown.') % older if older else t('Nothing to show here.')
    _job(out, state)
    return out, listed


def all_links(counts, chosen, rows, names, state, provider_name='', top=1):
    """All links, or one filter of them, or one provider's. rows: the page of them read so far, the last seen first."""
    total = counts[chosen] if chosen else sum(counts.values())
    out = _blank()
    out.update({'lh.title': t('%s \u00b7 links') % provider_name if provider_name else t('All links'),
                'lh.tone': chosen or 'gy', 'lh.icon': {'': 'clock', 'g': 'link', 'r': 'broken', 'y': 'clock'}[chosen],
                'lh.head': t('%d links') % total, 'lh.sub': t(LINK_WORD[chosen]) if chosen else t('Each link shown once')})
    _menu(out, counts, chosen)
    if sum(counts.values()):
        out.update({'lh.button': t('Check links'), 'lh.button.k': 'white'})
    listed = [item(row, names) for row in rows]
    out['lh.rows'] = str(min(total, LIST_ROWS)) if listed else ''
    out['lh.scroll'] = '1' if total > LIST_ROWS else ''
    out['lh.cap'] = cap_of(top, total)
    if not listed:
        out['lh.note'] = t('Nothing to show here.')
    _job(out, state)
    return out, listed


def one(full, names, state, ago, now):
    """One link: the whole file name, the film, and who found it. `full`: backup_links.one()."""
    tone = LINK_TONE.get(full.get('state') or '', 'y')
    movie = full['title'].split(':')[0] == 'movie'
    out = _blank()
    name = full.get('name') or film_of(full)
    out.update({'lh.title': t('Link'), 'lh.tone': tone, 'lh.icon': 'link', 'lh.head': {'g': t('Working link'), 'r': t('Broken link'), 'y': t('Not checked')}[tone],
                'lh.sub': ' \u00b7 '.join(x for x in (tag_of(full.get('quality'))[0], size_of(full.get('size'))) if x),
                'lh.button': t('Check this link'), 'lh.button.k': 'white', 'lh.open': t('Open the film page') if movie else t('Open the show page'),
                'lh.file': name, 'lh.long': '1' if len(name) > LONG_NAME else '', 'lh.what': t('Film') if movie else t('Episode'), 'lh.film': film_of(full)})
    providers = full.get('providers') or []
    out['lh.found'] = t('FOUND BY 1 PROVIDER') if len(providers) == 1 else t('FOUND BY %d PROVIDERS') % len(providers)
    out['lh.rows'] = str(min(len(providers), PROVIDER_ROWS)) if providers else ''
    out['lh.scroll'] = '1' if len(providers) > PROVIDER_ROWS else ''
    listed = []
    for p in providers:
        section, name = names.get(p['name'], ('', p['name']))
        said = ago(p['last'], now).replace(t('Today, '), t('Today, ').lower(), 1)
        listed.append({'label': name, 'label2': t('Seen %s') % said, 'word': t(LINK_WORD[tone]), 'tone': tone, 'tag': '', 'tagw': '',
                       'action': 'provider:%s:%s' % (section, p['name']) if section else ''})
    out.update({'lh.first': time.strftime('%d.%m.%Y', time.localtime(full['first'])), 'lh.seen': ago(full['last'], now),
                'lh.times': str(max([p['times'] for p in providers] or [1]))})
    if state.get('running') == 'link':
        out.update({'lh.tone': 'bl', 'lh.icon': 'spin', 'lh.head': t('Checking'), 'lh.button': t('Stop'), 'lh.button.k': 'stop'})
    elif state.get('note'):
        out['lh.sub'] = state['note']
    return out, listed
