"""Pack episode selection tests for alldebrid.pick and integrated_stream.resolve.
Against made-up file lists and a made-up service object; no network or Kodi runtime."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.dont_write_bytecode = True

import alldebrid
import backup_playback
import integrated_stream
import provider_fallback


class FakeDebrid:
    """Made-up stored debrid service with controlled file lists and unlock tracking."""

    def __init__(self, files):
        self._files = list(files)
        self.calls = []
        self.unlocked = []

    def add(self, info_hash):
        self.calls.append(('add', info_hash))
        return '900', True

    def status(self, magnet_id):
        self.calls.append(('status', magnet_id))
        return alldebrid.READY, 1.0, 'ready'

    def files(self, magnet_id):
        self.calls.append(('files', magnet_id))
        return list(self._files)

    def unlock(self, link):
        self.calls.append(('unlock', link))
        self.unlocked.append(link)
        return 'https://cdn.example/' + link, link + '.mkv', 1000


class PackEpisode(unittest.TestCase):
    def resolve_with(self, service, season, episode, absolute_base=None, release='Show.Pack'):
        request = {'media_type': 'episode', 'season': str(season), 'episode': str(episode)}
        if absolute_base is not None:
            request['absolute_base'] = absolute_base
        candidate = {'provider': 'p', 'name': release}
        with patch.object(provider_fallback, 'verified', return_value=[1]), \
             patch.object(backup_playback, 'verify_torrent', return_value='a' * 40):
            return integrated_stream.resolve(candidate, request, '', api=service, sleep=lambda s: None)

    def test_1_missing_episode_in_stored_pack_picks_nothing_raises_and_unlocks_nothing(self):
        files = [('Show/Show.S02E%02d.1080p.mkv' % n, 1000 + n, 'L%02d' % n) for n in range(1, 41)]
        with self.subTest('pick'):
            self.assertEqual(alldebrid.pick(files, 'episode', '2', '48'), [])
        with self.subTest('resolve'):
            service = FakeDebrid(files)
            with self.assertRaises(ValueError):
                self.resolve_with(service, 2, 48)
            self.assertEqual(service.unlocked, [])

    def test_2_stored_pack_with_target_unlocks_only_target_even_when_another_is_bigger(self):
        files = [
            ('Show/Show.S02E%02d.1080p.mkv' % n,
             9000 if n == 1 else (2000 if n == 48 else 3000 + n),
             'L%02d' % n)
            for n in range(1, 49)
        ]
        with self.subTest('pick'):
            self.assertEqual(
                alldebrid.pick(files, 'episode', '2', '48'),
                [('Show/Show.S02E48.1080p.mkv', 2000, 'L48')],
            )
        with self.subTest('resolve'):
            service = FakeDebrid(files)
            url = self.resolve_with(service, 2, 48)
            self.assertEqual(service.unlocked, ['L48'])
            self.assertEqual(url, 'https://cdn.example/L48')

    def test_3_single_video_naming_another_episode_must_not_be_picked(self):
        files = [('Show/Show.S02E03.1080p.mkv', 2000, 'L03')]
        with self.subTest('pick'):
            self.assertEqual(alldebrid.pick(files, 'episode', '2', '48'), [])
        with self.subTest('resolve'):
            service = FakeDebrid(files)
            with self.assertRaises(ValueError):
                self.resolve_with(service, 2, 48)
            self.assertEqual(service.unlocked, [])

    def test_5_double_episode_file_is_found_when_asking_for_second_episode(self):
        files = [
            ('Show/Show.S01E01E02.1080p.mkv', 4000, 'L0102'),
            ('Show/Show.S01E03.1080p.mkv', 2000, 'L03'),
            ('Show/Show.S01E04.1080p.mkv', 2000, 'L04'),
        ]
        with self.subTest('pick'):
            self.assertEqual(
                alldebrid.pick(files, 'episode', '1', '2'),
                [('Show/Show.S01E01E02.1080p.mkv', 4000, 'L0102')],
            )
        with self.subTest('resolve'):
            service = FakeDebrid(files)
            url = self.resolve_with(service, 1, 2)
            self.assertEqual(service.unlocked, ['L0102'])
            self.assertEqual(url, 'https://cdn.example/L0102')

    def test_6_single_video_without_any_episode_number_is_still_picked(self):
        files = [('Release/Show.1080p.WEB-DL.mkv', 3000, 'L1')]
        with self.subTest('pick'):
            self.assertEqual(
                alldebrid.pick(files, 'episode', '2', '48'),
                [('Release/Show.1080p.WEB-DL.mkv', 3000, 'L1')],
            )
        with self.subTest('resolve'):
            service = FakeDebrid(files)
            url = self.resolve_with(service, 2, 48)
            self.assertEqual(service.unlocked, ['L1'])
            self.assertEqual(url, 'https://cdn.example/L1')

    def test_7_a_lone_file_under_the_releases_own_numbering(self):
        import anime_match
        import source_match
        exp = source_match.expected('anime', ['Bleach'], tmdb='30984', season=2, episode=48, absolute=414)
        exp['numbering'] = anime_match.alternatives('30984', 2, 48, {1: 366, 2: 50})
        for name, right in (('Bleach.S17E48.mkv', True), ('Bleach.S02E48.mkv', True), ('Bleach.S02E03.mkv', False), ('Bleach.S17E47.mkv', False)):
            with self.subTest(name):
                got = alldebrid.pick([(name, 5, 'L')], 'episode', '2', '48', offset=366, expected=exp, release=name)
                self.assertEqual(bool(got), right)
                self.assertEqual(source_match.check(name, exp)[0], right)      # the search goes by the same rule

    def test_8_the_exact_file_beats_a_double_and_quality_words_are_no_episode(self):
        files = [('S01E01E02.mkv', 9, 'D'), ('Show.S01E02.mkv', 1, 'E')]
        self.assertEqual(alldebrid.pick(files, 'episode', '1', '2')[0][2], 'E')
        files = [('Show.S01E08-10bit.mkv', 9, 'A'), ('Show.S01E11.mkv', 1, 'B')]
        self.assertEqual(alldebrid.pick(files, 'episode', '1', '9'), [])
        for name, episode, right in (('Show.S01E01E02E03.mkv', 3, True), ('Show.S01E01-E02.mkv', 2, True), ('Show.S01E01-02.mkv', 2, True), ('Show.S01E01E02.mkv', 3, False)):
            with self.subTest(name):
                self.assertEqual(bool(alldebrid.pick([(name, 1, 'L')], 'episode', '1', str(episode))), right)


if __name__ == '__main__':
    unittest.main()
