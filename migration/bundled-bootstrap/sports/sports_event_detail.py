"""The detail of a race weekend for the game page (owner reference screenshots, 2026-11-27): each session's finishing order with the drivers' photos, the weekend's
schedule and the championship standings. ESPN's public scoreboard and standings feeds carry these for Formula 1 (no lap times, tyres or odds: they are not in them,
so none are drawn). Pure: `build()` takes the two JSON bodies, `fetch()` is the only network call. The result is plain data like sports_game_detail's:
{'kind': 'racing', 'state': 'pre'|'in'|'post', 'sessions': [{'name', 'state', 'when', 'order': [{'name', 'photo'}]}], 'drivers': [...], 'teams': [...], 'info': {...}}."""
import re
import time

SCOREBOARD = 'https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard'
STANDINGS = 'https://site.api.espn.com/apis/v2/sports/%s/standings'
HEADSHOT = 'https://a.espncdn.com/combiner/i?img=/i/headshots/rpm/players/full/%s.png&w=96&h=70'
PATHS = ('racing/f1',)
SESSION_NAMES = {'FP1': 'Practice 1', 'FP2': 'Practice 2', 'FP3': 'Practice 3', 'Qual': 'Qualifying', 'Race': 'Race', 'SQ': 'Sprint Qualifying', 'Sprint': 'Sprint'}
MAX_ORDER, MAX_STANDING = 22, 10
OPENF1 = 'https://api.openf1.org/v1/'
TYRE = {'SOFT': 'S', 'MEDIUM': 'M', 'HARD': 'H', 'INTERMEDIATE': 'I', 'WET': 'W'}
_cache = {}


def _last_name(text):
    import unicodedata
    plain = unicodedata.normalize('NFKD', str(text or '')).encode('ascii', 'ignore').decode().lower()
    return plain.replace('.', ' ').split()[-1] if plain.split() else ''


def lap_text(seconds):
    """82.557 -> '1:22.557'; a figure that is not a number gives ''."""
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return ''
    m, rest = divmod(s, 60)
    return '%d:%06.3f' % (m, rest) if m else '%.3f' % rest


def result_time(row, race):
    """The time column of one OpenF1 session_result row: the best lap of a practice or qualifying, the winner's time or the gap in a race."""
    if row.get('dns'):
        return 'DNS'
    if row.get('dsq'):
        return 'DSQ'
    if row.get('dnf'):
        return 'DNF'
    dur, gap = row.get('duration'), row.get('gap_to_leader')
    if isinstance(dur, list):   # qualifying: Q1, Q2, Q3: the last one set
        dur = next((x for x in reversed(dur) if x), None)
    if isinstance(gap, list):
        gap = next((x for x in reversed(gap) if x is not None), None)
    if race:
        if isinstance(gap, str):
            return gap
        if gap:
            return '+%.3f' % gap
        total = float(dur or 0)
        return '%d:%02d:%06.3f' % (total // 3600, total % 3600 // 60, total % 60) if total else ''
    return lap_text(dur)


def compass(degrees):
    return ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')[int((float(degrees) + 22.5) % 360 // 45)]


def weather(row):
    """Track conditions in the phone's US units (the owner's reference), or None."""
    try:
        f = lambda c: '%.1f\u00b0F' % (float(c) * 9 / 5 + 32)
        return {'Air Temp': f(row['air_temperature']), 'Humidity': '%d%%' % round(float(row['humidity'])), 'Pressure': '{:,.1f} mbar'.format(float(row['pressure'])),
                'Track Temp': f(row['track_temperature']), 'Speed': '%d mph' % round(float(row['wind_speed']) * 2.23694),
                'Direction': '%d\u00b0 %s' % (round(float(row['wind_direction'])), compass(row['wind_direction'])), 'rain': bool(row.get('rainfall'))}
    except (KeyError, TypeError, ValueError):
        return None


def enrich(detail, get):
    """Add team, tyre and time to each driver's row of the sessions that have run, and the track conditions, from OpenF1 (api.openf1.org). The ESPN data stays as it
    is when OpenF1 does not answer, so nothing here may raise."""
    try:
        starts = [s['start'] for s in detail['sessions'] if s['start']]
        if not starts:
            return detail
        from datetime import datetime, timezone
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%dT%H:%M')
        found = get('%ssessions?date_start%%3E=%s&date_start%%3C=%s' % (OPENF1, iso(min(starts) - 3600), iso(max(starts) + 3600))) or []
        keys = {}
        for f in found:
            t = _epoch(str(f.get('date_start', ''))[:16] + 'Z')
            if t:
                keys[t] = f
        detail['map'] = None   # the live map (sports_f1_map): the OpenF1 session that is on, and the weekend's sessions to take the track from
        live = next((s for s in detail['sessions'] if s['state'] == 'in' and s['start']), None)
        near = lambda s: min(keys, key=lambda t: abs(t - s['start'])) if keys else None
        if live is not None and near(live) is not None and abs(near(live) - live['start']) <= 900:
            found_live = keys[near(live)]
            detail['map'] = {'key': found_live['session_key'], 'name': live['name'], 'circuit': found_live.get('circuit_key'),
                             'keys': [keys[t]['session_key'] for t in sorted(keys, reverse=True)]}
        ran = [s for s in detail['sessions'] if s['order']]
        for n, s in enumerate(reversed(ran[-1:] if ran else [])):
            match = min(keys, key=lambda t: abs(t - s['start'])) if keys else None
            if match is None or abs(match - s['start']) > 900:
                continue
            key, race = keys[match]['session_key'], keys[match].get('session_type') == 'Race'
            drivers = {_last_name(d.get('last_name')): d for d in get('%sdrivers?session_key=%s' % (OPENF1, key)) or []}
            number = {d['driver_number']: _last_name(d.get('last_name')) for d in drivers.values()}
            results = {number.get(r['driver_number'], ''): r for r in get('%ssession_result?session_key=%s' % (OPENF1, key)) or []}
            stints = {}
            for st in get('%sstints?session_key=%s' % (OPENF1, key)) or []:
                stints[number.get(st['driver_number'], '')] = TYRE.get(str(st.get('compound')).upper(), '')
            for r in s['order']:
                last = _last_name(r['name'])
                r['team'] = _text((drivers.get(last) or {}).get('team_name'))
                r['tyre'] = stints.get(last, '')
                r['time'] = result_time(results[last], race) if last in results else ''
            rows = get('%sweather?session_key=%s' % (OPENF1, key)) or []
            detail['weather'] = weather(rows[-1]) if rows else None
    except Exception:
        pass
    return detail


def _text(v):
    return str(v or '').strip()


def _epoch(iso):
    from datetime import datetime, timezone
    try:
        return int(datetime.strptime(str(iso).replace('Z', '+0000'), '%Y-%m-%dT%H:%M%z').astimezone(timezone.utc).timestamp())
    except Exception:
        return None


def photo(athlete_id):
    return HEADSHOT % athlete_id if re.match(r'^\d+$', str(athlete_id or '')) else ''


def sessions(event):
    out = []
    for c in event.get('competitions') or []:
        abbr = _text((c.get('type') or {}).get('abbreviation'))
        state = _text(((c.get('status') or {}).get('type') or {}).get('state')) or 'pre'
        order = []
        for r in sorted(c.get('competitors') or [], key=lambda r: r.get('order') or 999):
            a = r.get('athlete') or {}
            name = _text(a.get('shortName') or a.get('displayName'))
            if name and r.get('order'):
                order.append({'name': name, 'photo': photo(r.get('id'))})
        out.append({'name': SESSION_NAMES.get(abbr, abbr or 'Session'), 'state': state, 'start': _epoch(c.get('date')), 'order': order})
    return out


def _standing(group, who):
    rows = []
    for e in (group.get('standings') or {}).get('entries') or []:
        stats = {s.get('name'): s for s in e.get('stats') or []}
        rank = int(float((stats.get('rank') or {}).get('value') or 0))
        pts = _text((stats.get('championshipPts') or stats.get('points') or {}).get('displayValue'))
        a, t = e.get('athlete') or {}, e.get('team') or {}
        name = _text(a.get('shortName') or a.get('displayName') or t.get('displayName'))
        if rank and name:
            rows.append({'rank': rank, 'name': name, 'points': pts, 'photo': photo(a.get('id')) if a else ''})
    rows.sort(key=lambda r: r['rank'])
    return rows[:MAX_STANDING]


def build(scoreboard, standings, event_id):
    """The weekend's detail, or None when the scoreboard does not have this event."""
    try:
        event = next(e for e in (scoreboard or {}).get('events') or [] if str(e.get('id')) == str(event_id))
    except StopIteration:
        return None
    ss = sessions(event)
    states = [s['state'] for s in ss]
    state = 'in' if 'in' in states else 'pre' if all(x == 'pre' for x in states) else 'post' if all(x == 'post' for x in states) else 'in'
    circuit = event.get('circuit') or {}
    addr = circuit.get('address') or {}
    comps = event.get('competitions') or []
    tv = ', '.join(dict.fromkeys(n for c in comps[-1:] for b in c.get('broadcasts') or [] for n in b.get('names') or []))
    drivers = teams = []
    for g in (standings or {}).get('children') or []:
        if 'Driver' in _text(g.get('name')):
            drivers = _standing(g, 'driver')
        elif 'Constructor' in _text(g.get('name')):
            teams = _standing(g, 'team')
    return {'kind': 'racing', 'state': state, 'name': _text(event.get('name')), 'sessions': ss, 'drivers': drivers, 'teams': teams,
            'weather': None, 'map': None, 'info': {'tv': tv, 'venue': _text(circuit.get('fullName')), 'place': ', '.join(x for x in (addr.get('city'), addr.get('country')) if x)}}


def pictures(detail):
    urls = []
    for s in (detail or {}).get('sessions') or []:
        urls += [r['photo'] for r in s['order']]
    for r in (detail or {}).get('drivers') or []:
        urls.append(r['photo'])
    return list(dict.fromkeys(u for u in urls if u))


def fetch(path, event_id, get=None, now=None, live=False):
    """The weekend's detail (kept 15 s while live, 10 minutes otherwise), or None. Never raises."""
    now = time.time() if now is None else now
    key = (path, str(event_id))
    hit = _cache.get(key)
    if hit and now - hit[0] < (15 if live else 600):
        return hit[1]
    try:
        if get is None:
            import sports_espn
            get = sports_espn.fetch_json
        detail = build(get(SCOREBOARD % path), get(STANDINGS % path), event_id)
        if detail is not None:
            enrich(detail, get)
    except Exception:
        return None
    if detail is not None:
        _cache[key] = (now, detail)
    return detail
