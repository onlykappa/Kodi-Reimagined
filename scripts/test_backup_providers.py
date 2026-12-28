"""The backup add-ons on Settings > Providers: off means never asked (every path), and a Check only searches, behind the P2P / VPN gate. Stand-ins only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import backup_providers as bp      # noqa: E402
import provider_fallback as f      # noqa: E402
import torrent_gate                # noqa: E402

REQ = {'media_type': 'movie', 'title': 'Heat', 'year': 1995, 'tmdb': '949', 'profile': {}}
SRC = {'name': 'Heat.1995.1080p.WEB.mkv', 'quality': '1080p', 'url': 'https://fixture.invalid/m.mkv', 'size': 1, 'seeders': 3}


class Transport:
    def __init__(self, profile, answers=None):
        self.profile, self.answers, self.searched, self.resolved = profile, answers or {}, [], []

    def available(self, provider):
        return True

    def search(self, provider, request, deadline, cancel):
        self.searched.append(provider)
        answer = self.answers.get(provider, [])
        if isinstance(answer, Exception):
            raise answer
        return answer

    def resolve(self, provider, candidate, request, deadline, cancel):
        self.resolved.append(provider)
        return 'https://fixture.invalid/r.mkv'


class Base(unittest.TestCase):
    def setUp(self):
        # Historical queue/helper behavior uses stand-in retired providers only.
        patch = mock.patch.object(bp, 'KEYS', f.PROVIDERS)
        patch.start()
        self.addCleanup(patch.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = temp.name
        gate = mock.patch.object(torrent_gate, 'may_search', lambda: True)
        gate.start()
        self.addCleanup(gate.stop)


class Off(Base):
    def test_the_list_is_the_chain(self):
        self.assertEqual(bp.KEYS, f.PROVIDERS)

    def test_a_search_never_asks_an_add_on_that_is_off(self):
        bp.set_off(self.profile, 'otaku', True)
        bp.set_off(self.profile, 'prism', True)
        transport = Transport(self.profile)
        f.search(REQ, transport=transport)
        self.assertEqual(transport.searched, ['pov'])      # otaku is for anime episodes

    def test_an_old_result_of_an_add_on_now_off_is_not_resolved(self):
        candidate = f.verified([SRC], REQ, 'pov')[0]
        bp.set_off(self.profile, 'pov', True)
        transport = Transport(self.profile)
        with self.assertRaises(ValueError):
            f.resolve(candidate, REQ, transport=transport)
        self.assertEqual(transport.resolved, [])

    def test_the_worker_is_not_even_started(self):
        bp.set_off(self.profile, 'otaku', True)
        launched = []
        transport = object.__new__(f.KodiTransport)
        transport.profile, transport.launch, transport.clock = self.profile, launched.append, lambda: 0
        transport.root = Path(self.profile) / 'jobs'
        for operation in ('search', 'resolve'):
            with self.assertRaises(ValueError):
                transport.call('otaku', operation, REQ, None, 10, None)
        self.assertEqual((launched, transport.root.exists()), ([], False))

    def test_a_damaged_file_counts_as_all_off_and_one_switch_keeps_the_rest_off(self):
        Path(bp.path(self.profile)).parent.mkdir(parents=True)
        Path(bp.path(self.profile)).write_text('{damaged', encoding='utf-8')
        self.assertEqual(bp.off_keys(self.profile), set(bp.KEYS))
        bp.set_off(self.profile, 'pov', False)
        self.assertEqual(bp.off_keys(self.profile), set(bp.KEYS) - {'pov'})


class Check(Base):
    def test_working_and_nothing_and_it_never_resolves(self):
        transport = Transport(self.profile, {'pov': [SRC]})
        why, record = bp.check(self.profile, 'pov', transport=transport)
        self.assertEqual((why, record['state'], record['found'], record['sample']), ('', 'working', 1, 'movie'))
        self.assertEqual(bp.check(self.profile, 'prism', transport=transport)[1]['state'], 'broken')
        self.assertEqual((transport.searched, transport.resolved), (['pov', 'prism'], []))
        self.assertEqual([r['state'] for r in bp.rows(self.profile)], ['working', 'unchecked', 'broken'])

    def test_nothing_is_sent_when_the_gate_is_closed_or_it_is_off(self):
        transport = Transport(self.profile)
        with mock.patch.object(torrent_gate, 'may_search', lambda: False):
            why, record = bp.check(self.profile, 'pov', transport=transport)
        self.assertEqual((why, record, transport.searched), ('Nothing has been sent.', {}, []))
        bp.set_off(self.profile, 'pov', True)
        self.assertTrue(bp.check(self.profile, 'pov', transport=transport)[0])
        self.assertTrue(bp.repair(self.profile, 'pov', transport=transport)[0])
        self.assertEqual(transport.searched, [])

    def test_a_wait_is_kept_by_check_and_repair(self):
        error = ConnectionError('x')
        error.code, error.headers = 429, {'Retry-After': '600'}
        transport = Transport(self.profile, {'pov': error})
        record = bp.check(self.profile, 'pov', transport=transport)[1]
        self.assertEqual(record['state'], 'blocked')
        bp.check(self.profile, 'pov', transport=transport)
        bp.repair(self.profile, 'pov', transport=transport)
        self.assertEqual(transport.searched, ['pov'])


if __name__ == '__main__':
    unittest.main()
