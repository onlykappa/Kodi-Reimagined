"""Anime numbering (anime_match.py) and where it joins the search, the title check and the file pick. Invented show, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock
import shared_files

LIB = shared_files.LIB
sys.path.insert(0, str(LIB))

import alldebrid
import anime_match
import independent_search
import independent_sites
import integrated_stream
import provider_fallback
import provider_pack14
import source_match
import stremio_addon
import stremio_source

SHOW = 'Star Harbor'


def row(season, first, last, named, part=None, titles=(), start=1):
    return {'tmdb_season': season, 'first': first, 'last': last, 'start': start, 'season': named, 'part': part, 'titles': list(titles)}


# 900001: TMDb keeps one long season, releases restart twice. 900002: releases split TMDb's season 2 into two parts.
# 900003: specials under their own name. 900004: releases number the second cour on from the first (13-24).
# 900005: releases call TMDb's season 2 their season 5.
TABLE = {
    '900001': [row(1, 1, 12, 1), row(1, 13, 24, 2, titles=['Star Harbor 2nd Season']),
               row(1, 25, 36, 2, 2, titles=['Star Harbor 2nd Season Part 2'])],
    '900002': [row(1, 1, 12, 1), row(2, 1, 12, 2), row(2, 13, 24, 2, 2, titles=['Star Harbor Night Arc'])],
    '900003': [row(0, 1, 2, None, titles=['Star Harbor OVA'])],
    '900004': [row(1, 1, 12, 1), row(2, 1, 12, 2, titles=['Star Harbor 2nd Season']),
               row(2, 13, 24, 2, 2, titles=['Star Harbor 2nd Season'], start=13)],
    '900005': [row(1, 1, 12, 1), row(2, 1, 12, 5)],
}
COUNTS = {'900001': {1: 36}, '900002': {1: 12, 2: 24}, '900003': {0: 2, 1: 12}, '900004': {1: 12, 2: 24},
          '900005': {1: 12, 2: 12}}


def expected(tmdb, season, episode, absolute=None):
    exp = source_match.expected('anime', [SHOW], tmdb=tmdb, imdb='tt1234567', season=season, episode=episode, absolute=absolute,
                                show_year=2020, countries=['JP'])
    found = anime_match.alternatives(tmdb, season, episode, COUNTS.get(tmdb, {}), TABLE)
    if found:
        exp['numbering'] = found
        exp['absolute'] = exp['absolute'] or (found['absolute'] if season > 1 else None)
    return exp


def ok(name, exp):
    return source_match.check(name, exp)[0]


def files(*paths):
    return [(p, 100, p) for p in paths]


def picked(pack, exp, release):
    got = alldebrid.pick(files(*pack), 'episode', exp['season'], exp['episode'], offset=12 if exp['season'] == 2 else None,
                         expected=exp, release=release)
    return [f[0] for f in got]


class Ordinary(unittest.TestCase):
    def test_show_not_in_the_table_is_untouched(self):
        exp = expected('555', 2, 5, absolute=17)
        self.assertNotIn('numbering', exp)
        self.assertIsNone(anime_match.judge('Star Harbor 2nd Season - 05', exp))
        for name, want in (('Star.Harbor.S02E05.1080p', True), ('Star Harbor - 17', True), ('Star Harbor S2 - 05', True),
                           ('Star Harbor S03E05', False), ('Star Harbor 2nd Season - 05', False)):
            self.assertEqual(ok(name, exp), want, name)
        self.assertEqual(picked(['Show S02E05.mkv', 'Show S02E06.mkv'], exp, 'Star Harbor S02'), ['Show S02E05.mkv'])
        self.assertEqual(len(independent_sites.Nyaa().plan(provider_fallback.request_from_expected(exp))), 1)


class SeasonDashEpisode(unittest.TestCase):
    def test_one_episode_no_longer_passes_as_a_season_pack(self):
        exp = expected('555', 2, 7, absolute=31)
        self.assertNotIn('numbering', exp)
        for name in ('Star Harbor S2 - 07', 'Star Harbor S2 - 07v2 [1080p]', 'Star Harbor Season 2 - 07', 'Star Harbor S2 - 31',
                     'Star Harbor S2 - 01-12', 'Star Harbor S01-S05', 'Star Harbor S2 1080p', 'Star Harbor Season 2'):
            self.assertTrue(ok(name, exp), name)
        for name in ('Star Harbor S2 - 05', 'Star Harbor Season 2 - 05', 'Star.Harbor.S2.-.05.1080p'):
            self.assertFalse(ok(name, exp), name)
        self.assertFalse(ok('Star Harbor S2 - 07', expected('555', 3, 7)))
        season = source_match.expected('season', [SHOW], season=2)        # a season download is as before
        self.assertTrue(ok('Star Harbor S2 - 05', season))


class Numbering(unittest.TestCase):
    def test_restarted_numbering_in_one_long_season(self):
        exp = expected('900001', 1, 13)
        for name in ('[Grp] Star Harbor 2nd Season - 01 (1080p)', 'Star.Harbor.S02E01.1080p.WEB', 'Star Harbor S2 - 01',
                     'Star Harbor Season 2 - 01', 'Star Harbor 2nd Season [Batch]', 'Star Harbor S02 1080p', 'Star Harbor - 13',
                     'Star Harbor S01E13', 'Star Harbor 2nd Season (01-12)'):
            self.assertTrue(ok(name, exp), name)
        # The first four were refused before; these stay (or are now) refused.
        for name in ('Star Harbor 2nd Season - 02', 'Star Harbor S02E02', 'Star Harbor S2 - 02', 'Star Harbor S03E01',
                     'Star Harbor 2nd Season Part 2 - 01', 'Star Harbor S2 Part 2 - 01', 'Star Harbor 3rd Season - 01',
                     'Star Harbor Movie - 01', 'Another Show S02E01'):
            self.assertFalse(ok(name, exp), name)

    def test_second_part_named_differently(self):
        exp = expected('900001', 1, 26)
        for name in ('Star Harbor 2nd Season Part 2 - 02', 'Star Harbor S2 Part 2 - 02', 'Star Harbor Season 2 Part 2 - 02'):
            self.assertTrue(ok(name, exp), name)
        for name in ('Star Harbor 2nd Season - 02', 'Star Harbor S2 - 02', 'Star Harbor S02E02', 'Star Harbor S2 Part 2 - 03'):
            self.assertFalse(ok(name, exp), name)

    def test_split_cours_inside_a_tmdb_season(self):
        exp = expected('900002', 2, 14)
        for name in ('Star Harbor S2 Part 2 - 02', 'Star Harbor Night Arc - 02', 'Star Harbor S02E14', 'Star Harbor - 26'):
            self.assertTrue(ok(name, exp), name)
        for name in ('Star Harbor S2 - 02', 'Star Harbor S02E02', 'Star Harbor Night Arc - 03', 'Star Harbor S2 Part 1 - 02'):
            self.assertFalse(ok(name, exp), name)
        first = expected('900002', 2, 2)
        self.assertFalse(ok('Star Harbor Night Arc - 02', first))       # the other cour's name
        self.assertFalse(ok('Star Harbor S2 Part 2 - 02', first))       # passed as a season 2 pack before

    def test_one_name_numbered_straight_across_two_cours(self):
        exp = expected('900004', 2, 14)
        self.assertTrue(ok('Star Harbor 2nd Season - 14', exp))
        self.assertFalse(ok('Star Harbor 2nd Season - 02', exp))

    def test_specials(self):
        exp = expected('900003', 0, 2)
        self.assertTrue(ok('Star Harbor OVA - 02', exp))
        self.assertFalse(ok('Star Harbor OVA - 01', exp))
        self.assertFalse(ok('Star Harbor S01E02', exp))

    def test_ambiguous_rows_give_no_answer(self):
        table = {'7': [row(1, 1, 12, 1), row(1, 12, 24, 2)]}
        self.assertIsNone(anime_match.alternatives('7', 1, 12, {1: 24}, table))
        self.assertIsNone(anime_match.alternatives('900001', 1, 13, {}, TABLE))           # TMDb's sizes unknown
        self.assertIsNone(anime_match.alternatives('900001', 1, 13, {1: 20}, TABLE))      # the row runs past TMDb's season
        self.assertIsNone(anime_match.alternatives('900001', 2, 1, {1: 36}, TABLE))
        # TMDb has its own S02E01, so "S02E01" cannot be read as the table's "season 2" episode 1.
        table = {'7': [row(1, 13, 24, 2)]}
        found = anime_match.alternatives('7', 1, 13, {1: 24, 2: 12}, table)
        self.assertFalse(found['by_season'])
        exp = dict(source_match.expected('anime', [SHOW], tmdb='7', season=1, episode=13), numbering=found)
        self.assertFalse(ok('Star Harbor S02E01', exp))
        # One name for two entries that both start at 1 is nobody's.
        table = {'7': [row(1, 1, 12, 1, titles=['Harbor Arc']), row(1, 13, 24, 2, titles=['Harbor Arc'])]}
        exp = dict(source_match.expected('anime', [SHOW, 'Harbor Arc'], tmdb='7', season=1, episode=13),
                   numbering=anime_match.alternatives('7', 1, 13, {1: 24}, table))
        self.assertFalse(ok('Harbor Arc - 01', exp))

    def test_saved_numbering_for_another_episode_is_ignored(self):
        exp = dict(expected('900001', 1, 13), episode=14)
        self.assertIsNone(anime_match.judge('Star Harbor 2nd Season - 01', exp))


class DataFile(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.folder))

    def load(self, raw, digest=None):
        path = self.folder / ('%d.json' % len(list(self.folder.iterdir())))
        path.write_bytes(raw)
        return anime_match.load(str(path), digest or hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest())

    def test_shipped_file_matches_its_pin(self):
        raw = Path(anime_match.DATA_PATH).read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(raw).hexdigest(), anime_match.DATA_SHA256)
        self.assertEqual(json.loads(raw)['version'], 1)

    def test_good_missing_changed_and_damaged(self):
        good = json.dumps({'version': 1, 'shows': TABLE}, indent=1).encode()
        self.assertEqual(self.load(good), TABLE)
        self.assertEqual(self.load(good.replace(b'\n', b'\r\n')), TABLE)          # a Windows checkout
        self.assertEqual(anime_match.load(str(self.folder / 'none.json'), 'x'), {})
        self.assertEqual(self.load(good, digest='0' * 64), {})
        for raw in (b'{"version": 1, "shows": ', b'\xff\xfe', b'[]', b'{"version": 2, "shows": {}}', b'{"version": 1, "shows": []}'):
            self.assertEqual(self.load(raw), {}, raw)
        bad = {'version': 1, 'shows': {'1': [row(1, 5, 2, 1)], '2': [{'tmdb_season': 1}], '3': [row(1, 1, 2, 1)]}}
        self.assertEqual(list(self.load(json.dumps(bad).encode())), ['3'])

    def test_bad_additional_way_drops_the_whole_show(self):
        good = {'first': 13, 'last': 24, 'start': 1, 'season': 1, 'part': 2, 'titles': ['Star Harbor Night Arc']}
        for ways in ([], None, [None], [dict(good, first=0)], [dict(good, last=25)], [dict(good, start=True)],
                     [dict(good, titles=[''])], [dict(good, titles=[], season=None)], [dict(good, ways=[good])]):
            entry = dict(row(1, 1, 24, 2), ways=ways)
            data = {'version': 1, 'shows': {'7': [entry], '8': [row(1, 1, 12, 1)]}}
            self.assertEqual(list(self.load(json.dumps(data).encode())), ['8'], ways)


# The shipped table: (show, TMDb id, title, TMDb season sizes).
REAL = {'bleach': ('30984', 'Bleach', {1: 366, 2: 50}),
        'frieren': ('209867', "Frieren: Beyond Journey's End", {1: 38}), 'oshi': ('203737', 'Oshi no Ko', {1: 35}),
        'spy': ('120089', 'Spy x Family', {1: 25, 2: 12, 3: 13}), 'mushoku': ('94664', 'Mushoku Tensei', {1: 23, 2: 24, 3: 14}),
        'titan': ('1429', 'Attack on Titan', {1: 25, 2: 12, 3: 22, 4: 28})}


def real(show, season, episode):
    tmdb, title, sizes = REAL[show]
    exp = source_match.expected('anime', [title], tmdb=tmdb, season=season, episode=episode, countries=['JP'])
    exp['numbering'] = anime_match.alternatives(tmdb, season, episode, sizes)
    assert exp['numbering'], (show, season, episode)
    return exp


class Shipped(unittest.TestCase):
    def test_every_row_loads_and_rows_do_not_overlap(self):
        raw = json.loads(Path(anime_match.DATA_PATH).read_text(encoding='utf-8'))['shows']
        self.assertEqual(anime_match.load(), raw)                       # the pin matches and no show was dropped
        self.assertGreaterEqual(len(raw), 12)
        for tmdb, rows in raw.items():
            self.assertTrue(all(anime_match._valid(r) for r in rows), tmdb)
            held = [(r['tmdb_season'], n) for r in rows for n in range(r['first'], r['last'] + 1)]
            self.assertEqual(len(held), len(set(held)), tmdb)

    def test_a_part_without_the_show_is_not_a_name(self):
        import anime_match
        rows = json.loads(open(anime_match.DATA_PATH, encoding='utf-8').read())['shows']['30984']
        titles = [t for r in rows for w in [r] + r.get('ways', []) for t in w['titles']]
        self.assertFalse([t for t in titles if t.lower().startswith('part ')])

    def test_existing_shows_keep_their_numbering_and_queries(self):
        import re
        previous = {'209867', '240411', '203737', '127532', '120089', '100565', '94664', '82684',
                    '86031', '1429', '60863', '88046', '45782'}
        for tmdb in previous:
            rows = anime_match.load()[tmdb]
            sizes = {}
            for r in rows:
                s = r['tmdb_season']
                sizes[s] = max(sizes.get(s, 0), r['last'])
            for r in rows:
                s = r['tmdb_season']
                for e in range(r['first'], r['last'] + 1):
                    within = r['start'] + e - r['first']
                    num = anime_match.alternatives(tmdb, s, e, sizes)
                    self.assertEqual(num, {
                        'tmdb_season': s, 'tmdb_episode': e, 'absolute': sum(sizes[n] for n in range(1, s)) + e,
                        'season': r['season'], 'part': r['part'], 'episode': within, 'start': r['start'],
                        'by_season': True, 'titles': r['titles'], 'ambiguous_titles': [],
                        'other_titles': [t for other in rows if other is not r for t in other['titles']]}, (tmdb, s, e))
                    exp = dict(source_match.expected('anime', [SHOW], tmdb=tmdb, season=s, episode=e), numbering=num)
                    label = '%s S%d%s' % (SHOW, r['season'], ' Part %d' % r['part'] if r['part'] else '')
                    words = '%s %02d' % (r['titles'][0] if r['titles'] else label, within)
                    words = ' '.join(re.sub(r'[^A-Za-z0-9\s.]+', ' ', words.replace('&', 'and')).split())
                    self.assertEqual(anime_match.search_words(exp), words)
                    self.assertEqual(anime_match.search_queries(exp), [words])
                    name = '%s - %02d' % (label, within)
                    self.assertIs(anime_match.judge(name, exp), True, (tmdb, name))
                    self.assertIs(anime_match.judge(label + ' - 99', exp), False, (tmdb, name))
                    video = files(name + '.mkv')
                    self.assertEqual(anime_match.pick_files(video, exp, label, alldebrid.absolute), (video, video))

    def check(self, exp, right, wrong):
        for name in right:
            self.assertTrue(ok(name, exp), name)
        for name in wrong:
            self.assertFalse(ok(name, exp), name)

    def test_frieren_second_season_inside_tmdb_season_one(self):
        self.check(real('frieren', 1, 31),
                   ['[Grp] Sousou no Frieren 2nd Season - 03 (1080p)', 'Frieren.Beyond.Journeys.End.S02E03.1080p.WEB',
                    "Frieren Beyond Journey's End S2 - 03", "Frieren Beyond Journey's End - 31"],
                   ['Sousou no Frieren 2nd Season - 04', "Frieren Beyond Journey's End S01E03", "Frieren Beyond Journey's End S03E03"])
        self.check(real('frieren', 1, 3), ["Frieren Beyond Journey's End S01E03"],
                   ['Sousou no Frieren 2nd Season - 03', "Frieren Beyond Journey's End S2 - 03"])

    def test_oshi_no_ko_third_season(self):
        self.check(real('oshi', 1, 26), ['[Grp] Oshi no Ko 3rd Season - 02', 'Oshi.no.Ko.S03E02.720p'],
                   ['Oshi no Ko 2nd Season - 02', 'Oshi no Ko S02E02', 'Oshi no Ko S01E02'])

    def test_spy_family_part_two(self):
        self.check(real('spy', 1, 14), ['[Grp] Spy x Family Part 2 - 02', 'Spy x Family S1 Part 2 - 02', 'Spy x Family S01E14',
                                        'Spy x Family - 14'],
                   ['Spy x Family - 02', 'Spy x Family S2 - 02', 'Spy x Family S02E02', 'Spy x Family Part 2 - 03'])

    def test_mushoku_second_season_second_part(self):
        self.check(real('mushoku', 2, 14),
                   ['[Grp] Mushoku Tensei II Part 2 - 02', 'Mushoku Tensei S2 Part 2 - 02', 'Mushoku Tensei S02E14', 'Mushoku Tensei S2 - 14'],
                   ['Mushoku Tensei II - 02', 'Mushoku Tensei S2 - 02', 'Mushoku Tensei Part 2 - 02', 'Mushoku Tensei S03E14'])

    def test_attack_on_titan_final_season_part_two(self):
        self.check(real('titan', 4, 20), ['[Grp] Shingeki no Kyojin The Final Season Part 2 - 04', 'Attack on Titan S4 Part 2 - 04', 'Attack on Titan S04E20'],
                   ['Shingeki no Kyojin The Final Season - 04', 'Attack on Titan S3 Part 2 - 04', 'Attack on Titan S04E04'])
        self.check(real('titan', 3, 2), ['Attack on Titan S3 Part 1 - 02'], ['Attack on Titan S3 Part 2 - 02'])


class Bleach(unittest.TestCase):
    def exp(self, episode, season=2):
        exp = real('bleach', season, episode)
        exp['absolute'] = exp['numbering']['absolute']
        return exp

    def pick(self, paths, exp, release):
        got = alldebrid.pick(files(*paths), 'episode', exp['season'], exp['episode'], offset=366 if exp['season'] == 2 else None,
                             expected=exp, release=release)
        return [f[0] for f in got]

    def test_each_name_belongs_to_one_episode(self):
        names = {
            (2, 48): ['Bleach S02E48', 'Bleach S17E48', 'S17E48', 'Bleach.S17E48.1080p.WEB',
                      'Bleach Thousand-Year Blood War - 48', 'Thousand-Year Blood War - 48',
                      'Thousand-Year Blood War S01E48', 'Bleach - 414', 'The Calamity - 08',
                      'Bleach Thousand-Year Blood War The Calamity - 08',
                      'Bleach Thousand-Year Blood War Part 4 - 08', 'Bleach Part 4 - 08', 'Bleach - Sennen Kessen-hen - 48',
                      'Bleach S17E48v2', 'Bleach - 414v2'],
            (2, 8): ['Thousand-Year Blood War - 08', 'Bleach Thousand-Year Blood War - 08',
                     'Thousand-Year Blood War S01E08', 'Bleach S02E08', 'Bleach S17E08', 'S02E08', 'S17E08',
                     'Bleach - 374', 'Bleach Thousand-Year Blood War Part 1 - 08'],
            (1, 48): ['Bleach - 048', 'Bleach S01E48'],
            (2, 21): ['The Separation - 08', 'Bleach Thousand-Year Blood War Part 2 - 08'],
            (2, 34): ['The Conflict - 08', 'Bleach Thousand-Year Blood War Part 3 - 08'],
        }
        for (season, episode), right in names.items():
            exp = self.exp(episode, season)
            for group in names.values():
                for name in group:
                    want = group is right
                    self.assertIs(anime_match.judge(name, exp), want, (season, episode, name))
                    self.assertEqual(ok(name, exp), want, (season, episode, name))
                    video = name + '.mkv'
                    self.assertEqual(self.pick([video], exp, ''), [video] if want else [], (season, episode, name))

    def test_the_short_form_and_the_japanese_part_names(self):
        for episode, part_name in ((21, 'Ketsubetsu-tan'), (34, 'Soukoku-tan'), (34, 'Sokoku-tan'), (48, 'Kashin-tan')):
            number = episode - {21: 13, 34: 26, 48: 40}[episode]
            exp = self.exp(episode)
            for name in ('Bleach - Sennen Kessen-hen - %s - %02d' % (part_name, number), '[Grp] Bleach Sennen Kessen-hen %s - %02d (1080p)' % (part_name, number),
                         'Bleach TYBW - %02d' % episode, 'Bleach.TYBW.S01E%02d.1080p' % episode):
                self.assertTrue(ok(name, exp), (episode, name))
            for name in ('Bleach - Sennen Kessen-hen - %s - %02d' % (part_name, number + 1), 'Bleach TYBW - %02d' % (episode - 1)):
                self.assertFalse(ok(name, exp), (episode, name))
        self.assertFalse(ok('Bleach Sennen Kessen-hen Ketsubetsu-tan - 08', self.exp(34)))      # part 2's name, part 3's episode

    def test_part_boundaries_and_straight_through_numbers(self):
        for first, last, title in ((1, 13, 'Bleach Thousand-Year Blood War Part 1'), (14, 26, 'The Separation'),
                                   (27, 40, 'The Conflict'), (41, 50, 'The Calamity')):
            for episode in range(first, last + 1):
                exp = self.exp(episode)
                local = episode - first + 1
                for name in ('Bleach S17E%02d' % episode, 'Thousand-Year Blood War - %02d' % episode,
                             'Bleach - %03d' % (366 + episode), '%s - %02d' % (title, local)):
                    self.assertTrue(ok(name, exp), (episode, name))
                self.assertFalse(ok('%s - %02d' % (title, local + 1), exp))
                if first > 1:
                    self.assertFalse(ok('Thousand-Year Blood War - %02d' % local, exp))
                    self.assertFalse(ok('Bleach S17E%02d' % local, exp))
        self.assertIsNone(anime_match.alternatives('30984', 2, 51, {1: 366, 2: 50}))
        self.assertIsNone(anime_match.alternatives('30984', 2, 48, {1: 366, 2: 49}))
        self.assertIsNone(anime_match.alternatives('30984', 2, 48, {2: 50}))

    def test_whole_packs_and_part_packs(self):
        exp = self.exp(48)
        for pattern in ('%02d.mkv', 'Episode %02d.mkv'):
            pack = [pattern % n for n in range(1, 51)]
            for release in ('Season 17', 'Bleach Season 17', 'Bleach S17', 'Thousand-Year Blood War',
                            'Bleach Thousand-Year Blood War [Batch]'):
                self.assertEqual(self.pick(pack, exp, release), [pack[47]], release)
                self.assertEqual(self.pick(pack, self.exp(8), release), [pack[7]], release)
                self.assertEqual(self.pick(pack[1:], exp, release), [], release)
            for release in ('The Conflict', 'Bleach Part 3', 'Bleach Thousand-Year Blood War Part 3'):
                self.assertEqual(self.pick(pack[:14], exp, release), [], release)
                self.assertEqual(self.pick(pack[:14], self.exp(34), release), [pack[7]], release)
            self.assertEqual(self.pick(pack[:10], exp, 'The Calamity'), [pack[7]])
            self.assertEqual(self.pick(pack[:10], self.exp(8), 'The Calamity'), [])
            self.assertEqual(self.pick(pack, exp, 'Bleach'), [])
        mixed = ['The Conflict/01.mkv', 'The Conflict/08.mkv', 'The Calamity/01.mkv', 'The Calamity/08.mkv']
        self.assertEqual(self.pick(mixed, exp, 'Bleach'), [mixed[3]])
        self.assertEqual(self.pick(mixed, self.exp(34), 'Bleach'), [mixed[1]])
        self.assertEqual(self.pick(['Season 17/01.mkv', 'Season 17/48.mkv'], exp, ''), ['Season 17/48.mkv'])
        self.assertEqual(self.pick(['The Conflict/08.mkv'], exp, 'Bleach S17'), [])
        self.assertEqual(self.pick(['Bleach S17E48.mkv'], exp, 'The Conflict'), [])
        self.assertEqual(self.pick(['Bleach - 048.mkv'], exp, 'Season 17'), [])
        self.assertEqual(self.pick(['Bleach - 414.mkv', 'Bleach - 048.mkv'], exp, 'Bleach'), ['Bleach - 414.mkv'])

    def test_ambiguous_ways_and_conflicting_numbers_are_refused(self):
        exp = self.exp(48)
        self.assertFalse(ok('Bleach S17E48 S02E08', exp))
        self.assertFalse(ok('The Calamity - 08 S17E08', exp))
        self.assertFalse(ok('The Conflict/08.mkv', exp))
        self.assertFalse(ok('Another Show S17E48', exp))
        exp['numbering'] = anime_match.alternatives('30984', 2, 48, {1: 366, 2: 50, 17: 50})
        self.assertFalse(ok('Bleach S17E48', exp))
        self.assertNotIn('Bleach S17E48', anime_match.search_queries(exp))
        ways = [{'first': first, 'last': first + 11, 'start': 1, 'season': 1, 'part': None, 'titles': ['Harbor Arc']}
                for first in (1, 13)]
        table = {'7': [dict(row(1, 1, 24, 3), ways=ways)]}
        for episode in (8, 20):
            num = anime_match.alternatives('7', 1, episode, {1: 24}, table)
            exp = dict(source_match.expected('anime', [SHOW], tmdb='7', season=1, episode=episode), numbering=num)
            self.assertFalse(ok('Harbor Arc - 08', exp))
            self.assertFalse(ok('Harbor Arc S01E08', exp))
            self.assertEqual(self.pick(['01.mkv', '08.mkv'], exp, 'Harbor Arc'), [])
            self.assertNotIn('Harbor Arc 08', anime_match.search_queries(exp))

    def test_searches_and_saved_numbering(self):
        exp = self.exp(48)
        self.assertEqual(anime_match.search_words(exp), 'Bleach S17E48')
        self.assertEqual(anime_match.search_queries(exp), [
            'Bleach S17E48', 'Bleach Thousand Year Blood War 48',
            'Bleach Thousand Year Blood War The Calamity 08', 'Bleach 414'])
        saved = json.loads(json.dumps(exp['numbering']))
        self.assertTrue(ok('The Calamity - 08', dict(exp, numbering=saved)))
        stale = dict(exp, episode=8)
        self.assertIsNone(anime_match.judge('The Calamity - 08', stale))
        self.assertEqual(anime_match.search_queries(stale), [])
        self.assertEqual(anime_match.search_words(stale), '')


class Enrich(unittest.TestCase):
    def enrich(self, season, episode, sizes, table=TABLE, tmdb='900001'):
        details = {'id': int(tmdb), 'name': SHOW, 'origin_country': ['JP'], 'external_ids': {'imdb_id': 'tt1234567'},
                   'first_air_date': '2020-01-01', 'seasons': [{'season_number': n, 'episode_count': c} for n, c in sizes.items()]}
        with mock.patch.object(source_match, 'tmdb_get', return_value=details) as get, \
                mock.patch.object(anime_match, 'load', return_value=table):
            exp = source_match.enrich(source_match.expected('episode', [SHOW], tmdb=tmdb, season=season, episode=episode), key='k')
        self.assertEqual([call[0][0].split('/')[1] for call in get.call_args_list], ['tv', 'search'])      # nothing for the numbering beyond the show's details; the search is for shows of the same name
        return exp

    def test_numbering_is_added_from_the_details_already_fetched(self):
        self.assertEqual(self.enrich(1, 13, {1: 36})['numbering']['episode'], 1)
        self.assertNotIn('numbering', self.enrich(1, 13, {1: 36}, table={}))

    def test_long_straight_through_numbering(self):
        self.assertEqual(self.enrich(2, 5, {1: 32, 2: 21}, {})['absolute'], 37)
        exp = self.enrich(2, 33, {1: 32, 2: 21}, {})                             # TMDb already counts on: it was 65
        self.assertEqual(exp['absolute'], 33)
        exp['kind'] = 'anime'
        self.assertTrue(ok('Star Harbor - 033', exp))
        self.assertFalse(ok('Star Harbor - 065', exp))


class Packs(unittest.TestCase):
    def test_restarted_files_in_a_season_pack(self):
        pack = ['Pack/[Grp] Star Harbor S2 - 01.mkv', 'Pack/[Grp] Star Harbor S2 - 02.mkv']
        self.assertEqual(picked(pack, expected('900001', 1, 14), 'Star Harbor S2'), [pack[1]])

    def test_bare_numbers_need_a_pack_that_starts_where_the_entry_does(self):
        exp = expected('900001', 1, 14)
        pack = ['Star Harbor - 01.mkv', 'Star Harbor - 02.mkv']
        self.assertEqual(picked(pack, exp, 'Star Harbor 2nd Season'), [pack[1]])
        self.assertEqual(picked(pack, exp, 'Star Harbor'), [])
        self.assertEqual(picked(['Star Harbor - 02.mkv', 'Star Harbor - 03.mkv'], exp, 'Star Harbor 2nd Season'), [])

    def test_second_cour_no_longer_takes_the_absolute_lookalike(self):
        pack = ['Star Harbor S2 - %02d.mkv' % n for n in (1, 13)]
        self.assertEqual(picked(pack, expected('900002', 2, 1), 'Star Harbor S2'), [pack[0]])     # it picked "- 13" before

    def test_other_parts_folder_is_left_alone(self):
        pack = ['X/Star Harbor 2nd Season Part 2/01.mkv', 'X/Star Harbor 2nd Season/Episode 01.mkv']
        self.assertEqual(picked(pack, expected('900001', 1, 13), 'Star Harbor 2nd Season'), [pack[1]])

    def test_resolve_picks_inside_the_pack(self):
        class Api:
            def add(self, digest):
                return 1, True

            def files(self, ident):
                return files('Star Harbor - 01.mkv', 'Star Harbor - 02.mkv')

            def unlock(self, link):
                return 'https://host.invalid/' + link, '', 1
        request = provider_fallback.request_from_expected(expected('900001', 1, 14))
        candidate = {'provider': 'local', 'name': 'Star Harbor 2nd Season [Batch]', 'torrent_hash': 'a' * 40, 'seeders': 3}
        self.assertEqual(integrated_stream.resolve(candidate, request, 't', api=Api()), 'https://host.invalid/Star Harbor - 02.mkv')
        with self.assertRaises(ValueError):
            integrated_stream.resolve(dict(candidate, name='Star Harbor 3rd Season'), request, 't', api=Api())


class Search(unittest.TestCase):
    def request(self, tmdb, season, episode):
        return provider_fallback.request_from_expected(expected(tmdb, season, episode))

    def test_one_extra_name_query(self):
        urls = independent_sites.Nyaa().plan(self.request('900001', 1, 13))
        self.assertEqual([u.split('q=')[1] for u in urls], ['Star+Harbor+S01E13', 'Star+Harbor+2nd+Season+01'])
        urls = independent_sites.Nyaa().plan(self.request('900002', 2, 2))
        self.assertEqual(urls[1].split('q=')[1], 'Star+Harbor+S2+02')

    def test_results_under_the_releases_numbering_are_kept(self):
        rows = [{'name': n, 'torrent_hash': c * 40, 'seeders': 2} for n, c in
                (('Star Harbor 2nd Season - 01', 'a'), ('Star Harbor 2nd Season - 02', 'b'), ('Star Harbor S2 - 01', 'c'))]
        kept = provider_fallback.verified(rows, self.request('900001', 1, 13), 'local')
        self.assertEqual([r['name'] for r in kept], ['Star Harbor 2nd Season - 01', 'Star Harbor S2 - 01'])

    def bleach(self):
        tmdb, title, counts = REAL['bleach']
        exp = source_match.expected('anime', [title], tmdb=tmdb, season=2, episode=48, absolute=414, show_year=2004)
        exp['countries'] = ['JP']
        exp['numbering'] = anime_match.alternatives(tmdb, 2, 48, counts)
        return provider_fallback.request_from_expected(exp, 'stream')

    def test_every_known_name_is_asked_one_after_the_other_while_there_is_time(self):
        request, asked, now = self.bleach(), [], [0.0]

        def fetch(url, timeout):
            asked.append(url.split('q=')[1])
            now[0] += step
            return '<rss xmlns:nyaa="https://nyaa.si/xmlns/nyaa"><channel></channel></rss>'
        step = .5
        independent_sites._ask_one(independent_sites.Nyaa(), request, fetch, 25, lambda: now[0])
        self.assertEqual(asked, ['Bleach+S02E48', 'Bleach+S17E48', 'Bleach+Thousand+Year+Blood+War+48', 'Bleach+Thousand+Year+Blood+War+The+Calamity+08', 'Bleach+414'])
        del asked[:]
        step, now[0] = 2.0, 0.0
        independent_sites._ask_one(independent_sites.Nyaa(), request, fetch, 25, lambda: now[0])
        self.assertEqual(asked, ['Bleach+S02E48', 'Bleach+S17E48'])

    def test_the_whole_way_from_a_row_to_the_right_file(self):
        request = self.bleach()
        row = {'name': 'Bleach S17E48 1080p WEB', 'torrent_hash': 'b' * 40, 'seeders': 4, 'size': 1}
        wrong = dict(row, name='Bleach S17E47 1080p WEB', torrent_hash='c' * 40)
        pack = dict(row, name='Bleach S17 1080p WEB', torrent_hash='d' * 40)
        feed = '<rss xmlns:nyaa="https://nyaa.si/xmlns/nyaa"><channel>%s</channel></rss>' % ''.join(
            '<item><title>%s</title><nyaa:infoHash>%s</nyaa:infoHash><nyaa:seeders>4</nyaa:seeders></item>' % (r['name'], r['torrent_hash']) for r in (row, wrong, pack))
        found = independent_sites._ask_one(independent_sites.Nyaa(), request, lambda url, timeout: feed, 25, lambda: 0)
        kept = provider_fallback.verified(found, request, 'local')
        self.assertEqual([r['name'] for r in kept], [row['name'], pack['name']])

        class Api:
            def add(self, digest):
                return digest, True

            def files(self, ident):
                if ident == 'b' * 40:
                    return files('Bleach S17E48 1080p.mkv')
                return files(*['Bleach S17/Bleach S17E%02d.mkv' % n for n in range(1, 51)])

            def unlock(self, link):
                return 'https://host.invalid/' + link, '', 1
        links = [integrated_stream.resolve(r, request, 't', api=Api()) for r in kept]
        self.assertTrue(all('S17E48' in link for link in links), links)

    def test_a_failed_second_query_keeps_the_first_answer(self):
        def fetch(url, timeout):
            if 'Season' in url:
                raise OSError('down')
            return ('<rss xmlns:nyaa="https://nyaa.si/xmlns/nyaa"><channel><item><title>Star Harbor - 13</title>'
                    '<nyaa:infoHash>%s</nyaa:infoHash></item></channel></rss>' % ('a' * 40))
        found = independent_sites._ask_one(independent_sites.Nyaa(), self.request('900001', 1, 13), fetch, 100, lambda: 0)
        self.assertEqual(len(found), 1)
        with self.assertRaises(OSError):
            independent_sites._ask_one(independent_sites.Nyaa(), self.request('900001', 1, 13),
                                       mock.Mock(side_effect=OSError('down')), 100, lambda: 0)


def add_on_answer(*names):
    return json.dumps({'streams': [{'url': 'https://files.example/%d.mkv' % i, 'behaviorHints': {'filename': name}} for i, name in enumerate(names)]})


class AddOnAnswers(unittest.TestCase):
    """The add-on sources' own filter on SxxEyy (stremio_addon.parse_streams), with made-up answers."""

    def request(self, tmdb='900005'):
        return provider_fallback.request_from_expected(expected(tmdb, 2, 5), 'stream')

    def names(self, text, request):
        found, skipped = stremio_addon.parse_streams(text, request, allow_not_web_ready=True)
        return [c['name'] for c in found], skipped.get('other_episode', 0)

    def test_the_releases_number_for_the_same_episode_is_kept(self):
        text = add_on_answer('Star.Harbor.S05E05.1080p.mkv', 'Star.Harbor.S02E05.720p.mkv', 'Star.Harbor.S05E06.mkv', 'Star.Harbor.S01E05.mkv')
        self.assertEqual(self.names(text, self.request()), (['Star.Harbor.S05E05.1080p.mkv', 'Star.Harbor.S02E05.720p.mkv'], 2))

    def test_the_line_with_the_number_is_judged_not_the_pack_above_it(self):
        text = json.dumps({'streams': [{'url': 'https://files.example/a.mkv', 'title': 'Star Harbor S05 Complete\nStar.Harbor.S05E07.mkv'}]})
        self.assertEqual(self.names(text, self.request()), ([], 1))

    def test_a_show_without_a_row_is_filtered_as_before(self):
        self.assertEqual(self.names(add_on_answer('Star.Harbor.S05E05.1080p.mkv'), self.request('900999')), ([], 1))


class AddOnSecondQuestion(unittest.TestCase):
    """The built-in add-on source asks once more under the releases' season number when TMDb's gives nothing (stremio_source.ask). Made-up answers."""

    ENDPOINT = ('https://agg.example', {})

    def setUp(self):
        stremio_source._rest.clear()
        stremio_source._budgets.clear()

    def ask(self, replies, tmdb='900005', episode=5, season=2):
        asked = []

        def fetch(url, headers=None, timeout=None):
            asked.append(url.rsplit('/', 1)[-1])
            reply = replies.pop(0)
            return reply if isinstance(reply, dict) else {'status': 200, 'headers': {}, 'body': reply, 'error': ''}
        request = provider_fallback.request_from_expected(expected(tmdb, season, episode), 'stream')
        found, notes = stremio_source.ask(self.ENDPOINT, request, fetch)
        return asked, [c['name'] for c in found]

    def test_nothing_under_tmdbs_number_is_asked_again_under_the_releases(self):
        asked, found = self.ask([add_on_answer(), add_on_answer('Star.Harbor.S05E05.1080p.mkv', 'Star.Harbor.S05E06.mkv')])
        self.assertEqual(asked, ['tt1234567:2:5.json', 'tt1234567:5:5.json'])
        self.assertEqual(found, ['Star.Harbor.S05E05.1080p.mkv'])

    def test_only_one_more_question(self):
        self.assertEqual(self.ask([add_on_answer(), add_on_answer(), add_on_answer()])[0], ['tt1234567:2:5.json', 'tt1234567:5:5.json'])

    def test_not_asked_again_after_an_answer_a_refusal_or_an_error(self):
        self.assertEqual(len(self.ask([add_on_answer('Star.Harbor.S02E05.mkv')])[0]), 1)
        self.assertEqual(len(self.ask([{'status': 429, 'headers': {}, 'body': '', 'error': ''}])[0]), 1)
        stremio_source._rest.clear()
        self.assertEqual(len(self.ask([{'status': 500, 'headers': {}, 'body': '', 'error': ''}])[0]), 1)
        self.assertEqual(len(self.ask([{'status': 200, 'headers': {'ratelimit-remaining': '3'}, 'body': add_on_answer(), 'error': ''}])[0]), 1)

    def test_not_for_a_show_without_a_row_or_a_season_split_into_parts(self):
        self.assertEqual(len(self.ask([add_on_answer()], tmdb='900999')[0]), 1)
        self.assertEqual(len(self.ask([add_on_answer()], tmdb='900002', episode=17)[0]), 1)      # releases' "S02E05" would be part one's
        self.assertEqual(len(self.ask([add_on_answer()], episode=5, season=1)[0]), 1)           # the same season number


def bay(*names):
    return json.dumps([{'name': name, 'info_hash': ('%x' % (i + 1)) * 40, 'seeders': '4', 'size': '100'} for i, name in enumerate(names)])


class SitesSearchedByName(unittest.TestCase):
    """A site searched by name is asked again by the releases' numbering only while its first answer holds little of the episode. Made-up answers."""

    def request(self, tmdb='900005'):
        return provider_fallback.request_from_expected(expected(tmdb, 2, 5), 'stream')

    def ask(self, adapter, request, answer, took=0.0):
        asked, now = [], [0.0]

        def fetch(url, timeout):
            asked.append(urllib.parse.unquote_plus(url.split('q=')[1].split('&')[0]) if 'q=' in url else url)
            now[0] += took
            return answer(asked[-1])
        rows = independent_sites._ask_one(adapter, request, fetch, 100, lambda: now[0])
        return asked, [row['name'] for row in rows]

    def test_little_in_the_first_answer_asks_by_the_releases_numbering(self):
        answer = lambda words: bay('Star Harbor S5 - 05') if 'S5' in words else bay()
        self.assertEqual(self.ask(independent_sites.Apibay(), self.request(), answer),
                         (['Star Harbor S02E05', 'Star Harbor S5 05'], ['Star Harbor S5 - 05']))

    def test_enough_in_the_first_answer_asks_nothing_more(self):
        answer = lambda words: bay('Star Harbor S02E05 1080p', 'Star Harbor S02E05 720p', 'Star Harbor S05E05 480p')
        self.assertEqual(len(self.ask(independent_sites.Apibay(), self.request(), answer)[0]), 1)

    def test_a_show_without_a_row_and_a_site_asked_by_number_ask_once(self):
        self.assertEqual(len(self.ask(independent_sites.Apibay(), self.request('900999'), lambda words: bay())[0]), 1)
        self.assertEqual(len(self.ask(independent_sites.Torrentio(), self.request(), lambda words: '{"streams": []}')[0]), 1)

    def test_bleach_is_asked_twice_more_at_most(self):
        request = Search.bleach(self)
        self.assertEqual(self.ask(independent_sites.Apibay(), request, lambda words: bay())[0],
                         ['Bleach S02E48', 'Bleach S17E48', 'Bleach Thousand Year Blood War 48'])
        self.assertEqual(len(self.ask(independent_sites.Apibay(), request, lambda words: bay(), took=3.5)[0]), 2)      # a slow site: one more

    def test_a_failed_further_question_keeps_the_first_answer(self):
        def answer(words):
            if 'S5' in words:
                raise OSError('down')
            return bay('Star Harbor S02E05')
        self.assertEqual(self.ask(independent_sites.Apibay(), self.request(), answer)[1], ['Star Harbor S02E05'])

    def test_every_name_searched_site_takes_the_words_it_is_given(self):
        request = dict(self.request(), search_words='Other Words 7')
        for site in (independent_sites.Apibay(), independent_sites.Knaben(), independent_sites.TorrentsCsv(), independent_sites.Torlock(),
                     independent_sites.TorrentGalaxy(), independent_sites.Bitsearch()):
            self.assertIn('Other Words 7', urllib.parse.unquote_plus(site.plan(request)[0]), site.name)
        self.assertEqual(independent_search.query(request), 'Other Words 7')

    def pack(self, request, answer):
        asked = []

        def fetch(url, timeout):
            asked.append(urllib.parse.unquote_plus(url.split('query=')[1].split('&')[0]))
            return json.dumps({'data': {'results': [{'title': name, 'infohash': 'a' * 40, 'seeders': 3} for name in answer(asked[-1])]}})
        site = provider_pack14.NekoBT()
        rows = site.search(provider_pack14.Context('nekobt', fetch, request, 100, clock=lambda: 0))
        return asked, [row['name'] for row in rows]

    def test_an_anime_site_is_asked_by_every_known_name(self):
        self.assertEqual(self.pack(Search.bleach(self), lambda words: [])[0],
                         ['Bleach', 'Bleach S17E48', 'Bleach Thousand Year Blood War 48', 'Bleach Thousand Year Blood War The Calamity 08', 'Bleach 414'])
        answer = lambda words: ['Star Harbor S5 - 05'] if 'S5' in words else []
        self.assertEqual(self.pack(self.request(), answer), (['Star Harbor', 'Star Harbor S5 05'], ['Star Harbor S5 - 05']))
        self.assertEqual(self.pack(self.request('900999'), lambda words: [])[0], ['Star Harbor'])

    def test_the_local_list_search_adds_the_releases_pages(self):
        asked = []

        def rows(page, base):
            return [{'name': 'Star Harbor S5 - 05', 'detail': base + '/torrent/1', 'seeders': 3, 'size': 1}] if 'S5' in page else []
        with mock.patch.object(independent_search, 'parse_list', rows):
            found = independent_search._by_release_numbers(self.request(), [], 'https://x.invalid',
                                                           lambda url, timeout: asked.append(urllib.parse.unquote(url)) or asked[-1], 100, lambda: 0)
        self.assertEqual((len(asked), len(found)), (1, 1))
        self.assertIn('Star Harbor S5 05', asked[0])


if __name__ == '__main__':
    unittest.main()
