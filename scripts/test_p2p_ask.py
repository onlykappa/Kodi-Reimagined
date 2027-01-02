"""Ask before P2P (board v1.2/p2p-ask-01). Stand-ins only: nothing is sent, no Kodi runs."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(shared_files.BOOT), str(shared_files.LIB), str(HERE)]
import p2p_ask  # noqa: E402
import p2p_page  # noqa: E402
import p2p_switch  # noqa: E402
import p2p_view  # noqa: E402
import vpn_check as vc  # noqa: E402

EPISODE = {'action': 'own_play', 'type': 'episode', 'tmdb': '7', 'season': '1', 'episode': '1', 'title': 'A show'}


class Home:
    def __init__(self):
        self.kept = {}

    def getProperty(self, key):
        return self.kept.get(key, '')

    def setProperty(self, key, value):
        self.kept[key] = value

    def clearProperty(self, key):
        self.kept.pop(key, None)


class Setting(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def test_it_asks_until_told_not_to_and_the_choice_is_kept(self):
        self.assertTrue(p2p_ask.asking(self.folder))
        p2p_ask.write(False, self.folder)
        self.assertFalse(p2p_ask.asking(self.folder))
        p2p_ask.write(True, self.folder)
        self.assertTrue(p2p_ask.asking(self.folder))

    def test_a_file_that_cannot_be_read_asks(self):
        for text in ('', '{', '[]', 'null', '{"ask": null}', '{"ask": 0}', '{"other": false}'):
            Path(self.folder, p2p_ask.NAME).write_text(text)
            self.assertTrue(p2p_ask.asking(self.folder), text)
        with mock.patch.object(p2p_switch, 'path', side_effect=OSError):
            self.assertTrue(p2p_ask.asking(self.folder))

    def test_nothing_is_searched_ahead_of_a_press_while_it_asks(self):
        with mock.patch.object(p2p_switch, 'windows', lambda: True), mock.patch.object(p2p_switch, 'debrid_name', lambda profile=None: self.debrid):
            for debrid, on, ask, held in (('', True, True, True), ('', True, False, False), ('', False, True, False), ('TorBox', True, True, False)):
                self.debrid = debrid
                p2p_switch.write(on, self.folder)
                p2p_ask.write(ask, self.folder)
                self.assertEqual(p2p_ask.holds(self.folder), held, (debrid, on, ask))
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            self.assertFalse(p2p_ask.holds(self.folder))
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertLess(text.index('p2p_ask.holds()'), text.index('own_prefetch.prefetch(values'))


class Once(unittest.TestCase):
    def test_try_again_is_not_asked_about_for_that_title_only_and_only_once(self):
        home = Home()
        p2p_ask.again(EPISODE, home, lambda: 100)
        self.assertTrue(p2p_ask.first(dict(EPISODE, episode='2'), home, lambda: 101))
        self.assertTrue(p2p_ask.first(EPISODE, home, lambda: 102))      # the other title used it up
        p2p_ask.again(EPISODE, home, lambda: 100)
        self.assertFalse(p2p_ask.first(dict(EPISODE, no_hosted='1'), home, lambda: 101))
        self.assertTrue(p2p_ask.first(EPISODE, home, lambda: 102))
        p2p_ask.again(EPISODE, home, lambda: 100)
        self.assertTrue(p2p_ask.first(EPISODE, home, lambda: 500))

    def chain(self, home, at, **more):
        home.setProperty(p2p_ask.NEXT, str(at))
        return p2p_ask.first(dict(EPISODE, episode='2', **more), home, lambda: at + 5)

    def test_next_episode_goes_on_after_a_yes(self):
        home = Home()
        self.assertTrue(self.chain(home, 1000))      # no yes yet
        p2p_ask.yes(EPISODE, home)
        self.assertFalse(self.chain(home, 2000))
        p2p_ask.stopped('{"end": true}', home, lambda: 3000)
        self.assertFalse(self.chain(home, 3001))
        self.assertTrue(p2p_ask.first(dict(EPISODE, episode='3'), home, lambda: 3010))      # the person's own press right after it
        self.assertTrue(self.chain(home, 4000))
        p2p_ask.yes(EPISODE, home)
        self.assertTrue(self.chain(home, 5000, tmdb='8'))      # another show

    def test_a_stopped_video_ends_the_yes(self):
        home = Home()
        with mock.patch.object(p2p_switch, 'windows', lambda: True):
            p2p_ask.yes(EPISODE, home)
            home.setProperty(p2p_ask.NEXT, '1000')
            p2p_ask.stopped('{"end": false}', home, lambda: 1001)      # Next Episode stops the old one itself
            self.assertFalse(p2p_ask.first(dict(EPISODE, episode='2'), home, lambda: 1005))
            home.setProperty(p2p_ask.STARTING, '1005')
            p2p_ask.stopped({'end': False}, home, lambda: 1100)      # one version is stopped to try the next
            self.assertIn(p2p_ask.YES, home.kept)
            home.setProperty(p2p_ask.STARTING, '')
            p2p_ask.stopped({'end': False}, home, lambda: 1200)
            self.assertTrue(self.chain(home, 2000))
        with mock.patch.object(p2p_switch, 'windows', lambda: True):
            home.setProperty(p2p_ask.STARTING, '')
            p2p_ask.yes(EPISODE, home)
            home.setProperty(p2p_ask.NEXT, '3000')
            p2p_ask.stopped({'end': False}, home, lambda: 3065)      # Next Episode, and closing the old video took 65 s
            self.assertFalse(p2p_ask.first(dict(EPISODE, episode='2'), home, lambda: 3066))
            p2p_ask.stopped({'end': False}, home, lambda: 3200)      # a Stop of the person's own, later
            self.assertNotIn(p2p_ask.YES, home.kept)
        self.assertIn("__import__('p2p_ask').stopped(data)", (shared_files.BOOT / 'service.py').read_text(encoding='utf-8'))


FOUND = {'state': vc.ON, 'home': '203.0.113.5', 'now': '198.51.100.7', 'vpn': True, 'checks': []}
PORT = {'number': 51820, 'kind': 'auto', 'later': False}


class Page(unittest.TestCase):
    def test_the_switch_shows_while_p2p_is_on_and_a_press_changes_only_it(self):
        seen = {'ask': True, 'reads': 0}

        class Ops:
            debrid = staticmethod(lambda: '')
            on = staticmethod(lambda: seen.get('on', True))
            saved = staticmethod(lambda: 0.0)
            waiting = held = staticmethod(lambda: False)
            engine = staticmethod(lambda: True)
            asking = staticmethod(lambda: seen['ask'])
            set_asking = staticmethod(lambda value: seen.update(ask=value))
            port = staticmethod(lambda found: PORT)

            @staticmethod
            def read():
                seen['reads'] += 1
                return dict(FOUND)
        page = p2p_page.Page(Ops(), lambda view: None)
        page.check()
        for want in ('off', 'on'):
            self.assertTrue(page.press('ask'))
            self.assertEqual((page.view['props']['p.ask'], page.view['props']['p.headline'], seen['reads']), (want, 'You are protected', 1))
        seen['on'] = False
        page.draw()
        self.assertNotIn('p.ask', page.view['props'])

    def test_try_again_leaves_the_mark_before_it_starts(self):
        home, ran = Home(), []
        import p2p_waiting
        kodi = types.SimpleNamespace(executebuiltin=lambda text: ran.append((text, dict(home.kept))))
        with mock.patch.object(p2p_waiting, 'get', lambda: EPISODE), mock.patch.object(p2p_ask, '_home', lambda: home):
            p2p_page.Ops(kodi, '').retry()
        self.assertIn('no_hosted=1', ran[0][0])
        self.assertIn(p2p_ask.AGAIN, ran[0][1])

    def test_long_words_never_run_into_the_switch(self):
        self.assertNotIn('p.up', p2p_view.view('', True, FOUND, port=PORT, ask=True)['props'])      # English: the board
        import reimagined_words
        for lang in ('de_de', 'es_es', 'fr_fr', 'it_it', 'pt_pt'):
            words = po(lang)
            with mock.patch.object(p2p_view, 't', lambda text: words.get(text) or text), mock.patch.object(reimagined_words, 't', lambda text: words.get(text) or text):
                self.assertLessEqual(p2p_view.width(words['Ask before streaming'], 30, True), 450, lang)
                for engine in (True, False, p2p_view.STARTING):
                    for kind in ('auto', 'yours', ''):
                        props = p2p_view.view('', True, FOUND, engine=engine, port=dict(PORT, kind=kind, number=1 if kind else None), ask=True)['props']
                        lines = p2p_view._lines(props['p.sub'], 26, 632)
                        foot = (514 if props.get('p.tall') else 458) + 34 * lines - {'': 0, '24': 24, 'all': 150}[props.get('p.up', '')]
                        self.assertLess(foot, 554 - (32 if props.get('p.port.tall') else 0), (lang, engine))

    def test_the_page_draws_it(self):
        import xml.etree.ElementTree as ET
        import p2ppage
        ET.fromstring(p2ppage.xml())
        self.assertIn('id="9803"', p2ppage.xml())


import own_play  # noqa: E402,F401
import p2p_cards  # noqa: E402
import stream_quality  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
from test_own_pipeline import row  # noqa: E402


class CardOps:
    def __init__(self, signed=()):
        self.ids, self.ran = signed, []

    def signed(self):
        return self.ids

    def run(self, action):
        self.ran.append(action)


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Play(unittest.TestCase):
    """A whole play with P2P on and nobody signed in. Everything that could send something is counted, and the count is read at the moment the question is on the card."""
    def play(self, press, vpn=True, vpn_card=False, ask=True, signed=(), hosted=True, first=True, found=None, argv=None):
        test, sent, seen = self, [], {'said': [], 'sent_when_asked': None, 'lines': [], 'vpn_cards': 0, 'wrote': []}
        self.ops = CardOps(signed)
        begun = threading.Event()

        class Card:
            state = {}

            def message(self, heading, body, buttons, size='', ready=''):
                seen['said'].append((heading, body, buttons, ready))
                seen['sent_when_asked'] = list(sent)
                return press

            def note_line(self, text):
                seen['lines'].append(text)
            search_again = note_line

            def open(self):
                pass

            def close(self):
                seen['closed'] = True

            def cancelled(self):
                return False
        self.ops.sheet = lambda values: Card()

        def count(name, answer=None):
            def called(*args, **kwargs):
                sent.append(name)
                begun.set()
                return answer
            return called

        class Scan:
            def wait(self, hold, check=None):
                begun.wait(0.3)
                return found

            def stop(self):
                pass

        def confirm():
            seen['vpn_cards'] += 1
            return vpn_card
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = switch.peers = lambda profile=None: True
        switch.windows = lambda: True
        switch.state, switch.ON = (lambda: 'on'), 'on'
        main = te.Main('run_main')
        deps = main.deps(pool=[], search=count('site search', ('ok', [row('a', '1080p', 2, 5)], {})), windows=True, vpn_now=lambda: vpn, vpn_ask=confirm, last_ops=self.ops, choose=None,
                         hosted=lambda request, cancel=None, log=None: Scan() if hosted else None, peers=count('peers'), fallback=count('fallback'), scan=count('trackers'), count=count('count'),
                         kick=count('kick'), probe=count('probe'))
        import dht_peers
        import independent_sites
        import swarm_scan
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}), mock.patch.object(p2p_ask, 'asking', lambda profile=None: ask), mock.patch.object(p2p_ask, 'first', lambda values: first), \
                mock.patch.object(p2p_ask, 'write', lambda value, profile=None: seen['wrote'].append(value)), mock.patch.object(independent_sites, 'search_all', count('real sites')), \
                mock.patch.object(swarm_scan, 'scan', count('real trackers')), mock.patch.object(dht_peers, 'look', count('real dht')):
            result, calls, error = main.run_main(argv or te.Main.ARGV, deps)
        test.assertIsNone(error)
        seen.update(sent=sent, resolved=calls['resolved'], notes=calls['notes'], kind=result.kind)
        return seen

    def test_nothing_is_sent_before_the_yes_and_the_yes_goes_on(self):
        seen = self.play(1)
        self.assertEqual(seen['sent_when_asked'], [])
        self.assertEqual(seen['said'], [('No hosted file found', 'You can stream with P2P instead.',
                                         ['Stream with P2P', 'Stream and don\u2019t ask again', 'Sign in to a debrid service', 'Not now'], 'P2P is ready')])
        self.assertEqual((seen['sent'].count('site search'), 'peers' in seen['sent'], seen['wrote'], seen['vpn_cards']), (1, True, [], 0))
        self.assertIn('Through P2P', seen['lines'])

    def test_every_other_answer_sends_nothing_and_changes_nothing(self):
        for press in (0, 4, 3):
            seen = self.play(press)
            self.assertEqual((seen['sent'], seen['wrote'], seen['resolved'], seen['notes'], seen['kind']), ([], [], [(7, False)], [], 'canceled'), press)
            self.assertEqual(self.ops.ran, [p2p_cards.SERVICES_PAGE] if press == 3 else [])
            self.assertTrue(seen['closed'])
        self.assertEqual(self.play(4, signed=['torbox'])['said'][0][2][2], 'Debrid services')

    def test_do_not_ask_again_is_saved(self):
        seen = self.play(2)
        self.assertEqual((seen['wrote'], seen['sent_when_asked'], 'site search' in seen['sent']), ([False], [], True))

    def test_without_a_confirmed_vpn_it_is_never_called_ready(self):
        seen = self.play(1, vpn=False)
        self.assertEqual((seen['said'], seen['vpn_cards'], seen['sent'], seen['resolved']), ([], 1, [], [(7, False)]))
        seen = self.play(1, vpn=False, vpn_card=True)      # confirmed on the VPN message: then the question
        self.assertEqual((len(seen['said']), seen['sent_when_asked'], 'site search' in seen['sent']), (1, [], True))

    def test_a_play_with_no_hosted_search_asks_too(self):
        for more in ({'hosted': False}, {'argv': [te.Main.ARGV[0], '7', te.Main.ARGV[2] + '&no_hosted=1']}):
            self.assertEqual(self.play(4, **more)['sent'], [])

    def test_it_is_not_asked_when_switched_off_or_said_already(self):
        for more in ({'ask': False}, {'first': False}):
            seen = self.play(4, **more)
            self.assertEqual((seen['said'], 'site search' in seen['sent']), ([], True), more)

    def test_a_hosted_file_plays_without_a_question(self):
        from test_free_route import FOUND as FILE
        seen = self.play(4, found=FILE)
        self.assertEqual((seen['said'], seen['sent'], seen['resolved'][0]), ([], [], (7, True)))


class Look(unittest.TestCase):
    def test_a_look_that_fails_is_not_ready(self):
        look = p2p_ask.Look(mock.Mock(side_effect=OSError))
        self.addCleanup(look.stop)
        self.assertFalse(look.ready())


class Drawn(unittest.TestCase):
    """The words fit the board's places in every language, and the card has a fourth button."""
    def test_the_words_fit(self):
        import quality
        inner = quality.INNER - 56
        for lang in ('en_gb', 'de_de', 'es_es', 'fr_fr', 'it_it', 'pt_pt'):
            words = po(lang)
            for text, size, bold, room, lines in (('No hosted file found', 30, True, inner, 1), ('P2P needs to be turned on', 30, True, inner, 1), ('You can stream with P2P instead.', 25, False, inner, 1),
                                                  ('P2P is ready', 25, True, inner - 38, 1), ('No hosted file was found. Turn on P2P to stream with it. A VPN is needed.', 25, False, inner, 2),
                                                  ('Stream with P2P', 28, True, 560, 1), ('Stream and don\u2019t ask again', 28, True, 560, 1), ('Sign in to a debrid service', 28, True, 560, 1)):
                said = words[text] or text
                if lines == 1:
                    self.assertLessEqual(p2p_view.width(said, size, bold), room, (lang, said))
                else:
                    self.assertLessEqual(p2p_view._lines(said, size, room), lines, (lang, said))

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_a_heading_fits_beside_the_service_s_logo(self):
        """Board windows-17: 60 wide, 20 between; the box has one or two lines for the heading (message_size)."""
        import quality
        room = quality.INNER - 56 - quality.LOGO - 20
        for lang in ('en_gb', 'de_de', 'es_es', 'fr_fr', 'it_it', 'pt_pt'):
            words = po(lang)
            for text in ('%s is still fetching it', 'Sign in to %s again', '%s says no', 'Nothing found while %s is off'):
                for service in ('Real-Debrid', 'Premiumize', 'AllDebrid', 'TorBox'):
                    said = (words[text] or text) % service
                    lines = 1 if stream_quality.message_size(said, '', True) == 's' else 2
                    self.assertLessEqual(p2p_view._lines(said, 30, room), lines, (lang, said))
        self.assertIn('msg.logo', quality.quality_xml())

    def test_the_window(self):
        import quality
        import xml.etree.ElementTree as ET
        text = quality.quality_xml()
        ids = {c.get('id') for c in ET.fromstring(text).iter('control')}
        self.assertTrue({str(n) for n in stream_quality.MESSAGE_IDS} <= ids)
        self.assertNotIn('seeders', text)
        for name in ('msg.ready', 'msg.b4', 'qc_ready.png'):
            self.assertIn(name, text)

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_the_boxes_get_no_seeders_and_an_early_enter_is_dropped_by_a_message(self):
        sheet = stream_quality.Sheet([], 'A film', '2025', xbmcgui=object(), xbmc=types.SimpleNamespace(getCondVisibility=lambda c: False), home='.')
        sheet.cards = [dict(card, found=True, seeders='24 seeders', tone='mid') for card in sheet.cards]
        out = sheet.props()
        self.assertEqual({out['q.%d.%s' % (n, k)] for n in (1, 2, 3, 4) for k in ('seeders', 'tone')}, {''})
        sheet.state['early'] = '1080p'
        sheet.window = types.SimpleNamespace(setProperty=lambda *a: None, setFocusId=lambda i: None)
        self.assertEqual(sheet.message('a', 'b', list('wxyz'), wait=lambda s: sheet.state.update(pressed=4) if s < 0.2 else None, size='p', ready='r'), 4)
        self.assertNotIn('early', sheet.state)


def po(lang):
    import re
    text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language' / ('resource.language.' + lang) / 'strings.po').read_text(encoding='utf-8')
    return dict(re.findall(r'msgid "(.*)"\nmsgstr "(.*)"', text))


if __name__ == '__main__':
    unittest.main()
