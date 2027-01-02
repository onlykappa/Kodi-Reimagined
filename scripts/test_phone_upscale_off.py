#!/usr/bin/env python3
"""AI Upscale is coming soon on a phone: whatever the older app saved, nothing is upscaled, and the row and its page say so."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import picture                 # noqa: E402
import reimagined_settings     # noqa: E402
import upscale_queue           # noqa: E402


class Off(unittest.TestCase):
    def test_a_saved_choice_and_waiting_copies_do_not_switch_it_on(self):
        with tempfile.TemporaryDirectory() as profile:
            data = picture.load(profile)
            data['default'] = {'upscale': '4K UHD', 'saturation': 3}
            data['shows'] = {'a': {'upscale': '1080p'}}
            data['videos'] = {'b': {'upscale': '4K UHD'}}
            data['downloads']['prepare'] = True
            picture.save(profile, data)
            upscale_queue.save(profile, {'copies': {'x': {'status': 'waiting'}, 'y': {'status': 'done'}}})
            self.assertTrue(picture.turn_off(profile))
            self.assertEqual(upscale_queue.drop_waiting(profile), 1)
            now = picture.load(profile)
            self.assertEqual([e['upscale'] for e in (now['default'], now['shows']['a'], now['videos']['b'])], ['Off'] * 3)
            self.assertEqual((now['default']['saturation'], now['downloads']['prepare']), (3, False))
            self.assertEqual({k: e['status'] for k, e in upscale_queue.load(profile)['copies'].items()}, {'x': 'cancelled', 'y': 'done'})
            self.assertFalse(picture.turn_off(profile))

    def test_the_picture_menu_of_a_pc_does_not_change(self):
        sys.path.insert(1, str(shared_files.BOOT))
        import picture_page
        self.assertEqual([picture_page.ai_here(d, windows=True) for d in ({}, {'engine': {'upscales': False}})], [True, False])
        self.assertIs(picture_page.ai_here({}, windows=False), False)

    def test_the_phone_rows_are_the_boards_and_upscale_and_p2p_say_coming_soon(self):
        keys = [k for _, group in reimagined_settings.rows('phone') for k in group]
        self.assertEqual(keys, ['debrid', 'streaming', 'providers', 'p2p', 'upscale', 'library_status', 'where', 'drive', 'premiumize',
                                'notifications', 'updates', 'preintegrated', 'how', 'report', 'export', 'files', 'events', 'info', 'recovery'])
        self.assertEqual(reimagined_settings.PHONE_SOON, ('p2p', 'upscale'))


if __name__ == '__main__':
    unittest.main()
