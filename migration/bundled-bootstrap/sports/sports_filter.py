"""Which leagues Sports shows (owner-approved board B, docs/design/sports-redesign-mockups.html).

One choice for the hub, Upcoming and Leagues, kept in sports-leagues.json in the add-on's data folder as the list of leagues
turned OFF. Nothing off (the default) shows every league, including ones the schedule has not listed before; a new league
appears switched on. Pure apart from the JSON file, so it is host-tested.
"""
import json
import os
import wide_page
from reimagined_words import t

FILE = 'sports-leagues.json'


def path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE)


def load(profile):
    """The set of league codes turned off."""
    try:
        with open(path(profile), encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return set()
    off = data.get('off') if isinstance(data, dict) else None
    return {str(c) for c in off} if isinstance(off, list) else set()


def save(profile, off):
    target = path(profile)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    tmp = target + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump({'off': sorted(off)}, handle)
    os.replace(tmp, target)


def games(items, off):
    """The games of the leagues that are on."""
    return [g for g in items if g.get('league') not in off]


def leagues(items, off):
    """The league rows (Leagues page) of the leagues that are on."""
    return [l for l in items if (l.get('code') or l.get('league')) not in off]


def known(items):
    """[(sport, code, name)] of every league seen in games or league rows, in first-seen order."""
    out, seen = [], set()
    for it in items:
        code = it.get('code') or it.get('league')
        if code and code not in seen:
            seen.add(code)
            out.append((it.get('sport') or '', code, it.get('league_name') or it.get('name') or code))
    return out


def toggled(off, code):
    return (set(off) - {code}) if code in off else (set(off) | {code})


def all_on(_known=None):
    return set()


def all_off(known_codes):
    return set(known_codes)


def only_sport(known_rows, sport):
    """Turn the sport's leagues on and every other league off."""
    return {code for s, code, _ in known_rows if s != sport}


def only_codes(known_codes, wanted):
    return {c for c in known_codes if c not in set(wanted)}


def active(off, known_codes):
    """True while at least one known league is off (the Edit button shows a count then)."""
    return bool(set(off) & set(known_codes))


def count_on(off, known_codes):
    return len([c for c in known_codes if c not in off])


def summary(off, known_rows):
    """'Showing NFL and NBA', 'Showing 4 leagues', 'No leagues selected', or '' when nothing is filtered."""
    codes = [c for _, c, _ in known_rows]
    if not active(off, codes):
        return ''
    on = [c for c in codes if c not in off]
    if not on:
        return t('No leagues selected')
    if len(on) <= 2:
        return t('Showing ') + t(' and ').join(on)
    return t('Showing %d leagues') % len(on)


# --- the provider every Sports page reads --------------------------------------------------------------------------------
def profile_dir():
    """Kodi's profile folder (the add-on's data lives under it), or KODI_IOS_SPORTS_PROFILE for tests and the rig."""
    forced = os.environ.get('KODI_IOS_SPORTS_PROFILE')
    if forced:
        return forced
    try:
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/')
    except Exception:
        return ''


class FilteredProvider:
    """The provider with the owner's league choice applied to every list and every count, so the hub, Upcoming and Leagues
    always agree. Anything else (game, refresh, sources, play) is the real provider's own."""

    def __init__(self, base, off=None, clock=None):
        self._base = base
        self._off = off or (lambda: load(profile_dir()) if profile_dir() else set())
        self._clock = clock

    def __getattr__(self, name):
        return getattr(self._base, name)

    def off(self):
        return set(self._off())

    def live_games(self, league=None):
        return games(self._base.live_games(league), self.off())

    def upcoming_games(self, league=None):
        return games(self._base.upcoming_games(league), self.off())

    def leagues(self):
        return leagues(self._base.leagues(), self.off())

    def all_leagues(self):
        """Every league the schedule lists, filtered or not, for the Edit sheet."""
        rows = list(self._base.leagues())
        seen = {(r.get('code')) for r in rows}
        for g in list(self._base.live_games()) + list(self._base.upcoming_games()):   # a league with games but no row
            if g.get('league') not in seen:
                seen.add(g.get('league'))
                rows.append({'code': g.get('league'), 'name': g.get('league_name') or g.get('league'), 'sport': g.get('sport') or '',
                             'live': 0, 'next': None})
        return rows

    def overview(self):
        import time
        import sports_model as sm
        base = self._base.overview()
        off = self.off()
        if not off:
            return base
        now = int(self._clock() if self._clock else time.time())
        offset = sm.device_offset(now)
        live = self.live_games()
        coming = [g['start'] for g in self.upcoming_games() if g['start'] >= now]
        today = [s for s in coming if sm.day_label(s, now, offset) == t('Today')]
        out = dict(base)
        out.update({'live': len(live), 'live_sports': sorted({g['sport'] for g in live}),
                    'next': min(coming) if coming else None, 'more_today': max(0, len(today) - 1),
                    'leagues': len(self.leagues())})
        return out


_WRAPPERS = {}


def wrap(provider):
    """One wrapper per provider, so asking twice gives the same object."""
    if isinstance(provider, FilteredProvider):
        return provider
    kept = _WRAPPERS.get(id(provider))
    if kept is None or kept[0] is not provider:
        kept = _WRAPPERS[id(provider)] = (provider, FilteredProvider(provider))
    return kept[1]


def unwrap(provider):
    """The real provider behind a wrapper (tests that check which provider the pages get)."""
    return getattr(provider, '_base', provider)


# --- the Edit sheet (sports_edit_page.py) ------------------------------------------------------------------------------------
SPORT_ORDER = ('American football', 'Basketball', 'Baseball', 'Hockey', 'Soccer', 'Golf', 'Combat sports', 'Motorsport')


def sports_of(rows):
    """[(sport, [league rows])] in a steady order (the Edit sheet does not jump around while leagues go live)."""
    by = {}
    for r in rows:
        by.setdefault(r.get('sport') or t('Other'), []).append(r)
    order = lambda s: (SPORT_ORDER.index(s) if s in SPORT_ORDER else len(SPORT_ORDER), s)
    return [(s, sorted(by[s], key=lambda r: (r.get('name') or r['code']).lower())) for s in sorted(by, key=order)]


SPORT_ICONS = {'American football': 'football-american.png', 'Basketball': 'basketball.png', 'Baseball': 'baseball.png',
               'Hockey': 'hockey-puck.png', 'Soccer': 'futbol.png', 'Golf': 'golf-ball-tee.png', 'Combat sports': 'hand-fist.png',
               'Motorsport': 'flag-checkered.png'}   # existing skin icons (special://skin/extras/icons/); others get the medal


def _detail(row, now, offset):
    import sports_model as sm
    live, nxt = sm.league_detail(row, now, offset)
    return ' · '.join(x for x in (live, nxt) if x) or t('Nothing coming up')


NONE_TITLE, NONE_TEXT = 'No leagues selected', 'Turn some on in League selection to see games here.'


def none_selected(provider):
    """Windows: true when League selection has every league switched off, so an empty page says so instead of 'nothing is scheduled'."""
    if not wide_page.wide():
        return False
    state = edit_state(provider)
    return state.get('edit.on') == 'true' and state.get('edit.count') == '0'


def edit_state(provider):
    """The Edit button's window properties and the hub's "Showing …" line, from the provider (a plain one: no filter, no badge)."""
    name = t('League selection') if wide_page.wide() else t('Edit')   # Windows (owner 2026-12-17): the Edit button is called League selection
    plain = {'edit.label': name, 'edit.on': '', 'edit.summary': '', 'edit.count': ''}
    try:
        off = set(provider.off())
        if not off:   # nothing switched off: the plain button, without reading the whole saved schedule (that read took 2.3-3.9 s on a page's first draw: tester 2026-12-17)
            return plain
        rows = known(provider.all_leagues())
    except Exception:
        return plain
    codes = [c for _, c, _ in rows]
    if not active(off, codes):
        return plain
    return {'edit.label': '%s · %d' % (name, count_on(off, codes)), 'edit.on': 'true', 'edit.summary': summary(off, rows), 'edit.count': str(count_on(off, codes))}


# --- the Edit sheet window (owner mockups B1-B2): one flat list of sport headings and league rows ------------------------------
EDIT_SLOTS = 40   # sports_edit_page.SLOTS: eight sports and thirty-two leagues


def grid_nav(groups, cols=3):
    """Windows grid: {slot: {'col', 'lf', 'rt', 'up', 'dn'}} (neighbour slots as text, '' when none) for tiles laid out `cols` to a line inside each group
    (a sport), the groups stacked in order; Up and Down keep the column and step into the next or previous group's nearest tile."""
    out = {}
    for g, slots in enumerate(groups):
        for n, slot in enumerate(slots):
            col = n % cols
            nav = {'col': str(col), 'lf': str(slots[n - 1]) if col else '', 'rt': str(slots[n + 1]) if col < cols - 1 and n + 1 < len(slots) else ''}
            if n >= cols:
                nav['up'] = str(slots[n - cols])
            elif g and groups[g - 1]:
                before = groups[g - 1]
                nav['up'] = str(before[min(((len(before) - 1) // cols) * cols + col, len(before) - 1)])
            else:
                nav['up'] = ''
            if n + cols < len(slots):
                nav['dn'] = str(slots[n + cols])
            elif g + 1 < len(groups) and groups[g + 1]:
                nav['dn'] = str(groups[g + 1][min(col, len(groups[g + 1]) - 1)])
            else:
                nav['dn'] = ''
            out[slot] = nav
    return out


def sheet_items(rows, off, logos=None, now=None):
    """[{'kind': 'head'|'row', 'title', 'detail', 'logo', 'on', 'pos', 'sport', 'code'}] for the sheet, sports in a steady order, leagues by name."""
    import time
    import sports_model as sm
    now = int(time.time()) if now is None else now
    offset = sm.device_offset(now)
    logos = logos or {}
    items = []
    for sport, entries in sports_of(rows):
        items.append({'kind': 'head', 'title': sport, 'sport': sport})
        for n, r in enumerate(entries):
            items.append({'kind': 'row', 'title': r.get('name') or r['code'], 'detail': _detail(r, now, offset), 'logo': logos.get(r['code'], ''),
                          'on': 'off' if r['code'] in off else 'on', 'sport': sport, 'code': r['code'],
                          'pos': 'only' if len(entries) == 1 else 'first' if n == 0 else 'last' if n == len(entries) - 1 else 'mid'})
    return items[:EDIT_SLOTS]


def windows_items(rows, off, logos=None, now=None):
    """The League selection list for Windows: one tile per league, no heading slots; each sport starts a new line of three (padding tiles fill the last line) and the
    first tile of a sport carries its name in 'head'. [{'kind': 'row'|'pad', ...}] as sheet_items gives, for the same properties."""
    flat = [i for i in sheet_items(rows, off, logos, now) if i['kind'] == 'row']
    out, last = [], None
    for item in flat:
        if item['sport'] != last:
            while len(out) % 3:
                out.append({'kind': 'pad'})
            last = item['sport']
            item = dict(item, head=item['sport'])
        out.append(item)
    while len(out) % 3:
        out.append({'kind': 'pad'})
    return out[:EDIT_SLOTS]


def sheet_props(items):
    """Window properties item.N.* for the items (unused slots empty), and the help line."""
    props = {'edit.help': t('Choose what shows in Sports. Games from leagues that are off are hidden.')}
    for n in range(EDIT_SLOTS):
        item = items[n] if n < len(items) else {}
        for key in ('kind', 'title', 'detail', 'logo', 'on', 'pos', 'code', 'head'):
            value = item.get(key, '')
            props['item.%d.%s' % (n, key)] = t(value) if value and (key == 'head' or key == 'title' and item['kind'] == 'head') else value      # a sport's name
    # Windows landscape sheet: three tiles a line inside each sport, and how many leagues are on (the phone sheet ignores these).
    groups, by = [], {}
    for n, item in enumerate(items):
        if item['kind'] == 'row':
            if item['sport'] not in by:
                by[item['sport']] = []
                groups.append(by[item['sport']])
            by[item['sport']].append(n)
    nav = grid_nav(groups)
    for n in range(EDIT_SLOTS):
        for key in ('col', 'lf', 'rt', 'up', 'dn'):
            props['item.%d.%s' % (n, key)] = nav.get(n, {}).get(key, '')
    rows_ = [i for i in items if i['kind'] == 'row']
    props['edit.sub'] = t('%d of %d leagues on · only these show on Live Now, Upcoming and the Sports home') % (sum(1 for i in rows_ if i['on'] == 'on'), len(rows_))
    return props
