"""The torrent popup and the VPN hint (owner, 2026-11-23). The hint is read from the phone's own interface list; these tests use lists shaped like the ones the logs imply,
and prove what the code decides, not what an iPhone's network does."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, types, unittest
from unittest.mock import patch
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import vpn_hint, torrent_prompt, elementum_download as ed

WIFI = [('lo0', '127.0.0.1'), ('en0', '192.168.1.20')]
CELL = [('lo0', '127.0.0.1'), ('pdp_ip0', '10.20.30.40')]
VPN_ON_WIFI = WIFI + [('utun4', '10.2.0.2')]


class Fresh(unittest.TestCase):
    def setUp(self):
        torrent_prompt._approved.clear()      # a yes is remembered for a while (REMEMBER); every test starts with none
        phone = patch.object(torrent_prompt, 'os', types.SimpleNamespace(name='posix'))      # this file is the phone's question; the PC has no question (test_p2p_windows.py)
        phone.start()
        self.addCleanup(phone.stop)
        import p2p_switch
        no_search_look = patch.object(p2p_switch, 'windows', lambda: False)      # the PC's look before a search: test_search_vpn.py
        no_search_look.start()
        self.addCleanup(no_search_look.stop)
        tested = patch.dict(sys.modules, {'p2p_test': types.SimpleNamespace(check=lambda log: True)})      # the PC's data test after the gate (test_p2p_windows.py)
        tested.start()
        self.addCleanup(tested.stop)


class AnotherScript(Fresh):
    def test_a_yes_is_kept_on_the_home_window_for_the_next_script(self):   # owner log e2fe20d4: asked twice 0.5 s apart
        import types
        props = {}
        win = types.SimpleNamespace(setProperty=props.__setitem__, getProperty=lambda k: props.get(k, ''))
        sys.modules['xbmcgui'] = types.SimpleNamespace(Window=lambda i: win)
        try:
            found = vpn_hint.look('10.2.0.2', VPN_ON_WIFI)
            asked = []
            class D:
                def yesno(self, *a, **k): asked.append(1); return True
            self.assertTrue(torrent_prompt.ask(found, D()))
            torrent_prompt._approved.clear()          # the next script has its own module state
            self.assertTrue(torrent_prompt.ask(found, D()))
            self.assertEqual(len(asked), 1)
        finally:
            del sys.modules['xbmcgui']


class Hint(Fresh):
    def test_a_vpn_carrying_the_traffic_is_the_route_through_a_tunnel(self):
        found = vpn_hint.look('10.2.0.2', VPN_ON_WIFI)
        self.assertEqual((found['state'], found['route'], found['tunnels']), ('tunnel', 'utun4', ['utun4']))
    def test_wifi_and_cellular_without_a_vpn_are_direct(self):
        self.assertEqual(vpn_hint.look('192.168.1.20', WIFI)['state'], 'direct'); self.assertEqual(vpn_hint.look('10.20.30.40', CELL)['state'], 'direct')
    def test_a_helper_tunnel_that_does_not_take_the_route_is_not_a_vpn(self):   # LocalDevVPN: a tunnel exists, the default route stays on Wi-Fi
        found = vpn_hint.look('192.168.1.20', WIFI + [('utun5', '10.7.0.1')])
        self.assertEqual((found['state'], found['tunnels']), ('direct', ['utun5']))
    def test_no_route_or_an_unknown_interface_is_unknown(self):
        self.assertEqual(vpn_hint.look('', WIFI)['state'], 'unknown'); self.assertEqual(vpn_hint.look('9.9.9.9', WIFI)['state'], 'unknown')
        self.assertEqual(vpn_hint.look('10.1.1.1', [('awdl0', '10.1.1.1')])['state'], 'unknown')
    def test_the_log_line_has_names_only(self):
        text = vpn_hint.line(vpn_hint.look('10.2.0.2', VPN_ON_WIFI))
        self.assertEqual(text, 'vpn check: a VPN looks active; default route via utun4; tunnel interfaces: utun4'); self.assertNotIn('10.2', text)
        self.assertIn('no VPN', vpn_hint.line(vpn_hint.look('192.168.1.20', WIFI)))
    def test_a_failing_reader_gives_unknown_not_an_error(self):
        self.assertEqual(vpn_hint.current(lambda: 1 / 0, lambda: [])['state'], 'unknown')


class Prompt(Fresh):
    class Dialog:
        def __init__(self, answer): self.answer, self.shown = answer, []
        def yesno(self, heading, message, nolabel='', yeslabel=''): self.shown.append((heading, message, nolabel, yeslabel)); return self.answer
    def test_the_words_follow_the_hint_and_cancel_is_the_first_choice(self):
        for state, status, yes in (('direct', 'No VPN detected', 'Download'), ('unknown', 'Cannot tell if a VPN is on', 'Download'), ('tunnel', 'A VPN looks active', 'Download')):
            dialog = self.Dialog(False); torrent_prompt.ask({'state': state, 'route': 'x', 'tunnels': []}, dialog)
            heading, text, no, yes_label = dialog.shown[0]
            self.assertEqual((heading, no, yes_label), ('Download this torrent directly?', 'Cancel', yes)); self.assertIn(status, text); self.assertIn('BitTorrent', text); self.assertIn('AllDebrid', text)
    def test_the_body_fits_kodis_question_box(self):
        for state in ('direct', 'unknown', 'tunnel'):
            for stream in (False, True):
                body = torrent_prompt.message({'state': state}, stream)[0].split('\n\n')[0]
                self.assertLessEqual(len(body), 100, body)   # about three lines; the rig clipped the old 170-character text
    def test_a_vpn_look_is_never_called_protected_or_verified_as_true(self):
        text = torrent_prompt.message({'state': 'tunnel', 'route': 'utun4', 'tunnels': ['utun4']})[0]
        self.assertIn('not verified', text.lower()); self.assertNotIn('protected', text.lower())
    def test_a_stream_with_a_vpn_looking_active_is_not_asked_but_a_download_and_no_vpn_still_are(self):
        tunnel = {'state': 'tunnel', 'route': 'utun4', 'tunnels': ['utun4']}
        dialog = self.Dialog(False); lines = []
        self.assertTrue(torrent_prompt.ask(tunnel, dialog, lines.append, stream=True))
        self.assertEqual(dialog.shown, []); self.assertTrue(any('not asked' in l for l in lines))
        dialog = self.Dialog(False); self.assertFalse(torrent_prompt.ask(tunnel, dialog))                       # a download still asks
        self.assertEqual(len(dialog.shown), 1)
        dialog = self.Dialog(False); self.assertFalse(torrent_prompt.ask({'state': 'direct', 'route': 'en0', 'tunnels': []}, dialog, stream=True))
        self.assertEqual(len(dialog.shown), 1)
    def test_the_answer_is_returned_and_logged_without_addresses(self):
        lines = []; self.assertTrue(torrent_prompt.ask({'state': 'direct', 'route': 'en0', 'tunnels': []}, self.Dialog(True), lines.append))
        torrent_prompt._approved.clear()      # the yes above is remembered for a moment; the no is a separate ask
        self.assertFalse(torrent_prompt.ask({'state': 'direct', 'route': 'en0', 'tunnels': []}, self.Dialog(False), lines.append))
        self.assertTrue(any('cancelled; nothing started' in l for l in lines))


class Gate(Fresh):
    PLAY = 'plugin://plugin.video.elementum/play?uri=magnet%3A%3Fxt%3Durn%3Abtih%3Aabc'
    SEARCH = 'plugin://plugin.video.elementum/show/1/season/1/episode/1/download'

    def follow(self, gate, route=lambda url: False, url=None):
        url = url or self.PLAY
        touched = []
        class Response:
            def read(self): return b''
            def close(self): pass
        class Opener:
            def open(self, url, timeout=0): touched.append(url); return Response()
        try:
            ed.follow(url, opener=Opener(), route=route, gate=gate)
            return touched, None
        except ed.Canceled as error:
            return touched, error
    def test_declining_never_contacts_the_engine(self):
        def declined(): raise ed.Canceled('Nothing was started.')
        touched, error = self.follow(declined); self.assertEqual(touched, []); self.assertIsNotNone(error)
    def test_accepting_goes_on_to_the_engine(self):
        touched, error = self.follow(lambda: None); self.assertEqual(len(touched), 1); self.assertIsNone(error)
    def test_the_allDebrid_route_is_not_asked_about_and_the_gate_is_a_no_op_outside_kodi(self):
        asked = []; touched, _ = self.follow(lambda: asked.append(1), route=lambda url: True); self.assertEqual((asked, touched), ([], []))
        self.assertIsNone(ed._torrent_gate())
    def test_a_search_is_not_a_torrent_starting_so_it_is_never_asked_about(self):
        # Owner, 2026-11-30 (build 856 log a54d32b6): Build Season fired 52 searches at once and each asked "Download this torrent directly?" before one source was found.
        asked = []
        touched, error = self.follow(lambda: asked.append(1), url=self.SEARCH)
        self.assertEqual((asked, len(touched), error), ([], 1, None))
        touched, error = self.follow(lambda: asked.append(1), url=self.PLAY)
        self.assertEqual((len(asked), len(touched)), (1, 1))   # a chosen torrent that AllDebrid did not take still asks
    def test_download_to_play_redirect_keeps_one_approval_for_the_same_uri(self):
        from urllib.error import HTTPError
        import io
        for changed in (False,True):
            asked=[];calls=[]
            class Opener:
                def open(self,url,timeout=0):
                    calls.append(url)
                    if len(calls)==1:
                        target='http://127.0.0.1:65220/play?uri='+('two' if changed else 'one')+'&background=true'
                        raise HTTPError(url,302,'redirect',{'Location':target},None)
                    return io.BytesIO(b'')
            ed.follow('http://127.0.0.1:65220/download?uri=one',opener=Opener(),route=lambda url:False,
                      gate=lambda:asked.append(len(calls)))
            self.assertEqual(len(calls),2)
            self.assertEqual(asked,[0,1] if changed else [0])

    def test_the_service_logs_the_hint_and_the_gate_is_wired_before_the_engine(self):
        service = (ROOT / 'migration/bundled-bootstrap/service.py').read_text(); self.assertIn('vpn_hint.line(found)', service); self.assertIn("KodiIOS.VPNLook", service)
        src = (ROOT / 'migration/bundled-bootstrap/resources/lib/elementum_download.py').read_text()
        self.assertLess(src.index('(gate or _torrent_gate)()'), src.index('if engine is not None:engine()'))


class Remembered(Fresh):
    class Dialog:
        def __init__(self, answers):
            self.answers = list(answers)
            self.asked = 0

        def yesno(self, *args, **kwargs):
            self.asked += 1
            return self.answers.pop(0)

    FOUND = {'state': 'direct', 'route': 'en0', 'tunnels': []}

    def test_a_yes_is_not_asked_again_for_a_moment(self):
        now, dialog = [100.0], self.Dialog([True, True])
        self.assertTrue(torrent_prompt.ask(self.FOUND, dialog, clock=lambda: now[0]))
        now[0] += 2
        self.assertTrue(torrent_prompt.ask(self.FOUND, dialog, clock=lambda: now[0]))      # owner log 3fcddd6f: the same tap asked twice, two seconds apart
        self.assertEqual(dialog.asked, 1)

    def test_it_is_asked_again_after_a_while(self):
        now, dialog = [100.0], self.Dialog([True, True])
        torrent_prompt.ask(self.FOUND, dialog, clock=lambda: now[0])
        now[0] += torrent_prompt.REMEMBER + 1
        torrent_prompt.ask(self.FOUND, dialog, clock=lambda: now[0])
        self.assertEqual(dialog.asked, 2)

    def test_a_no_is_never_remembered(self):
        now, dialog = [100.0], self.Dialog([False, False])
        self.assertFalse(torrent_prompt.ask(self.FOUND, dialog, clock=lambda: now[0]))
        self.assertFalse(torrent_prompt.ask(self.FOUND, dialog, clock=lambda: now[0]))
        self.assertEqual(dialog.asked, 2)


class Background(Fresh):
    """Owner, build 677 log 94a6a00c: Filters -> Done on the Leagues page, and the torrent dialog came up over it: a followed show's automatic download. Only a download the
    person started may ask; the automatic one is skipped without a word."""
    def test_the_background_gate_never_asks_and_never_goes_on(self):
        with self.assertRaises(ed.Canceled): ed.background_gate()
    def test_an_automatic_download_that_alldebrid_does_not_take_starts_nothing(self):
        started = []
        opener = type('O', (), {'open': lambda self, *a, **k: started.append(a) or (_ for _ in ()).throw(AssertionError('a request reached the engine'))})()
        with self.assertRaises(ed.Canceled):
            ed.follow('plugin://plugin.video.elementum/play?uri=magnet%3A%3Fxt%3Durn%3Abtih%3Aabc', opener=opener, route=lambda url: False, engine=lambda: started.append('engine'), gate=ed.background_gate)
        self.assertEqual(started, [])
    def test_the_followed_shows_job_uses_it_and_the_download_button_still_asks(self):
        run = (ROOT / 'migration/bundled-bootstrap/resources/lib/episode_watch_runtime.py').read_text()
        self.assertIn('gate=elementum_download.background_gate', run)
        dl = (ROOT / 'migration/bundled-bootstrap/download.py').read_text()
        self.assertIn('return dl.follow(url)', dl)   # no gate argument: the person's own download keeps the question


class Picker(Fresh):
    def test_the_episode_list_marks_owned_episodes_without_asking_drive_for_each_one(self):
        # Owner, 2026-11-30 (build 856): Download > Choose episodes took a strict copy check, with its own busy ring, for every episode of a 52-episode season.
        text = (ROOT / 'migration/bundled-bootstrap/download.py').read_text()
        self.assertIn("cloud='cached'", text); self.assertNotIn("owned=[bool(check('episode',season,n)) for n,label in choices]", text)
        self.assertIn("if not owned[i] and check('episode',season,choices[i][0]):owned[i]=True", text)   # the strict check, for the picked episodes only


if __name__ == '__main__':
    unittest.main()
