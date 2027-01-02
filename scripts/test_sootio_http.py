"""Offline all-HTTP configuration, source fairness and proven-file provenance."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_fence  # noqa: F401
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import sootio_http as http
import stremio_addon as addon
import stremio_source as source
import test_stremio_source as fixture
import hosted_providers as hosted
import hosted_sources


def stream(key, number=1, **extra):
    return fixture.stream('https://files.example/%s-%d.mp4' % (key, number), httpProvider=key, **extra)


class FullHTTP(unittest.TestCase):
    def test_documented_relay_wait_is_bounded_by_remaining_play_time(self):
        calls = []
        def probe(url, headers, byte_range, timeout, read):
            calls.append(timeout)
            return fixture.media()
        for options, url, end, expected in (
                ({'site': 'sootio'}, 'https://sooti.click/111477-relay/fixture/a', 130, 20),
                ({'site': 'sootio'}, 'https://sooti.click/111477-relay/fixture/a', 106, 6),
                ({'site': 'sootio'}, 'https://sooti.click/resolve/a', 130, source.SOOTIO_STEP_SECONDS),      # it looks the file up first: 9 s and more
                ({'site': 'sootio'}, 'https://files.example/a.mp4', 130, source.STEP_SECONDS),      # a file host
                ({'site': '111477'}, 'https://files.example/a.mp4', 130, source.STEP_SECONDS)):
            source.endpoint_probe(probe, options, deadline=end, clock=lambda: 100)(url)
            self.assertEqual(calls[-1], expected)

    def test_shared_host_cooldown_prevents_another_upstream_request(self):
        calls = []
        def probe(url, *args):
            calls.append(url)
            return fixture.page(429)
        checked = source.endpoint_probe(probe, {'site': 'sootio'})
        self.assertEqual(checked('https://files.example/first')['status'], 429)
        response = checked('https://files.example/another-source')
        self.assertEqual(response['status'], 0)
        self.assertGreater(response['cooldown_seconds'], 0)
        self.assertEqual(len(calls), 1)

    def test_simultaneous_cooldowns_keep_other_records_and_saved_switches(self):
        with tempfile.TemporaryDirectory() as profile:
            hosted.save(profile, {'111477': {'off': True, 'owner_field': 'keep'}})
            keys = [key for key in hosted.HTTP_KEYS]
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(lambda key: hosted.note_file_wait(profile, key, 120), keys))
            records = hosted.load(profile)
            self.assertTrue(records['111477']['off'])
            self.assertEqual(records['111477']['owner_field'], 'keep')
            self.assertTrue(all(hosted.waiting(records[key]) for key in keys))

    def setUp(self):
        hosted_sources._file_waits.clear()
        source._rest.clear()
        source._budgets.clear()

    def test_only_documented_known_service_relays_are_allowed(self):
        row = {'http_upstreams': ['111477']}
        self.assertEqual(http.relay_paths(row, 'https://sooti.click'), ('/111477-relay/',))
        self.assertEqual(http.relay_paths(row, 'https://other.example'), ())
        self.assertEqual(http.relay_paths({'http_upstreams': ['4khdhub']}, 'https://sooti.click'), ())

    def test_approved_byte_relay_still_needs_real_ranges(self):
        url = 'https://sooti.click/111477-relay/public-fixture/film.mkv'
        world = fixture.World([], {url: fixture.media()})
        with self.assertRaises(source.Rejected):
            source.resolve(url, {}, 'https://sooti.click', world.probe)
        found = source.resolve(url, {}, 'https://sooti.click', world.probe,
                               relay_paths=('/111477-relay/',))
        self.assertEqual(found['kind'], 'relay')
        for bad in ('https://sooti.click/paid-relay/film', 'https://sooti.click/111477-relay.evil/film'):
            with self.assertRaises(source.Rejected):
                source.resolve(bad, {}, 'https://sooti.click', fixture.World([], {bad: fixture.media()}).probe,
                               relay_paths=('/111477-relay/',))

    def test_a_search_nobody_pressed_play_for_leaves_out_111477_on_every_way(self):
        ends = [('https://a.example', {}, {'site': '111477'}), ('https://sooti.click', http.configuration(), {'site': 'sootio', 'allowed_upstreams': ['4khdhub', '111477']})]
        out = source.ahead(ends)
        self.assertEqual([(e[2]['site'], e[2]['allowed_upstreams'], e[2]['max_checks']) for e in out], [('sootio', ['4khdhub'], source.AHEAD_CHECKS)])
        self.assertFalse(out[0][1]['DebridServices'][0]['http111477'])
        self.assertTrue(out[0][1]['DebridServices'][0]['http4khdhub'])
        self.assertEqual(source.ahead([(ends[1][0], {}, {'site': 'sootio', 'allowed_upstreams': ['111477']})]), [])

    def test_the_files_looked_at_first_are_of_more_than_one_quality(self):
        rows = [{'quality': '1080p', 'n': n} for n in range(10)] + [{'quality': '720p', 'n': n} for n in range(10, 13)]
        first, rest = source.within(rows, 8)
        self.assertEqual(([one['n'] for one in first], len(rest)), ([0, 1, 2, 3, 4, 10, 11, 12], 5))
        self.assertEqual(source.within(rows[:3], 8), (rows[:3], []))

    def test_a_list_whose_files_all_fail_is_not_walked_to_its_end(self):
        """Sir, 2026-12-31: respect every limit. 26 files were asked for one film when none opened."""
        rows = [stream('pixeldrain' if n % 2 else 'mkvbase', n, title='Old.Film.1968.1080p.%d.mkv' % n) for n in range(20)]
        for more, most in ({}, source.PLAY_CHECKS), ({'max_checks': source.AHEAD_CHECKS}, source.AHEAD_CHECKS):
            asked = []

            def probe(url, *a, **k):
                asked.append(url)
                return fixture.page(404)
            source._rest.clear()
            source._budgets.clear()
            lines = []
            with tempfile.TemporaryDirectory() as folder, mock.patch('free_http.fallback_check', return_value=('eligible', '')):
                found = source.scan(dict(fixture.MOVIE), endpoints=[('https://sooti.click', http.configuration(), dict({'site': 'sootio', 'allowed_upstreams': [k for k, _, _ in http.PROVIDERS]}, **more))],
                                    fetch=lambda url, **k: {'status': 200, 'headers': {}, 'body': json.dumps({'streams': rows}), 'final': url, 'error': ''}, probe=probe, log=lines.append,
                                    profile=folder, min_bytes=0)
            self.assertEqual((found, len(asked)), ([], most), lines)

    def test_a_file_host_that_refused_is_left_alone_and_one_that_serves_goes_on(self):
        """Advisor, 2026-12-31: 403 twice within a minute for two films, the same host asked again."""
        source._rest.clear()
        now, wall, asked, said = [0.0], [1e9], [], []
        answers = {'https://no.files.example/a': 403, 'https://no.files.example/b': 200, 'https://mixed.example/a': 403, 'https://mixed.example/b': 206}
        ask = lambda url, *a, **k: asked.append(url) or fixture.page(answers.get(url, 403))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(source, 'wall', lambda: wall[0]):
            store = str(Path(folder) / 'limits.json')

            def play(*urls):      # each play is a new Python: only the saved file is left
                source._rest.clear()
                del asked[:]
                hosts, out = source.FileHosts(ask, store, said.append, lambda: now[0]), []
                for url in urls:
                    try:
                        out.append(hosts(url)['status'])
                    except source.Rejected as error:
                        out.append(error.why)
                return out, len(asked)
            rests = source.FileHosts.RESTS
            self.assertEqual(play('https://no.files.example/a', 'https://no.files.example/b'), ([403, rests], 1))
            self.assertEqual(said, ['file host files refused; nothing more is asked there for an hour'])
            wall[0] += 3500
            self.assertEqual(play('https://no.files.example/b'), ([rests], 0))
            wall[0] += 200
            self.assertEqual(play('https://no.files.example/a'), ([403], 1))
            self.assertIn('for a day', said[-1])
            wall[0] += 80000
            self.assertEqual(play('https://no.files.example/b'), ([rests], 0))
            wall[0] += 7000
            self.assertEqual(play('https://no.files.example/b'), ([200], 1))
            del said[:]
            self.assertEqual(play('https://mixed.example/b', 'https://mixed.example/a', 'https://mixed.example/b')[0], [206, 403, 206])
            self.assertEqual((play('https://mixed.example/b')[0], said), ([206], []))
            self.assertNotIn('example', Path(store).read_text())

    def test_a_dead_link_or_a_fault_is_no_refusal_and_a_bot_check_is_one(self):
        with tempfile.TemporaryDirectory() as folder:
            for number, (answer, rests) in enumerate(((fixture.page(404), 0), (fixture.page(410), 0), (fixture.page(500), 0), (fixture.page(503), 0), (fixture.page(0), 0), (fixture.page(401), 0),
                                                      (fixture.page(429), 1), (dict(fixture.page(403), headers={'cf-mitigated': 'challenge'}), 1), (fixture.page(403), 1))):
                source._rest.clear()
                store = str(Path(folder) / ('%d.json' % number))
                hosts = source.FileHosts(lambda url: answer, store, lambda text: None, own='sooti.click')
                hosts('https://files.example/a')
                self.assertEqual(source.saved_rest(store, hosts.key('files.example')) > 3500, bool(rests), answer)
            store = str(Path(folder) / 'more.json')      # one that served a file and then asks for a pause is left alone all the same, and as long as it says
            source._rest.clear()
            hosts = source.FileHosts(lambda url: fixture.media() if url.endswith('good') else dict(fixture.page(429), headers={'retry-after': '7200'}), store, lambda text: None, own='sooti.click')
            hosts('https://files.example/good')
            hosts('https://files.example/a')
            self.assertGreater(source.saved_rest(store, hosts.key('files.example')), 7000)
            hosts('https://sooti.click/resolve/a')      # Sootio's own 429 has its own rule
            self.assertEqual(source.saved_rest(store, hosts.key('sooti.click')), 0)

    def test_two_refusals_side_by_side_are_one_and_a_file_that_comes_ends_the_rest(self):
        source._rest.clear()
        with tempfile.TemporaryDirectory() as folder:
            said, store = [], str(Path(folder) / 'limits.json')
            hosts = source.FileHosts(None, store, said.append)
            key = hosts.key('cdn.example')
            hosts.refused(key, 'cdn.example')
            hosts.refused(key, 'cdn.example')
            self.assertEqual((len(said), source.saved_rest(store, key) > 3500), (1, True))
            self.assertLessEqual(source.saved_rest(store, key), 3600)
            hosts.serves(key)
            self.assertEqual(source.saved_rest(store, key), 0)
            source.FileHosts(None, store, said.append).refused(key, 'cdn.example')
            self.assertIn('an hour', said[-1])

    def test_account_headers_are_not_accepted_for_builtin_http_sources(self):
        self.assertTrue(http.account_free({'headers': {'Referer': 'https://example.org/'}}))
        for name in ('Cookie', 'Authorization', 'Proxy-Authorization', 'X-API-Key'):
            self.assertFalse(http.account_free({'headers': {name: 'fixture'}}))

    def test_one_limited_upstream_does_not_stop_an_unrelated_http_source(self):
        first, other = 'https://limited.example/one.mp4', 'https://good.example/two.mp4'
        rows = [{'url': first, 'name': 'First', 'http_upstreams': ['111477']},
                {'url': other, 'name': 'Second', 'http_upstreams': ['pixeldrain']}]
        world = fixture.World([], {first: fixture.page(429), other: fixture.media()})
        limited, stopped = [], []
        found = source.verify(rows, 'https://sooti.click', world.probe, None, False, 0, 1, {}, workers=1,
            isolate_limits=True, on_limited=stopped.append,
            on_source_limited=lambda row, seconds: limited.append(http.sources(row)))
        self.assertEqual(found[0]['url'], other)
        self.assertEqual(limited, [['111477']])
        self.assertEqual(stopped, [])

    def test_own_service_rate_limit_stops_all_sources(self):
        first, other = 'https://sooti.click/resolve/one', 'https://good.example/two.mp4'
        rows = [{'url': first, 'name': 'First', 'http_upstreams': ['111477']},
                {'url': other, 'name': 'Second', 'http_upstreams': ['pixeldrain']}]
        world = fixture.World([], {first: fixture.page(429), other: fixture.media()})
        stopped = []
        self.assertEqual(source.verify(rows, 'https://sooti.click', world.probe, None, False, 0, 1, {}, workers=1,
                                       isolate_limits=True, on_limited=stopped.append), [])
        self.assertEqual(len(world.probes), 1)
        self.assertTrue(stopped)

    def test_disabling_source_prevents_the_next_file_request(self):
        row = {'url': 'https://files.example/a.mp4', 'http_upstreams': ['111477']}
        world = fixture.World([], {row['url']: fixture.media()})
        found = source.verify([row], 'https://sooti.click', world.probe, None, False, 0, 1, {},
                              permitted=lambda candidate: False)
        self.assertEqual((found, world.probes), ([], []))

    def test_each_http_source_is_registered_once_in_hosted_and_recovery(self):
        import provider_recovery
        for key, label, _ in http.PROVIDERS:
            saved = http.hosted_key(key)
            self.assertEqual(hosted.KEYS.count(saved), 1)
            self.assertEqual(hosted.NAMES[saved], label)
            self.assertEqual(provider_recovery.route_for(saved), 'hosted')
        self.assertEqual(len(hosted.KEYS), 14)  # thirteen sources and the existing Sootio service control

    def test_individual_check_requests_exactly_its_http_source(self):
        for key, _, flag in http.PROVIDERS:
            endpoint = hosted._endpoint(http.hosted_key(key), '', via_sootio=True)
            service = endpoint[1]['DebridServices'][0]
            self.assertEqual(sum(value is True for value in service.values()), 1)
            self.assertTrue(service[flag])
            self.assertEqual(endpoint[2]['source_key'], http.hosted_key(key))

    def test_source_switch_changes_normal_search_configuration(self):
        with tempfile.TemporaryDirectory() as profile:
            for key, _, flag in http.PROVIDERS:
                hosted.save(profile, {http.hosted_key(key): {'off': True}})
                endpoint = source.configured_endpoints(profile)[0]
                self.assertFalse(endpoint[1]['DebridServices'][0][flag])
                self.assertEqual(sum(value is True for value in endpoint[1]['DebridServices'][0].values()), 12)

    def test_master_service_off_keeps_individual_saved_choices_but_sends_no_sootio(self):
        with tempfile.TemporaryDirectory() as profile:
            hosted.set_off(profile, 'sootio', True)
            self.assertFalse(any(endpoint[0] == source.CANDIDATE[0] for endpoint in source.configured_endpoints(profile)))
            self.assertFalse(hosted.is_on('hdhub4u', profile))
            self.assertNotIn('hdhub4u', hosted.off_keys(profile))

    def test_all_thirteen_sources_are_explicitly_enabled_without_credentials(self):
        config = source.CANDIDATE[1]
        self.assertEqual(config, http.configuration())
        self.assertEqual(len(http.PROVIDERS), 13)
        self.assertEqual(set(config), {'DebridServices'})
        service = config['DebridServices'][0]
        self.assertEqual(service['provider'], 'httpstreaming')
        self.assertEqual({flag: service[flag] for _, _, flag in http.PROVIDERS},
                         {flag: True for _, _, flag in http.PROVIDERS})
        self.assertEqual(len(service), 14)

    def test_isolated_test_config_turns_every_other_http_source_off(self):
        entry = http.configuration(['111477'])['DebridServices'][0]
        self.assertTrue(entry['http111477'])
        self.assertFalse(entry['httpInternetArchive'])
        self.assertEqual(sum(value is True for value in entry.values()), 1)
        with self.assertRaises(ValueError):
            http.configuration(['unreviewed'])

    def test_parser_retains_upstream_and_camel_case_filename(self):
        value = stream('111477', behaviorHints={'fileName': 'Old.Show.S01E02.mkv'})
        rows, skipped = addon.parse_streams(json.dumps(fixture.answer(value)), fixture.EPISODE, allow_not_web_ready=True)
        self.assertEqual(rows, [])
        self.assertEqual(skipped['other_episode'], 1)
        rows, _ = addon.parse_streams(json.dumps(fixture.answer(stream('InternetArchive'))), fixture.MOVIE, allow_not_web_ready=True)
        self.assertEqual(rows[0]['http_upstreams'], ['internetarchive'])

    def test_sootio_reads_past_the_old_forty_row_cutoff_and_gives_sources_turns(self):
        rows = [stream('4KHDHub', i) for i in range(45)] + [stream('111477'), stream('InternetArchive')]
        world = fixture.World([fixture.answer(*rows)], {})
        source._rest.clear()
        source._budgets.clear()
        found, _ = source.ask(source.CANDIDATE, fixture.MOVIE, world.fetch)
        first = {value for row in found[:3] for value in row.get('http_upstreams') or []}
        self.assertEqual(first, {'4khdhub', '111477', 'internetarchive'})
        self.assertLessEqual(len(found), http.MAX_CANDIDATES)

    def test_unknown_upstream_is_not_invented_from_a_filename(self):
        rows, _ = addon.parse_streams(json.dumps(fixture.answer(fixture.stream('https://files.example/111477.mp4'))), fixture.MOVIE)
        self.assertEqual(rows[0].get('http_upstreams', []), [])

    def test_verified_file_keeps_child_source_and_service_labels(self):
        item = stream('111477')
        world = fixture.World([fixture.answer(item)], {item['url']: fixture.media()})
        with tempfile.TemporaryDirectory() as profile, mock.patch('free_http.fallback_check', return_value=('eligible', '')):
            found = source.scan(fixture.MOVIE, endpoints=source.configured_endpoints(profile)[:1],
                                fetch=world.fetch, probe=world.probe, profile=profile, min_bytes=0)
        self.assertEqual(found[0]['http_upstreams'], ['111477'])
        self.assertEqual(found[0]['source_services'], ['sootio'])

    def test_duplicate_file_unions_provenance_and_keeps_original_name(self):
        first = {'url': 'https://files.example/a.mp4', 'site': '111477', 'name': 'Original'}
        second = {'url': 'https://sooti.click/resolve/a', 'chain': ['https://files.example/a.mp4'],
                  'site': 'sootio', 'name': 'Other label', 'http_upstreams': ['111477']}
        found = source.merge([first], [second])
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['name'], 'Original')
        self.assertEqual(found[0]['source_services'], ['111477', 'sootio'])
        self.assertEqual(found[0]['http_upstreams'], ['111477'])


if __name__ == '__main__':
    unittest.main()
