"""Repair system part 5 (1.4): reader rules from a signed file. Data only, checked at every load, tested on the site before use."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, os, random, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import independent_sites
import own_sources
import reader_rules as rr
import reader_rules_test as page_test
import sign_reader_rules as signer


def _prime(bits, rng):
    small = [p for p in range(3, 2000, 2) if all(p % d for d in range(3, int(p ** .5) + 1, 2))]
    while True:
        n = rng.getrandbits(bits) | (3 << (bits - 2)) | 1
        if any(n % p == 0 for p in small) or (n - 1) % 65537 == 0:
            continue
        d, s = n - 1, 0
        while not d & 1:
            d, s = d >> 1, s + 1
        for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            x = pow(a, d, n)
            if x not in (1, n - 1):
                for _ in range(s - 1):
                    x = x * x % n
                    if x == n - 1:
                        break
                else:
                    break
        else:
            return n


def _modinv(a, m):
    x0, x1, b = 0, 1, m
    while a:
        q, b, a = b // a, a, b % a
        x0, x1 = x1, x0 - q * x1
    return x0 % m


_rng = random.Random(14)          # a throwaway key for tests only, made on the spot
_p, _q = _prime(1024, _rng), _prime(1024, _rng)
N, D = _p * _q, _modinv(65537, (_p - 1) * (_q - 1))
KEY = '%x' % N


def sign(data):
    size = (N.bit_length() + 7) // 8
    return pow(int.from_bytes(rr.signed_block(data, size), 'big'), D, N).to_bytes(size, 'big')


def rules(version, readers):
    data = json.dumps({'format': 1, 'version': version, 'readers': readers}).encode()
    return data, sign(data)


NEW_ROW = r'<a href="/x/([0-9A-Fa-f]{40})/[^"]*">(.*?)</a>'
BASE = independent_sites.TorrentDownload.RULES


class On(follow.Folders):
    def setUp(self):
        super().setUp()
        for name, value in (('PUBLIC_KEY', KEY), ('URL', 'https://rules.example/reader-rules.json'), ('folder_now', lambda: self.data)):
            patch = mock.patch.object(rr, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        rr._cache.clear()

    def take(self, version, readers, verdict=True):
        offered = rr.offer(self.data, *rules(version, readers))
        rr.judge(self.data, lambda reader, entry: verdict)
        return offered

    def link(self):
        rr._cache.clear()
        return independent_sites.TorrentDownload().rules()['link']


class File(On):
    def test_a_newer_build_wins_over_an_older_file(self):
        data, signature = rules(3, {'p2p:torrentdownload': {'link': NEW_ROW}})
        self.assertTrue(rr.offer(self.data, data, signature))
        kept = rr.state(self.data)
        kept['use'] = dict(kept['pending'])
        rr.save(self.data, kept)
        self.assertEqual(rr.rules_for('p2p:torrentdownload', BASE, self.data)['link'], NEW_ROW)
        with mock.patch.object(rr, 'BUILT_IN', 3):
            self.assertEqual(rr.rules_for('p2p:torrentdownload', BASE, self.data)['link'], BASE['link'])
            self.assertFalse(rr.offer(self.data, *rules(3, {'p2p:torrentdownload': {'link': NEW_ROW}})))

    def test_only_a_right_signature_is_taken(self):
        data, sig = rules(1, {'p2p:torrentdownload': {'link': NEW_ROW}})
        self.assertTrue(rr.verify(data, sig))
        for bad_data, bad_sig in ((data + b' ', sig), (data, sig[:-1]), (data, b'\x00' * len(sig)), (data, (N + 1).to_bytes(len(sig), 'big')), (data, b'')):
            self.assertFalse(rr.verify(bad_data, bad_sig))
            self.assertFalse(rr.offer(self.data, bad_data, bad_sig))
        self.assertFalse(rr.verify(data, sig, key='ff' * 64))           # too short a key
        for text in (b'{"format":1,"version":1,"readers":{},"version":2}', b'{"format":2,"version":1,"readers":{}}', b'{"format":1,"version":true,"readers":{}}', b'[', b'\xff'):
            self.assertFalse(rr.offer(self.data, text, sign(text)), text)
        big = b'{"format":1,"version":1,"readers":{},"pad":"' + b'x' * rr.MAX_BYTES + b'"}'
        self.assertFalse(rr.offer(self.data, big, sign(big)))

    def test_tested_rules_are_used_and_the_file_is_checked_at_every_load(self):
        self.assertEqual(self.link(), BASE['link'])
        self.assertTrue(self.take(3, {'p2p:torrentdownload': {'link': NEW_ROW}}))
        self.assertEqual(self.link(), NEW_ROW)
        rows = independent_sites.TorrentDownload().parse('<p class="tt-name"></p><tr><a href="/x/%s/n">Heat 1995</a></tr>' % ('a' * 40), None)
        self.assertEqual([r['torrent_hash'] for r in rows], ['a' * 40])
        with open(rr._files(self.data, 3)[0], 'ab') as handle:
            handle.write(b' ')
        self.assertEqual(self.link(), BASE['link'])

    def test_older_and_the_same_version_are_ignored_also_after_a_failed_one(self):
        self.take(5, {'p2p:torrentdownload': {'link': NEW_ROW}}, verdict=False)
        self.assertEqual((self.link(), rr.state(self.data)['seen']), (BASE['link'], 5))
        for version in (4, 5):
            self.assertFalse(self.take(version, {'p2p:torrentdownload': {'link': NEW_ROW}}))

    def test_a_failed_reader_keeps_the_last_working_rules_and_an_empty_file_takes_all_back(self):
        self.take(1, {'p2p:torrentdownload': {'link': NEW_ROW}})
        self.take(2, {'p2p:torrentdownload': {'link': NEW_ROW.replace('/x/', '/y/')}}, verdict=False)
        self.assertEqual(self.link(), NEW_ROW)
        self.take(3, {})
        self.assertEqual(self.link(), BASE['link'])
        self.assertEqual([n for n in os.listdir(self.data) if n.startswith('reader-rules-')], [])

    def test_not_judged_waits_and_a_test_that_hung_is_skipped_for_good(self):
        entry = {'p2p:torrentdownload': {'link': NEW_ROW}}
        self.take(1, entry, verdict=None)
        self.assertEqual((self.link(), rr.state(self.data)['pending']), (BASE['link'], {'p2p:torrentdownload': 1}))
        kept = rr.state(self.data)
        kept['trying'] = [1, 'p2p:torrentdownload']              # as a hung test would leave it
        rr.save(self.data, kept)
        rr.recover(self.data)
        rr.judge(self.data, lambda *a: self.fail('tried again'))
        self.assertEqual((self.link(), rr.state(self.data)['bad']), (BASE['link'], [[1, 'p2p:torrentdownload']]))

    def test_what_an_entry_may_not_say(self):
        known = rr.defaults()
        good = 'p2p:torrentdownload'
        self.assertTrue(rr.entry_ok(good, {'path': '/s/{q}', 'mark': 'tt-name-2', 'link': NEW_ROW}, known))
        for entry in ({'host': 'https://evil.example'}, {'path': '//evil.example/{q}'}, {'path': '/s'}, {'path': '/{q}/{q}'}, {'path': '/@x/{q}'}, {'path': '/a b{q}'},
                      {'path': 'https://e/{q}'}, {'path': '/x#{q}'}, {'mark': 'ab'}, {'link': 'no groups'}, {'link': '('}, {'link': r'(a+)+(b)'},
                      {'link': r'<a (\w+\s?)*>(x)'}, {'link': r'((?:a|b+){2,50})(c)'}, {'link': 'x' * 600}, {'link': 5}, {}):
            self.assertFalse(rr.entry_ok(good, entry, known), entry)
        for reader in ('p2p:nowhere', 'p2p:apibay', 'sports:zz'):
            self.assertFalse(rr.entry_ok(reader, {'link': NEW_ROW}, known), reader)
        for reader, built_in in known.items():
            self.assertTrue(rr.entry_ok(reader, built_in, known), reader)      # also Bitsearch's own repeat inside a repeat

    def test_q_is_replaced_never_formatted(self):
        self.take(1, {'p2p:torrentdownload': {'path': '/{q.__class__}/{q}'}})
        self.assertEqual(self.link(), BASE['link'])
        url = independent_sites.TorrentDownload()._url('heat')
        self.assertNotIn('class', url)

    def test_off_until_there_is_a_key_and_an_address(self):
        self.take(1, {'p2p:torrentdownload': {'link': NEW_ROW}})
        with mock.patch.object(rr, 'PUBLIC_KEY', ''):
            self.assertEqual(self.link(), BASE['link'])
            self.assertFalse(rr.refresh(self.data, fetch=lambda url: self.fail('fetched')))
        with mock.patch.object(rr, 'URL', ''):
            rr.tick(self.data, self.root)
            self.assertFalse(rr.refresh(self.data, fetch=lambda url: self.fail('fetched')))
        self.assertEqual(rr.__dict__['_trial'], {})

    def test_as_shipped_it_is_off(self):
        with open(rr.__file__, encoding='utf-8') as handle:
            text = handle.read()
        self.assertIn("\nPUBLIC_KEY = ''", text)
        self.assertIn("\nURL = ''", text)

    def test_once_a_day(self):
        data, sig = rules(1, {})
        asked = []

        def fetch(url):
            asked.append(url)
            return sig if url.endswith('.sig') else data
        self.assertTrue(rr.refresh(self.data, now=10 ** 9, fetch=fetch))
        self.assertFalse(rr.refresh(self.data, now=10 ** 9 + 3600, fetch=fetch))
        self.assertEqual(len(asked), 2)
        with self.assertRaises(ValueError):
            rr.download('http://rules.example/x')


class Page(On):
    ROW = '<p class="tt-name"></p>' + '<tr><a href="/%s/%s/n">Heat 1995 1080p</a></tr>'

    def judged(self, text):
        with mock.patch.object(independent_sites.TorrentDownload, 'applies', lambda self, r: True), mock.patch('torrent_gate.may_search', return_value=True):
            def fetch(url, seconds):
                if isinstance(text, Exception):
                    raise text
                return text
            return page_test.p2p('p2p:torrentdownload', {'link': NEW_ROW}, self.root, fetch=fetch)

    def test_new_rules_are_taken_only_on_a_page_they_read(self):
        row = '<tr><a href="%s' + 'a' * 40 + '/n">Heat</a></tr>'
        head = '<p class="tt-name"></p>'
        self.assertIs(self.judged(head + row % '/x/'), True)             # the site changed: only the new rules read it
        self.assertIs(self.judged(head + row % '/'), False)              # the present rules read it, the new ones do not
        self.assertIsNone(self.judged(head))                             # nothing to read either way
        self.assertIsNone(self.judged(OSError('down')))
        self.assertEqual(rr._trial, {})

    def test_the_counts(self):
        self.assertEqual([page_test.verdict(*c) for c in ((3, 3), (3, 0), (2, 3), (0, 3), (0, 0))], [True, True, False, False, None])


class Addresses(On):
    def test_a_rule_never_sends_a_reader_somewhere_else(self):
        page = '<a class="gm" data-ts="1800000000" x="@127.0.0.1/a"><span class="tm"><b>A</b></span><span class="tm"><b>B</b></span></a>'
        with mock.patch.object(rr, 'rules_for', return_value=dict(own_sources.StreamsEast.RULES, link=r'x="([^"]+)"')), \
                mock.patch.object(own_sources, 'base_of', return_value='https://streamseast.fans'):
            self.assertEqual(own_sources.StreamsEast().events(lambda url, headers=None: (url, page), ['nba']), [])


class Signing(unittest.TestCase):
    def test_a_slow_pattern_is_not_signed(self):
        self.assertFalse(signer.quick(r'(a|a)*(b)', ['a' * 40], seconds=2))
        self.assertTrue(signer.quick(NEW_ROW, signer.NASTY))
        data = rules(1, {'p2p:torrentdownload': {'link': r'(a+)+(b)'}})[0]
        self.assertEqual(signer.refusals(data), ['p2p:torrentdownload: the app would refuse this entry'])
        data = rules(1, {'p2p:torrentdownload': {'link': r'(a|a)*(b)'}})[0]
        self.assertEqual(signer.refusals(data, seconds=2), ['p2p:torrentdownload: link is too slow'])


    def test_wide_repeats_in_a_repeat_or_side_by_side_are_refused_and_built_ins_are_not(self):
        import sre_parse
        for slow in (r'<tr (?:\w+\s?){1,10}>(x)', r'<td \w*\w*\w*\w*\w*>(x)'):
            self.assertTrue(rr._nested(sre_parse.parse(slow)), slow)
            self.assertFalse(signer.quick(slow, signer.starts(slow), seconds=3), slow)
        for reader, entry in rr.defaults().items():
            for name, value in entry.items():
                if rr.kind_of(name) == 'pattern':
                    self.assertTrue(signer.quick(value, signer.NASTY + signer.starts(value), seconds=40), (reader, name))      # they finish; how fast depends on what else runs

if __name__ == '__main__':
    unittest.main()
