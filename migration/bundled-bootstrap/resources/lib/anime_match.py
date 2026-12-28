# -*- coding: utf-8 -*-
"""Anime season and episode matching: the other ways releases number one TMDb episode (Kodi Reimagined 1.4).

TMDb may hold one long season where releases say "2nd Season", "S2" or "Part 2" and start again at 1, or split what releases number
together. A small shipped table (anime_map.json) says which is which. A show that is not in it costs one dictionary lookup and nothing
changes; no answer is ever worked out from a title or guessed. No network, no Kodi imports.

Data: anime_map.json beside this file, our own format, pinned by DATA_SHA256. Every show is checked against two public pages;
no third-party dataset is used (Otaku's mappings.db and Anime-Lists state no licence, and the lists that do are built from them).
docs/ANIME-NUMBERING.md lists the pages and says how to add a show.

    {"version": 1, "credits": "...", "shows": {"<TMDb show id>": [
        {"tmdb_season": 1, "first": 13, "last": 24,      the TMDb episodes this release entry holds
         "start": 1,                                      the number releases give the first of them
         "season": 1, "part": 2,                          what releases call it (either may be null)
         "titles": ["Show Part 2"]}                       names used for this entry only, never the show's plain title
    ]}}

List every entry of a show, the first one too: a name that belongs to another entry is then refused.
"""
import hashlib
import json
import os
import re

import source_match

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'anime_map.json')
DATA_SHA256 = 'c78fb1495bf326594d7c17fe5118a95fd7a5646d7b9b946f069b8b9de279184d'
_loaded = {}


def _number(value, low=0):
    return isinstance(value, int) and not isinstance(value, bool) and value >= low


def _valid(row):
    return (isinstance(row, dict) and _number(row.get('tmdb_season')) and _number(row.get('first'), 1) and _number(row.get('last'), 1)
            and row['last'] >= row['first'] and _number(row.get('start'), 1)
            and all(row.get(k) is None or _number(row[k], 1) for k in ('season', 'part'))
            and isinstance(row.get('titles'), list) and all(isinstance(t, type(u'')) and t.strip() for t in row['titles']))


def load(path=None, digest=None):
    """{tmdb id: [rows]}. A missing, changed or damaged file is an empty table; a show with any bad row is left out."""
    path, digest = path or DATA_PATH, DATA_SHA256 if digest is None else digest
    key = (path, digest)
    if key not in _loaded:
        shows = {}
        try:
            with open(path, 'rb') as handle:
                raw = handle.read().replace(b'\r\n', b'\n')
            if hashlib.sha256(raw).hexdigest() == digest:
                data = json.loads(raw.decode('utf-8'))
                if data.get('version') == 1:
                    shows = dict((str(k), v) for k, v in data['shows'].items() if isinstance(v, list) and v and all(_valid(r) for r in v))
        except (IOError, OSError, ValueError, TypeError, KeyError, AttributeError):
            shows = {}
        _loaded[key] = shows
    return _loaded[key]


def _span(row):
    return row['start'], row['start'] + row['last'] - row['first']


def alternatives(tmdb, season, episode, counts, table=None):
    """The one other numbering of TMDb's season/episode, or None (not in the table, two rows claim it, or TMDb's season sizes do not
    bear the row out). `counts` is {TMDb season: episode count}."""
    rows = (load() if table is None else table).get(str(tmdb or ''))
    if not rows or season is None or not episode:
        return None
    season, episode, counts = int(season), int(episode), counts or {}
    covering = [r for r in rows if r['tmdb_season'] == season and r['first'] <= episode <= r['last']]
    if len(covering) != 1:
        return None
    row = covering[0]
    size = counts.get(season) or 0
    if episode > size or row['last'] > size:
        return None
    within = row['start'] + episode - row['first']
    named, part = row.get('season'), row.get('part')
    # "S02E01" can only be read the releases' way when TMDb has no other episode by that number.
    by_season = named is not None and (part is not None or (named, within) == (season, episode) or (counts.get(named) or 0) < within)
    own = dict((source_match.normalize(t), t) for t in row['titles'])
    other, ambiguous = [], []
    for r in rows:
        if r is row:
            continue
        low, high = _span(r)
        if (r.get('season'), r.get('part')) == (named, part) and low <= within <= high:
            by_season = False
        for title in r['titles']:
            key = source_match.normalize(title)
            if key not in own:
                other.append(title)
            elif low <= _span(row)[1] and high >= _span(row)[0]:       # one name, two entries numbered alike
                ambiguous.append(title)
    before = [counts.get(n) for n in range(1, season)]
    absolute = sum(before) + episode if season and all(before) else None
    return {'tmdb_season': season, 'tmdb_episode': episode, 'absolute': absolute, 'season': named, 'part': part, 'episode': within,
            'start': row['start'], 'by_season': by_season, 'titles': [t for t in row['titles'] if t not in ambiguous],
            'other_titles': other, 'ambiguous_titles': ambiguous}


def _current(exp):
    """The expected identity's numbering, when it is for the episode asked."""
    num = (exp or {}).get('numbering')
    if isinstance(num, dict) and num.get('tmdb_season') == exp.get('season') and num.get('tmdb_episode') == exp.get('episode'):
        return num
    return None


SEASON = re.compile(r'^(?:s(\d{1,2})(?![0-9])|season ?(\d{1,2})(?!\d)|(\d{1,2})(?:st|nd|rd|th) season(?![a-z]))')
SXE = re.compile(r'^ ?e(\d{1,4})(?:-?e(\d{1,4}))?(?![0-9])')
PART = re.compile(r'^ ?(?:- )?(?:part|cour) ?(\d{1,2})(?!\d)')
MARK = r'(?:- ?(?:(?:episode|ep|e) ?)?|(?:episode|ep|e) ?)'
RANGE = re.compile(r'^ ?' + MARK + r'?(\d{1,4})(?:-| ?~ ?)(\d{1,4})(?= |$)')
MARKED = re.compile(r'^ ?' + MARK + r'(\d{1,4})(?:v\d)?(?= |$)')
BARE = re.compile(r'^ ?(\d{1,4})(?:v\d)?(?= |$)')
DASHED = re.compile(r'^(?:s\d{1,2}|season ?\d{1,2}) - \d{1,4}(?:v\d)?(?= |$)')
ORDINAL = re.compile(r'^(?:\d{1,2}(?:st|nd|rd|th)|part|cour)$')
PACK_WORDS = frozenset(('batch', 'bd', 'complete')) | source_match.TAGS


def _read(name, exp, num):
    """(verdict, names one or several episodes). True: this name is the episode in the releases' numbering. False: the table says it is
    something else. None: nothing to add, the ordinary rules decide."""
    text = source_match._fold(source_match._clean(name))
    tokens = list(source_match.TOKEN.finditer(text))
    keys = {}
    for kind, titles in (('main', exp.get('titles') or ()), ('other', num['other_titles']), ('own', num['titles']),
                         ('ambiguous', num['ambiguous_titles'])):
        for title in titles:
            # The show's first title is never an entry's own name, whatever the table says.
            if kind != 'main' and source_match.normalize(title) == source_match.normalize((exp.get('titles') or [''])[0]):
                continue
            for key in source_match.title_keys(title):
                keys[key] = kind
    found = None
    for i, token in enumerate(tokens):
        title = source_match.normalize(text[:token.end()])
        kind = keys.get(title) or keys.get(title.replace(u' ', u''))
        after = tokens[i + 1].group(0) if i + 1 < len(tokens) else None
        if kind and (after is None or source_match._boundary(after, True) or ORDINAL.match(after) or after in ('season', 'batch')):
            found = (kind, token.end())                                 # the longest title wins
    if not found:
        return None, False
    kind, end = found
    rest = u' '.join(re.sub(r'[\s._\[\]()]+', u' ', text[end:]).split())
    while rest:
        word = rest.split(u' ')[0]
        year = source_match._year(word)
        country = source_match.COUNTRY.get(word)
        if year is not None:
            if exp.get('show_year') and year != exp['show_year']:
                return None, False
        elif country is None:
            break
        elif exp.get('countries') and country not in exp['countries']:
            return None, False
        rest = rest[len(word):].lstrip()
    # "S2 - 05", spaces round the dash, is season 2 episode 5; "S01-S05" and "Season 1-3" are ranges of seasons.
    if not DASHED.match(rest) and any(rx.search(rest) for rx in source_match.SEASON_RANGE):
        return None, False
    season = part = span = None
    sxe = False
    m = SEASON.match(rest)
    if m:
        season, rest = int(next(g for g in m.groups() if g)), rest[m.end():]
        e = SXE.match(rest)
        if e:
            sxe, span, rest = True, (int(e.group(1)), int(e.group(2) or e.group(1))), rest[e.end():]
    if span is None:
        m = PART.match(rest)
        if m:
            part, rest = int(m.group(1)), rest[m.end():]
        m = RANGE.match(rest)
        if m and int(m.group(2)) > int(m.group(1)):
            span = (int(m.group(1)), int(m.group(2)))
        else:
            m = MARKED.match(rest) or (BARE.match(rest) if season is None and part is None else None)
            if m and source_match._year(m.group(1)) is None:
                span = (int(m.group(1)), int(m.group(1)))
    words = rest.split()
    pack = span is None and (not words or words[0] in PACK_WORDS or re.match(r'^\d{3,4}p$', words[0]) is not None)
    covers = span is not None and span[0] <= num['episode'] <= span[1]
    if part == 1 and num['part'] is None:
        part = None                                                    # "Season 3 Part 1" of a season whose first entry it is
    one = span[0] if span is not None and span[0] == span[1] else None
    # Counted on the old way ("Part 2 name - 13", "- 60"): the number is TMDb's own, so the ordinary rules keep their say.
    counted_on = one is not None and part is None and one != num['episode'] and one in (exp.get('episode'), exp.get('absolute'))

    if kind == 'other' and counted_on:
        return None, False
    if kind in ('other', 'ambiguous'):
        return False, span is not None
    if kind == 'own':
        if (season is not None and season != (num['season'] or 1)) or (part is not None and part != num['part']):
            return False, span is not None
        if span is not None:
            return (None, False) if counted_on and not covers else (covers, True)
        return (True if pack else None), False
    if season is None and part is None:
        return None, False                                             # the plain title, numbered straight through: the ordinary rules
    if num['season'] is not None and (1 if season is None else season) == num['season'] and part == num['part']:
        if not num['by_season']:
            return None, False
        if span is None:
            return (True if pack else None), False
        if covers:
            return True, True
        if sxe:
            return None, False
    elif part is not None and num['part'] is not None and part != num['part']:
        return False, span is not None
    if span is None or sxe:
        return None, False
    # "Show S2 - 05" used to pass as a season 2 pack for any episode of season 2.
    if part is None and one is not None and season == exp.get('season') and one in (exp.get('episode'), exp.get('absolute')):
        return None, False
    if part is None and season == num['season'] and counted_on:        # "S2 - 29" for the season TMDb folded into its first
        return None, False
    return False, True


def judge(name, exp):
    """True / False / None for one release or file name (see _read)."""
    num = _current(exp)
    if not num:
        return None
    parts = [p for p in re.split(r'[/\\]', source_match._s(name)) if p.strip()]
    for text in ([parts[-1]] if len(parts) > 1 else []) + [name]:
        verdict = _read(text, exp, num)[0]
        if verdict is not None:
            return verdict
    return None


def pick_files(videos, exp, release, bare_number):
    """For the files of a pack [(path, size, ...)]: (files that may still be picked, files that are this episode in the releases'
    numbering). `release` is the pack's name; `bare_number(path)` reads a file that names no season ("Show - 01")."""
    num = _current(exp)
    if not num:
        return videos, []
    pack = _read(release, exp, num)[0] if release else None
    allowed, named, bare = [], [], []
    for item in videos:
        parts = [p for p in item[0].split('/') if p]
        verdict, numbered = _read(parts[-1], exp, num)
        folders = [_read(p, exp, num)[0] for p in parts[:-1]]
        if verdict is False or (verdict is None and False in folders):
            continue
        allowed.append(item)
        if verdict and numbered:
            named.append(item)
        elif verdict is None and (pack or True in folders) and not re.search(r'(?i)(?<![a-z0-9])(s\d{1,2}|season)(?![a-z])|\d{1,2}x\d{2}', parts[-1]):
            number = bare_number(item[0])
            if number is not None:
                bare.append((number, item))
    # A bare "- 05" counts only in a pack that visibly starts its numbering where this entry does.
    if not named and bare and min(n for n, _ in bare) == num['start']:
        named = [item for n, item in bare if n == num['episode']]
    return allowed, named


def search_words(exp):
    """One more query for a site that is searched by name, or '' (the ordinary words are enough)."""
    num = _current(exp)
    if not num:
        return ''
    if num['titles']:
        words = '%s %02d' % (num['titles'][0], num['episode'])
    elif num['by_season'] and exp.get('titles'):
        words = '%s S%d%s %02d' % (exp['titles'][0], num['season'], ' Part %d' % num['part'] if num['part'] else '', num['episode'])
    else:
        return ''
    return ' '.join(re.sub(r'[^A-Za-z0-9\s.]+', ' ', words.replace('&', 'and')).split())
