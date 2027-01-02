"""The rows the redesigned game page draws under its tabs (owner mockups 2026-11-28): Stats, Play-By-Play and Standings, each ending with the game's information.

`rows(detail, tab, when, pictures)` turns sports_game_detail's data into a flat list of slots; the page (sports_game_page.py) draws up to SLOTS of them, each by its
`form`, and sports_game.py writes their properties. Pure. A slot is {'form', 'pos', 't1', 't2', 'r', 'c1'..'c7', 'img', 'ik' ('photo' for a player's picture, 'logo'), 'hi', 'pct', 'glyph', 'ca', 'cb'}:
  form  'title' (a card's heading, with the team logo left of it when `img`), 'head' (a table's column titles), 'ohead' (the odds table's),  'row' (a player or team: picture, name, up to seven
        figures, right-aligned), 'status' (picture, name, one line of text on the right), 'leader' (picture, name, a line under it), 'stat' (two figures and a label over a split bar), 'odds' (a team, spread,
        total, moneyline: two lines each), 'play' (when, then the text and a second line), 'drive' (a team's drive: logo, name, result, summary), 'note' (small grey text),
        'ginfo' (the "Game Information" heading), 'info' (an icon and a line), 'empty' (a centred message), 'gap'.
  pos   'only' / 'first' / 'mid' / 'last': the slot's place in its grouped card (rounded ends), '' for a slot with no card.
A picture the phone does not have yet is left empty (`img` ''): the page draws nothing there, never a placeholder."""
from reimagined_words import t

SLOTS = 56
TABS = ('stats', 'plays', 'standings')
TAB_LABELS = {'stats': 'Stats', 'plays': 'Play-By-Play', 'standings': 'Standings'}
RACE_LABELS = {'stats': 'Results', 'plays': 'Schedule', 'standings': 'Standings'}   # the same three tabs for a race weekend


def labels(detail):
    return RACE_LABELS if (detail or {}).get('kind') == 'racing' else TAB_LABELS
GREY = 'FF8E8E93'
CELLS = 7
GREEN, RED, ORANGE = 'FF30D158', 'FFFF453A', 'FFFF9F0A'


def tint(color):
    """An 'FFRRGGBB' colour for a stat bar from ESPN's 'rrggbb' team colour, lifted when it would vanish on black."""
    c = str(color or '').strip().lstrip('#')
    if len(c) != 6 or any(x not in '0123456789abcdefABCDEF' for x in c):
        return 'FF8E8E93'
    rgb = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    light = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255
    if light < 0.22:
        mix = 0.5
        rgb = [round(v + (255 - v) * mix) for v in rgb]
    return 'FF%02X%02X%02X' % tuple(rgb)


def grey(text):
    return '[COLOR %s]%s[/COLOR]' % (GREY, text)


def slot(form, **kw):
    s = {'form': form, 'pos': '', 't1': '', 't2': '', 'r': '', 'img': '', 'ik': 'logo', 'hi': '', 'pct': '', 'glyph': '', 'ca': '', 'cb': ''}
    s.update({'c%d' % i: '' for i in range(1, CELLS + 1)})
    s.update(kw)
    return s


def cells(values):
    """{'c1'..'c7'}: the figures right-aligned, so a short table uses the right-hand columns."""
    values = [str(v) for v in values][-CELLS:]
    out = {'c%d' % i: '' for i in range(1, CELLS + 1)}
    for n, v in enumerate(values):
        out['c%d' % (CELLS - len(values) + n + 1)] = v
    return out


def result_text(result):
    color = RED if result == 'Live' else GREEN if result in ('Touchdown', 'Field Goal', 'Rushing TD', 'Passing TD') else GREY
    return '[COLOR %s]%s[/COLOR]' % (color, result) if result else ''


def play(**kw):
    """A play row: 'play' (the text on up to two lines) or, with a second line (score, spot), the taller 'plays'."""
    return slot('plays' if kw.get('t2') else 'play', **kw)


def card(slots):
    """The slots of one grouped card with their `pos`."""
    slots = [s for s in slots if s]
    for n, s in enumerate(slots):
        s['pos'] = 'only' if len(slots) == 1 else 'first' if n == 0 else 'last' if n == len(slots) - 1 else 'mid'
    return slots


def pic(pictures, url):
    return (pictures or {}).get(url or '', '')


def name_text(name, pos=''):
    return name + (('  ' + grey(pos)) if pos else '')


# ---------------------------------------------------------------- stats
def odds_card(d):
    o = d.get('odds')
    if not o:
        return None
    out = [slot('title', t1=t('Betting Odds')), slot('ohead', t1=t('Team'), c5=t('Spread'), c6=t('Total'), c7=t('Moneyline'))]
    for r in o['rows']:
        out.append(slot('odds', t1=r['team'], c5='%s[CR]%s' % (r['spread'] or '–', r['spread_odds']) if r['spread'] else '–',
                        c6='%s[CR]%s' % (r['total'], r['total_odds']) if r['total'] else '–', c7=r['moneyline'] or '–'))
    out.append(slot('note', t1=t('Odds provided by %s') % o['provider'] if o.get('provider') else t('Odds')))
    return card(out)


def line_card(d, pictures):
    ls = d.get('linescore')
    if not ls:
        return None
    out = [slot('head', t1='', **cells(ls['head']))]
    for r in ls['rows']:
        out.append(slot('row', t1=r['name'], img=pic(pictures, r['logo']), **cells(r['cells'] + [r['total']])))
    return card(out)


def stats_card(d, title, rows):
    if not rows:
        return None
    out = [slot('title', t1=title)]
    ca, cb = tint(d['away']['color']), tint(d['home']['color'])
    # Owner (build 812): "the numbers do not line up ... why is there a % next to it": a legend says which colour is which team, and a percentage row shows its % on the figure.
    out.append(slot('head', t1='[COLOR %s]\u25cf[/COLOR] %s' % (ca, d['away']['abbr']), r='%s [COLOR %s]\u25cf[/COLOR]' % (d['home']['abbr'], cb)))
    for r in rows:
        total = (r['a'] or 0) + (r['b'] or 0)
        pct = r['label'].rstrip().endswith('%')
        out.append(slot('stat', t1=r['label'], c1=r['a_text'] + ('%' if pct and not r['a_text'].endswith('%') else ''), c2=r['b_text'] + ('%' if pct and not r['b_text'].endswith('%') else ''), pct=str(int(round(100.0 * (r['a'] or 0) / total))) if total else '50', ca=ca, cb=cb))
    return card(out)


def basketball_cards(d, pictures):
    cards = []
    for side in d['players']:
        out = [slot('title', t1=side['name'], img=pic(pictures, side['logo']))]
        for g in side['groups']:
            if not g['rows']:
                continue
            out.append(slot('head', t1=g['name'], **cells(side['head'] if g['name'] == t('Starters') else [''] * len(side['head']))))
            for r in g['rows']:
                out.append(slot('row', t1=name_text(r['name'], r['pos']), img=pic(pictures, r['photo']), ik='photo', **cells(r['cells'])))
        cards.append(card(out))
    return cards


def football_cards(d, pictures):
    cards = []
    for side in d['players']:
        out = [slot('title', t1=side['title']), slot('head', t1=t('Player'), **cells(side['head']))]
        for r in side['rows']:
            out.append(slot('row', t1=name_text(r['name'], '%s · %s' % (r['pos'], r['team']) if r['pos'] else r['team']), img=pic(pictures, r['photo']), ik='photo', **cells(r['cells'])))
        cards.append(card(out))
    return cards


def injury_card(d, pictures):
    rows = d.get('injuries') or []
    if not rows:
        return None
    out = [slot('title', t1=t('Injuries'))]
    for r in rows:
        color = RED if r['status'].lower().startswith('out') else ORANGE
        out.append(slot('status', t1=name_text(r['name'], '%s · %s' % (r['pos'], r['team']) if r['pos'] else r['team']), img=pic(pictures, r['photo']), ik='photo',
                        r='[COLOR %s]%s[/COLOR]' % (color, r['status'])))
    return card(out)


def key_players_card(d, pictures):
    rows = d.get('leaders') or []
    if not rows:
        return None
    out = [slot('title', t1=t('Key Players'))]
    for r in rows:
        # Two lines: a football passer's figures ("312-478, 4213 YDS, 31 TD, 10 INT") stood over the position when both shared one.
        out.append(slot('leader', t1=name_text(r['name'], '%s · %s' % (r['pos'], r['team']) if r['pos'] else r['team']), img=pic(pictures, r['photo']), ik='photo',
                        t2='%s  %s' % (grey(r['cat']), r['value'])))
    return card(out)


def score_row(d):
    """The current score as the first team stat ("Points", away on the left), from the line score's totals; None when there is no score yet. Owner (2026-11-28, a live NBA game): Team Stats began with Field Goal %, not the score."""
    rows = ((d.get('linescore') or {}).get('rows')) or []
    try:
        a, b = int(rows[0]['total']), int(rows[1]['total'])
    except (IndexError, KeyError, TypeError, ValueError):
        return None
    return {'label': t('Points') if d['kind'] == 'basketball' else t('Score'), 'a': float(a), 'b': float(b), 'a_text': str(a), 'b_text': str(b)}


def stats_tab(d, pictures):
    cards = [odds_card(d)]
    if d['state'] != 'pre':
        first = score_row(d)
        cards += [line_card(d, pictures), stats_card(d, t('Team Stats'), ([first] if first else []) + list(d.get('team_stats') or []))]
        cards += basketball_cards(d, pictures) if d['kind'] == 'basketball' else football_cards(d, pictures)
    else:
        cards += [stats_card(d, t('Season Stats'), d.get('season_stats')), key_players_card(d, pictures)]
    cards.append(injury_card(d, pictures))
    return [c for c in cards if c]


# ---------------------------------------------------------------- plays
PERIODS = ('Q1', 'Q2', 'Q3', 'Q4', 'OT')   # the Play-By-Play's pills; every overtime is one "OT"
PLAYS_SHOWN = 44


def period_of(play):
    when = str(play.get('when') or '')
    return 'OT' if when.startswith('OT') else when


def periods(d):
    """The quarters that have plays, in game order (basketball only; [] otherwise)."""
    if d.get('kind') != 'basketball' or d.get('state') == 'pre':
        return []
    have = {period_of(p) for p in d.get('plays') or []}
    return [x for x in PERIODS if x in have]


def current_period(d):
    """The latest quarter with plays: the one the Play-By-Play opens on."""
    got = periods(d)
    return got[-1] if got else ''


def plays_tab(d, pictures, when='', quarter=''):
    if d['state'] == 'pre':
        return [card([slot('empty', t1=t('No plays yet'), t2=(t('Plays appear here from the start, %s, and update every few seconds.') % when) if when else t('Plays appear here once the game starts.'))])]
    cards = []
    if d['kind'] == 'basketball':
        out = []
        quarter = quarter if quarter in periods(d) else current_period(d)
        mine = [p for p in d['plays'] if not quarter or period_of(p) == quarter]   # newest first
        for p in mine[:PLAYS_SHOWN]:
            out.append(play(c1=p['clock'], c2=p['when'], t1=p['text'], t2=grey(p['score']) if p['score'] else ''))
        if len(mine) > PLAYS_SHOWN:
            out.append(slot('note', t1=t('Showing the latest %d of %d plays in %s') % (PLAYS_SHOWN, len(mine), quarter)))
        if out:
            cards.append(card(out))
    else:
        out = []
        for dr in d['drives']:
            out.append(slot('drive', t1=dr['name'], t2=result_text(dr['result']), c1=dr['summary'], img=pic(pictures, dr['logo']), hi='1' if dr['live'] else ''))
            for p in dr['plays'][:3]:
                out.append(play(c1=p['down'], c2=t('Q%s %s') % (p['period'], p['clock']) if p['period'] else p['clock'], t1=p['text'], t2=grey(p['spot']) if p['spot'] else ''))
        if out:
            cards.append(card(out))
        sc = [slot('title', t1=t('Scoring Plays'))]
        for p in d['scoring']:
            sc.append(play(c1=p['when'], c2=p['clock'], t1=p['text'], t2=grey(p['score'])))
        if len(sc) > 1:
            cards.append(card(sc))
    if not cards:
        cards.append(card([slot('empty', t1=t('No plays yet'), t2=t('They appear here as the game goes on.'))]))
    return cards


# ---------------------------------------------------------------- standings
def standings_tab(d, pictures):
    cards = []
    for g in d.get('standings') or []:
        out = [slot('title', t1=g['title']), slot('head', t1='', **cells(g['head']))]
        for r in g['rows']:
            out.append(slot('row', t1='%d   %s' % (r['rank'], r['name']), img=pic(pictures, r['logo']), hi='1' if r['mine'] else '', **cells(r['cells'])))
        cards.append(card(out))
    forms = d.get('form') or []
    if forms:
        out = [slot('title', t1=t('Recent Form'))]
        for f in forms:
            letters = '  '.join('[COLOR %s]%s[/COLOR]' % (GREEN if x == 'W' else RED, x) for x in f['results'])
            out.append(slot('status', t1=f['name'], img=pic(pictures, f['logo']), r=letters, hi='1'))
            for g in f['games']:
                color = GREEN if g['result'].startswith('W') else RED
                out.append(slot('status', t1=grey(g['when']), r='[COLOR %s]%s[/COLOR]' % (color, g['result'])))
        cards.append(card(out))
    series = (d.get('info') or {}).get('series')
    if series:
        cards.append(card([slot('title', t1=t('Season Series')), slot('note', t1=series)]))
    if not cards:
        cards.append(card([slot('empty', t1=t('Standings are not available yet'), t2=t('They appear here once ESPN has them for this game.'))]))
    return cards


# ---------------------------------------------------------------- information
def info_slots(d, when=''):
    """The Game Information block that closes every tab: time, weather, officials, then the location last."""
    i = d.get('info') or {}
    rows = [('clock', t('Time'), when or ''), ('weather', t('Weather'), i.get('weather', '')), ('person', t('Officials'), i.get('officials', '')),   # no TV row (owner, 2026-11-29)
            ('pin', t('Location'), ', '.join(x for x in (i.get('venue', ''), i.get('place', '')) if x))]
    rows = [r for r in rows if r[2]]
    if not rows:
        return []
    return [slot('gap'), slot('ginfo', t1=t('Race Information') if d.get('kind') == 'racing' else t('Game Information'))] + [slot('info', glyph=g, t1='%s  %s' % (grey(label + ':'), text)) for g, label, text in rows]


# ---------------------------------------------------------------- a race weekend
TYRES = {'S': 'FFFF453A', 'M': 'FFFFD60A', 'H': 'FFFFFFFF', 'I': 'FF30D158', 'W': 'FF0A84FF'}


def tyre_text(letter):
    return '[COLOR %s]%s[/COLOR]' % (TYRES.get(letter, GREY), letter) if letter else ''


def results_tab(d, pictures):
    """Each session's finishing order, the latest session in full (22 drivers), earlier ones as their top five."""
    done = [s for s in d['sessions'] if s['order']]
    cards = []
    for n, s in enumerate(reversed(done)):
        shown = s['order'] if n == 0 else s['order'][:5]
        live = s['state'] == 'in'
        out = [slot('title', t1=s['name'] + ('  ' + '[COLOR %s]%s[/COLOR]' % (RED, t('Live')) if live else ''))]
        full = any(r.get('time') for r in shown)   # OpenF1 answered: team, tyre and time as the reference
        out.append(slot('head', t1=t('Driver'), **(dict(cells([]), c4=t('Tyre'), c7=t('Time')) if full else cells([t('Pos')]))))
        for i, r in enumerate(shown, 1):
            if full:
                out.append(slot('driver', t1=r['name'], t2=r.get('team', ''), img=pic(pictures, r['photo']), ik='photo', c1=str(i), c2=tyre_text(r.get('tyre')), c3=r.get('time', '')))
            else:
                out.append(slot('row', t1=r['name'], img=pic(pictures, r['photo']), ik='photo', **cells([str(i)])))
        cards.append(card(out))
    w = d.get('weather')
    if w and cards:   # right under the latest session, ahead of the earlier ones (a long list is cut at the end)
        names = ('Air Temp', 'Humidity', 'Pressure', 'Track Temp', 'Speed', 'Direction')      # the keys of the weather answer; translated where they are shown
        out = [slot('title', t1=t('Track Conditions'))]
        for a in (0, 3):
            out.append(slot('cond', c1=t(names[a]), c2=t(names[a + 1]), c3=t(names[a + 2]), c4=w[names[a]], c5=w[names[a + 1]], c6=w[names[a + 2]]))
        cards.insert(1, card(out))
    if not cards:
        cards.append(card([slot('empty', t1=t('No results yet'), t2=t('The order appears here once a session has run.'))]))
    return cards


def schedule_tab(d, when_text):
    out = [slot('title', t1=t('Schedule'))]
    for s in d['sessions']:
        state = {'in': '[COLOR %s]%s[/COLOR]' % (RED, t('Live')), 'post': grey(t('Done'))}.get(s['state'], '')
        day, _, clock = (when_text(s['start']) if when_text and s['start'] else '').partition(' \u00b7 ')   # "Fri, Nov 27" over "5:30 AM", as the reference
        out.append(slot('sched', t1=s['name'], t2=state, r=day, c1=clock))
    return [card(out)]


def race_standings(d, pictures):
    cards = []
    for title, key in ((t('Drivers'), 'drivers'), (t('Constructors'), 'teams')):
        rows = d.get(key) or []
        if rows:
            out = [slot('title', t1=title), slot('head', t1='', **cells(['PTS']))]
            for r in rows:
                out.append(slot('row', t1='%d   %s' % (r['rank'], r['name']), img=pic(pictures, r['photo']), ik='photo', **cells([r['points']])))
            cards.append(card(out))
    return cards or [card([slot('empty', t1=t('Standings are not available yet'), t2=t('They appear here once ESPN has them.'))])]


def rows(detail, tab, when='', pictures=None, when_text=None, quarter=''):
    """The slots of one tab (at most SLOTS). `when` is the game's time as the page words it ('Today at 2:00 PM'); `pictures` maps an address to the file on the phone."""
    if not detail:
        return [slot('empty', t1=t('Loading the game'), t2=t('The details appear here in a moment.'))]
    tab = tab if tab in TABS else 'stats'
    if detail.get('kind') == 'racing':
        cards = results_tab(detail, pictures) if tab == 'stats' else schedule_tab(detail, when_text) if tab == 'plays' else race_standings(detail, pictures)
        out = []
        for n, c in enumerate(cards):
            out += ([slot('gap')] if n else []) + c
        tail = info_slots(detail, when)
        body = out[:SLOTS - len(tail)]
        if body and body[-1]['pos'] in ('mid', 'first'):
            body[-1]['pos'] = 'last' if body[-1]['pos'] == 'mid' else 'only'
        return body + tail
    cards = stats_tab(detail, pictures) if tab == 'stats' else plays_tab(detail, pictures, when, quarter) if tab == 'plays' else standings_tab(detail, pictures)
    out = []
    for n, c in enumerate(cards):
        if n:
            out.append(slot('gap'))
        out += c
    tail = info_slots(detail, when)
    body = out[:SLOTS - len(tail)]
    if body and body[-1]['pos'] in ('mid', 'first'):   # cut inside a card: round its new last row
        body[-1]['pos'] = 'last' if body[-1]['pos'] == 'mid' else 'only'
    return body + tail   # the game's information always closes the tab; a long box score is cut instead
