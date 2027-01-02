"""A time of day is written the way the device writes it: German 16:12, English 4:12 PM (Mobile lead, from the Android chat).

Before, saved links, the provider checks and the Library showed AM/PM always. The style is Kodi's region setting (ends_at.device_pattern).
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import sys
import time
import types
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
for folder in ('library', 'links'):
    sys.path.insert(0, str(shared_files.BOOT / folder))
import ends_at
import library_rows
import providers_page
import saved_links_view

WHEN = time.mktime((2026, 12, 30, 16, 12, 0, 0, 0, -1))


def region(style):
    return mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(getRegion=lambda kind: style)})


class DeviceClock(unittest.TestCase):
    def every(self):
        return [ends_at.device_clock(WHEN), saved_links_view._clock(time.localtime(WHEN)), providers_page.clock_of(WHEN), library_rows.clock12(WHEN),
                library_rows.clock_text(600, now=WHEN - 600)]

    def test_a_24_hour_device_never_shows_am_or_pm(self):
        with region('%H:%M:%S'):
            self.assertEqual(self.every(), ['16:12'] * 5)

    def test_a_12_hour_device_shows_no_leading_zero(self):
        with region('%I:%M:%S %p'):
            self.assertEqual(self.every(), ['4:12 PM'] * 5)
            self.assertEqual(ends_at.device_clock(time.mktime((2026, 12, 30, 9, 5, 0, 0, 0, -1))), '9:05 AM')

    def test_providers_last_check_says_today_with_the_device_clock(self):
        with region('%H:%M:%S'):
            self.assertTrue(providers_page.ago(WHEN, WHEN + 60).endswith('16:12'))

    def test_without_kodi_the_old_12_hour_style_stays(self):
        self.assertEqual(ends_at.device_clock(WHEN), '4:12 PM')


if __name__ == '__main__':
    unittest.main()
