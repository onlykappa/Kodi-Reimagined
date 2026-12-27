"""Read-only Drive folder visibility diagnostics; synthetic accounts and no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'migration/bundled-bootstrap/resources/lib'))
import drive_folder_probe as probe
import drivelibrary
import driveupload
import library_scan

FOLDER = drivelibrary.FOLDER


def folder(name): return {'name': name, 'mimeType': FOLDER}


class Drive:
    def __init__(self, pages=None, roots=None):
        self.pages = pages or [{'files': []}]
        self.roots = ['private-parent-id'] if roots is None else roots
        self.calls = []
        self.error = None
        self.alive = True
        self.abort_on_list = False

    @property
    def folders(self): raise AssertionError('Uploader cache must not be read')

    def call(self, method, url, *args):
        self.calls.append((method, url))
        assert method == 'GET' and not args
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        if 'mimeType=' in q['q']:
            return 200, {}, json.dumps({'files': [{'id': x} for x in self.roots]})
        if self.error: raise self.error
        page = int(q.get('pageToken', '0'))
        data = self.pages[min(page, len(self.pages)-1)]
        if self.abort_on_list: self.alive = False
        if isinstance(data, tuple): return data
        return 200, {}, json.dumps(data)


class Visibility(unittest.TestCase):
    def test_counts_classify_visible_names_but_never_return_names_or_ids(self):
        drive = Drive([{'files': [folder('TV Shows'), folder('Tv Shows'), folder(' TV Shows '),
                                 folder(' tv  shows '), folder('Movies'), folder('.Preparation'),
                                 folder('private-folder-name'), {'name': 'TV Shows', 'mimeType': 'application/vnd.google-apps.shortcut'}]}])
        result = probe.inspect(drive)
        self.assertEqual(result['status'], 'ok'); self.assertTrue(result['complete'])
        for key in ['tv_exact', 'tv_case_only', 'tv_spacing_only', 'tv_case_and_spacing',
                    'tv_nonfolder', 'movies_exact', 'preparation', 'other_folders']:
            self.assertEqual(result[key], 1, key)
        blob = json.dumps(result)
        for secret in ['private-parent-id', 'private-folder-name', 'TV Shows', 'Tv Shows', '.Preparation', 'https://']:
            self.assertNotIn(secret, blob)
        self.assertTrue(all(method == 'GET' for method, _ in drive.calls))

    def test_movie_and_tv_candidates_correlate_selected_ids_without_leaking_them(self):
        a = dict(folder('Movies'), id='private-movie-id')
        b = dict(folder('Tv shows'), id='private-old-tv-id')
        c = dict(folder('TV Shows'), id='private-new-tv-id')
        result = probe.inspect(Drive([{'files': [a,b,c,folder(' movies ')]}]),
                               selected={'Movies': [a['id']], 'TV Shows': [c['id']]})
        self.assertEqual(result['movies_case_and_spacing'], 1)
        self.assertEqual([x['selected'] for x in result['candidates']], [True,False,True,False])
        self.assertEqual(result['candidates'][0]['ref'], probe.reference(a['id']))
        self.assertEqual(result['candidates'][1]['match'], 'case_only')
        blob=json.dumps(result)
        for secret in ('private-', 'Tv shows', 'TV Shows', ' movies '):
            self.assertNotIn(secret, blob)
        self.assertNotEqual(probe.reference(a['id']), probe.reference(b['id']))

    def test_candidate_output_is_bounded(self):
        result=probe.inspect(Drive([{'files': [dict(folder('TV Shows'),id=str(i)) for i in range(40)]}]))
        self.assertEqual(len(result['candidates']),24)
        self.assertEqual(result['candidate_overflow'],16)

    def test_absent_tv_candidate_is_not_reported_as_a_permission_diagnosis(self):
        result = probe.inspect(Drive([{'files': [folder('Movies')]}]))
        self.assertEqual(result['tv_exact'] + result['tv_case_only'], 0)
        self.assertEqual(result['movies_exact'], 1)
        self.assertTrue(result['complete'])
        self.assertNotIn('permission', json.dumps(result))

    def test_a_fresh_probe_requeries_the_parent_after_changes_on_the_same_drive(self):
        drive = Drive([{'files': [folder('Tv Shows')]}])
        first = probe.inspect(drive)
        drive.roots = ['different-private-parent-id']
        drive.pages = [{'files': [folder('TV Shows')]}]
        second = probe.inspect(drive)
        self.assertEqual((first['tv_case_only'], second['tv_exact']), (1, 1))
        self.assertIn('different-private-parent-id', drive.calls[-1][1])
        self.assertEqual(sum('mimeType%3D' in url for _, url in drive.calls), 2)

    def test_pagination_is_followed_without_logging_the_page_token(self):
        drive = Drive([{'files': [folder('Movies')], 'nextPageToken': '1'}, {'files': [folder('TV Shows')]}])
        result = probe.inspect(drive)
        self.assertEqual((result['pages'], result['movies_exact'], result['tv_exact']), (2, 1, 1))
        self.assertTrue(result['complete'])

    def test_page_limit_is_explicit_not_misreported_as_complete(self):
        drive = Drive([{'files': [folder('Movies')], 'nextPageToken': '0'}])
        result = probe.inspect(drive)
        self.assertEqual(result['pages'], probe.MAX_PAGES)
        self.assertEqual(result['status'], 'limited'); self.assertFalse(result['complete'])

    def test_duplicate_roots_are_counted_and_sampling_is_bounded(self):
        drive = Drive(roots=['id-%d' % n for n in range(probe.MAX_ROOTS+1)])
        result = probe.inspect(drive)
        self.assertEqual(result['roots'], probe.MAX_ROOTS+1)
        self.assertLessEqual(result['sampled_roots'], probe.MAX_ROOTS)
        self.assertFalse(result['complete'])

    def test_no_top_folder_is_a_complete_zero_visibility_result(self):
        result = probe.inspect(Drive(roots=[]))
        self.assertEqual((result['roots'], result['pages']), (0, 0))
        self.assertTrue(result['complete'])

    def test_refused_parent_listing_keeps_only_the_http_status(self):
        result = probe.inspect(Drive([(403, {}, 'private-response-with-account-id')]))
        self.assertEqual((result['status'], result['http_status']), ('http_error', 403))
        self.assertFalse(result['complete']); self.assertNotIn('private', json.dumps(result))

    def test_malformed_response_or_request_exception_is_isolated_and_redacted(self):
        for drive in [Drive([(200, {}, 'private invalid JSON')]), Drive()]:
            if isinstance(drive.pages[0], dict): drive.error = RuntimeError('https://private.invalid/?token=private-token')
            result = probe.inspect(drive)
            self.assertEqual(result['status'], 'probe_failed'); self.assertFalse(result['complete'])
            for secret in ['private', 'token=', 'https://']: self.assertNotIn(secret, json.dumps(result))

    def test_cancellation_before_or_during_probe_propagates(self):
        drive = Drive()
        with self.assertRaises(driveupload.Stop): probe.inspect(drive, lambda: False)
        self.assertFalse(drive.calls)
        drive.abort_on_list = True
        with self.assertRaises(driveupload.Stop): probe.inspect(drive, lambda: drive.alive)

    def test_budget_stops_new_requests_between_calls(self):
        clock = iter([0, 0, probe.BUDGET+1])
        drive = Drive()
        result = probe.inspect(drive, clock=lambda: next(clock))
        self.assertEqual(result['status'], 'limited'); self.assertEqual(result['pages'], 0)
        self.assertEqual(len(drive.calls), 1)


class ScanWiring(unittest.TestCase):
    def test_explicit_callback_runs_even_with_a_healthy_tv_root(self):
        for roots, callback, expected in [([[], []], None, 0), ([[], ['tv']], lambda _: None, 1), ([[], []], lambda _: None, 1)]:
            with patch.object(drivelibrary, 'find_folders', side_effect=roots), patch.object(drivelibrary, 'children', return_value=[]), patch.object(probe, 'inspect', return_value={'status': 'ok'}) as checked:
                self.assertEqual(library_scan.remote_files(object(), folder_report=callback), [])
                self.assertEqual(checked.call_count, expected)

    def test_scan_reports_selected_root_and_empty_folder_without_raw_ids(self):
        reports=[]
        with patch.object(drivelibrary,'find_folders',side_effect=[['secret-movie'],['secret-tv']]), \
             patch.object(drivelibrary,'children',return_value=[]), \
             patch.object(probe,'inspect',return_value={'status':'ok'}) as checked:
            library_scan.remote_files(object(),folder_report=reports.append)
        self.assertEqual(checked.call_args.kwargs['selected'],
                         {'Movies':['secret-movie'],'TV Shows':['secret-tv']})
        tv=reports[0]['sections']['TV Shows']
        self.assertEqual(tv['empty_folders'],1)
        self.assertEqual(tv['root_refs'],[probe.reference('secret-tv')])
        self.assertNotIn('secret-',json.dumps(reports))

    def test_callback_failure_does_not_discard_discovered_movies(self):
        movie = {'id': 'private-video-id', 'name': 'Example.mkv', 'size': '10'}
        def failed(_): raise RuntimeError('private diagnostic consumer failure')
        with patch.object(drivelibrary, 'find_folders', side_effect=[['movies'], []]), patch.object(drivelibrary, 'children', return_value=[movie]), patch.object(probe, 'inspect', return_value={'status': 'probe_failed'}):
            result = library_scan.remote_files(object(), folder_report=failed)
        self.assertEqual(len(result), 1); self.assertEqual(result[0]['id'], movie['id'])


if __name__ == '__main__': unittest.main()
