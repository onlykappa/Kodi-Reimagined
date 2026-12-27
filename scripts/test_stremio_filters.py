"""Supplementary-media regressions. Filenames only, no public requests."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import stremio_filters as filters


class PrimaryMedia(unittest.TestCase):
    def reason(self, name, **request):
        return filters.non_feature_reason({'name': name}, dict({'title': 'Example'}, **request))

    def test_observed_extra_is_rejected_without_reading_media(self):
        label = 'Back.to.the.Future.1985.Extras.01.1080p.REMUX.HEVC.Dolby.Digital.Audio.English.DataLass.mkv [a11 1.9 GB]'
        self.assertEqual(self.reason(label, title='Back to the Future'), 'extras')

    def test_explicit_supplementary_labels(self):
        for label, reason in [('Example.2026.sample.mkv', 'sample'), ('Sample-Example-2026.mkv', 'sample'),
                              ('Example.2026.sample001.mp4', 'sample'), ('Example.2026.trailer02.mp4', 'trailer'),
                              ('Example.2026.Trailer.1080p.mp4', 'trailer'), ('Example.2026.Featurette.The.Making.Of.mkv', 'featurette'),
                              ('Example.2026.BONUS.mkv', 'bonus'), ('Example.2026.Deleted_Scenes.mkv', 'deleted scenes'),
                              ('Example.2026.Behind-the-scenes.mp4', 'behind the scenes')]:
            with self.subTest(label=label):
                self.assertEqual(self.reason(label), reason)

    def test_requested_titles_containing_label_words_remain(self):
        for title, label in [('Extras', 'Extras.S01E01.720p.mkv'), ('Sample This', 'Sample.This.2012.1080p.mkv'),
                             ('Trailer Park Boys', 'Trailer.Park.Boys.S01E01.1080p.mkv'), ('The Bonus', '[Group] The_Bonus_2026.mkv')]:
            with self.subTest(title=title):
                self.assertEqual(self.reason(label, title=title), '')

    def test_second_label_is_not_protected_by_the_title(self):
        self.assertEqual(self.reason('Extras.2005.Extras.01.mkv', title='Extras'), 'extras')
        self.assertEqual(self.reason('The.Extras.2005.Extras.01.mkv', title='The Extras', aliases=['Extras']), 'extras')
        self.assertEqual(self.reason('Trailer.Park.Boys.S01E01.Trailer.mp4', title='Trailer Park Boys'), 'trailer')

    def test_original_title_and_episode_title_are_protected(self):
        self.assertEqual(self.reason('Sample.This.2012.mkv', title='Localized title', original_title='Sample This'), '')
        self.assertEqual(self.reason('Example.S01E01.The.Trailer.1080p.mkv', episode_title='The Trailer'), '')

    def test_substrings_are_not_labels(self):
        for label in ('Extraordinary.2019.mkv', 'Sampling.2026.mkv', 'Trailerpark.2026.mkv'):
            self.assertEqual(self.reason(label), '')

    def test_order_and_full_candidate_are_preserved(self):
        good = {'name': 'Example.2026.1080p.mkv', 'headers': {'X-Test': 'fixture'}, 'subtitles': [{'lang': 'en'}]}
        later = {'name': 'Example.2026.720p.mkv'}
        kept, dropped = filters.primary_candidates([{'name': 'Example.2026.Sample.mp4'}, good, later], {'title': 'Example'})
        self.assertEqual(kept, [good, later]);self.assertIs(kept[0], good)
        self.assertEqual(dropped, {'sample': 1})

    def test_unlabelled_and_empty_names_are_not_guessed(self):
        self.assertEqual(self.reason('Example.2026.1080p.mkv'), '')
        self.assertEqual(self.reason(''), '')


if __name__ == '__main__':
    unittest.main()
