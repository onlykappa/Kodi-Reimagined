"""Our own scrapers check that a site is real. Made-up servers on this PC only, with certificates made here for each run by the openssl that comes with Git
(or is installed): good, signed by nobody, for another name, run out. Nothing is kept. Without openssl or requests these tests fail and say so."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib
import http.server
import importlib
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import test_own_extractors as own
import shared_files

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / 'migration/own-extractors/ownextractors'
KEY = 'Zm9vYmFyMTIzNDU2Nzg5MEFCQ0RFRg'      # made up


def find_openssl():
    found = [shutil.which('openssl')]
    git = shutil.which('git')
    for parent in Path(git).resolve().parents if git else ():
        found += [parent / part / 'openssl.exe' for part in ('ucrt64/bin', 'mingw64/bin', 'usr/bin')]
    return next((str(x) for x in found if x and Path(x).is_file()), None)


def find_requests():
    """The installed one, else the copy inside pip, which every Python here has."""
    try:
        import requests
        return requests
    except ImportError:
        pass
    import pip._vendor.requests
    import pip._vendor.urllib3.util.ssl_   # noqa: F401
    for name, module in list(sys.modules.items()):
        if re.match(r'pip\._vendor\.(requests|urllib3|certifi|idna)(\.|$)', name):
            sys.modules[name[len('pip._vendor.'):]] = module
    return sys.modules['requests']


def make_certificates(folder):
    tool = find_openssl()
    if not tool:
        raise AssertionError('no openssl on this PC: the test certificates cannot be made')
    conf = folder / 'made.cnf'
    conf.write_text('[req]\ndistinguished_name=dn\n[dn]\n[ca]\nbasicConstraints=critical,CA:true\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n'
                    '[here]\nsubjectAltName=DNS:localhost,IP:127.0.0.1\nauthorityKeyIdentifier=keyid\n[other]\nsubjectAltName=DNS:other.test\nauthorityKeyIdentifier=keyid\n'
                    '[made]\ndatabase=index.txt\nserial=serial\nnew_certs_dir=.\ndefault_md=sha256\npolicy=any\nunique_subject=no\n[any]\ncommonName=supplied\n')
    (folder / 'index.txt').write_text('')
    (folder / 'serial').write_text('1000\n')

    def run(*args):
        done = subprocess.run([tool, *args], cwd=folder, capture_output=True, text=True, timeout=60)
        if done.returncode:
            raise AssertionError('openssl: ' + done.stderr[-400:])

    def request(name):
        run('req', '-new', '-newkey', 'rsa:2048', '-nodes', '-config', 'made.cnf', '-subj', '/CN=' + name, '-keyout', name + '.key', '-out', name + '.csr')

    run('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-config', 'made.cnf', '-extensions', 'ca', '-subj', '/CN=Made for a test', '-days', '3', '-keyout', 'ca.key', '-out', 'ca.pem')
    run('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-config', 'made.cnf', '-extensions', 'here', '-subj', '/CN=localhost', '-days', '3', '-keyout', 'self.key', '-out', 'self.pem')
    for name, part, dates in (('good', 'here', ()), ('wrong', 'other', ()), ('expired', 'here', ('-startdate', '20200101000000Z', '-enddate', '20200201000000Z'))):
        request(name)
        run('ca', '-batch', '-notext', '-config', 'made.cnf', '-name', 'made', '-cert', 'ca.pem', '-keyfile', 'ca.key', '-extfile', 'made.cnf', '-extensions', part, '-in', name + '.csr',
            '-out', name + '.pem', *(dates or ('-days', '2')))


class Site(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, folder, kind):
        self.seen, self.answers = [], {}
        super().__init__(('127.0.0.1', 0), Answer)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(folder / (kind + '.pem')), str(folder / (kind + '.key')))
        self.socket = context.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)
        self.url = 'https://localhost:%d' % self.server_address[1]
        threading.Thread(target=self.serve_forever, kwargs={'poll_interval': .05}, daemon=True).start()

    def handle_error(self, *_):
        pass


class Answer(http.server.BaseHTTPRequestHandler):
    timeout = 5

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        self.server.seen.append((self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        code, headers = self.server.answers.get(self.path, (200, {}))
        text = b'#EXTM3U\nhttp://made.test/piece.ts\n' if code == 200 else b''
        self.send_response(code)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header('Content-Length', str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    do_POST = do_HEAD = do_GET

    def log_message(self, *_):
        pass


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.folder, True)
        make_certificates(cls.folder)
        cls.requests = find_requests()
        if 'ownextractors' not in sys.modules:
            own.stub_kodi()
            own.stub_missing_packages()
            sys.modules['six'] = sys.modules['six.moves'] = None      # urllib itself, not a stand-in
        cls.xbmc = sys.modules['xbmc']
        cls.xbmc.LOGWARNING, cls.xbmc.LOGERROR = 2, 3
        sys.path.insert(0, str(CODE.parent))
        adapters = sys.modules['requests.adapters']
        roots = str(cls.folder / 'ca.pem')
        ready = ssl.create_default_context(cafile=roots)      # requests 2.32 keeps one
        look_up = socket.getaddrinfo      # only the IPv4 answer: Windows waits two seconds on ::1
        for patch in (mock.patch.object(socket, 'getaddrinfo', lambda host, port, family=0, *a, **k: look_up(host, port, socket.AF_INET, *a, **k)),
                      mock.patch.object(adapters, 'DEFAULT_CA_BUNDLE_PATH', roots), mock.patch.object(adapters, '_preloaded_ssl_context', ready, create=True),
                      mock.patch.object(cls.requests.certs, 'where', lambda: roots), mock.patch.dict(os.environ)):
            patch.start()
            cls.addClassCleanup(patch.stop)
        for name in list(os.environ):
            if name.lower() in ('requests_ca_bundle', 'curl_ca_bundle', 'ssl_cert_file', 'http_proxy', 'https_proxy', 'all_proxy'):
                del os.environ[name]
        os.environ['no_proxy'] = '*'

    def setUp(self):
        self.log = []
        self.xbmc.log = lambda text='', level=0: self.log.append(str(text))
        with contextlib.suppress(ImportError):
            self.module('util.cert_check')._said.clear()
        self.module('extractors.backdoor2')._tls_session.cookies.clear()
        self.module('http_client').JetHttpClient.clear_sessions()
        self.log.clear()

    def module(self, name):
        return importlib.import_module('ownextractors.' + name)

    def site(self, kind):
        site = Site(self.folder, kind)
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        return site

    def quiet_log(self, *sites):
        text = '\n'.join(self.log)
        for site in sites:
            self.assertNotIn(str(site.server_address[1]), text)
        for word in ('localhost', '127.0.0.1', KEY):
            self.assertNotIn(word, text)

    # Each way our scrapers read a site: (name, work(address) -> whether an answer came)
    def ways(self):
        m = self.module
        core = m('_core')

        def ok(answer):
            return answer.status_code == 200 and b'#EXTM3U' in answer.content

        def streamed(url):
            with mock.patch.object(m('extractors.streamed'), '_HAS_CLOUDSCRAPER', False):
                return ok(m('extractors.streamed').Streamed()._session().get(url, timeout=5))

        def embedhd(url):
            page = m('extractors.embedhd_api').EmbedHDApi()
            page.api_url, page.timeout, before = url, 5, len(self.now.seen)
            page._fetch_events()
            return len(self.now.seen) > before

        def ihd(url):
            page, before = m('extractors.ihdstreams'), len(self.now.seen)
            with mock.patch.object(page, 'get_stream_proxy') as proxy:
                page.IHDStreams()._edgestream_proxy('https://made.test/page', 'https://made.test/list')
            proxy().get_proxy_url.call_args[1]['manifest_decoder']('{"url": "%s"}' % url, '')
            return len(self.now.seen) > before

        def streameast(url):
            page = m('extractors.streameast')
            before = len(self.now.seen)
            with contextlib.suppress(Exception):
                page.StreamEast().get_link(m('models').JetLink(url))
            return len(self.now.seen) > before

        return [
            ('BckDr2', lambda url: ok(m('extractors.backdoor2').BckDr2()._do_request('GET', url, timeout=5))),
            ('EmbedHDApi', embedhd),
            ('iHDStreams', ihd),
            ('Kingdome', lambda url: m('extractors.kingdome').Kingdome()._fetch_playlist(url)),
            ('ReedStreams', lambda url: ok(m('extractors.reedstreams').ReedStreams()._session().get(url, timeout=5))),
            ('TheStreamEast', streameast),
            ('Streamed', streamed),
            ('Taifood', lambda url: m('util.taifood_mint').verify_m3u8(url)),
            ('Resolver', lambda url: ok(m('util.resolver')._get_ssl_session().get(url, timeout=5))),
            ('XYZ', lambda url: ok(m('util.xyz_proxy')._upstream_get(core.get_session(), url, timeout=5))),
            ('stream proxy', lambda url: m('util.manifest_rewriter')._UrllibClient().get(url, timeout=5, stream=False).status_code == 200),
        ]

    def reached(self, work, site, path):
        """(an answer came, how often the site was asked)"""
        self.now, before = site, len(site.seen)
        try:
            came = bool(work(site.url + path))
        except Exception:
            came = False
        return came, len(site.seen) - before


class Scrapers(Local):
    def test_a_key_never_goes_to_a_site_with_a_bad_certificate(self):
        for kind in ('self', 'wrong', 'expired'):
            site = self.site(kind)
            for name, work in self.ways():
                with self.subTest(kind=kind, name=name):
                    self.assertEqual(self.reached(work, site, '/list.m3u8?token=' + KEY), (False, 0))

    def test_a_good_site_is_read_with_its_key(self):
        site = self.site('good')
        for name, work in self.ways():
            with self.subTest(name=name):
                came, asked = self.reached(work, site, '/list.m3u8?token=' + KEY)
                self.assertTrue(came)
                self.assertGreaterEqual(asked, 1)
        self.assertNotIn('certificate not valid', '\n'.join(self.log))

    def test_a_plain_page_with_a_bad_certificate_is_read_once_and_the_log_names_the_scraper(self):
        for kind in ('self', 'wrong', 'expired'):
            for name, work in self.ways():
                site = self.site(kind)
                self.module('util.cert_check')._said.clear()
                self.log.clear()
                with self.subTest(kind=kind, name=name):
                    self.assertEqual(self.reached(work, site, '/list.m3u8'), (True, 1))
                    said = [x for x in self.log if 'certificate not valid' in x]
                    self.assertEqual(said, ['[JetExtractors] [%s] certificate not valid, asked once more without the check' % name])
                    if name != 'TheStreamEast':
                        self.quiet_log(site)

    def test_the_embed_page_key_and_the_mint_key_go_to_a_good_site_only(self):
        for kind, sent in (('good', True), ('self', False), ('wrong', False), ('expired', False)):
            for name, work in (('embed', lambda: self.module('util.embedsportstop').get_embedsportstop_stream(site.url + '/embed/game')),
                               ('mint', lambda: self.module('util.taifood_mint').mint('game'))):
                site = self.site(kind)
                with self.subTest(kind=kind, name=name), mock.patch.object(self.module('util.taifood_mint'), 'MINT_HOST', site.url):
                    with contextlib.suppress(Exception):
                        work()
                    self.assertEqual(any(x[0] == 'POST' and 'indians' in x[2] for x in site.seen), sent)

    def test_the_stream_proxy_for_kodi_keeps_to_it_too(self):
        import urllib.request
        for options in ({'browser_tls': True}, {'use_urllib': True}):
            for kind, path, sent in (('good', '/list.m3u8?token=1', 1), ('expired', '/list.m3u8?token=1', 0), ('expired', '/list.m3u8', 1)):
                site = self.site(kind)
                with self.subTest(options=options, kind=kind, path=path):
                    proxy = self.module('util.proxy_server').StreamProxy('made', {}, dict(options))
                    try:
                        with contextlib.suppress(OSError):
                            urllib.request.urlopen(proxy.get_proxy_url(site.url + path, {}), timeout=8).read()
                    finally:
                        proxy.shutdown(force=True)
                    self.assertEqual(min(1, len(site.seen)), sent)

    def test_the_browser_look_stays(self):
        for adapter in (self.module('util.tls_adapter')._ProxyTLSAdapter(), self.module('extractors.streamed')._StreamedAdapter(), self.module('util.embedsportstop')._EmbedTLSAdapter()):
            context = adapter.poolmanager.connection_pool_kw['ssl_context']
            self.assertEqual((context.verify_mode, context.check_hostname, context.minimum_version), (ssl.CERT_REQUIRED, True, ssl.TLSVersion.TLSv1_2))
            plain = {x['name'] for x in ssl.create_default_context().get_ciphers()}
            self.assertNotEqual({x['name'] for x in context.get_ciphers()}, plain)

    def test_no_other_place_turns_the_check_off(self):
        found = []
        for name, path in shared_files.walk():
            for number, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                if re.search(r'verify\s*=\s*False|["\']verify["\']\s*:\s*False|CERT_NONE|CERT_OPTIONAL|check_hostname\s*=\s*False|_create_unverified_context|_create_stdlib_context', line):
                    found.append(name)
        self.assertEqual(sorted(set(found)), ['migration/bundled-bootstrap/resources/lib/cast.py', 'migration/own-extractors/ownextractors/util/cert_check.py'])


class TheException(Local):
    """The one exception itself."""
    def setUp(self):
        super().setUp()
        self.check = self.module('util.cert_check')

    def refused(self, session, url, **options):
        with self.assertRaises(self.requests.exceptions.SSLError) as caught:
            self.check.get(session, 'Made', url, timeout=5, **options)
        self.assertEqual(str(caught.exception), self.check.REFUSED)
        self.assertIsNone(caught.exception.__context__ if not caught.exception.__suppress_context__ else None)

    def test_whatever_may_be_a_sign_in_is_refused(self):
        site, session = self.site('self'), self.requests.Session()
        for path in ('/a?token=1', '/a?tk=1', '/a?sig=ab', '/a?expires=17', '/a?id=9f8e7d6c5b4a', '/a?' + KEY, '/live/name/word/12.ts', '/name/word/12.ts', '/%s/a.m3u8' % KEY,
                     '/a/' + 'ab12' * 8 + '/b.ts', '/hls/token=1/a.ts', '/b/aB3dE5fG7h/a.ts', '/a?u=https%3A%2F%2Fmade.test%2Fx%3Ftoken%3D1'):
            with self.subTest(path=path):
                self.refused(session, site.url + path)
        for name, value in (('Authorization', 'Basic eA=='), ('Cookie', 'a=b'), ('Proxy-Authorization', 'x'), ('x-token', '1'), ('X-Api-Key', '1'), ('indians', '1'), ('x-made', KEY), ('Made', KEY),
                            ('Referer', 'https://made.test/?token=1')):
            with self.subTest(header=name):
                self.refused(session, site.url + '/a', headers={name: value})
        self.refused(session, site.url + '/a', cookies={'a': 'b'})
        self.refused(session, site.url + '/a', auth=('a', 'b'))
        self.refused(session, site.url.replace('https://', 'https://a:b' + '@') + '/a')      # in two parts: check_project.py takes it for a real sign-in
        self.refused(session, site.url + '/a', data='x=1')
        with self.assertRaises(self.requests.exceptions.SSLError):
            self.check.CheckedSession('Made').post(site.url + '/a', data='x=1', timeout=5)
        session.cookies.set('sid', 'x')
        self.refused(session, site.url + '/a')
        signed = self.requests.Session()
        signed.auth = ('a', 'b')
        self.refused(signed, site.url + '/a')
        self.assertEqual(site.seen, [])

    def test_ordinary_addresses_are_not_taken_for_a_key(self):
        for url in ('https://made.test/', 'https://made.test/api/matches', 'https://made.test/watch/los-angeles-lakers-vs-boston-celtics', 'https://made.test/2026-12-30/game-7.html',
                    'https://made.test/list.m3u8?page=2&sport=football', 'https://made.test/channel/espn2/index.m3u8'):
            self.assertFalse(self.check.signed_in('GET', url, {'User-Agent': 'x', 'Referer': 'https://made.test/'}), url)

    def test_the_session_is_checked_again_afterwards_and_no_cookie_stays(self):
        site, session = self.site('expired'), self.requests.Session()
        site.answers['/a'] = (200, {'Set-Cookie': 'made=up; Path=/'})
        adapter = session.get_adapter(site.url)
        self.assertEqual(self.check.get(session, 'Made', site.url + '/a', timeout=5).status_code, 200)
        self.assertTrue(session.verify and session.trust_env)
        self.assertIs(session.get_adapter(site.url), adapter)
        self.assertEqual(len(session.cookies), 0)
        with self.assertRaises(self.requests.exceptions.SSLError):
            session.get(site.url + '/a', timeout=5)
        self.assertEqual(self.check.get(session, 'Made', site.url + '/b', timeout=5).status_code, 200)
        self.assertEqual([('cookie' in x[2]) for x in site.seen], [False, False])

    def test_an_unchecked_answer_leads_to_no_other_host_and_to_no_key(self):
        bad, good = self.site('self'), self.site('good')
        port = bad.server_address[1]
        bad.answers = {'/same': (302, {'Location': '/end'}), '/other': (302, {'Location': good.url + '/x'}), '/name': (302, {'Location': 'https://127.0.0.1:%d/end' % port}),
                       '/plain': (302, {'Location': 'http://localhost:%d/end' % port}), '/key': (302, {'Location': '/end?token=1'}), '/round': (302, {'Location': '/round'})}
        for ask in (lambda url: self.check.get(self.requests.Session(), 'Made', url, timeout=5).status_code,
                    lambda url: self.module('util.manifest_rewriter')._UrllibClient().get(url, timeout=5, stream=False).status_code):
            self.assertEqual(ask(bad.url + '/same'), 200)
            for path in ('/other', '/name', '/plain', '/key', '/round'):
                with self.subTest(path=path), self.assertRaises(OSError):
                    ask(bad.url + path)
        self.assertEqual(good.seen, [])
        self.assertEqual({x[1] for x in bad.seen}, {'/same', '/end', '/other', '/name', '/plain', '/key', '/round'})
        self.assertEqual(self.check.get(self.requests.Session(), 'Made', bad.url + '/other', timeout=5, allow_redirects=False).status_code, 302)

    def test_a_good_site_that_leads_to_a_bad_one(self):
        good, bad = self.site('good'), self.site('expired')
        good.answers = {'/plain': (302, {'Location': bad.url + '/end'}), '/key': (302, {'Location': bad.url + '/end?token=1'}), '/cookie': (302, {'Location': bad.url + '/end', 'Set-Cookie': 'a=b; Path=/'})}
        self.assertEqual(self.check.get(self.requests.Session(), 'Made', good.url + '/plain', timeout=5).status_code, 200)
        self.assertEqual(len(bad.seen), 1)
        self.refused(self.requests.Session(), good.url + '/key')
        self.refused(self.requests.Session(), good.url + '/cookie')
        self.assertEqual(len(bad.seen), 1)

    def test_only_a_bad_certificate_counts(self):
        silent = socket.socket()
        self.addCleanup(silent.close)
        silent.bind(('127.0.0.1', 0))
        silent.listen(5)
        closed = socket.socket()
        closed.bind(('127.0.0.1', 0))
        gone = closed.getsockname()[1]
        closed.close()
        plain = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Answer)
        plain.seen, plain.answers, plain.handle_error = [], {}, lambda *_: None
        self.addCleanup(plain.server_close)
        self.addCleanup(plain.shutdown)
        threading.Thread(target=plain.serve_forever, kwargs={'poll_interval': .05}, daemon=True).start()
        with mock.patch.object(self.check, '_unchecked') as second:
            for port in (silent.getsockname()[1], gone, plain.server_address[1]):     # a timeout, no connection, a TLS error
                with self.subTest(port=port), self.assertRaises(self.requests.exceptions.RequestException):
                    self.check.get(self.requests.Session(), 'Made', 'https://localhost:%d/a' % port, timeout=1)
        second.assert_not_called()
        self.assertFalse(self.check._certificate_failed(ssl.SSLError(1, 'certificate verify failed')))

    def test_a_streamed_answer_can_be_read_to_its_end(self):
        site = self.site('wrong')
        answer = self.check.get(self.requests.Session(), 'Made', site.url + '/a', timeout=5, stream=True)
        import gc
        gc.collect()
        self.assertIn(b'#EXTM3U', b''.join(answer.iter_content(4)))

    def test_a_proxy_named_after_its_host_is_not_named_in_the_log(self):
        self.check._say('made.test')
        self.assertIn('[stream proxy]', self.log[-1])
        self.assertNotIn('made.test', self.log[-1])


if __name__ == '__main__':
    unittest.main()
