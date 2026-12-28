"""Version 1.4, provider upgrade: the history of what sources answered, the switches and waits the backup searches must respect, and honest counts."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import independent_sites as sites                  # noqa: E402
import provider_fallback                           # noqa: E402
import provider_fallback_worker as worker          # noqa: E402
import provider_network as network                 # noqa: E402
import provider_recovery as recovery               # noqa: E402
import source_contract as contract                 # noqa: E402
import source_health                               # noqa: E402
import source_provenance as provenance             # noqa: E402
import stream_providers                            # noqa: E402


def profile_folder(test):
    temp = tempfile.TemporaryDirectory()
    test.addCleanup(temp.cleanup)
    return temp.name


class Journal(unittest.TestCase):
    def setUp(self):
        self.path = Path(profile_folder(self)) / recovery.FILE
        self.now = time.time()
        self.store = recovery.Recovery(self.path, lambda: self.now)

    def test_failure_success_and_restart_are_distinct_from_playback(self):
        self.store.outcome('pov', 'account-required', self.now + 60)
        self.now += 1
        self.store.outcome('pov', 'ok')
        events = recovery.Recovery(self.path, lambda: self.now).events()
        self.assertEqual([e['event'] for e in events], ['recovered', 'account'])
        self.assertEqual(events[0]['route'], 'fallback')

    def test_cancellation_no_match_and_parser_change_are_not_confused(self):
        self.store.outcome('torrentio', 'canceled')
        self.assertFalse(self.path.exists())
        self.store.outcome('torrentio', 'empty')
        self.store.outcome('pov', 'unsupported')
        self.assertEqual([e['event'] for e in self.store.events()], ['parser', 'empty'])

    def test_unknown_values_and_extra_private_fields_cannot_escape(self):
        self.assertFalse(self.store.event('https://private.example/token', 'offline'))
        self.assertFalse(self.store.outcome('swarm:0123456789abcdef', 'offline'))
        self.store.outcome('pov', 'offline')
        data = json.loads(self.path.read_text())
        data['events'][0]['token'] = 'must-not-survive'
        data['events'] += [[], {'source': []}, {'source': 'pov', 'at': float('nan')}]
        data['sources']['pov']['origin'] = 'https://must-not-survive.example'
        self.path.write_text(json.dumps(data))
        self.assertNotIn('token', self.store.events()[0])
        self.store.outcome('jacktook', 'empty')
        self.assertNotIn('must-not-survive', self.path.read_text())

    def test_history_is_bounded_and_repeat_events_coalesce_in_time_order(self):
        for i in range(120):
            self.now += 61
            self.store.outcome('pov', 'offline' if i % 2 else 'ok')
        self.assertEqual(len(self.store.events()), recovery.MAX_EVENTS)
        self.store.outcome('jacktook', 'offline')
        self.now += 1
        self.store.outcome('pov', 'offline')
        self.assertEqual(self.store.events()[0]['source'], 'pov')
        self.assertEqual(len(self.store.events()), recovery.MAX_EVENTS)

    def test_concurrent_stores_merge_without_losing_other_sources(self):
        keys = list(recovery.NAMES)[:8]
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertTrue(all(pool.map(lambda key: recovery.Recovery(self.path).outcome(key, 'offline'), keys)))
        self.assertEqual({e['source'] for e in recovery.Recovery(self.path).events()}, set(keys))


class SharedHistory(unittest.TestCase):
    def test_source_health_writes_it_and_the_provider_rows_read_it(self):
        profile = profile_folder(self)
        health = source_health.Health(str(Path(profile) / 'addon_data/service.kodi.ios.bootstrap/source-health.json'))
        health.record('torrentio', 'unsupported')
        health.record('prism', 'offline')
        events = recovery.default(profile).events()
        self.assertEqual([(e['source'], e['route']) for e in events], [('prism', 'fallback'), ('torrentio', 'direct')])
        row = next(r for r in stream_providers.rows(profile) if r['key'] == 'torrentio')
        self.assertEqual((row['check'], row['recovery']['event']), ('unchecked', 'parser'))


class Response:
    headers = {}

    def getcode(self):
        return 200

    def close(self):
        pass


class BackupPolicy(unittest.TestCase):
    URL = 'https://kick4ss.com/usearch/example/?page=1'

    def setUp(self):
        self.profile = profile_folder(self)
        stream_providers.set_off(self.profile, 'kick4ss', False)
        self.health = source_health.Health(str(Path(self.profile) / 'health.json'))
        self.journal = recovery.default(self.profile)
        self.policy = network.Policy(self.profile, self.health, self.journal, fallback='pov')

    def test_our_off_switch_stops_a_backup_request_and_its_alias(self):
        self.assertIsNone(self.policy.check(self.URL))
        stream_providers.set_off(self.profile, 'kick4ss', True)
        with self.assertRaises(contract.Outcome):
            self.policy.check(self.URL)
        self.assertFalse(network.allowed('kickass2', self.profile))
        self.assertTrue(network.allowed('some-unknown-site', self.profile))

    def test_a_wait_the_site_asked_for_survives_a_new_worker(self):
        self.policy.response(self.URL, 429, {'Retry-After': '120'})
        other = network.Policy(self.profile, source_health.Health(self.health.path), self.journal)
        with self.assertRaises(contract.Outcome) as caught:
            other.check(self.URL)
        self.assertEqual(caught.exception.kind, 'refused')
        self.assertGreater(source_health.retry_after(caught.exception), 0)
        self.assertEqual(self.journal.events()[0]['event'], 'waiting')

    def test_one_failed_inner_request_does_not_rest_the_whole_addon(self):
        self.policy.response('https://unlisted.example/search', 429, {'Retry-After': '120'})
        self.assertEqual(source_health.Health(self.health.path).state('pov'), 'unknown')
        self.assertEqual(self.policy.failures[0]['kind'], 'refused')

    def test_backup_search_addresses_are_never_changed_and_a_wait_stops_the_request(self):
        import urllib.request
        folder = Path(self.profile) / 'mailbox'
        folder.mkdir()
        native = types.SimpleNamespace(getAddonInfo=lambda key: self.profile, getSetting=lambda key: '')
        xbmc = types.SimpleNamespace(log=lambda *a: None, executebuiltin=lambda *a: None)
        gui = types.SimpleNamespace(Dialog=object, DialogProgress=object, DialogProgressBG=object)
        addons = types.SimpleNamespace(Addon=lambda *a, **k: native)
        context = worker.Context('pov', folder, time.monotonic() + 30, native, self.profile)
        asked = []

        def opener(this, request, data=None, timeout=None, *args, **kwargs):
            asked.append(request.full_url if hasattr(request, 'full_url') else request)
            return Response()

        urls = [self.URL, sites.Kick.mirrors[2] + '/usearch/example/']
        with mock.patch.object(urllib.request.OpenerDirector, 'open', opener):
            with worker.guarded(context, xbmc, gui, addons):
                for url in urls:
                    urllib.request.urlopen(urllib.request.Request(url)).close()
                context.network_policy.response(self.URL, 429, {'Retry-After': '120'})
                with self.assertRaises(contract.Outcome):
                    urllib.request.urlopen(urllib.request.Request(self.URL))
        self.assertEqual(asked, urls)


class TypedReplies(unittest.TestCase):
    def test_the_mailbox_keeps_the_reason_the_code_and_the_wait(self):
        profile = profile_folder(self)
        xbmc = types.SimpleNamespace(executebuiltin=lambda command: None, Monitor=lambda: None)
        vfs = types.SimpleNamespace(translatePath=lambda path: profile)
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcvfs': vfs}):
            transport = provider_fallback.KodiTransport(profile, launch=lambda command: None, wait=lambda seconds: False)

            def launch(command):
                folder = next(transport.root.iterdir())
                provider_fallback.write_private(folder / 'result.json', {'status': 'refused', 'code': 429, 'retry_after': 300, 'value': None})

            transport.launch = launch
            with self.assertRaises(contract.Outcome) as caught:
                transport.call('pov', 'search', {}, None, time.monotonic() + 5, lambda: False)
        self.assertEqual((caught.exception.kind, caught.exception.code, source_health.retry_after(caught.exception)), ('refused', 429, 300))
        self.assertEqual(list(transport.root.iterdir()), [])


class Fake:
    name = 'x'

    def __init__(self, items=1):
        self.items = items

    def applies(self, request):
        return True

    def plan(self, request):
        return ['https://x.invalid/']

    def parse(self, text, request):
        return [{'name': 'Heat 1995 1080p', 'torrent_hash': ('%040x' % (i + 1)), 'seeders': 1, 'size': 0.0} for i in range(self.items)]


class Counts(unittest.TestCase):
    def setUp(self):
        import torrent_gate          # these are about the records, on fake pages; the gate has its own tests (test_torrent_gate.py)
        patch = mock.patch.object(torrent_gate, 'needed', lambda profile=None: False)
        patch.start()
        self.addCleanup(patch.stop)

    def test_only_names_we_know_are_reported(self):
        self.assertEqual(provenance.reported({'title': 'Heat 1995 1080p\n\U0001F464 10 \u2699\ufe0f TPB'}), ['The Pirate Bay'])
        self.assertEqual(provenance.reported({'title': 'YTS Heat 1995 1080p'}), [])
        self.assertEqual(provenance.reported({'source': 'https://private/?token=secret', 'tracker': '[B]TPB[/B]'}), [])
        self.assertEqual(provenance.reported({'sources': ['TPB', 'The Pirate Bay', 'YTS', 'unknown']}), ['The Pirate Bay', 'YTS'])

    def test_a_check_counts_a_release_once_and_keeps_the_named_sites(self):
        streams = [{'infoHash': 'a' * 40, 'title': 'Heat 1995 1080p\n\U0001F464 9 \u2699\ufe0f ' + site} for site in ('TPB', 'YTS')]
        record = stream_providers.check(sites.Torrentio(), lambda url, timeout: json.dumps({'streams': streams}), now=time.time())
        self.assertEqual((record['found'], record['origin_sites'], record['test_title'], record['limited']), (1, ['The Pirate Bay', 'YTS'], 'Heat', False))

    def test_the_row_limit_is_recorded(self):
        record = stream_providers.check(Fake(sites.MAX_ROWS), lambda url, timeout: 'x', now=time.time())
        self.assertEqual((record['limited'], record['result_limit']), (True, sites.MAX_ROWS))


class Privacy(unittest.TestCase):
    def test_the_list_of_providers_is_still_the_same_22(self):
        self.assertEqual(len(sites.SITES), 22)
        self.assertFalse({'therarbg', 'torrentfunk'} & set(sites.SITES))


if __name__ == '__main__':
    unittest.main()
