"""Live page redesign, data side (owner-approved mockup docs/design/live-page-redesign-mockups.html, 2026-12-08; DEC-082 follow-up). No Kodi imports.

Turns the playlist's channels into what the new Live page shows: clean names, duplicates merged to the best source, a category for every channel, Local (matched
to one area the person types), the main-channel quick picks (ABC, CNN, Fox, Discovery, ...), and the person's own choice of which channels show.
`build()` is the one call the page makes; `catalog()` is what the Edit page lists (every channel, no guide). Files stay in live_tv.json (the profile, never Git).

Which channels show: `chosen` in live_tv.json is the list of keys the person picked on the Edit page. Until they pick, a small playlist (<= SMALL) shows everything
and a big one shows the main channels + local + favourites, so a 3,000-channel list never opens as a wall.
"""
import re
import time

import live_playlist as lp
import live_tv as lt
from reimagined_words import t

SMALL = 250
CATS = (('news', 'News'), ('movies', 'Movies'), ('series', 'Series'), ('kids', 'Kids'), ('docs', 'Documentary'),
        ('music', 'Music'), ('ent', 'Entertainment'), ('other', 'Everything else'))
CAT_NAME = dict(CATS)
SHOWN_CATS = ('news', 'movies', 'series', 'kids', 'docs', 'music', 'ent')   # the For you blocks after Local and Sports, in this order
PACKS = (('broadcast', 'Broadcast networks', 'ABC, CBS, NBC, Fox, PBS, The CW', ('abc', 'cbs', 'nbc', 'fox', 'pbs', 'cw', 'the cw')),
         ('news', 'National news', 'CNN, Fox News, MSNBC, CNBC, BBC News, Al Jazeera', ('cnn', 'fox news', 'msnbc', 'cnbc', 'bbc news', 'bbc world news', 'al jazeera', 'al jazeera english',
                                                                                                     # free channels the networks run themselves (alternatives, shown under their own names)
                                                                                                     'abc news live', 'cbs news 24 7', 'nbc news now', 'bbc news north america', 'bloomberg', 'fox weather', 'cnn headlines')),
         ('docs', 'Documentary and lifestyle', 'Discovery, Animal Planet, TLC, HGTV, History, National Geographic, A&E',
          ('discovery', 'animal planet', 'tlc', 'hgtv', 'history', 'national geographic', 'nat geo', 'ae', 'a and e')),
         ('kids', 'Kids', 'Nickelodeon, Cartoon Network, Disney Channel', ('nickelodeon', 'nick', 'cartoon network', 'disney', 'disney channel', 'nickelodeon pluto', 'pbs kids')),
         ('movies', 'Movie channels', 'HBO, AMC, TCM', ('hbo', 'amc', 'tcm', 'turner classic movies')))
PACK_NAME = {p[0]: p[1] for p in PACKS}
_NOISE = {'hd', 'fhd', 'uhd', 'sd', '4k', 'hevc', 'east', 'west', 'us', 'usa', 'live', 'channel', 'network', 'tv', 'hdtv', 'eastern', 'pacific'}
_PREFIX = re.compile(r'^\s*[A-Za-z]{2,3}\s*[:|]\s*')
_TRAIL = re.compile(r'\s+(?:HD|FHD|UHD|SD|4K|HEVC|HDTV|\d{3,4}[pi]|[\d.]+\s?fps|raw|backup|vip)\s*$', re.I)
_TAG = re.compile(r'\s*[\[\(][^\]\)]*(?:hd|sd|4k|\d{3,4}[pi]|fps|sub|dub|vip|backup|hevc|raw|low|multi)[^\]\)]*[\]\)]\s*', re.I)
_QNUM = re.compile(r'(\d{3,4})p')
_WEATHER = re.compile(r'weather|forecast|radar|council|community|public access|city hall|government|town|county', re.I)
GROUP_CAT = (('news', r'news|noticias|weather'), ('movies', r'movie|film|cinema'), ('series', r'series|drama|sitcom|serie'), ('kids', r'kid|child|cartoon|junior|animation'),
             ('docs', r'document|science|nature|history|education|lifestyle|travel|cooking|outdoor'), ('music', r'music|radio|musica'), ('ent', r'entertain|general|comedy|classic|culture|family|variety|relax'))
NAME_CAT = (('sports', lp.SPORT_NAME),
            ('news', r'\bnews\b|cnn|msnbc|cnbc|bbc world|al jazeera|weather'), ('kids', r'nickelodeon|cartoon|disney|kids|junior|toons'),
            ('movies', r'\bhbo\b|\bamc\b|\btcm\b|movies?|cinema|film'), ('docs', r'discovery|animal planet|national geographic|\bhistory\b|hgtv|\btlc\b|documentary'),
            ('music', r'\bmtv\b|music|\bradio\b|hits'))


def clean_name(name):
    """The name as the page shows it: no country prefix ("US| ABC"), no trailing HD tag. The raw name stays in the playlist and the log."""
    name = _PREFIX.sub('', str(name or '')).strip()
    name = _TAG.sub(' ', name).strip()
    while True:
        shorter = _TRAIL.sub('', name).strip()
        if shorter == name:
            break
        name = shorter
    return re.sub(r'\s{2,}', ' ', name) or str(name or '')


def norm(name):
    """A name reduced for matching: lower case, no brackets, no quality or region words, '&' as 'and'."""
    text = re.sub(r'[\(\[].*?[\)\]]', ' ', clean_name(name).lower().replace('&', ' and '))
    words = [w for w in re.findall(r'[a-z0-9]+', text) if w not in _NOISE]
    return ' '.join(words)


_ALIAS = {}
for _id, _n, _s, _al in PACKS:
    for _a in _al:
        _ALIAS.setdefault(norm(_a) if norm(_a) else _a, _id)
_ALIAS['a and e'] = 'docs'
_ALIAS['ae'] = 'docs'


# Owner (2026-12-09, twice: "broadcasts, documentary and movie channels dont work, the pills wont switch on"): the free lists carry no national ABC, CBS, NBC, Fox, PBS, Discovery, History, A&E,
# AMC or HBO feed, only stations and brand-named channels, so an exact-name match left three of the six switches with nothing to switch. These patterns put the brand's own stations
# ("ABC 7 New York", "FOX 25 Boston", "PBS KET2") and brand-named channels ("History Hit", "AMC Thrillers") under their switch. A pack's exact names still win, and "CBS News Boston",
# "Foxtel" and "CNN Turk" stay out.
_LOOSE = (('broadcast', re.compile(r'(?<![a-z0-9])(?:abc|cbs|nbc|fox|cw)\s+\d{1,2}(?![a-z0-9])|^(?:abc|cbs|nbc|fox)\s*\(|^pbs(?![a-z0-9])')),
          ('docs', re.compile(r'^(?:discovery|animal planet|tlc|hgtv|history|a and e|national geographic|nat geo)(?![a-z0-9])')),
          ('movies', re.compile(r'^(?:hbo|amc|tcm|turner classic movies)(?![a-z0-9])')))


def pack_of(channel):
    """The quick-pick pack a channel belongs to, or ''. The reduced name matches a pack's names exactly (CNN, ESPN2, ...); failing that, a station or channel named after a broadcast, documentary
    or movie brand belongs to that switch (_LOOSE)."""
    name = norm(channel.get('name'))
    if name in _ALIAS:
        return _ALIAS[name]
    shown = clean_name(channel.get('name')).lower()        # brackets are kept here: "ABC (WPLG-DT1) Miami FL"
    for pid, pattern in _LOOSE:
        if pattern.search(name) or pattern.search(shown):
            return pid
    return ''


def category_of(channel):
    group = (channel.get('group') or '').lower()
    if lp.category(channel) == lp.SPORTS:
        return 'sports'
    if pack_of(channel):
        return {'broadcast': 'ent'}.get(pack_of(channel), pack_of(channel))
    name = (channel.get('name') or '').lower()
    for cat, pattern in NAME_CAT:
        if re.search(pattern, name):
            return cat
    for cat, pattern in GROUP_CAT:
        if re.search(pattern, group):
            return cat
    return 'other'


# Other names a market goes by in playlists: abbreviations and the call signs of its main stations. Short list for the biggest markets; any other area still
# matches by its own name. Measured with scripts/measure_local_match.py.
MARKETS = {
    'new york': ('nyc', 'ny1', 'wabc', 'wnbc', 'wcbs', 'wnyw', 'wpix'), 'los angeles': ('la', 'kabc', 'kcbs', 'knbc', 'ktla', 'kttv'),
    'chicago': ('wls', 'wgn', 'wmaq', 'wbbm', 'wfld'), 'houston': ('khou', 'ktrk', 'kprc', 'kriv'), 'dallas': ('wfaa', 'kdfw', 'kxas', 'dfw'),
    'miami': ('south florida', 'wsvn', 'wplg', 'wtvj'), 'atlanta': ('wsb', 'wxia', '11alive', 'wgcl'), 'boston': ('wcvb', 'wbz', 'whdh'),
    'seattle': ('king', 'komo', 'kiro'), 'denver': ('denver7', 'kusa', 'kmgh', 'kdvr'), 'philadelphia': ('philly', 'wpvi', 'kyw', 'wcau'),
    'san francisco': ('kgo', 'ktvu', 'kpix', 'bay area'), 'washington': ('wusa', 'wjla', 'wrc', 'dc'), 'phoenix': ('kpnx', 'knxv', 'kttv'),
    'detroit': ('wxyz', 'wdiv', 'wjbk'), 'minneapolis': ('kstp', 'kare', 'wcco', 'twin cities'), 'tampa': ('wfla', 'wtsp', 'wfts'),
}
_NOT_LOCAL = ('sports', 'series', 'movies', 'kids', 'music')


def _word(term, text):
    return re.search(r'(?<![a-z0-9])%s(?![a-z0-9])' % re.escape(term), text) is not None


def local_match(channel, area):
    """True when the channel's name or group names the person's area (whole words, so 'Springfield' does not match 'Springfieldia'), or one of that market's
    usual short names or call signs. A sports, series, film, kids or music channel is never "local news" even if it names the city."""
    area = (area or '').split(',')[0].strip().lower()     # "Spokane, WA" is the city Spokane
    if len(area) < 3:
        return False
    text = ('%s %s' % (channel.get('name', ''), channel.get('group', ''))).lower()
    if category_of(channel) in _NOT_LOCAL:
        return False
    import live_providers as pv
    terms = tuple(MARKETS.get(area, ())) + tuple(c for c, *_ in dict(pv.ls.MARKETS).get(pv.market_of(area), ((), ()))[1])    # plus the call signs of the market's stations
    return _word(area, text) or any(_word(t, text) for t in terms)


def quality_rank(channel):
    m = _QNUM.search(channel.get('quality') or '')
    return int(m.group(1)) if m else 0


def merge(channels, health=None, now=None):
    """One entry per channel: duplicates (same reduced name) become the best source. Order of preference: not dead, then the highest picture quality, then not
    recently failed, then playlist order (the person's own playlists come first). 'ver' counts the sources, 'alts' keeps the other addresses in the order a failed
    channel should try them, 'srcs' says which provider each address is from."""
    import live_health
    groups, order = {}, []
    for n, c in enumerate(channels):
        k = norm(c.get('name')) or c.get('url')
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append((n, c))
    out = []
    for k in order:
        ranked = sorted(groups[k], key=lambda x: (live_health.state(health, x[1]['url'], now) == 2, -quality_rank(x[1]), live_health.state(health, x[1]['url'], now), x[0]))
        c = dict(ranked[0][1], ver=len(ranked), alts=[x[1]['url'] for x in ranked[1:] if x[1]['url'] != ranked[0][1]['url']])
        c['srcs'] = {x[1]['url']: x[1].get('src', '') for x in ranked}
        c['display'] = clean_name(c['name'])
        c['cat'] = category_of(c)
        c['pack'] = pack_of(c)
        if c['cat'] == 'sports':
            continue      # owner, 2026-12-09: sports channels are not part of Live (Library › Sports has them); not shown, not counted, not on Edit
        out.append(c)
    return out


def default_chosen(channels, area='', favs=()):
    """The keys shown before the person has chosen: all of a small playlist, else the main channels, the local ones and the favourites."""
    if len(channels) <= SMALL:
        return {lt.key_of(c) for c in channels}
    return {lt.key_of(c) for c in channels if c.get('pack') or local_match(c, area) or lt.key_of(c) in set(favs)}


def chosen(profile, channels, area=''):
    data = lt.load(profile)
    if 'chosen' in data:
        return set(data['chosen'])
    return default_chosen(channels, area, data.get('fav', []))


def set_chosen(profile, keys):
    data = lt.load(profile)
    data['chosen'] = sorted(set(keys))
    lt.save(profile, data)


def settings(profile):
    data = lt.load(profile)
    return {'area': data.get('area', ''), 'hide_dead': data.get('hide_dead', True), 'last': data.get('last', ''), 'frames': bool(data.get('frames', False))}


def push_recent(old, key, keep=3):
    """The channels played last, newest first, each once: Quick switch on the Windows Live page."""
    out = [key] + [k for k in (old if isinstance(old, list) else []) if k != key]
    return out[:keep]


def get_setting(profile, key, default=None):
    return lt.load(profile).get(key, default)


def set_setting(profile, key, value):
    data = lt.load(profile)
    data[key] = value
    lt.save(profile, data)


def reset_choice(profile):
    data = lt.load(profile)
    data.pop('chosen', None)
    lt.save(profile, data)


def _channels(profile, request, now, saved_ok=False):
    """(playlist name, channels of every source, the sources that answered, how many failed). Sources: the person's playlists, then the built-in providers.
    saved_ok: use the saved copy of each list whatever its age and download nothing (the page's first draw; a source with no copy at all is fetched as usual)."""
    lists = lt.sources(profile)
    raw, answered = [], []
    name = (lt.playlists(profile) or [{}])[0].get('name') or t('Live channels')

    def one(pl):
        try:
            if saved_ok:
                try:
                    return lt.fetch(profile, pl, request, now, saved_ok=True)
                except OSError:
                    pass                      # nothing saved for this source yet: the normal fetch below
            return lt.fetch(profile, pl, request, now)
        except OSError:
            return None
    if len(lists) > 1:                             # a dozen providers: read them side by side, never one after the other (each can take seconds)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as pool:
            got = list(pool.map(one, lists))
    else:
        got = [one(pl) for pl in lists]
    for pl, chans in zip(lists, got):               # in list order, so the person's playlists still rank first
        if chans is not None:
            raw += chans
            answered.append(pl)
    return name, raw, answered, len(lists) - len(answered)


def catalog(profile, request=lt.default_request, now=None):
    """For the Edit page: every channel (merged), each with `on`, plus the totals. No guide, no network beyond the playlist (cached while fresh)."""
    now = time.time() if now is None else now
    name, raw, _answered, failed = _channels(profile, request, now)
    chans = merge(raw, lt.load(profile).get('health'), now)
    st = settings(profile)
    on = chosen(profile, chans, st['area'])
    fails = lt.load(profile).get('fails', {})
    for c in chans:
        k = lt.key_of(c)
        c['key'] = k
        c['on'] = k in on
        c['dead'] = int(fails.get(k, 0)) >= lt.DEAD_AFTER
    return {'name': name, 'channels': chans, 'total': len(raw), 'failed': failed, 'settings': st}


def counts(chans):
    """{cat: (total, shown)} and {pack: (found, shown)} for the Edit page."""
    cats = {k: [0, 0] for k, _ in CATS}
    packs = {p[0]: [0, 0] for p in PACKS}
    for c in chans:
        cats[c['cat']][0] += 1
        cats[c['cat']][1] += 1 if c['on'] else 0
        if c['pack']:
            packs[c['pack']][0] += 1
            packs[c['pack']][1] += 1 if c['on'] else 0
    return cats, packs


def search(chans, query, limit=60):
    q = re.sub(r'\s+', ' ', str(query or '').strip().lower())
    if not q:
        return []
    hits = [c for c in chans if q in c['display'].lower() or q in CAT_NAME[c['cat']].lower() or q in (c.get('group') or '').lower()]
    hits.sort(key=lambda c: (0 if c['display'].lower().startswith(q) else 1, 0 if c['pack'] else 1, c['display'].lower()))
    return hits[:limit]


def _card(c, guide, now, tz, favs, details):
    entry = guide.get(c.get('id')) or {}
    show = entry.get('now')
    info = details(show) if details and show else None
    card = lt.card(dict(c, name=c['display']), show, now, tz, lt.key_of(c) in favs, (info or {}).get('line', ''), info)
    nxt = entry.get('next')
    card.update({'cat': c['cat'], 'pack': c['pack'], 'quality': c.get('quality') or '', 'ver': c['ver'], 'alts': list(c.get('alts', [])),
                 'next': (nxt or {}).get('title', ''), 'next_at': lt.clock(nxt['start'], tz) if nxt else '', 'group': c.get('group', ''), 'hint': lp.match_hint(show)})
    card['line'] = card['show']
    card['frame'] = (show or {}).get('icon', '')     # the guide's picture of what is on: shown on the card instead of a plain tile
    card['stream'] = c.get('url', '')
    return card


TIMING = {}     # seconds the last build spent reading and parsing the channel lists (live.py logs it: where a slow first opening goes)


def build(profile, request=lt.default_request, now=None, tz_offset=0, details=None, network=True):
    """Everything the Live page shows. state 'none' (no playlist), 'error' (no playlist answered), 'empty' (a playlist, but nothing chosen), else 'ok'."""
    now = time.time() if now is None else now
    if not lt.sources(profile):
        return {'state': 'none'}
    began = time.time()
    name, raw, answered, failed = _channels(profile, request, now, saved_ok=not network)
    TIMING['read'] = time.time() - began
    if not raw:
        return {'state': 'error', 'name': name}
    data = lt.load(profile)
    chans = merge(raw, data.get('health'), now)
    st = settings(profile)
    favs, hidden, fails = set(data.get('fav', [])), set(data.get('hidden', [])), data.get('fails', {})
    on = chosen(profile, chans, st['area'])
    live = [c for c in chans if lt.key_of(c) in on and lt.key_of(c) not in hidden and not (st['hide_dead'] and int(fails.get(lt.key_of(c), 0)) >= lt.DEAD_AFTER)]
    guide = {}
    for pl in answered:
        mine = [c for c in live if c.get('id') and c.get('src', '') == pl.get('provider', '')]
        if mine:
            guide.update(lt.guide_for(profile, pl, mine, request, now, network))
    cards = [_card(c, guide, now, tz_offset, favs, details) for c in live]
    # Owner (2026-12-09, "the search isn't finding spokane"): Local looks at every channel of the playlist, not only the ones ticked on Edit; the three Spokane stations were
    # not ticked, so the Local tab said there were none.
    shown_keys = {lt.key_of(c) for c in live}
    extra = [c for c in chans if lt.key_of(c) not in shown_keys and lt.key_of(c) not in hidden and local_match(c, st['area'])
             and not (st['hide_dead'] and int(fails.get(lt.key_of(c), 0)) >= lt.DEAD_AFTER)]
    extra_cards = [_card(c, guide, now, tz_offset, favs, details) for c in extra]
    if st['frames']:
        import live_still
        for k in cards:
            still = live_still.cached(profile, k['stream'], now)
            if still:
                k['frame'] = live_still.art_url(still)       # a still of the stream wins over the guide's programme picture; the logo shows until it arrives
    area = st['area']
    for c, k in zip(live, cards):
        k['local'] = local_match(c, area)
    for k in extra_cards:
        k['local'] = True
    out = {'state': 'ok' if cards else 'empty', 'name': name, 'count': len(cards), 'shown': len(on & {lt.key_of(c) for c in chans}), 'total': len(chans), 'area': area, 'cards': cards,
           'settings': st, 'hints': [k['hint'] for k in cards if k.get('hint')][:40]}
    by_key = {k['key']: k for k in cards}
    out['continue'] = by_key.get(st['last'])
    recent = lt.load(profile).get('recent')
    out['recent'] = [by_key[k] for k in (recent if isinstance(recent, list) else []) if k in by_key][:3]
    out['favs'] = [k for k in cards if k['fav']]
    local = [k for k in cards if k['local']] + extra_cards
    out['local_news'] = [k for k in local if not _WEATHER.search(k['label'])]
    out['local_other'] = [k for k in local if _WEATHER.search(k['label'])]
    out['cats'] = {key: _by_guide([k for k in cards if k['cat'] == key and not k['local']]) for key, _ in CATS}
    out['more'] = [(key, CAT_NAME[key], len(out['cats'][key])) for key in ('movies', 'series', 'kids', 'docs', 'music', 'ent', 'other') if out['cats'][key]]
    return out


def _by_guide(cards):
    """Main channels first, then channels with a guide entry (they say what is on), then the rest in playlist order."""
    return sorted(cards, key=lambda k: (0 if k['pack'] else 1, 0 if k['bar'] != '' or k['line'] != k['quality'] else 1))
