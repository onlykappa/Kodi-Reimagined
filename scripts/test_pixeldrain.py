"""Pixeldrain known links: the link parser, the /info policy (explicit refusals fail; only a metadata-service failure falls back to the ranged read),
and the gate: the /info check belongs only to no debrid signed in AND P2P off. Made-up answers, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
sys.path.insert(0, HERE)
import pixeldrain as px  # noqa: E402
import hosted_sources as h  # noqa: E402
import test_hosted_sources as th  # noqa: E402

GB = 1 << 30
LINK = 'https://pixeldrain.dev/u/abc123'
FILE_API = 'https://pixeldrain.dev/api/file/abc123?download'
INFO_API = 'https://pixeldrain.dev/api/file/abc123/info'


def reply(status=200, body='', **headers):
    return th.reply(status, body, **headers)


def info(**kw):
    data = {'success': True, 'name': 'Film.2024.1080p.mkv', 'size': 3 * GB, 'mime_type': 'video/x-matroska', 'availability': '', 'abuse_type': ''}
    data.update(kw)
    return reply(200, json.dumps(data))


class Links(unittest.TestCase):
    def test_known_forms(self):
        self.assertEqual(px.parse_link(LINK), ('pixeldrain.dev', 'abc123'))
        self.assertEqual(px.parse_link('https://pixeldrain.net/api/file/abc123?download'), ('pixeldrain.net', 'abc123'))
        self.assertEqual(px.file_url('https://pixeldrain.com/u/abc123'), 'https://pixeldrain.com/api/file/abc123?download')
        self.assertEqual(px.info_url(LINK), INFO_API)

    def test_not_files(self):
        for bad in ('', None, 'https://pixeldrain.com/l/abc123', 'http://pixeldrain.com/u/abc123', 'https://evil.example/u/abc123',
                    'https://pixeldrain.com.evil.example/u/abc123', 'javascript:alert(1)', 'https://pixeldrain.com/u/'):
            self.assertFalse(px.is_pixeldrain(bad), bad)
            self.assertEqual(px.file_url(bad), '')


class InfoPolicy(unittest.TestCase):
    def state(self, response):
        return px.known(LINK, lambda url, headers=None: response)['state']

    def test_explicit_refusals_fail(self):
        self.assertEqual(self.state(reply(404, '{"success":false,"value":"not_found"}')), px.FAIL)
        self.assertEqual(self.state(reply(403, '{"success":false,"value":"forbidden"}')), px.FAIL)
        self.assertEqual(self.state(reply(401, '')), px.FAIL)
        self.assertEqual(self.state(reply(429, '')), px.FAIL)
        self.assertEqual(self.state(info(availability='file_rate_limited_captcha_required')), px.FAIL)
        self.assertEqual(self.state(info(availability='ip_download_limited_captcha_required')), px.FAIL)
        self.assertEqual(self.state(info(abuse_type='copyright')), px.FAIL)
        self.assertEqual(self.state(reply(200, '{"success":false,"value":"forbidden"}')), px.FAIL)
        self.assertEqual(self.state(reply(403, '<title>Just a moment...</title>')), px.FAIL)
        self.assertEqual(self.state(reply(200, '{}', cf_mitigated='challenge')), px.FAIL)

    def test_only_a_service_failure_is_unknown(self):
        self.assertEqual(self.state(reply(500, '')), px.UNKNOWN)
        self.assertEqual(self.state(reply(503, 'busy')), px.UNKNOWN)
        self.assertEqual(self.state({'status': None, 'headers': {}, 'body': ''}), px.UNKNOWN)

        def boom(url, headers=None):
            raise OSError('net')
        self.assertEqual(px.known(LINK, boom)['state'], px.UNKNOWN)

    def test_missing_fields_and_types(self):
        self.assertEqual(self.state(info(size=0)), px.UNKNOWN, 'no size: the ranged read decides')
        self.assertEqual(self.state(info(mime_type='')), px.UNKNOWN, 'unknown type: the ranged read decides')
        self.assertEqual(self.state(reply(200, 'not json')), px.UNKNOWN)
        self.assertEqual(self.state(info(size='x')), px.UNKNOWN)
        self.assertEqual(self.state(info(size=-5)), px.FAIL)
        self.assertEqual(self.state(info(mime_type='image/png')), px.FAIL)
        self.assertEqual(self.state(info(mime_type='text/html')), px.FAIL)
        self.assertEqual(self.state(info(mime_type='application/zip')), px.FAIL)
        self.assertEqual(self.state(info(mime_type='video/mp4')), px.OK)
        self.assertEqual(self.state(info(mime_type='application/octet-stream')), px.OK)

    def test_words_never_carry_the_address(self):
        for response in (reply(404), info(availability='x'), reply(500)):
            self.assertNotIn('pixeldrain', px.known(LINK, lambda url, headers=None: response)['why'])


class Checking(unittest.TestCase):
    def fetcher(self, info_reply, calls, total=3 * GB, file_status=206):
        def fetch(url, headers=None, byte_range=None, timeout=None):
            calls.append((url, byte_range))
            if url == INFO_API:
                return info_reply
            return reply(file_status if byte_range == 'bytes=0-0' else 200, '', content_type='video/x-matroska', content_range='bytes 0-0/%d' % total)
        return fetch

    def check(self, info_reply, calls, **kw):
        return h.check_file(LINK, 'https://r.example/', self.fetcher(info_reply, calls, **kw.pop('fetch_kw', {})), gate=True, **kw)

    def ranged(self, calls):
        return [c for c in calls if c[1]]

    def test_each_explicit_refusal_asks_no_byte(self):
        for refusal in (reply(404, '{"success":false}'), reply(403, ''), reply(429, ''), info(availability='file_rate_limited_captcha_required'),
                        info(abuse_type='malware'), info(mime_type='image/png')):
            calls = []
            self.assertIsNone(self.check(refusal, calls))
            self.assertEqual(self.ranged(calls), [], 'no byte asked after an explicit refusal')

    def test_service_failure_falls_back_to_the_ranged_read(self):
        for down in (reply(500), reply(503, 'busy'), info(size=0), info(mime_type='')):
            calls = []
            got = self.check(down, calls)
            self.assertIsNotNone(got)
            self.assertTrue(self.ranged(calls))

    def test_service_failure_does_not_excuse_a_dead_file(self):
        calls = []
        self.assertIsNone(self.check(reply(500), calls, fetch_kw={'file_status': 404}))

    def test_live_file_is_offered_with_its_api_address_and_headers(self):
        calls = []
        got = self.check(info(), calls)
        self.assertEqual(got['url'], FILE_API)
        self.assertEqual(got['headers']['Referer'], 'https://r.example/')
        self.assertIn((FILE_API, 'bytes=0-'), calls, 'the open-ended read Kodi makes was checked too')

    def test_info_and_file_disagreeing_on_size_is_refused(self):
        self.assertIsNone(self.check(info(size=3 * GB), [], fetch_kw={'total': 5 * GB}))

    def test_wrong_size_for_the_row_is_refused_before_any_byte(self):
        calls = []
        self.assertIsNone(self.check(info(size=3 * GB), calls, expect_gb=20.0))
        self.assertEqual(self.ranged(calls), [])

    def test_excluded_pathway_asks_nothing(self):
        calls = []
        self.assertIsNone(h.check_file(LINK, 'https://r.example/', self.fetcher(info(), calls), gate=False))
        self.assertEqual(calls, [])
        self.assertEqual(px.known(LINK, self.fetcher(info(), calls), gate=False)['state'], px.FAIL)
        self.assertEqual(calls, [])


def world_with_live_pixeldrain():
    world = th.full_world()
    for key in list(world.routes):
        if key.startswith('https://files.example/'):
            world.routes[key] = reply(404)
    page = '<a href="https://files.example/good.mkv">Download File [6 GB]</a><a href="%s">Download [PixelServer : 2]</a>' % LINK
    world.routes[th.BUTTONS % 'good'] = reply(200, page)
    world.routes[FILE_API] = th.file_ok(6.0)
    world.routes[INFO_API] = info(size=6 * GB)
    return world


if __name__ == '__main__':
    unittest.main()
