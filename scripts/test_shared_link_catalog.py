"""Offline cross-provider union and cross-device round-trip regression tests."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_catalog
import browser_page_results
import shared_link_catalog as catalog

NOW = 1800000000
REQUEST = {'media_type': 'movie', 'title': 'Example Film', 'year': 2024}


def row(key='1', site='knaben', name='Example Film 2024 1080p'):
    return {'torrent_hash': key * 40, 'name': name, 'site': site, 'size': 2, 'seeders': 50}


class Shared(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = str(Path(temp.name) / 'windows')
        self.other = str(Path(temp.name) / 'mobile')
        self.file = Path(temp.name) / 'shared.json'
        network = mock.patch.object(socket, 'create_connection', side_effect=AssertionError('Offline test attempted networking'))
        network.start()
        self.addCleanup(network.stop)

    def observe(self, rows, at=NOW, profile=None):
        return catalog.observe(profile or self.profile, rows, at=at)

    def test_cross_provider_hash_union_reports_only_genuinely_new_hashes(self):
        self.assertEqual(self.observe([row()])['added'], 1)
        result = self.observe([row(site='uindex'), row('2', site='uindex')])
        self.assertEqual((result['added'], result['already_known'], result['total_unique_hashes']), (1, 1, 2))
        saved = catalog.snapshot(self.profile)
        self.assertEqual([s['id'] for s in saved['rows'][0]['sources']], ['knaben', 'uindex'])

    def test_hex_uppercase_and_base32_are_one_hash(self):
        original = row('a')
        encoded = dict(original, torrent_hash=base64.b32encode(bytes.fromhex('a' * 40)).decode())
        self.observe([original, encoded, dict(original, torrent_hash='A' * 40)])
        self.assertEqual(catalog.snapshot(self.profile)['count'], 1)

    def test_sources_keep_individual_observation_dates(self):
        self.observe([row()], NOW)
        self.observe([row(site='uindex')], NOW + 20)
        saved = catalog.snapshot(self.profile)['rows'][0]
        self.assertEqual((saved['first_seen'], saved['last_seen']), (NOW, NOW + 20))
        self.assertEqual([s['last_seen'] for s in saved['sources']], [NOW, NOW + 20])

    def test_export_allowlist_drops_secrets_and_availability_claims(self):
        data = dict(row(), url='https://example.invalid/private', headers={'private': 'discard'},
                    cached=True, resolver={'private': 'discard'})
        self.observe([data])
        catalog.export_file(self.profile, self.file)
        text = self.file.read_text(encoding='utf-8')
        for forbidden in ('private', 'headers', 'cached', 'resolver', 'seeders', 'https://'):
            self.assertNotIn(forbidden, text)
        self.assertEqual(catalog.import_file(self.other, self.file, now=NOW)['added'], 1)

    def test_reimport_is_idempotent_and_disappearing_rows_are_retained(self):
        self.observe([row(), row('2')])
        catalog.export_file(self.profile, self.file)
        catalog.import_file(self.other, self.file, now=NOW)
        self.assertEqual(catalog.import_file(self.other, self.file, now=NOW)['added'], 0)
        self.observe([row()], NOW + 10, self.other)
        self.assertEqual(catalog.snapshot(self.other)['count'], 2)

    def test_import_never_becomes_a_live_uindex_check(self):
        self.observe([row(site='uindex')])
        catalog.merge(self.other, catalog.snapshot(self.profile), now=NOW)
        found = catalog.discover_missing(self.other, REQUEST)
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]['seeders'], found[0]['seeders_known']), (0, False))
        self.assertTrue(found[0]['needs_availability_check'])
        self.assertNotIn('cached', found[0])
        self.assertIsNone(browser_page_results.check_record(self.other, now=NOW))

    def test_only_missing_hashes_returned(self):
        self.observe([row(), row('2')])
        found = catalog.discover_missing(self.profile, REQUEST, current=[row()])
        self.assertEqual([r['torrent_hash'] for r in found], ['2' * 40])
        self.assertEqual(found[0]['magnet'], 'magnet:?xt=urn:btih:' + '2' * 40)

    def test_disabled_sources_are_excluded_but_another_enabled_source_survives(self):
        self.observe([row(), row(site='uindex')])
        self.assertEqual(catalog.discover_missing(self.profile, REQUEST, off=['knaben'])[0]['sites'], ['uindex'])
        self.assertEqual(catalog.discover_missing(self.profile, REQUEST, off=['knaben', 'uindex']), [])

    def test_identity_rejects_wrong_year_and_wrong_episode(self):
        self.observe([row(name='Example Film 2023 1080p')])
        self.assertEqual(catalog.discover_missing(self.profile, REQUEST), [])
        self.observe([row('2', name='Example Show S01E02 1080p')])
        request = {'media_type': 'episode', 'title': 'Example Show', 'season': 1, 'episode': 1}
        self.assertEqual(catalog.discover_missing(self.profile, request), [])

    def test_aliases_are_searchable_and_merge_order_converges(self):
        self.observe([row(name='Example Film 2024 1080p')])
        one = catalog.snapshot(self.profile)
        self.observe([row(name='Alternate Film 2024 1080p', site='uindex')])
        two = catalog.snapshot(self.profile)
        catalog.merge(self.other, two, now=NOW)
        catalog.merge(self.other, one, now=NOW)
        self.assertEqual(catalog.snapshot(self.other), catalog.snapshot(self.profile))
        self.assertEqual(len(catalog.discover_missing(self.other, REQUEST)), 1)

    def test_invalid_row_is_atomic_and_cannot_partially_merge(self):
        self.observe([row(), row('2')])
        payload = catalog.snapshot(self.profile)
        payload['rows'][1]['torrent_hash'] = '0' * 40
        with self.assertRaises(ValueError):
            catalog.merge(self.other, payload, now=NOW)
        self.assertEqual(catalog.snapshot(self.other)['count'], 0)

    def test_cancel_during_transaction_rolls_back(self):
        self.observe([row(), row('2')])
        calls = [False, False, False, True]
        result = catalog.merge(self.other, catalog.snapshot(self.profile), now=NOW, cancel=lambda: calls.pop(0))
        self.assertTrue(result['canceled'])
        self.assertEqual(catalog.snapshot(self.other)['count'], 0)

    def test_future_or_nonfinite_dates_rejected(self):
        self.observe([row()])
        for bad in (float('nan'), float('inf'), NOW + 61, True):
            payload = catalog.snapshot(self.profile)
            payload['rows'][0]['last_seen'] = bad
            with self.assertRaises(ValueError):
                catalog.merge(self.other, payload, now=NOW)

    def test_generic_provider_is_not_mislabelled_as_uindex(self):
        self.observe([row()])
        self.assertEqual(browser_catalog.matching_rows(self.profile, REQUEST, now=NOW), [])

    def test_uindex_import_automatically_enters_shared_catalogue(self):
        from test_browser_page_results import payload
        browser_page_results.import_scan(self.profile, payload(), now=NOW)
        saved = catalog.snapshot(self.profile)
        self.assertEqual(saved['count'], 1)
        self.assertEqual(saved['rows'][0]['sources'][0]['id'], 'uindex')

    def test_completed_provider_searches_enter_same_catalogue(self):
        import independent_sites
        with mock.patch('own_providers.profile_dir', return_value=self.profile), mock.patch('link_history.note'), \
                mock.patch.object(catalog, 'note', side_effect=lambda profile, rows: catalog.observe(profile, rows, at=NOW)):
            independent_sites._remember([row()])
        self.assertEqual(catalog.snapshot(self.profile)['count'], 1)

    def test_corrupt_catalogue_cannot_break_normal_search_history(self):
        import independent_sites
        target = Path(browser_catalog.path(self.profile))
        target.parent.mkdir(parents=True)
        target.write_text('not a database')
        with mock.patch('own_providers.profile_dir', return_value=self.profile), mock.patch('link_history.note'), \
                mock.patch.object(catalog, 'note', side_effect=lambda profile, rows: catalog.observe(profile, rows, at=NOW)):
            independent_sites._remember([row()])

    def test_background_capture_does_not_wait_for_sqlite_and_is_bounded(self):
        entered, release = threading.Event(), threading.Event()
        original = catalog.observe

        def slow(profile, rows, at=None):
            entered.set()
            release.wait(3)
            return original(profile, rows, at=at)

        with mock.patch.object(catalog, 'observe', side_effect=slow):
            try:
                self.assertTrue(catalog.note(self.profile, [row()]))
                self.assertTrue(entered.wait(2))
                for _ in range(8):
                    self.assertTrue(catalog.note(self.profile, [row()]))
                self.assertFalse(catalog.note(self.profile, [row()]))
            finally:
                release.set()
                catalog._PENDING.join()
        self.assertEqual(catalog.snapshot(self.profile)['count'], 1)

    def test_the_writer_ends_when_all_is_written(self):      # Kodi waits for every thread of a script: the busy circle stayed over the list for good
        for n in ('3', '4'):
            self.assertTrue(catalog.note(self.profile, [row(n)]))
            catalog._PENDING.join()
            end = time.monotonic() + 3
            while catalog._WORKER is not None and time.monotonic() < end:
                time.sleep(.01)
            self.assertIsNone(catalog._WORKER)
        self.assertEqual(catalog.snapshot(self.profile)['count'], 2)

    def test_search_discovery_lane_separates_missing_hashes_from_live_candidates(self):
        import independent_sites
        self.observe([row(), row('2', site='uindex')])
        received = []
        with mock.patch('own_providers.profile_dir', return_value=self.profile), mock.patch('stream_providers.off_keys', return_value=[]):
            independent_sites._catalogue_discover(REQUEST, [row()], (), None, received.extend)
        self.assertEqual([r['torrent_hash'] for r in received], ['2' * 40])
        self.assertTrue(received[0]['needs_availability_check'])

    def test_discovery_callback_respects_disabled_providers_and_stop(self):
        import independent_sites
        self.observe([row()])
        received = []
        with mock.patch('own_providers.profile_dir', return_value=self.profile), mock.patch('stream_providers.off_keys', return_value=['knaben']):
            independent_sites._catalogue_discover(REQUEST, [], (), None, received.extend)
            independent_sites._catalogue_discover(REQUEST, [], (), lambda: True, received.extend)
        self.assertEqual(received, [])

    def test_closed_gate_never_invokes_catalogue_callback(self):
        import independent_sites
        receive = mock.Mock()
        with mock.patch('torrent_gate.search') as session:
            session.return_value.__enter__.return_value.ok.return_value = False
            outcome, found, report = independent_sites.search_all(REQUEST, on_discovered=receive)
        self.assertEqual((outcome, found, report), ('offline', [], {}))
        receive.assert_not_called()

    def test_search_callback_does_not_admit_metadata_as_playable_or_mark_site_working(self):
        import independent_sites
        self.observe([row()])
        receive = mock.Mock()
        with mock.patch('torrent_gate.search') as session, mock.patch.object(independent_sites, '_search_all', return_value=('empty', [], {})), \
                mock.patch.object(independent_sites, '_backups', return_value=[]), mock.patch.object(independent_sites, '_remember'), \
                mock.patch.object(independent_sites, '_keep'), mock.patch('own_providers.profile_dir', return_value=self.profile), \
                mock.patch('stream_providers.off_keys', return_value=[]):
            session.return_value.__enter__.return_value.ok.return_value = True
            result = independent_sites.search_all(REQUEST, on_discovered=receive)
        self.assertEqual(result, ('empty', [], {}))
        self.assertEqual(len(receive.call_args[0][0]), 1)

    def test_capacity_failure_rolls_back_without_evicting_existing_hashes(self):
        self.observe([row()])
        self.observe([row('2'), row('3')], profile=self.other)
        payload = catalog.snapshot(self.other)
        with mock.patch.object(catalog, 'MAX_ROWS', 2):
            with self.assertRaises(ValueError):
                catalog.merge(self.profile, payload, now=NOW)
        self.assertEqual(catalog.snapshot(self.profile)['count'], 1)

    def test_bounded_file_reader_rejects_oversize(self):
        self.file.write_bytes(b'x' * 33)
        with mock.patch.object(catalog, 'MAX_BYTES', 32):
            with self.assertRaises(ValueError):
                catalog.import_file(self.profile, self.file)

    def pipeline(self, hits=(), scan=None, allowed=True, live=()):
        import own_pipeline

        class Service:
            name = 'test-cache'

            def make(self):
                return self

            def cached(self, hashes):
                return {key: key in hits for key in hashes}

        pool = [Service()] if hits is not None else []
        resolved = []

        def resolve(item, *args, **kwargs):
            resolved.append(item)
            return 'https://example.invalid/test-video'

        with mock.patch('own_providers.profile_dir', return_value=self.profile), \
                mock.patch('stream_providers.off_keys', return_value=[]), mock.patch('torrent_gate.may_search', return_value=allowed):
            result = own_pipeline.run(dict(REQUEST, integrated_stream=True),
                lambda request, **kwargs: ('ok' if live else 'empty', list(live), {}), pool, '', resolve,
                scan=scan, log=lambda message: None, refused=own_pipeline.Refusals(profile=self.profile))
        return result, resolved

    def test_pipeline_uses_archive_only_hash_after_fresh_cache_hit(self):
        self.observe([row()])
        result, resolved = self.pipeline(hits={'1' * 40})
        self.assertEqual(result.kind, 'play')
        self.assertEqual([r['torrent_hash'] for r in resolved], ['1' * 40])
        self.assertEqual(resolved[0]['catalogue_availability'], 'cache')

    def test_pipeline_does_not_resolve_uncached_or_unknown_archive_only_hash(self):
        self.observe([row()])
        result, resolved = self.pipeline(hits=set())
        self.assertEqual((result.kind, resolved), ('none', []))

    def test_pipeline_admits_peer_candidate_only_after_positive_live_seeders(self):
        import swarm_scan
        self.observe([row()])
        scan = mock.Mock()
        scan.scan.return_value = {'1' * 40: (2, 0)}
        scan.apply.side_effect = swarm_scan.apply
        result, resolved = self.pipeline(hits=None, scan=scan)
        self.assertEqual((result.kind, resolved), ('no_service', []))
        self.assertEqual(result.candidates[0]['catalogue_availability'], 'peers')
        self.assertEqual(result.candidates[0]['seeders'], 2)

    def test_pipeline_does_not_promote_tracker_silence(self):
        import swarm_scan
        self.observe([row()])
        scan = mock.Mock()
        scan.scan.return_value = {}
        scan.apply.side_effect = swarm_scan.apply
        result, resolved = self.pipeline(hits=None, scan=scan)
        self.assertEqual((result.kind, resolved), ('none', []))

    def test_pipeline_closed_gate_does_not_use_stored_candidates(self):
        self.observe([row()])
        result, resolved = self.pipeline(hits={'1' * 40}, allowed=False)
        self.assertEqual((result.kind, resolved), ('none', []))

    def test_pipeline_live_candidates_survive_unavailable_catalogue_hashes(self):
        self.observe([row()])
        live = row('2', site='uindex')
        result, resolved = self.pipeline(hits={'2' * 40}, live=[live])
        self.assertEqual(result.kind, 'play')
        self.assertEqual([r['torrent_hash'] for r in resolved], ['2' * 40])

    def test_pipeline_extras_strip_imported_availability_and_honor_quality(self):
        import own_pipeline
        corrupt = dict(row(), cached=True, live=(999, 0), cache='cached', sites=['knaben'])
        with mock.patch('torrent_gate.may_search', return_value=True), \
                mock.patch('independent_sites._catalogue_discover', side_effect=lambda request, found, off, cancel, callback: callback([corrupt])):
            rows = own_pipeline.catalogue_extras(dict(REQUEST, integrated_stream=True), [])
            rejected = own_pipeline.catalogue_extras(dict(REQUEST, integrated_stream=True, profile={'strict_quality': True, 'quality': '720p'}), [])
        self.assertEqual(rejected, [])
        self.assertEqual(rows[0]['seeders'], 0)
        self.assertNotIn('cached', rows[0])
        self.assertNotIn('live', rows[0])
        self.assertNotIn('cache', rows[0])

    def test_pipeline_stop_prevents_archive_admission(self):
        import own_pipeline
        item = dict(row(), catalogue_metadata_only=True, cache='cached')
        self.assertEqual(own_pipeline.admit_catalogue([item], cancel=lambda: True), [])


if __name__ == '__main__':
    unittest.main()
