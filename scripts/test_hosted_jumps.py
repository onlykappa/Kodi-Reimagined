"""Sir's test of build 1384: a hosted film that was its "Behind the Scenes", jumps that waited, and a drag of the bar that did nothing. Made-up servers and files only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import struct
import sys
import threading
import time
import types
import unittest
import urllib.request
from pathlib import Path
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import hosted_length  # noqa: E402
import jump_log  # noqa: E402
import own_pipeline  # noqa: E402
import own_play  # noqa: E402
import remote_media as rm  # noqa: E402
import stremio_filters  # noqa: E402
import stremio_source as ss  # noqa: E402

MB = 1 << 20
DATA = bytes((i * 7 + i // 251) % 256 for i in range(4 * MB)) * 12
URL = 'https://files.example/film.mkv'


class Upstream(object):
    """Refuses reads longer than `longest`; gives `pace` bytes a second."""
    def __init__(self, longest=None, pace=0):
        self.longest, self.pace, self.asked = longest, pace, []

    def __call__(self, request, timeout):
        a, b = map(int, request.get_header('Range')[6:].split('-'))
        b = min(b, len(DATA) - 1)
        self.asked.append((a, b))
        if self.longest and b - a >= self.longest:
            raise ConnectionError('no')
        body, pace = io.BytesIO(DATA[a:b + 1]), self.pace

        class Reply(object):
            status, headers = 206, {'Content-Range': 'bytes %d-%d/%d' % (a, b, len(DATA))}
            shut = False

            def getcode(self):
                return 206

            def read(self, size=-1):
                if self.shut:
                    raise OSError('closed')
                part = body.read(min(size, 65536) if size and size > 0 else 65536)
                if pace:
                    time.sleep(len(part) / float(pace))
                return part

            def close(self):
                self.shut = True
        return Reply()


class Jumps(unittest.TestCase):
    def source(self, upstream):
        s = rm.Foreground(URL, open_url=upstream)
        s.be_gentle()
        self.addCleanup(s.close)
        s.blocks.sizes['media'] = s.answered_size = len(DATA)
        return s

    def read(self, source, at, last=None):
        reply = urllib.request.urlopen(urllib.request.Request(source.media_url, headers={'Range': 'bytes=%d-%d' % (at, len(DATA) - 1 if last is None else last)}), timeout=8)
        self.addCleanup(reply.close)
        return reply

    def test_a_server_that_refuses_a_long_read_gives_its_first_bytes_before_the_block_is_whole(self):
        up = Upstream(longest=5 * MB, pace=2 * MB)      # a whole 4 MB block takes 2 s
        reply = self.read(self.source(up), 13 * MB)
        began = time.monotonic()
        self.assertEqual(reply.read(32768), DATA[13 * MB:13 * MB + 32768])
        self.assertLess(time.monotonic() - began, 1.0)

    def test_the_long_read_is_not_asked_again_and_the_bytes_are_right(self):
        up = Upstream(longest=5 * MB)
        self.assertEqual(self.read(self.source(up), 13 * MB + 5).read(), DATA[13 * MB + 5:])
        self.assertEqual(len([1 for a, b in up.asked if b - a >= 5 * MB]), 1)

    def test_a_jump_takes_the_place_of_a_read_nobody_takes_from_and_that_read_can_go_on(self):
        up = Upstream()
        source = self.source(up)
        old = [self.read(source, 0), self.read(source, 8 * MB)]
        heads = [r.read(1000) for r in old]
        time.sleep(0.6)      # Kodi reads neither of them any more
        reply = self.read(source, 30 * MB)
        began = time.monotonic()
        self.assertEqual(reply.read(1000), DATA[30 * MB:30 * MB + 1000])
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(source.pieces.size, 2)
        self.assertGreaterEqual(source.pieces.free, 0)
        reply.close()
        self.assertEqual(heads[0] + old[0].read(9 * MB), DATA[:9 * MB + 1000])      # no byte lost, none twice

    def test_a_read_that_is_taken_from_keeps_its_place(self):
        source = self.source(Upstream())
        live, stuck = mock.Mock(), mock.Mock()
        source.relays = {live: 0, stuck: time.monotonic() - 5}
        source._make_room()
        self.assertFalse(live.abort.called)
        self.assertTrue(stuck.abort.called)

    def test_a_pause_the_server_asks_for_is_not_answered_with_another_request(self):
        source = self.source(Upstream())
        source.limited_until = time.monotonic() + 60
        self.assertEqual(source.relay_tail('media', 13 * MB, len(DATA) - 1, lambda b: None), 0)
        self.assertFalse(source.short_reads)


def ebml(ident, body):
    return ident + (0x10000000 | len(body)).to_bytes(4, 'big') + body


def matroska(seconds):
    info = ebml(b'\x15\x49\xa9\x66', ebml(b'\x2a\xd7\xb1', (1000000).to_bytes(3, 'big')) + ebml(b'\x44\x89', struct.pack('>d', seconds * 1000.0)))
    return ebml(b'\x1a\x45\xdf\xa3', b'\0' * 20) + ebml(b'\x18\x53\x80\x67', info + b'\0' * 100)


def real(seconds, name=''):
    """As the usual programs write it: a table of contents that names the Info, 4 KB kept free, then the Info with the file's own title."""
    info = ebml(b'\x15\x49\xa9\x66', ebml(b'\x2a\xd7\xb1', (1000000).to_bytes(3, 'big')) + ebml(b'\x44\x89', struct.pack('>d', seconds * 1000.0)) + (ebml(b'\x7b\xa9', name.encode()) if name else b''))
    table = ebml(b'\x11\x4d\x9b\x74', ebml(b'\x4d\xbb', b'\x53\xab\x84\x15\x49\xa9\x66\x53\xac\x82\x10\x20'))
    return ebml(b'\x1a\x45\xdf\xa3', b'\0' * 20) + ebml(b'\x18\x53\x80\x67', table + ebml(b'\xec', b'\0' * 4096) + info + b'\0' * 100)


def mp4(seconds, version=0):
    times = struct.pack('>QQIQ', 0, 0, 600, seconds * 600) if version else struct.pack('>IIII', 0, 0, 600, seconds * 600)
    return b'\0\0\0\x18ftypisom' + b'\0' * 12 + b'\0\0\0\x6cmvhd' + bytes([version, 0, 0, 0]) + times + b'\0' * 80


class Length(unittest.TestCase):
    def test_the_length_is_read_from_the_header(self):
        self.assertAlmostEqual(hosted_length.of_file(matroska(3867)), 3867, delta=1)
        self.assertAlmostEqual(hosted_length.of_file(mp4(5400)), 5400, delta=1)
        self.assertAlmostEqual(hosted_length.of_file(b'\0' * 50, mp4(5400, 1)), 5400, delta=1)
        for other in (b'', b'\x1a\x45\xdf\xa3', b'mvhd', b'\0' * 100, matroska(3867)[:40]):
            self.assertEqual(hosted_length.of_file(other), 0)

    def test_the_table_of_contents_is_not_taken_for_it(self):
        self.assertAlmostEqual(hosted_length.of_file(real(3021, 'Film Bonus Disc')), 3021, delta=1)
        self.assertEqual((hosted_length.title(real(3021, 'Film Bonus Disc')), hosted_length.title(real(3021)), hosted_length.title(b'\0' * 99)), ('Film Bonus Disc', '', ''))

    def test_a_file_that_says_it_is_something_else(self):
        """Laptop, 2026-12-31: 6.4 GB, 1080p, 50 minutes, "Bonus Disc", offered as the best fit for a film of 169 minutes."""
        film = {'media_type': 'movie', 'title': 'Made Up', 'year': 2014, 'tmdb': '1'}

        def why(seconds, name, expected, request=film):
            return hosted_length.another(real(seconds, name), request, types.SimpleNamespace(kind='movie', seconds=lambda: expected))
        self.assertEqual(why(3021, 'Made Up Bonus Disc', 169 * 60), 'too short')
        self.assertEqual(why(3021, '', 169 * 60), 'too short')
        self.assertEqual(why(3021, 'Made Up Bonus Disc', 0), 'bonus')      # TMDb does not say
        self.assertEqual(why(169 * 60, 'Made Up with extras by somebody', 169 * 60), '')      # as long as the film: it is the film
        self.assertEqual(why(169 * 60, 'Made Up 1999', 0), '')      # a year in there is no proof
        self.assertEqual(why(100 * 60, 'Extras', 0, dict(film, title='Extras')), '')
        self.assertEqual((hosted_length.another(None, film), hosted_length.another(real(9, 'Bonus'), None)), ('', ''))

    def test_its_front_is_read_from_the_same_answer_and_never_waited_for(self):
        import io
        data = real(3021, 'Bonus') + b'\0' * 90000
        body = io.BufferedReader(io.BytesIO(data))
        self.assertEqual(hosted_length.head_of(body, body.read(1)), data[:hosted_length.HEAD])
        web = io.BufferedReader(io.BytesIO(b'<html>' + b'x' * 90000))
        self.assertLess(len(hosted_length.head_of(web, web.read(2048))), 2049)      # no video: nothing more
        self.assertEqual(hosted_length.head_of(mock.Mock(read1=mock.Mock(side_effect=OSError)), b'\x1a\x45\xdf\xa3'), b'\x1a\x45\xdf\xa3')

    def test_the_searches_pass_it_over(self):
        import hosted_sources as hs
        import stremio_source as ss
        film = {'media_type': 'movie', 'title': 'Made Up', 'year': 2014, 'tmdb': ''}
        heads = {'https://f.example/a.mkv': real(3021, 'Made Up Bonus Disc'), 'https://f.example/b.mkv': real(169 * 60, 'Made Up')}
        probe = lambda url, *a, **k: {'status': 206, 'headers': {'content-type': 'video/x-matroska', 'content-range': 'bytes 0-1/%d' % (6 << 30)}, 'location': '', 'body': '', 'head': heads[url], 'error': ''}
        dropped = {}
        files = ss.verify([{'url': url, 'quality': '1080p'} for url in sorted(heads)], 'https://addon.example', probe, None, False, 1, 2, dropped, workers=1, request=film)
        self.assertEqual(([f['url'] for f in files], dropped), (['https://f.example/b.mkv'], {'another video: bonus': 1}))
        self.assertNotIn('head', files[0])
        page = {'status': 200, 'headers': {}, 'body': 'x', 'final': '', 'error': ''}
        lines = []
        with mock.patch.multiple(hs, _get=lambda *a, **k: page, decode_gate=lambda body: 'https://hub.example/', find_button_page=lambda body: 'https://button.example/', public=lambda url: True,
                                 parse_buttons=lambda body: [('one', url) for url in sorted(heads)],
                                 check_file=lambda url, *a, **k: {'url': url, 'headers': {}, 'size': 6 << 30, 'type': '', 'head': heads[url]}):
            found = hs._walk({'gate': 'https://gate.example/', 'gb': 6.0, 'film': film}, 'https://site.example/', None, None, time.monotonic() + 5, time.monotonic, lines.append)
        self.assertEqual((found['url'], 'head' in found), ('https://f.example/b.mkv', False))

    def test_only_a_length_far_off_is_wrong_and_an_unknown_one_never(self):
        self.assertEqual(hosted_length.wrong(64 * 60, 166 * 60), 'short')
        self.assertEqual(hosted_length.wrong(500 * 60, 100 * 60), 'long')
        for found, known in ((0, 9960), (3867, 0), (150 * 60, 166 * 60), (200 * 60, 166 * 60), (60, 300)):
            self.assertEqual(hosted_length.wrong(found, known), '')
        self.assertEqual(hosted_length.wrong(42 * 60, 60 * 60, 'episode'), '')

    def test_an_answer_that_fails_or_is_late_is_an_unknown_length(self):
        self.assertEqual(hosted_length.Known({}, ask=lambda r: 1 / 0).seconds(), 0)
        gate = threading.Event()
        self.addCleanup(gate.set)
        self.assertEqual(hosted_length.Known({}, ask=lambda r: gate.wait(5)).seconds(0.05), 0)

    def test_the_cache_tells_the_length_without_asking_the_server(self):
        up = mock.Mock()
        broker = rm.Broker(open_url=up)
        self.addCleanup(broker.close)
        source = broker.current = rm.Foreground(URL, open_url=up)
        source.blocks.sizes['media'] = 40 * MB
        source.blocks.data[('media', 0)] = matroska(3867)
        home = types.SimpleNamespace(getProperty=lambda key: broker.url)
        self.assertAlmostEqual(rm.film_seconds(source.media_url, home), 3867, delta=1)
        self.assertEqual(rm.film_seconds('http://127.0.0.1/other', home), 0)
        self.assertFalse(up.called)

    def play(self, lengths, expected=9960):
        files = [URL, 'https://b.example/b.mkv']
        result = own_pipeline.Result(own_pipeline.PLAY, url=files[0], quality='1080p', item={
            'source': 'hosted', 'next_file': lambda shut: {'url': files[1], 'quality': '720p', 'size': 2.0, 'subtitles': []},
            'known': types.SimpleNamespace(kind='movie', seconds=lambda: expected)})
        lines = []
        with mock.patch.object(own_pipeline, 'line', lambda log, text: lines.append(text)):
            address = own_play.open_hosted(result, route=lambda url: ('cache-%d' % files.index(url), '', 0), length=lambda address: lengths[int(address[-1])])
        self.assertFalse([x for x in lines if '//' in x])
        return address, lines

    def test_a_file_of_another_length_is_passed_over_for_the_next(self):
        address, lines = self.play([3867, 9900])
        self.assertEqual(address, 'cache-1')
        self.assertTrue(any('length 64 min, expected 166 min: too short' in x for x in lines))

    def test_a_good_or_unknown_file_plays(self):
        self.assertEqual(self.play([9900, 0])[0], 'cache-0')
        self.assertEqual(self.play([0, 0])[0], 'cache-0')
        self.assertEqual(self.play([3867, 0], expected=0)[0], 'cache-0')


class Names(unittest.TestCase):
    FILM = {'media_type': 'movie', 'title': 'Example Film', 'year': '2014'}

    def reason(self, name, request=None):
        return stremio_filters.non_feature_reason({'name': name}, request or self.FILM)

    def test_extras_and_another_years_film_are_not_the_film(self):
        self.assertEqual(self.reason('Example.Film.2014.Behind.The.Scenes.1080p.mkv'), 'behind the scenes')
        self.assertEqual(self.reason('The Making of Example Film (2014).mkv'), 'making of')
        self.assertEqual(self.reason('Example.Film.1987.1080p.mkv'), 'another year')

    def test_a_good_name_stays(self):
        for name in ('Example.Film.2014.1080p.mkv', 'Example.Film.2015.mkv', 'Example.Film.1080p.mkv', 'video.mp4', 'Example.Film.2014.Restored.2021.mkv'):
            self.assertEqual(self.reason(name), '', name)
        self.assertEqual(self.reason('2001 Example 1080p.mkv', {'title': '2001 Example', 'year': '1968'}), '')
        self.assertEqual(self.reason('Show.S01E05.The.Making.of.a.Hero.2020.mkv', {'media_type': 'tv', 'title': 'Show', 'year': '2014'}), '')

    def test_the_name_at_the_end_of_the_way_is_looked_at_too(self):
        dropped = {}
        candidates = [{'url': 'https://a.example/%d' % i, 'name': 'Example Film', 'headers': {}} for i in range(2)]

        def resolve(url, *rest):
            end = 'Example%20Film%20-%20Behind%20the%20Scenes.mkv' if url.endswith('0') else 'Example.Film.2014.mkv'
            return {'url': 'https://b.example/' + end, 'size': 1 << 30, 'type': 'video/x-matroska', 'kind': 'file', 'chain': []}
        with mock.patch.object(ss, 'resolve', resolve):
            got = ss.verify(candidates, 'https://a.example', None, None, False, 0, 2, dropped, request=self.FILM)
        self.assertEqual([g['url'].rsplit('/', 1)[1] for g in got], ['Example.Film.2014.mkv'])
        self.assertEqual(dropped, {'another video: behind the scenes': 1})

    def test_the_best_picture_comes_first_and_a_too_heavy_file_last(self):
        rows = [('480p', 0.3), ('720p', 2.0), ('2160p', 60.0), ('1080p', 6.0), ('', 1.0), ('2160p', 0)]
        got = ss.best_first([{'quality': q, 'size': s} for q, s in rows])
        self.assertEqual([(c['quality'], c['size']) for c in got], [('1080p', 6.0), ('720p', 2.0), ('480p', 0.3), ('', 1.0), ('2160p', 60.0), ('2160p', 0)])


class JumpLine(unittest.TestCase):
    def follow(self, places, total=9960, by='bar'):
        lines, now = [], [0.0]
        places = iter(places)

        def wait(seconds):
            now[0] += seconds
        return jump_log.follow(600, total, by, lambda: next(places, 600), lines.append, wait, clock=lambda: now[0]), lines

    def test_the_line_says_length_place_and_who_asked(self):
        done, lines = self.follow([100, 100, 599.0, 599.0, 599.4])
        self.assertEqual((done, len(lines)), ('moved on', 1))
        self.assertIn('to 600 s of 9960 s by bar: moved on after 0.4 s', lines[0])

    def test_a_picture_that_stands_still_is_said(self):
        done, lines = self.follow([599.0] + [599.0] * 500, total=0, by='button')
        self.assertEqual(done, 'did not move on')
        self.assertIn('an unknown length by button', lines[0])

    def test_who_asked(self):
        self.assertEqual([jump_log.asked_by(lambda i, chosen=c: i == chosen) for c in (7131, 7111, 7113, 0)], ['bar', 'button', 'button', 'other'])


if __name__ == '__main__':
    unittest.main()
