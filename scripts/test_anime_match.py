"""Anime numbering (anime_match.py) and where it joins the search, the title check and the file pick. Invented show, no network."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LIB = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0, str(LIB))

import alldebrid
import anime_match
import independent_sites
import integrated_stream
import provider_fallback
import source_match

SHOW = 'Star Harbor'


def row(season, first, last, named, part=None, titles=(), start=1):
    return {'tmdb_season': season, 'first': first, 'last': last, 'start': start, 'season': named, 'part': part, 'titles': list(titles)}


# 900001: TMDb keeps one long season, releases restart twice. 900002: releases split TMDb's season 2 into two parts.
# 900003: specials under their own name. 900004: releases number the second cour on from the first (13-24).
TABLE = {
    '900001': [row(1, 1, 12, 1), row(1, 13, 24, 2, titles=['Star Harbor 2nd Season']),
               row(1, 25, 36, 2, 2, titles=['Star Harbor 2nd Season Part 2'])],
    '900002': [row(1, 1, 12, 1), row(2, 1, 12, 2), row(2, 13, 24, 2, 2, titles=['Star Harbor Night Arc'])],
    '900003': [row(0, 1, 2, None, titles=['Star Harbor OVA'])],
    '900004': [row(1, 1, 12, 1), row(2, 1, 12, 2, titles=['Star Harbor 2nd Season']),
               row(2, 13, 24, 2, 2, titles=['Star Harbor 2nd Season'], start=13)],
}
COUNTS = {'900001': {1: 36}, '900002': {1: 12, 2: 24}, '900003': {0: 2, 1: 12}, '900004': {1: 12, 2: 24}}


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


# The shipped table: (show, TMDb id, title, TMDb season sizes).
REAL = {'frieren': ('209867', "Frieren: Beyond Journey's End", {1: 38}), 'oshi': ('203737', 'Oshi no Ko', {1: 35}),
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


class Enrich(unittest.TestCase):
    def enrich(self, season, episode, sizes, table=TABLE, tmdb='900001'):
        details = {'id': int(tmdb), 'name': SHOW, 'origin_country': ['JP'], 'external_ids': {'imdb_id': 'tt1234567'},
                   'first_air_date': '2020-01-01', 'seasons': [{'season_number': n, 'episode_count': c} for n, c in sizes.items()]}
        with mock.patch.object(source_match, 'tmdb_get', return_value=details) as get, \
                mock.patch.object(anime_match, 'load', return_value=table):
            exp = source_match.enrich(source_match.expected('episode', [SHOW], tmdb=tmdb, season=season, episode=episode), key='k')
        self.assertEqual(get.call_count, 1)                     # nothing is asked for beyond the show's details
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


if __name__ == '__main__':
    unittest.main()
