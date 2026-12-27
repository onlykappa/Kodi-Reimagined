"""Everything the redesigned game page shows below the teams (owner mockups 2026-11-28, docs/design/sports-game-pages-interactive.html), read from ESPN's
public game summary (the same host as the scoreboard, no key): betting odds, the line score, team stats, each team's players with their photos, the
plays or drives, injuries, standings, recent form and the game's information. Football and basketball first; a part ESPN has nothing for is left out,
never drawn empty. Pure: `build()` takes the summary's JSON, `fetch()` is the only network call and is replaced by tests.

The result is plain data (strings, numbers, lists) so it can be kept, compared and drawn by sports_game_feed.py:
{'state': 'pre'|'in'|'post', 'kind': 'basketball'|'football'|'', 'away': team, 'home': team, 'odds': ..., 'linescore': ..., 'team_stats': [...],
 'season_stats': [...], 'players': [...], 'plays': [...], 'drives': [...], 'scoring': [...], 'injuries': [...], 'standings': [...], 'form': [...], 'info': {...}}
where team = {'id', 'abbr', 'name', 'logo'}. Every picture is an address on ESPN's image host (kept on the phone by sports_logos)."""
import re
import threading
import time
from reimagined_words import t

SUMMARY = 'https://site.api.espn.com/apis/site/v2/sports/%s/summary?event=%s'
HEADSHOT = 'https://a.espncdn.com/combiner/i?img=%s&w=96&h=70'
MINUS = '−'
TTL_LIVE, TTL_OTHER = 15, 600
_cache, _lock = {}, threading.Lock()

# (ESPN stat name, label) in the order drawn; the figure compared is the number in the displayed text
TEAM_STATS = {
    'basketball': (('fieldGoalPct', 'Field Goal %'), ('threePointFieldGoalPct', 'Three Point %'), ('freeThrowPct', 'Free Throw %'), ('assists', 'Assists'),
                   ('totalRebounds', 'Rebounds'), ('steals', 'Steals'), ('blocks', 'Blocks'), ('turnovers', 'Turnovers'), ('pointsInPaint', 'Points in the Paint'),
                   ('fastBreakPoints', 'Fast Break Points')),
    'football': (('totalYards', 'Total Yards'), ('netPassingYards', 'Passing Yards'), ('rushingYards', 'Rushing Yards'), ('firstDowns', 'First Downs'),
                 ('thirdDownEff', '3rd Down'), ('turnovers', 'Turnovers'), ('possessionTime', 'Possession'), ('totalPenaltiesYards', 'Penalties'))}
SEASON_STATS = {
    'basketball': (('avgPoints', 'Points per Game'), ('avgPointsAgainst', 'Points Allowed'), ('avgRebounds', 'Rebounds'), ('avgAssists', 'Assists'),
                   ('fieldGoalPct', 'Field Goal %'), ('threePointFieldGoalPct', 'Three Point %')),
    'football': (('avgPointsFor', 'Points per Game'), ('avgPointsAgainst', 'Points Allowed'), ('avgTotalYards', 'Yards per Game'), ('turnoverDifferential', 'Turnover Margin'))}
NBA_COLUMNS = (('minutes', 'MIN'), ('points', 'PTS'), ('rebounds', 'REB'), ('assists', 'AST'), ('steals', 'STL'), ('blocks', 'BLK'), ('turnovers', 'TO'))
# football tables: (category key, title, columns to show (ESPN label), rows kept per team)
NFL_TABLES = (('passing', 'Passing', ('C/ATT', 'YDS', 'TD', 'INT'), 1), ('rushing', 'Rushing', ('CAR', 'YDS', 'AVG', 'TD'), 3),
              ('receiving', 'Receiving', ('REC', 'YDS', 'LONG', 'TD'), 4), ('defensive', 'Defense', ('TOT', 'SOLO', 'SACKS', 'TFL'), 4))
STANDING_COLUMNS = {'basketball': (('wins', 'W'), ('losses', 'L'), ('winPercent', 'PCT'), ('gamesBehind', 'GB'), ('streak', 'STRK')),
                    'football': (('wins', 'W'), ('losses', 'L'), ('winPercent', 'PCT'), ('pointsFor', 'PF'), ('pointsAgainst', 'PA'))}
MAX_PLAYS, MAX_DRIVES, MAX_STANDING_ROWS, MAX_INJURIES = 480, 6, 16, 4   # a whole game's plays, so the Play-By-Play can show any quarter


def _text(v):
    return '' if v is None else str(v)


def _number(text):
    """The first number in a displayed figure ('43', '17/29' -> 17, '19:20' -> 1160 seconds), or None."""
    s = _text(text).strip()
    m = re.fullmatch(r'(\d+):(\d{2})', s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.search(r'-?\d+(?:\.\d+)?', s)
    return float(m.group(0)) if m else None


def _figure(key, text):
    """The number a stat bar compares: a made-attempted figure ('2-8') as its share, anything else as its first number."""
    m = re.fullmatch(r'(\d+)[/-](\d+)', _text(text).strip())
    if m and key == 'thirdDownEff':
        return int(m.group(1)) / float(int(m.group(2)) or 1) * 100.0
    return _number(text)


def signed(value, places=1):
    """'+3.5' / '−3.5' for a spread; the typographic minus."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return ''
    text = ('%.*f' % (places, abs(v))).rstrip('0').rstrip('.') if places else '%d' % abs(v)
    return ('+' if v > 0 else MINUS if v < 0 else '') + text


def money(value):
    try:
        v = int(float(value))
    except (TypeError, ValueError):
        return ''
    return ('+%d' % v) if v > 0 else (MINUS + str(abs(v)))


def headshot(athlete):
    """The small headshot address of an athlete (ESPN's image host), or ''."""
    href = _text((athlete.get('headshot') or {}).get('href'))
    m = re.match(r'https://a\.espncdn\.com(/i/headshots/.+\.png)$', href)
    return HEADSHOT % m.group(1) if m else ''


def logo(team):
    href = _text(team.get('logo') or ((team.get('logos') or [{}])[0].get('href')))
    return href if href.startswith('https://a.espncdn.com/') else ''


def _team(competitor):
    team = competitor.get('team') or {}
    return {'id': _text(team.get('id') or competitor.get('id')), 'abbr': _text(team.get('abbreviation')), 'name': _text(team.get('shortDisplayName') or team.get('name') or team.get('displayName')),
            'logo': logo(team), 'color': _text(team.get('color'))}


def _sides(summary):
    """(away, home, competition) from the summary's header; None when ESPN gave no two sides."""
    comp = ((summary.get('header') or {}).get('competitions') or [{}])[0]
    away = next((c for c in comp.get('competitors') or [] if c.get('homeAway') == 'away'), None)
    home = next((c for c in comp.get('competitors') or [] if c.get('homeAway') == 'home'), None)
    return away, home, comp


def odds(summary, away, home):
    pick = (summary.get('pickcenter') or [None])[0]
    if not pick:
        return None
    try:
        spread = abs(float(pick.get('spread')))
    except (TypeError, ValueError):
        spread = None
    ao, ho = pick.get('awayTeamOdds') or {}, pick.get('homeTeamOdds') or {}
    total = pick.get('overUnder')

    def line(team, mine, other, over):
        sign = -1 if mine.get('favorite') else 1 if other.get('favorite') else 0
        return {'team': team['abbr'], 'spread': signed(sign * spread) if spread is not None and sign else '', 'spread_odds': money(mine.get('spreadOdds')),
                'total': ('%s %s' % ('O' if over else 'U', ('%g' % float(total)))) if total not in (None, '') else '',
                'total_odds': money(pick.get('overOdds' if over else 'underOdds')), 'moneyline': money(mine.get('moneyLine'))}
    rows = [line(away, ao, ho, True), line(home, ho, ao, False)]
    if not any(r['moneyline'] or r['spread'] or r['total'] for r in rows):
        return None
    return {'provider': _text((pick.get('provider') or {}).get('name')), 'rows': rows}


def linescore(away, home, away_c, home_c, kind):
    heads, rows = None, []
    for team, comp in ((away, away_c), (home, home_c)):
        cells = [_text(s.get('displayValue') or s.get('value')).replace('.0', '') for s in comp.get('linescores') or []]
        if not cells:
            return None
        rows.append({'team': team['abbr'], 'name': team['name'], 'logo': team['logo'], 'cells': cells, 'total': _text(comp.get('score'))})
    n = max(len(r['cells']) for r in rows)
    regular = 4
    heads = [str(i + 1) if i < regular else ('OT' if i == regular and n == regular + 1 else 'OT%d' % (i - regular + 1)) for i in range(n)]
    for r in rows:
        r['cells'] += ['–'] * (n - len(r['cells']))
    return {'head': heads + ['T'], 'rows': rows}


def _stats(summary, kind, table):
    out, teams = [], summary.get('boxscore', {}).get('teams') or []
    if len(teams) != 2:
        return out
    by = [{s.get('name'): s for s in (t.get('statistics') or [])} for t in teams]
    for key, label in table.get(kind, ()):
        a, b = by[0].get(key), by[1].get(key)
        if not a or not b:
            continue
        at, bt = _text(a.get('displayValue')), _text(b.get('displayValue'))
        out.append({'label': label, 'a_text': at, 'b_text': bt, 'a': _figure(key, at) or 0.0, 'b': _figure(key, bt) or 0.0})
    return out


def _boxscore_team_order(summary, away, home):
    """boxscore.teams / players are listed in ESPN's order (home or away first): the list of 0/1 positions of (away, home)."""
    teams = summary.get('boxscore', {}).get('teams') or []
    ids = [_text((t.get('team') or {}).get('id')) for t in teams]
    return ids.index(away['id']) if away['id'] in ids else 0, ids.index(home['id']) if home['id'] in ids else 1


def _team_stats_oriented(summary, kind, table, away, home):
    """Team stat rows with the away team on the left, whatever order ESPN listed the teams in."""
    teams = summary.get('boxscore', {}).get('teams') or []
    ia, ih = _boxscore_team_order(summary, away, home)
    if len(teams) != 2:
        return []
    swapped = {'boxscore': {'teams': [teams[ia], teams[ih]]}}
    return _stats(swapped, kind, table)


def players_basketball(summary, away, home):
    out = []
    ids = {away['id']: away, home['id']: home}
    for block in summary.get('boxscore', {}).get('players') or []:
        team = ids.get(_text((block.get('team') or {}).get('id')))
        if not team or not block.get('statistics'):
            continue
        stat = block['statistics'][0]
        keys = list(stat.get('keys') or [])
        idx = [keys.index(k) if k in keys else None for k, _ in NBA_COLUMNS]
        starters, bench = [], []
        for a in stat.get('athletes') or []:
            if a.get('didNotPlay'):
                continue
            ath = a.get('athlete') or {}
            stats = a.get('stats') or []
            row = {'name': _text(ath.get('shortName') or ath.get('displayName')), 'pos': _text((ath.get('position') or {}).get('abbreviation')), 'photo': headshot(ath),
                   'cells': [(stats[i] if i is not None and i < len(stats) else '') for i in idx]}
            (starters if a.get('starter') else bench).append(row)
        bench.sort(key=lambda r: -(_number(r['cells'][0]) or 0))
        out.append({'team': team['abbr'], 'name': team['name'], 'logo': team['logo'], 'head': [l for _, l in NBA_COLUMNS],
                    'groups': [{'name': t('Starters'), 'rows': starters[:5]}, {'name': t('Bench'), 'rows': bench[:6]}]})
    out.sort(key=lambda t: 0 if t['team'] == away['abbr'] else 1)
    return out


def players_football(summary, away, home):
    ids = {away['id']: away, home['id']: home}
    tables = []
    for key, title, labels, keep in NFL_TABLES:
        rows = []
        for block in summary.get('boxscore', {}).get('players') or []:
            team = ids.get(_text((block.get('team') or {}).get('id')))
            if not team:
                continue
            cat = next((c for c in block.get('statistics') or [] if c.get('name') == key), None)
            if not cat:
                continue
            names = list(cat.get('labels') or [])
            idx = [names.index(l) if l in names else None for l in labels]
            for a in (cat.get('athletes') or [])[:keep]:
                ath = a.get('athlete') or {}
                stats = a.get('stats') or []
                rows.append({'team': team['abbr'], 'logo': team['logo'], 'name': _text(ath.get('shortName') or ath.get('displayName')),
                             'pos': _text((ath.get('position') or {}).get('abbreviation')), 'photo': headshot(ath),
                             'cells': [(stats[i] if i is not None and i < len(stats) else '') for i in idx]})
        if rows:
            rows.sort(key=lambda r: 0 if r['team'] == away['abbr'] else 1)
            tables.append({'title': title, 'head': [l.replace('SACKS', 'SACK') for l in labels], 'rows': rows})
    return tables


def plays_basketball(summary, away, home):
    out = []
    for p in reversed(summary.get('plays') or []):
        text = _text(p.get('text'))
        if not text:
            continue
        period = (p.get('period') or {}).get('number') or 0
        out.append({'when': ('Q%d' % period if period <= 4 else 'OT' + (str(period - 4) if period > 5 else '')), 'clock': _text((p.get('clock') or {}).get('displayValue')),
                    'text': text, 'score': ('%s %s – %s %s' % (away['abbr'], p.get('awayScore'), home['abbr'], p.get('homeScore'))) if p.get('scoringPlay') else '',
                    'scoring': bool(p.get('scoringPlay'))})
        if len(out) >= MAX_PLAYS:
            break
    return out


def drives_football(summary, away, home):
    ids = {away['id']: away, home['id']: home}
    block = summary.get('drives') or {}
    drives = list(block.get('previous') or [])
    if block.get('current'):
        drives.append(dict(block['current'], _current=True))
    out = []
    for d in reversed(drives):
        team = ids.get(_text((d.get('team') or {}).get('id')), {'abbr': _text((d.get('team') or {}).get('abbreviation')), 'name': _text((d.get('team') or {}).get('shortDisplayName')), 'logo': logo(d.get('team') or {})})
        plays = []
        for p in reversed(d.get('plays') or []):
            start = p.get('start') or {}
            plays.append({'down': _text(start.get('shortDownDistanceText') or start.get('downDistanceText')), 'clock': _text((p.get('clock') or {}).get('displayValue')),
                          'period': (p.get('period') or {}).get('number') or 0, 'text': _text(p.get('text')), 'spot': _text(start.get('possessionText'))})
        out.append({'team': team['abbr'], 'name': team['name'], 'logo': team['logo'], 'result': _text(d.get('displayResult') or (t('Live') if d.get('_current') else '')),
                    'live': bool(d.get('_current')), 'summary': _text(d.get('description')), 'plays': plays})
        if len(out) >= MAX_DRIVES:
            break
    return out


def scoring_football(summary, away, home):
    out = []
    for p in reversed(summary.get('scoringPlays') or []):
        out.append({'when': 'Q%s' % ((p.get('period') or {}).get('number') or ''), 'clock': _text((p.get('clock') or {}).get('displayValue')), 'text': _text(p.get('text')),
                    'score': '%s %s – %s %s' % (away['abbr'], p.get('awayScore'), home['abbr'], p.get('homeScore'))})
    return out[:6]


def injuries(summary, away, home):
    out = []
    for block in summary.get('injuries') or []:
        team = block.get('team') or {}
        for i in (block.get('injuries') or [])[:MAX_INJURIES]:
            ath = i.get('athlete') or {}
            out.append({'team': _text(team.get('abbreviation')), 'name': _text(ath.get('shortName') or ath.get('displayName')), 'pos': _text((ath.get('position') or {}).get('abbreviation')),
                        'photo': headshot(ath), 'status': _text(i.get('status'))})
    order = {away['abbr']: 0, home['abbr']: 1}
    out.sort(key=lambda r: order.get(r['team'], 2))
    return out


def leaders(summary, away, home):
    """Each team's season (or game) leaders: [{'team', 'cat', 'name', 'pos', 'photo', 'value'}], at most three per team."""
    out = []
    for block in summary.get('leaders') or []:
        team = _text((block.get('team') or {}).get('abbreviation'))
        for cat in (block.get('leaders') or [])[:3]:
            top = (cat.get('leaders') or [None])[0]
            if not top:
                continue
            ath = top.get('athlete') or {}
            out.append({'team': team, 'cat': _text(cat.get('displayName')), 'name': _text(ath.get('shortName') or ath.get('displayName')),
                        'pos': _text((ath.get('position') or {}).get('abbreviation')), 'photo': headshot(ath), 'value': _text(top.get('displayValue'))})
    order = {away['abbr']: 0, home['abbr']: 1}
    out.sort(key=lambda r: order.get(r['team'], 2))
    return out


def standings(summary, kind, away, home, league):
    out = []
    cols = STANDING_COLUMNS.get(kind, ())
    mine = {away['id'], home['id']}
    for g in (summary.get('standings') or {}).get('groups') or []:
        entries = ((g.get('standings') or {}).get('entries')) or []
        if not any(_text(e.get('id')) in mine for e in entries):
            continue
        rows = []
        for e in entries:
            stats = {s.get('name'): s for s in e.get('stats') or []}
            m = re.search(r'/name/([a-z0-9]+)/', _text(e.get('link')))
            team = e.get('team')
            rows.append({'id': _text(e.get('id')), 'name': _text(team if isinstance(team, str) else (team or {}).get('shortDisplayName')), 'mine': _text(e.get('id')) in mine,
                         'logo': 'https://a.espncdn.com/i/teamlogos/%s/500/%s.png' % (league, m.group(1)) if m and league else '',
                         'cells': [_text((stats.get(k) or {}).get('displayValue')) for k, _ in cols],
                         '_sort': (-(_number((stats.get('winPercent') or {}).get('displayValue')) or 0.0), -(_number((stats.get('wins') or {}).get('displayValue')) or 0))})
        rows.sort(key=lambda r: r['_sort'])
        for n, r in enumerate(rows, 1):
            r['rank'] = n
            del r['_sort']
        title = re.sub(r'^\d{4}(?:-\d{2,4})?\s+', '', _text(g.get('header') or g.get('name'))).replace(' Standings', '')
        out.append({'title': title, 'head': [l for _, l in cols], 'rows': rows[:MAX_STANDING_ROWS]})
    return out[:2]


def form(summary, away, home):
    out = []
    ids = {away['id']: away, home['id']: home}
    for block in summary.get('lastFiveGames') or []:
        team = ids.get(_text((block.get('team') or {}).get('id')))
        if not team:
            continue
        games = sorted(block.get('events') or [], key=lambda e: _text(e.get('gameDate')))
        results = ''.join(_text(g.get('gameResult'))[:1] for g in games if g.get('gameResult'))
        lines = []
        for g in games[-4:]:
            home_game = g.get('atVs') == 'vs'
            own, theirs = (g.get('homeTeamScore'), g.get('awayTeamScore')) if home_game else (g.get('awayTeamScore'), g.get('homeTeamScore'))
            lines.append({'when': '%s %s' % ('vs' if home_game else 'at', _text((g.get('opponent') or {}).get('abbreviation'))),
                          'result': '%s %s–%s' % (_text(g.get('gameResult'))[:1], own, theirs)})
        out.append({'team': team['abbr'], 'name': team['name'], 'logo': team['logo'], 'results': results[-5:], 'games': lines})
    out.sort(key=lambda f: 0 if f['team'] == away['abbr'] else 1)
    return out


def info(summary, comp):
    gi = summary.get('gameInfo') or {}
    venue = gi.get('venue') or {}
    addr = venue.get('address') or {}
    place = ', '.join(x for x in (_text(addr.get('city')), _text(addr.get('state') or addr.get('country'))) if x)
    tv = ', '.join(dict.fromkeys(_text((b.get('media') or {}).get('shortName') or b.get('station')) for b in summary.get('broadcasts') or [] if b.get('media') or b.get('station')))
    refs = [_text(o.get('displayName') or o.get('fullName')) for o in gi.get('officials') or []]
    weather = gi.get('weather') or {}
    w = _text(weather.get('displayValue'))
    if weather.get('temperature') not in (None, '') and not w:
        w = '%s°' % weather['temperature']
    series = ((summary.get('seasonseries') or [{}])[0] or {}).get('summary')
    return {'venue': _text(venue.get('fullName')), 'place': place, 'tv': tv, 'officials': refs[0] if refs else '', 'weather': w, 'series': _text(series), 'date': _text(comp.get('date'))}


def kind_of(path):
    return 'basketball' if _text(path).startswith('basketball') else 'football' if _text(path).startswith('football') else ''


def build(summary, path=''):
    """The normalized detail of one game from ESPN's summary JSON, or None when it has no two sides."""
    if not isinstance(summary, dict):
        return None
    away_c, home_c, comp = _sides(summary)
    if not away_c or not home_c:
        return None
    away, home = _team(away_c), _team(home_c)
    kind = kind_of(path)
    state = _text((((comp.get('status') or {}).get('type')) or {}).get('state')) or 'pre'
    league = _text(path).split('/')[-1]
    out = {'state': state, 'kind': kind, 'away': away, 'home': home, 'odds': odds(summary, away, home), 'info': info(summary, comp), 'form': form(summary, away, home),
           'injuries': injuries(summary, away, home), 'leaders': leaders(summary, away, home), 'standings': standings(summary, kind, away, home, league), 'linescore': None, 'team_stats': [], 'season_stats': [], 'players': [],
           'plays': [], 'drives': [], 'scoring': []}
    if state in ('in', 'post'):
        out['linescore'] = linescore(away, home, away_c, home_c, kind)
        out['team_stats'] = _team_stats_oriented(summary, kind, TEAM_STATS, away, home)
        if kind == 'basketball':
            out['players'] = players_basketball(summary, away, home)
            out['plays'] = plays_basketball(summary, away, home)
        elif kind == 'football':
            out['players'] = players_football(summary, away, home)
            out['drives'] = drives_football(summary, away, home)
            out['scoring'] = scoring_football(summary, away, home)
    else:
        out['season_stats'] = _team_stats_oriented(summary, kind, SEASON_STATS, away, home)
    return out


def pictures(detail):
    """Every picture address the detail uses, once (the page keeps them on the phone through sports_logos)."""
    urls = []

    def add(u):
        if u and u not in urls:
            urls.append(u)
    if not detail:
        return urls
    for t in (detail['away'], detail['home']):
        add(t['logo'])
    for table in detail['players'] if detail['kind'] == 'football' else []:
        for r in table['rows']:
            add(r['logo']), add(r['photo'])
    for team in detail['players'] if detail['kind'] == 'basketball' else []:
        add(team['logo'])
        for g in team['groups']:
            for r in g['rows']:
                add(r['photo'])
    for r in detail['injuries'] + detail['leaders']:
        add(r['photo'])
    for g in detail['standings']:
        for r in g['rows']:
            add(r['logo'])
    for f in detail['form']:
        add(f['logo'])
    for d in detail['drives']:
        add(d['logo'])
    if detail['linescore']:
        for r in detail['linescore']['rows']:
            add(r['logo'])
    return urls


def fetch(path, event_id, get=None, now=None, live=False):
    """The detail of one game from ESPN (cached for a few seconds while live, minutes otherwise), or None. Never raises."""
    now = time.time() if now is None else now
    url = SUMMARY % (path, event_id)
    ttl = TTL_LIVE if live else TTL_OTHER
    with _lock:
        hit = _cache.get(url)
        if hit and now - hit[0] < ttl:
            return hit[1]
    try:
        if get is None:
            import sports_espn
            get = sports_espn.fetch_json if hasattr(sports_espn, 'fetch_json') else None
        body = get(url) if get else None
        detail = build(body, path)
    except Exception:
        return None
    if detail is not None:
        with _lock:
            _cache[url] = (now, detail)
    return detail


KEEP = 40   # games kept on the phone


def _file(profile, path, event_id):
    import os
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', 'sports-detail', re.sub(r'[^A-Za-z0-9_.-]', '_', '%s_%s' % (path, event_id)) + '.json')


def saved(profile, path, event_id):
    """The detail last kept for this game (any age), or None: the page draws it at once and then asks ESPN again. Never raises."""
    try:
        import json
        with open(_file(profile, path, event_id), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) and data.get('away') else None
    except Exception:
        return None


def keep(profile, path, event_id, detail):
    """Write the detail down (atomically) and drop the oldest games beyond KEEP. Never raises."""
    try:
        import json
        import os
        target = _file(profile, path, event_id)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        temp = target + '.tmp'
        with open(temp, 'w', encoding='utf-8') as handle:
            json.dump(detail, handle, separators=(',', ':'))
        os.replace(temp, target)
        old = sorted((os.path.join(os.path.dirname(target), n) for n in os.listdir(os.path.dirname(target)) if n.endswith('.json')), key=os.path.getmtime)
        for stale in old[:-KEEP]:
            os.remove(stale)
    except Exception:
        pass


def forget():
    with _lock:
        _cache.clear()
