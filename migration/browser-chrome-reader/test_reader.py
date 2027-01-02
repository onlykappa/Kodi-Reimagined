"""Offline DOM tests in installed Chrome; all page requests are fulfilled locally."""
import base64
import json
from pathlib import Path
import unittest
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
SCRIPT = (ROOT / 'reader-core.js').read_text(encoding='utf-8')


def row(digest='1' * 40, seeders='5', name='Ubuntu 24.04'):
    return ('<tr><td><a class="uk-link" title="%s">Release</a>'
            '<a href="magnet:?xt=urn:btih:%s">Magnet</a></td>'
            '<td class="c-seed">%s</td><td class="c-size">2.5 GB</td></tr>') % (name, digest, seeders)


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(channel='chrome', headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        self.context = self.browser.new_context()
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()

    def scan(self, html, url='https://uindex.org/search.php?search=Ubuntu'):
        self.context.route('**/*', lambda route: route.fulfill(status=200, content_type='text/html', body=html))
        self.page.goto(url)
        return self.page.evaluate(SCRIPT)

    def test_real_captured_uindex_rows(self):
        fixture = ROOT / 'fixtures/uindex_rows.json'
        value = self.scan(json.loads(fixture.read_text(encoding='utf-8'))['body'])
        self.assertEqual((value['state'], value['count']), ('readable', 2))
        self.assertTrue(all(len(r['torrent_hash']) == 40 for r in value['rows']))

    def test_duplicate_hash_keeps_better_peer_count(self):
        value = self.scan('<table>' + row(seeders='2') + row(seeders='8') + '</table>')
        self.assertEqual(value['count'], 1)
        self.assertEqual(value['rows'][0]['seeders'], 8)

    def test_different_encodes_are_not_collapsed(self):
        value = self.scan('<table>' + row() + row('2' * 40) + '</table>')
        self.assertEqual(value['count'], 2)

    def test_base32_hash_normalizes_to_hex(self):
        digest = base64.b32encode(bytes.fromhex('1' * 40)).decode()
        value = self.scan('<table>' + row(digest) + '</table>')
        self.assertEqual(value['rows'][0]['torrent_hash'], '1' * 40)

    def test_zero_hash_is_not_a_result(self):
        value = self.scan('<table>' + row('0' * 40) + '</table>')
        self.assertEqual(value['count'], 0)

    def test_unknown_seeders_remain_unknown(self):
        value = self.scan('<table>' + row(seeders='?') + '</table>')
        self.assertEqual((value['rows'][0]['seeders'], value['rows'][0]['seeders_known']), (None, False))

    def test_more_than_forty_rows_survive(self):
        value = self.scan('<table>' + ''.join(row('%040x' % i) for i in range(1, 101)) + '</table>')
        self.assertEqual(value['count'], 100)

    def test_verification_and_honest_empty_are_distinct(self):
        self.assertEqual(self.scan('<title>Just a moment...</title>Verify you are human')['state'], 'verification-needed')
        self.context.unroute('**/*')
        self.assertEqual(self.scan('No results found')['state'], 'empty')

    def test_other_sites_are_refused(self):
        value = self.scan('<table>' + row() + '</table>', 'https://example.org/')
        self.assertEqual(value['state'], 'wrong-site')

    def test_featured_cards_are_not_sources(self):
        self.assertEqual(self.scan('<a class="fm-card">Film</a>')['state'], 'catalogue')

    def test_result_does_not_export_page_query_or_cookies(self):
        value = self.scan('<table>' + row() + '</table>')
        self.assertEqual(value['source_path'], '/search.php')
        self.assertNotIn('search=Ubuntu', json.dumps(value))
        self.assertNotIn('cookies', value)

    def test_manifest_scopes_optional_native_access_to_uindex(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        self.assertEqual(set(manifest['permissions']), {'activeTab', 'scripting', 'storage'})
        self.assertNotIn('host_permissions', manifest)
        self.assertEqual(manifest['optional_permissions'], ['nativeMessaging'])
        self.assertEqual(manifest['optional_host_permissions'], ['https://uindex.org/*'])
        self.assertIn("connect-src 'none'", manifest['content_security_policy']['extension_pages'])

    def popup(self, result):
        def route(request):
            name = 'popup.js' if request.request.url.endswith('/popup.js') else 'popup.html'
            request.fulfill(status=200, body=(ROOT / name).read_text(encoding='utf-8'),
                            content_type='text/javascript' if name.endswith('.js') else 'text/html')
        self.context.route('**/*', route)
        self.page.add_init_script('globalThis.chrome = {runtime:{sendMessage:async()=>({connected:false})}, permissions:{request:async()=>false}, tabs: {query: async () => [{id: 1, url: "https://uindex.org/search.php"}]}, scripting: {executeScript: async () => [{result: ' + json.dumps(result) + '}]}};')
        self.page.goto('https://prototype.invalid/popup.html')

    def test_popup_renders_names_as_text_and_exports_metadata(self):
        result = {'state': 'readable', 'count': 1, 'rows': [{'name': '<img src=x onerror=alert(1)>', 'torrent_hash': '1' * 40}]}
        self.popup(result)
        self.page.locator('#read').click()
        self.page.wait_for_function('document.querySelector("#save").disabled === false')
        self.assertIn('1 unique torrent hashes', self.page.locator('#status').inner_text())
        self.assertEqual(self.page.locator('#sample img').count(), 0)
        with self.page.expect_download() as event:
            self.page.locator('#save').click()
        download = event.value
        self.assertEqual(json.loads(Path(download.path()).read_text()), result)

    def test_popup_tells_user_to_complete_verification(self):
        self.popup({'state': 'verification-needed', 'rows': [], 'count': 0})
        self.page.locator('#read').click()
        self.page.wait_for_function('document.querySelector("#save").disabled === false')
        self.assertIn('complete it yourself', self.page.locator('#status').inner_text())

    def pages(self, documents, stop_ms=None, keepalive=True, config=None, start=1):
        from urllib.parse import urlsplit, parse_qs
        calls = []
        def route(request):
            page = int(parse_qs(urlsplit(request.request.url).query).get('p', ['1'])[0])
            calls.append((page, time.monotonic(), request.request.resource_type))
            status, body = documents.get(page, (500, 'Unexpected request'))
            request.fulfill(status=status, body=body, content_type='text/html')
        self.context.route('**/*', route)
        self.page.goto('https://uindex.org/search.php?search=Ubuntu' + ('&p=%d' % start if start > 1 else ''))
        self.page.evaluate(SCRIPT)
        self.page.evaluate('(config)=>{globalThis.UIndexReaderScanRequest=config}', dict(jobId='offline', **(config or {})))
        if keepalive:
            self.page.evaluate('globalThis.testPing=setInterval(()=>{if(globalThis.UIndexReaderJob)globalThis.UIndexReaderJob.ping=Date.now()},100)')
        if stop_ms is not None:
            self.page.evaluate('(ms)=>setTimeout(()=>{const j=globalThis.UIndexReaderJob;if(j){j.stopped=true;j.controller.abort()}},ms)', stop_ms)
        value = self.page.evaluate((ROOT / 'pagination.js').read_text(encoding='utf-8'))
        return value, calls

    def test_five_pages_deduplicate_and_never_fetch_sixth(self):
        docs = {}
        for n in range(1, 7):
            docs[n] = (200, '<table>' + row('%040x' % n) + row('%040x' % (n + 1)) + '</table>' +
                       '<a rel="next" href="/search.php?search=Ubuntu&amp;p=%d">Next</a>' % (n + 1))
        value, calls = self.pages(docs)
        self.assertEqual([x[0] for x in calls], [1, 2, 3, 4, 5])
        self.assertEqual((value['pages_read'], value['count'], value['duplicates_removed'], value['requests']), (5, 6, 4, 4))
        self.assertEqual(value['stop_reason'], 'page-cap')
        self.assertFalse(value['complete'])
        for first, second in zip(calls, calls[1:]):
            self.assertGreaterEqual(second[1] - first[1], 1.8)

    def test_stop_between_requests_preserves_partial_data_and_stops_fetching(self):
        docs = {n: (200, '<table>' + row('%040x' % n) + '</table><a href="?search=Ubuntu&amp;p=%d">Next</a>' % (n + 1)) for n in range(1, 5)}
        value, calls = self.pages(docs, stop_ms=2300)
        self.assertEqual(value['stop_reason'], 'stopped')
        self.assertLessEqual(len(calls), 2)
        self.assertFalse(value['complete'])

    def test_challenge_on_second_page_is_partial_not_site_changed(self):
        docs = {1: (200, '<table>' + row() + '</table><a href="?search=Ubuntu&amp;p=2">Next</a>'),
                2: (403, '<title>Just a moment...</title>Verify you are human')}
        value, calls = self.pages(docs)
        self.assertEqual((value['count'], value['pages_read'], value['stop_reason']), (1, 1, 'verification-needed'))
        self.assertEqual(len(calls), 2)

    def test_unrelated_queries_and_origins_are_not_followed(self):
        body = ('<table>' + row() + '</table>'
                '<a href="https://example.org/search.php?search=Ubuntu&p=2">Next</a>'
                '<a href="?search=Other&p=2">2</a><a href="?search=Ubuntu&p=2&token=notused">3</a>')
        value, calls = self.pages({1: (200, body)})
        self.assertEqual(value['stop_reason'], 'no-next-page')
        self.assertEqual(len(calls), 1)

    def test_repeated_server_page_does_not_loop(self):
        body = '<table>' + row() + '</table>'
        docs = {1: (200, body + '<a href="?search=Ubuntu&p=2">Next</a>'),
                2: (200, body + '<a href="?search=Ubuntu&p=3">Next</a>')}
        value, calls = self.pages(docs)
        self.assertEqual((value['count'], value['stop_reason'], len(calls)), (1, 'repeated-page', 2))

    def test_fetched_assets_and_scripts_never_run(self):
        first = '<table>' + row() + '</table><a href="?search=Ubuntu&p=2">Next</a>'
        second = ('<table>' + row('2' * 40) + '</table><img src="https://example.org/track">'
                  '<script>fetch("https://example.org/run")</script>')
        value, calls = self.pages({1: (200, first), 2: (200, second)})
        self.assertEqual((value['count'], len(calls)), (2, 2))

    def test_closed_popup_lease_stops_the_scan(self):
        docs = {n: (200, '<table>' + row('%040x' % n) + '</table><a href="?search=Ubuntu&p=%d">Next</a>' % (n+1)) for n in range(1, 5)}
        value, calls = self.pages(docs, keepalive=False)
        self.assertEqual(value['stop_reason'], 'popup-closed')
        self.assertLessEqual(len(calls), 2)

    def test_chosen_count_reads_exactly_three_available_pages(self):
        docs = {n:(200,'<table>'+row('%040x'%n)+'</table><a href="?search=Ubuntu&p=%d">Next</a>'%(n+1)) for n in range(1,6)}
        value,calls=self.pages(docs,config={'mode':'count','pageLimit':3})
        self.assertEqual([c[0] for c in calls],[1,2,3])
        self.assertEqual((value['version'],value['requested_pages'],value['stop_reason']),(3,3,'page-cap'))

    def test_all_mode_stops_at_the_last_link_without_guessing_more_pages(self):
        docs={1:(200,'<table>'+row()+'</table><a href="?search=Ubuntu&p=2">Next</a>'),
              2:(200,'<table>'+row('2'*40)+'</table>')}
        value,calls=self.pages(docs,config={'mode':'all'})
        self.assertEqual([c[0] for c in calls],[1,2])
        self.assertEqual((value['mode'],value['page_cap'],value['end_reached'],value['complete']),('all',100,True,True))

    def test_all_from_page_two_is_not_claimed_as_whole_list(self):
        value,calls=self.pages({2:(200,'<table>'+row()+'</table>')},config={'mode':'all'},start=2)
        self.assertEqual((value['start_page'],value['end_page'],value['end_reached'],value['complete']),(2,2,True,False))

    def test_invalid_page_counts_never_fetch_another_page(self):
        for count in [0,101,1.5]:
            with self.assertRaisesRegex(Exception,'Choose 1 to 100'):
                self.pages({1:(200,'<table>'+row()+'</table>')},config={'mode':'count','pageLimit':count})
            self.context.unroute('**/*')

    def test_popup_rejects_zero_count_without_starting_a_job(self):
        self.popup({'state':'readable','count':1,'rows':[]})
        self.page.locator('#pageLimit').fill('0')
        self.page.locator('#scan').click()
        self.assertIn('whole number from 1 to 100',self.page.locator('#status').inner_text())

    def test_popup_all_mode_disables_count(self):
        self.popup({'state':'readable','count':1,'rows':[]})
        self.page.locator('#mode').select_option('all')
        self.assertTrue(self.page.locator('#pageLimit').is_disabled())


if __name__ == '__main__':
    unittest.main()
