"""1.4 took the old sports scraper libraries out: a check of one of our own sports sources must never ask for them, and an old saved one of theirs must only come back empty."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import own_sources                    # noqa: E402
import sports_source_probe as probe   # noqa: E402

GONE = {'jetextractors': None, 'jetextractors.extractor': None, 'jetextractors.models': None, 'resolveurl': None}   # any import of them raises


def run(value):
    return probe.Resolver(mock.MagicMock(), mock.MagicMock())({'play': json.dumps(value)})


class WithoutTheOldLibraries(unittest.TestCase):
    def test_our_own_source_is_checked_without_them(self):
        with mock.patch.dict(sys.modules, GONE):
            found = run({'e': own_sources.NAME, 'l': {'address': 'https://fixture.invalid/live.m3u8|Referer=x'}})
        self.assertEqual(found[0], 'https://fixture.invalid/live.m3u8')

    def test_an_old_saved_source_of_theirs_just_finds_nothing(self):
        with mock.patch.dict(sys.modules, GONE):
            self.assertIsNone(run({'e': 'someoldscraper', 'l': {'address': 'https://fixture.invalid/x'}}))


if __name__ == '__main__':
    unittest.main()
