"""archive_sources and the subtitle hand-over: made-up archive.org answers in the shape the public JSON API returns (checked live 2026-12-25), no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import unittest
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import archive_sources as a
import hosted_sources as hs
import own_play

MB = 1024 * 1024
DOCS = [{'identifier': 'trailer1', 'title': 'Film trailer', 'year': 1968}, {'identifier': 'noyear', 'title': 'Film', 'year': None},
        {'identifier': 'wrongyear', 'title': 'Film', 'year': 1999}, {'identifier': 'good', 'title': 'Film', 'year': 1968}, {'identifier': 'good2', 'title': 'Film (1968)', 'year': 1967}]
FILES = [{'name': 'Film_512kb.mp4', 'size': 900 * MB, 'source': 'derivative'}, {'name': 'Film.mp4', 'size': 700 * MB, 'source': 'derivative'}, {'name': 'Film.mkv', 'size': 3000 * MB, 'source': 'original'},
         {'name': 'Film-trailer.mp4', 'size': 300 * MB, 'source': 'original'}, {'name': 'tiny.mp4', 'size': 20 * MB, 'source': 'original'},
         {'name': 'Film.en.srt', 'size': 90000, 'source': 'original'}, {'name': 'Film_meta.xml', 'size': 5000, 'source': 'metadata'}]


class Items(unittest.TestCase):
    def test_exact_title_and_year_only(self):
        got = [d['identifier'] for d in a.pick_items(DOCS, ['Film'], 1968, False)]
        self.assertEqual(got, ['good', 'good2'])      # no year, wrong year and a different title are never guessed at

    def test_series_title_may_continue(self):
        docs = [{'identifier': 'x', 'title': 'Dragnet 1951'}, {'identifier': 'y', 'title': 'Dragonnet'}]
        self.assertEqual([d['identifier'] for d in a.pick_items(docs, ['Dragnet'], None, True)], ['x'])

    def test_search_leaves_out_trailers_and_community_uploads(self):
        url = a.search_url('Film', False)
        for word in ('movie_trailers', 'opensource_movies', 'feature_films', 'mediatype%3A%28movies%29'):
            self.assertIn(word, url)


class Files(unittest.TestCase):
    def test_original_big_video_and_subtitles(self):
        name, size, subs = a.pick_files(FILES, False, 0, 0)
        self.assertEqual((name, size, subs), ('Film.mkv', 3000 * MB, ['Film.en.srt']))

    def test_episode_needs_its_own_number(self):
        files = [{'name': 'S01/Show S01E02.mp4', 'size': 100 * MB, 'source': 'original'}, {'name': 'S01/Show S01E03.mp4', 'size': 100 * MB, 'source': 'original'}]
        self.assertEqual(a.pick_files(files, True, 1, 3)[0], 'S01/Show S01E03.mp4')
        self.assertIsNone(a.pick_files(files, True, 1, 4)[0])

    def test_url_is_quoted_per_segment(self):
        self.assertEqual(a.file_url('id 1', 'A b/C#d.mp4'), 'https://archive.org/download/id%201/A%20b/C%23d.mp4')

    def test_language_from_name(self):
        self.assertEqual(a._lang('Film.en.srt'), 'en')
        self.assertEqual(a._lang('Film.srt'), '')


class World(object):
    def __init__(self, ok=True):
        self.calls, self.ok = [], ok

    def fetch(self, url, headers=None, byte_range=None, timeout=10):
        self.calls.append(url)
        if 'advancedsearch' in url:
            return {'status': 200, 'headers': {'content-type': 'application/json'}, 'body': json.dumps({'response': {'docs': DOCS}})}
        if '/metadata/' in url:
            return {'status': 200, 'headers': {'content-type': 'application/json'}, 'body': json.dumps({'files': FILES})}
        return {'status': 206 if self.ok else 403, 'headers': {'content-type': 'video/x-matroska', 'content-range': 'bytes 0-0/%d' % (3000 * MB)}, 'body': ''}


class Scan(unittest.TestCase):
    REQ = {'media_type': 'movie', 'title': 'Film', 'year': 1968}

    def test_found_with_subtitles_and_open_ended_read(self):
        world = World()
        lines = []
        found = a.scan(self.REQ, fetch=world.fetch, log=lines.append)
        self.assertEqual(found['url'], 'https://archive.org/download/good/Film.mkv')
        self.assertEqual(found['subtitles'], [{'url': 'https://archive.org/download/good/Film.en.srt', 'lang': 'en'}])
        self.assertEqual(found['site'], 'archive')
        self.assertTrue(any('found a playable file' in l for l in lines))
        self.assertFalse(any('http' in l for l in lines), 'a log line never carries an address')

    def test_refused_read_tries_next_item_then_none(self):
        world = World(ok=False)
        self.assertIsNone(a.scan(self.REQ, fetch=world.fetch))

    def test_cancel_stops_before_any_request(self):
        world = World()
        self.assertIsNone(a.scan(self.REQ, fetch=world.fetch, cancel=lambda: True))
        self.assertEqual(world.calls, [])

    def test_unidentified_title_is_not_asked(self):
        world = World()
        self.assertIsNone(a.scan({'media_type': 'movie', 'title': 'Film'}, fetch=world.fetch))
        self.assertEqual(world.calls, [])

    def test_a_file_with_its_index_at_the_end_says_so(self):
        """Laptop, 2026-12-31: The Last Man on Earth, 18 s to the picture; only files named by Sootio carried it."""
        import struct
        size = 1200 * 1024 * 1024
        head = struct.pack('>I4s8x', 16, b'ftyp') + struct.pack('>I4s', size - 3000016, b'mdat') + b'x' * 100

        def fetch(url, byte_range=None, **k):
            return {'status': 206, 'headers': {'content-type': 'video/mp4', 'content-range': 'bytes 0-0/%d' % size}, 'body': '', 'error': '', **({'head': head} if byte_range == 'bytes=0-' else {})}
        self.assertEqual(hs.check_file('https://archive.org/download/film/film.mp4', 'https://archive.org/', fetch, gate=True)['index_at'], size - 3000000)

    def test_a_failing_network_never_raises(self):
        def boom(url, **kw):
            raise OSError('down')
        self.assertIsNone(a.scan(self.REQ, fetch=boom))

    def test_hosted_scan_falls_back_to_the_archive_without_site_files(self):
        world = World()
        found = hs.scan(dict(self.REQ, expected={'titles': ['Film']}), fetch=world.fetch)
        self.assertTrue(found and found['site'] == 'archive')


class Subtitles(unittest.TestCase):
    def test_only_http_files_up_to_eight(self):
        subs = [{'url': 'https://a/x.srt'}, {'url': 'file:///c/x.srt'}, {'url': 'https://a/y\r\n.srt'}, {'url': 5}, 'junk'] + [{'url': 'http://a/%d.srt' % i} for i in range(10)]
        got = own_play.subtitle_urls(subs)
        self.assertEqual(len(got), 8)
        self.assertTrue(all(u.startswith('http') for u in got))

    def test_handed_to_the_player_and_never_raises(self):
        class Item(object):
            got = None

            def setSubtitles(self, urls):
                self.got = urls
        item = Item()
        own_play.apply_subtitles(item, [{'url': 'https://a/x.srt'}])
        self.assertEqual(item.got, ['https://a/x.srt'])
        own_play.apply_subtitles(object(), [{'url': 'https://a/x.srt'}])      # no setSubtitles: quiet


if __name__ == '__main__':
    unittest.main()
