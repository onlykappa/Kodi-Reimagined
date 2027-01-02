"""Version 1.4: the on/off switch and the saved check of the free hosted providers (board settings-23). One test per path: off means no request."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import archive_sources        # noqa: E402
import free_http              # noqa: E402
import hosted_providers as hp  # noqa: E402
import hosted_sources as hs   # noqa: E402
import own_pipeline           # noqa: E402
import stremio_source         # noqa: E402

REQUEST = own_pipeline.request_from_params(dict(hp.SAMPLE))


class Web:
    """Records every address asked; answers nothing useful."""
    def __init__(self, status=404):
        self.asked, self.status = [], status

    def __call__(self, url, headers=None, byte_range=None, timeout=None):
        self.asked.append(url)
        return {'status': self.status, 'headers': {}, 'body': '', 'final': url, 'error': ''}

    def to(self, word):
        from urllib.parse import urlsplit
        return [u for u in self.asked if word in (urlsplit(u).hostname or '')]


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name
        hs.forget_memory()
        hs._rest.clear()
        stremio_source._rest.clear()
        stremio_source._budgets.clear()
        for target, name, value in ((free_http, 'literal_sign_in', lambda profile=None: 'signed_out'), (free_http, 'p2p_state', lambda profile=None: 'off'),
                                    (free_http, 'debrid_state', lambda profile=None, has_debrid=None: 'signed_out'),
                                    (hs, 'site_base', lambda fetch, force=False: 'https://4khdhub.test'), (hs, 'public', lambda url: True),
                                    (free_http, 'data_folder', lambda profile=None: self.folder if profile is None else str(profile))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def off(self, *keys):
        for key in keys:
            hp.set_off(self.folder, key, True)


class Paths(Base):
    def scan(self, web):
        return hs.scan(REQUEST, fetch=web, profile=self.folder, has_debrid=False)

    def test_all_on_asks_each(self):
        web = Web()
        self.scan(web)
        self.assertTrue(web.to('4khdhub') and web.to('archive.org') and web.to('sooti.click'))

    def test_each_switch_stops_its_own_requests_in_a_search(self):
        for key, word in (('4khdhub', '4khdhub'), ('archive', 'archive.org'), ('sootio', 'sooti.click'), ('111477', '111477')):
            hp.save(self.folder, {key: {'off': True}})
            hs._rest.clear()
            stremio_source._rest.clear()
            web = Web()
            self.scan(web)
            self.assertEqual(web.to(word), [], key)

    def test_the_archive_entry_point_itself_asks_nothing_when_off(self):
        self.off('archive')
        web = Web()
        self.assertIsNone(archive_sources.scan(REQUEST, fetch=web, gate=True, profile=self.folder))
        self.assertEqual(web.asked, [])

    def test_the_add_on_server_entry_point_itself_asks_nothing_when_off(self):
        self.off('sootio', '111477')
        web = Web()
        self.assertEqual(stremio_source.scan(REQUEST, fetch=web, profile=self.folder), [])
        self.assertEqual(web.asked, [])

    def test_all_off_starts_no_scan_first_or_after_debrid(self):
        self.off(*hp.KEYS)
        web = Web()
        self.assertIsNone(hs.start(REQUEST, fetch=web, profile=self.folder, has_debrid=False))
        self.assertIsNone(hs.start(REQUEST, fetch=web, profile=self.folder, after_debrid=True))
        self.assertEqual(web.asked, [])

    def test_an_unreadable_switch_file_asks_nobody(self):
        Path(hp.path(self.folder)).write_text('{broken', encoding='utf-8')
        self.assertEqual(hp.off_keys(self.folder), set(hp.KEYS))

    def test_a_changed_switch_voids_a_remembered_nothing(self):
        hs.note_none(REQUEST, 'who')
        self.assertTrue(hs.recently_none(REQUEST, 'who'))
        hp.set_off(self.folder, 'sootio', True)
        self.assertFalse(hs.recently_none(REQUEST, 'who'))


class Unreadable(Base):
    def test_switching_one_on_after_a_damaged_file_keeps_the_others_off(self):
        with open(hp.path(self.folder), 'w', encoding='utf-8') as handle:
            handle.write('{damaged')
        self.assertTrue(hp.all_off(self.folder))
        hp.set_off(self.folder, 'archive', False)
        self.assertEqual(hp.off_keys(self.folder), set(hp.KEYS) - {'archive'})


class Checks(Base):
    def test_the_archive_is_asked_for_public_domain_films_and_the_others_for_what_people_watch(self):
        self.assertEqual([t['title'] for t in hp.titles_of('archive')], ['Night of the Living Dead', 'His Girl Friday', 'Charade'])
        for key in ('4khdhub', 'sootio', '111477'):
            self.assertEqual([(t['title'], t['type']) for t in hp.titles_of(key)], [('Dune', 'movie'), ('Stranger Things', 'episode'), ('Oppenheimer', 'movie')])

    def test_a_check_asks_only_that_provider_about_a_public_domain_film(self):
        web = Web()
        why, record = hp.check(self.folder, 'archive', fetch=web, now=1000)
        self.assertEqual((why, record['title'], record['found'], record['tried']), ('', 'Charade', 0, 3))      # three films before it is written off
        self.assertTrue(web.to('archive.org'))
        from urllib.parse import unquote
        alternate = [unquote(u) for u in web.to('sooti.click')]
        self.assertTrue(alternate)
        self.assertTrue(all('"httpInternetArchive":true' in u and '"http111477":false' in u for u in alternate))

    def test_three_tries_only_while_it_answers_and_has_nothing(self):
        def run(answers, **more):
            films = []
            def ask(key, request, profile, fetch, clock, notes, seconds=0, cancel=None):
                films.append(request['title'])
                return answers[len(films) - 1]
            real, hp._ask = hp._ask, ask
            try:
                why, record = hp.check(self.folder, 'archive', fetch=Web(), now=1000 + 100000 * len(self.folder), **more)
            finally:
                hp._ask = real
            hp.save(self.folder, {})
            return len(films), record
        nothing, works = (0, 'broken', 0), (1, 'working', 0)
        tries, record = run([works])
        self.assertEqual((tries, record['state'], record['title']), (1, 'working', 'Night of the Living Dead'))
        tries, record = run([nothing, works])
        self.assertEqual((tries, record['state'], record['title']), (2, 'working', 'His Girl Friday'))
        self.assertEqual(run([nothing] * 3)[0], 3)
        for answer in ((0, 'resting', 60), (0, 'failed', 0)):
            self.assertEqual(run([answer])[0], 1)
        tries, record = run([nothing] * 3, stop=lambda: True)
        self.assertEqual((tries, record), (0, {}))
        ticks = iter(range(0, 1000, hp.CHECK_SECONDS))
        tries, record = run([nothing] * 3, clock=lambda: next(ticks))
        self.assertEqual((tries, record['state'], record['kind']), (1, 'failed', 'time-limit'))

    def test_off_is_not_checked_and_not_repaired(self):
        self.off('archive')
        web = Web()
        for call in (hp.check, hp.repair):
            why, record = call(self.folder, 'archive', fetch=web)
            self.assertIn('off', why)
        self.assertEqual(web.asked, [])
        self.assertEqual(hp.off_keys(self.folder), {'archive'})

    def test_the_services_keep_their_sign_in_and_p2p_rules(self):
        web = Web()
        with mock.patch.object(free_http, 'literal_sign_in', lambda profile=None: 'signed_in'):
            for key in ('sootio', '111477'):
                self.assertIn('only when no debrid', hp.check(self.folder, key, fetch=web)[0])
        with mock.patch.object(free_http, 'p2p_state', lambda profile=None: 'on'):
            self.assertEqual(hp.not_asked_because('sootio', self.folder), '')      # Sir, 2026-12-30: all HTTP sources, also with P2P on
            self.assertEqual(hp.not_asked_because('111477', self.folder), '')
        with mock.patch.object(free_http, 'p2p_state', lambda profile=None: 'unknown'):
            for key in hp.KEYS:
                self.assertTrue(hp.check(self.folder, key, fetch=web)[0])
        self.assertEqual(web.asked, [])

    def test_a_refusal_is_said_and_a_wait_is_kept_through_repair(self):
        web = Web(403)
        self.assertEqual(hp.check(self.folder, 'archive', fetch=web)[1]['state'], 'blocked')
        hp.save(self.folder, {'4khdhub': {'at': 1000, 'state': 'resting', 'until': 1900}})
        web = Web()
        why, record = hp.repair(self.folder, '4khdhub', fetch=web, now=1100)
        self.assertEqual((record['state'], web.asked), ('resting', []))
        hp.repair(self.folder, '4khdhub', fetch=web, now=2000)
        self.assertTrue(web.asked)

    def run_4khdhub(self, refusing):
        """A check of 4KHDHub in which `refusing` requests answer 403: the site's title page, or a file's host."""
        asked = []

        def web(url, headers=None, byte_range=None, timeout=None):
            asked.append(url)
            status = 403 if refusing == ('file' if byte_range else 'page') else 200
            return {'status': status, 'headers': {}, 'body': 'x' * hs.SMALL_PAGE, 'final': url, 'error': ''}

        def read(base, want, fetch, cancel, deadline, clock, say):
            if hs._get(fetch, base + '/film/', cancel, deadline, clock)['status'] != 200:
                raise hs.Moved()      # a plain refusal, with no bot-check page
            fetch('https://files.test/f', headers={'Referer': base}, byte_range='bytes=0-0')
            return None
        with mock.patch.object(hs, '_read_site', read):
            record = hp.check(self.folder, '4khdhub', fetch=web, now=1000)[1]
        return record, asked

    def test_a_file_host_that_refuses_is_not_the_site_refusing(self):
        record, asked = self.run_4khdhub('file')
        self.assertEqual((record['state'], record['verdict'], record['tried']), ('broken', 'no-match', 1))
        self.assertEqual((record['evidence']['step'], record['evidence']['http'], len(asked)), ('file-host', 403, 3))

    def test_the_sites_own_refusal_stays_a_refusal_with_a_wait(self):
        record, asked = self.run_4khdhub('page')
        self.assertEqual((record['state'], record['verdict']), ('blocked', 'refuses'))
        self.assertEqual((record['evidence']['step'], len(asked)), ('title', 2))

    def test_rows_say_only_what_is_known(self):
        rows = hp.rows(self.folder)
        self.assertEqual([r['key'] for r in rows], list(hp.KEYS))
        self.assertEqual({r['state'] for r in rows}, {'unchecked'})


if __name__ == '__main__':
    unittest.main()
