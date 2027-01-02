"""Trakt runs only while someone is signed in, and syncs fully twice a day (Sir, 2026-12-26)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import trakt_settings  # noqa: E402
import trakt_twice as tw  # noqa: E402
import windows_payload as payload  # noqa: E402

NOW = 1_800_000_000


class TwiceADay(unittest.TestCase):
    def ask(self, last=0, signed=True, use='trakt', busy=False, now=NOW):
        with tempfile.TemporaryDirectory() as profile:
            if last:
                trakt_settings.mark_synced(profile, last)
            ran = []
            asked = tw.step(profile, lambda: signed, lambda: use, lambda: busy, ran.append, trakt_settings, now)
            self.assertEqual(ran, [tw.ACTION] if asked else [])
            self.assertEqual(trakt_settings.last_sync(profile), now if asked else last)
            return asked

    def test_every_twelve_hours_and_sync_now_counts(self):
        self.assertTrue(self.ask())
        self.assertFalse(self.ask(last=NOW - 3600))
        self.assertFalse(self.ask(last=NOW - tw.EVERY + 1))
        self.assertTrue(self.ask(last=NOW - tw.EVERY))
        self.assertTrue(self.ask(last=NOW + 7200))      # the clock was put back

    def test_not_signed_out_not_while_simkl_is_in_use_not_while_playing(self):
        self.assertFalse(self.ask(signed=False))
        self.assertFalse(self.ask(use='simkl'))
        self.assertFalse(self.ask(use='off'))
        self.assertFalse(self.ask(busy=True))

    def test_it_is_silent_and_one_of_the_workers(self):
        self.assertIn('silent=true', tw.ACTION)
        self.assertIn("('trakt_sync',trakt_sync)", (ROOT / 'migration/windows/service.kodi.windows.bootstrap/runtime.py').read_text(encoding='utf-8'))

    def test_the_phone_runs_it_too(self):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn("trakt_twice.run(xbmc,calm,", text)
        self.assertIn('defer(60,trakt_sync_loop)', text)

    def test_one_look_after_three_minutes_then_every_five(self):
        class Xbmc:
            conditions, ran = {'System.AddonIsEnabled(script.trakt)'}, []
            getCondVisibility = staticmethod(lambda rule: rule in Xbmc.conditions)
            executebuiltin = staticmethod(lambda action: Xbmc.ran.append(action))
        waits = []

        class Monitor:
            def waitForAbort(self, seconds):
                waits.append(seconds)
                return len(waits) > 3
        import trakt_page_ui
        with tempfile.TemporaryDirectory() as profile, mock.patch.object(trakt_page_ui, 'trakt_signed', lambda: True), mock.patch.object(trakt_page_ui, 'use_of', lambda p: 'trakt'):
            tw.run(Xbmc, Monitor(), profile, lambda text: None)
        self.assertEqual((waits, Xbmc.ran), ([tw.FIRST, tw.LOOK, tw.LOOK, tw.LOOK], [tw.ACTION]))      # asked once, then the 12 hours run


class OnlyWhenSignedIn(unittest.TestCase):
    def folder(self, root, spoil=''):
        for name, changes in payload.TRAKT_IDLE.items():
            path = Path(root) / 'script.trakt' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#\n'.join(old for old, _ in changes if old != spoil), encoding='utf-8')

    def test_every_change_lands_once(self):
        with tempfile.TemporaryDirectory() as root:
            self.folder(root)
            payload.trakt_when_signed_in(Path(root))
            first = {n: (Path(root) / 'script.trakt' / n).read_text(encoding='utf-8') for n in payload.TRAKT_IDLE}
            payload.trakt_when_signed_in(Path(root))
            for name, changes in payload.TRAKT_IDLE.items():
                self.assertEqual(first[name], (Path(root) / 'script.trakt' / name).read_text(encoding='utf-8'))
                for _, new in changes:
                    self.assertIn(new, first[name])
            self.assertLess(first['default.py'].index("if getSetting('authorization')"), first['default.py'].index('import traktService'))

    def test_another_version_stops_the_build(self):
        with tempfile.TemporaryDirectory() as root:
            self.folder(root, spoil=payload.TRAKT_IDLE['resources/lib/service.py'][2][0])
            with self.assertRaises(ValueError):
                payload.trakt_when_signed_in(Path(root))


if __name__ == '__main__':
    unittest.main()
