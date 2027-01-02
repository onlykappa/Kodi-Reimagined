"""A new episode shows ONE card on a PC (Mobile lead): notices.add already draws the card on Windows, so the extra Dialog().notification is only for the phones."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import sys
import types
import unittest
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import episode_watch_runtime as runtime


class Cards(unittest.TestCase):
    def run_alert(self, windows):
        seen = []
        notices = types.SimpleNamespace(add=lambda profile, kind, title, text: seen.append('message'))
        xbmcgui = types.SimpleNamespace(NOTIFICATION_INFO='info', Dialog=lambda: types.SimpleNamespace(notification=lambda *a: seen.append('card')))
        runtime.alert('profile', 'Fall', 'New episode', notices, xbmcgui, windows=windows)
        return seen

    def test_on_a_pc_the_message_is_the_only_call_that_draws_a_card(self):
        self.assertEqual(self.run_alert(True), ['message'])

    def test_on_a_phone_the_in_app_card_stays(self):
        self.assertEqual(self.run_alert(False), ['message', 'card'])

    def test_notify_goes_through_alert(self):
        text = shared_files.find('episode_watch_runtime').read_text(encoding='utf-8') if hasattr(shared_files.find('episode_watch_runtime'), 'read_text') else open(shared_files.find('episode_watch_runtime'), encoding='utf-8').read()
        self.assertIn('alert(profile,title,text,notices,xbmcgui)', text)
        self.assertNotIn("xbmcgui.Dialog().notification(title,text,xbmcgui.NOTIFICATION_INFO,6000)\n  except", text.replace('\r\n', '\n').split('def pass_once')[1])


if __name__ == '__main__':
    unittest.main()
