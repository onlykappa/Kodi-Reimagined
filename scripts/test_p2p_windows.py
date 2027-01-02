"""P2P on the PC (Version 1.3, boards v1.2/settings-14 and settings-15): the switch is off until turned on, the page's states, the cards, the drop guard and the data test."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/ui'))
import p2p_cards  # noqa: E402
import p2p_page  # noqa: E402
import p2ppage  # noqa: E402
import p2p_guard  # noqa: E402
import p2p_switch  # noqa: E402
import p2p_test  # noqa: E402
import p2p_view  # noqa: E402
import p2p_waiting  # noqa: E402
import stream_quality  # noqa: E402
import vpn_check as vc  # noqa: E402

HOME, NOW = '203.0.113.48', '198.51.100.7'      # made-up documentation addresses


def found(state, now=NOW, vpn=True):
    return {'state': state, 'home': '' if state == vc.UNSAVED else HOME, 'now': now, 'vpn': vpn, 'checks': [('VPN adapter in use', vpn)]}


class Switch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = folder.name

    def test_off_until_turned_on(self):
        with patch.object(p2p_switch, 'windows', lambda: True), patch.object(p2p_switch, 'debrid_name', lambda profile=None: ''):
            self.assertFalse(p2p_switch.allowed(self.profile))
            self.assertTrue(p2p_switch.write(True, self.profile))
            self.assertTrue(p2p_switch.allowed(self.profile))

    def test_a_debrid_service_in_use_turns_p2p_off_for_good(self):
        p2p_switch.write(True, self.profile)
        with patch.object(p2p_switch, 'windows', lambda: True), patch.object(p2p_switch, 'debrid_name', lambda profile=None: 'Real-Debrid'):
            self.assertEqual(p2p_switch.state(self.profile), 'notneeded')
            self.assertFalse(p2p_switch.allowed(self.profile))
            self.assertTrue(p2p_switch.with_debrid(self.profile))
        self.assertFalse(p2p_switch.on(self.profile))      # signing out again does not bring it back

    def test_a_damaged_file_is_off_and_the_phone_has_no_p2p(self):
        with open(os.path.join(self.profile, p2p_switch.NAME), 'w') as handle:
            handle.write('{')
        self.assertFalse(p2p_switch.on(self.profile))
        with patch.object(p2p_switch, 'windows', lambda: False):
            self.assertFalse(p2p_switch.allowed(self.profile))


class Page(unittest.TestCase):
    def test_the_states_of_the_board(self):
        head = lambda *a, **k: p2p_view.view(*a, **k)['props']['p.headline']
        self.assertEqual(head('Real-Debrid', True), 'Debrid service signed in')
        self.assertEqual(head('', False), 'P2P is off')
        self.assertEqual(head('', True, found(vc.ON)), 'You are protected')
        self.assertEqual(head('', True, found(vc.OFF, HOME, False)), 'Your VPN is off')
        self.assertEqual(head('', True, found(vc.UNSAVED)), 'One step left')

    def test_with_a_debrid_service_the_switch_cannot_be_turned_on(self):
        turned = []

        class Ops:
            debrid = staticmethod(lambda: 'Real-Debrid')
            on = staticmethod(lambda: False)
            turn = staticmethod(turned.append)
            saved = staticmethod(lambda: 0.0)
            waiting = staticmethod(lambda: False)
            read = staticmethod(lambda: self.fail('the VPN is not looked at'))
        page = p2p_page.Page(Ops(), lambda view: None)
        page.check()
        self.assertEqual((page.view['props']['p.sub'], page.view['props']['p.switch']), ('Sign out to enable P2P.', 'grey'))
        self.assertTrue(page.press('switch'))      # mouse, keyboard and remote all end here; the settings row only opens this page
        self.assertEqual(turned, [])
        text = p2ppage.xml()      # and the control itself cannot be pressed while grey
        self.assertIn('<enable>!String.IsEqual(Window.Property(p.switch),grey)</enable>', text)
        self.assertNotIn('Turn off', ' '.join(page.view['props'].values()))

    def test_signed_in_and_switched_on_blocks_but_switched_off_does_not(self):
        import debrid_choice
        import debrid_pick
        with tempfile.TemporaryDirectory() as folder:
            def services(profile=None, **kw):      # a signed-in AllDebrid, offered only while its switch is on (debrid_choice)
                return [type('S', (), {'name': 'debrid'})()] if debrid_choice.read(profile) == 'debrid' else []
            with patch.object(debrid_pick, 'services', services), patch.object(p2p_switch, 'windows', lambda: True):
                for choice, want, allowed in (('debrid', 'notneeded', False), ('off', 'on', True)):
                    debrid_choice.write(choice, folder)
                    p2p_switch.write(True, folder)
                    self.assertEqual((p2p_switch.state(folder), p2p_switch.allowed(folder)), (want, allowed), choice)

    def test_the_home_address_stays_hidden_until_asked_for(self):
        hidden = p2p_view.view('', True, found(vc.ON))['props']
        self.assertNotIn(HOME, ' '.join(hidden.values()))
        self.assertIn(HOME, ' '.join(p2p_view.view('', True, found(vc.ON), show=True)['props'].values()))


class PageLayout(unittest.TestCase):
    """A row whose grey line is short stays as the board draws it; a longer one moves up and wraps."""

    def texts(self, two):
        import xml.etree.ElementTree as ET
        hidden = '!String.IsEmpty(Window.Property(p.r2.two))' if not two else 'String.IsEmpty(Window.Property(p.r2.two))'
        out = []
        for node in ET.fromstring(p2ppage.xml()).iter('control'):
            label = node.findtext('label') or ''
            if label in ('[B]$INFO[Window.Property(p.r2)][/B]', '$INFO[Window.Property(p.r2.sub)]') and node.findtext('visible') != hidden:
                out.append((node.get('type'), int(node.findtext('top')), int(node.findtext('height'))))
        return out

    def test_one_line_is_where_it_was_and_two_lines_fit_in_the_row(self):
        self.assertEqual(self.texts(False), [('label', 351, 40), ('label', 395, 66)])      # row 2 starts at 319: title +32, line +76
        self.assertEqual(self.texts(True), [('label', 339, 40), ('textbox', 381, 80)])      # ends at 461, inside the row (319 + 144)

    def test_only_a_line_too_long_for_one_is_marked(self):
        props = p2p_view.view('TorBox', True)['props']
        self.assertEqual((props.get('p.r1.two'), props.get('p.r2.two')), ('1', None))
        for text, two in (('Es wird zuerst gepr\u00fcft. Nichts wird gesendet, bevor es best\u00e4tigt ist.', False),      # 828 wide, the longest one-line text
                          ('Streams und Downloads laufen dar\u00fcber. Nichts wird mit anderen geteilt.', True)):      # 884, the shortest two-line one
            self.assertEqual(p2p_view.two_lines(text), two, text)
        self.assertIn('p.r1.two', p2p_view.KEYS)      # so a state without it clears it


class LongTexts(unittest.TestCase):
    """Other languages: a headline, an address card or a check chip too long for its place. A text that fits is never marked."""

    def test_nothing_is_marked_in_english_but_the_one_headline_that_was_cut(self):
        for state in (vc.ON, vc.OFF, vc.UNBOUND, vc.CANNOT):
            props = p2p_view.view('', True, found(state), show=True)['props']
            self.assertEqual(props.get('p.tall'), '1' if state == vc.CANNOT else None, state)      # 'Your VPN could not be checked': 679 in 656
            self.assertFalse([k for k in props if k.endswith(('.size', '.subsize', '.small'))], state)
        self.assertEqual(p2p_view.switch_off('TorBox')['props']['p.tall'], '1')

    def test_long_words_get_the_smaller_forms(self):
        german = {'Could not check': 'Pr\u00fcfung fehlgeschlagen', 'Cannot compare yet': "Comparaison impossible pour l'instant",
                  'Not tied to the VPN': 'Nicht ans VPN gebunden', 'Not your home': 'Nicht dein Zuhause'}
        look = dict(found(vc.UNBOUND, '', True), home='', checks=[('VPN adapter in use', True), ('Not your home address', True), ('Peer engine not on a VPN adapter', False)])
        with patch.object(p2p_view, 't', lambda text: german.get(text, text)):
            props = p2p_view.view('', True, look)['props']
        self.assertEqual((props.get('p.now.size'), props.get('p.now.subsize'), props.get('p.c3.small'), props.get('p.c2.small'), props.get('p.home.size')),
                         ('small', 'small', '1', None, None))
        for key in ('p.now.size', 'p.now.subsize', 'p.home.size', 'p.c3.small'):
            self.assertIn(key, p2p_view.KEYS)

    def test_a_long_ipv6_address_takes_two_lines_and_a_short_one_keeps_the_big_font(self):
        long = '2001:0db8:85a3:0000:0000:8a2e:0370:7334'
        props = p2p_view.view('', True, found(vc.ON, long))['props']
        self.assertEqual((props['p.now.size'], props['p.now.value'].replace('[CR]', '')), ('address', long))
        self.assertTrue(all(p2p_view.width(line, bold=True) <= 470 for line in props['p.now.value'].split('[CR]')))
        for short in ('255.255.255.255', '2001:db8::1'):
            props = p2p_view.view('', True, found(vc.ON, short))['props']
            self.assertEqual((props.get('p.now.size'), props['p.now.value']), (None, short))

    def test_the_page_draws_each_form_only_when_marked(self):
        import xml.etree.ElementTree as ET
        drawn = {}
        for node in ET.fromstring(p2ppage.xml()).iter('control'):
            label = node.findtext('label') or ''
            if 'p.now.value' in label or 'p.c3)' in label or label.endswith('p.now.sub)]'):
                drawn.setdefault(node.findtext('font'), node.findtext('visible'))
        self.assertEqual(sorted(drawn), ['wd_body', 'wd_button', 'wd_caption', 'wd_p2p_num', 'wd_v12_opt', 'wd_v12_small'])
        self.assertIn('String.IsEmpty(Window.Property(p.now.size))', drawn['wd_p2p_num'])


class Window:
    def __init__(self):
        self.props = {}

    def setProperty(self, key, value):
        self.props[key] = value

    def getProperty(self, key):
        return self.props.get(key, '')

    def clearProperty(self, key):
        self.props.pop(key, None)


class HostedFile(unittest.TestCase):
    """Board settings-18: Try again on the P2P page, and the title kept for it."""
    VALUES = {'action': 'own_play', 'type': 'episode', 'tmdb': '1', 'title': 'A, (B) & C', 'season': '2', 'episode': '3'}

    def test_the_waiting_title_is_forgotten_when_a_video_plays_or_debrid_is_in_use(self):
        window = Window()
        p2p_waiting.remember(self.VALUES, window)
        p2p_waiting.playing(False, window)
        self.assertEqual(p2p_waiting.get(window, lambda: ''), self.VALUES)
        p2p_waiting.playing(True, window)
        self.assertIsNone(p2p_waiting.get(window, lambda: ''))
        p2p_waiting.remember(self.VALUES, window)
        self.assertIsNone(p2p_waiting.get(window, lambda: 'TorBox'))
        self.assertEqual(window.props, {})

    def test_try_again_starts_the_same_request(self):
        import urllib.parse
        address = p2p_waiting.url(self.VALUES)
        self.assertTrue(address.startswith('plugin://plugin.video.kodi.ios.watch/?'))
        self.assertNotIn(',', address)
        self.assertEqual(dict(urllib.parse.parse_qsl(address.split('?', 1)[1])), self.VALUES)

    def test_try_again_shows_only_when_protected_and_waiting(self):
        self.assertEqual(p2p_view.view('', True, found(vc.ON), waiting=True)['buttons'][:2], ['retry', 'check'])
        self.assertNotIn('retry', p2p_view.view('', True, found(vc.ON))['buttons'])
        for state in (vc.OFF, vc.UNSAVED, vc.UNBOUND, vc.CANNOT):
            self.assertNotIn('retry', p2p_view.view('', True, found(state), waiting=True)['buttons'], state)

    def test_an_open_page_notices_the_vpn_coming_and_going(self):
        looks, up = [found(vc.ON), found(vc.OFF, HOME, False), found(vc.ON)], [True]
        for look, vpn in zip(looks, (True, False, True)):
            look['vpn'] = vpn

        class Ops:
            debrid = staticmethod(lambda: '')
            on = staticmethod(lambda: True)
            saved = staticmethod(lambda: 0.0)
            waiting = staticmethod(lambda: False)
            held = staticmethod(lambda: False)
            read = staticmethod(lambda: looks.pop(0))
            tunnel = staticmethod(lambda: up[0])
        page = p2p_page.Page(Ops(), lambda view: None)
        page.check()
        self.assertFalse(page.watch())      # nothing changed: no new check, nothing asked of anyone
        self.assertEqual(len(looks), 2)
        up[0] = False
        self.assertTrue(page.watch())
        self.assertEqual(page.view['props']['p.headline'], 'Your VPN is off')
        up[0] = True
        self.assertTrue(page.watch())
        self.assertEqual(page.view['props']['p.headline'], 'You are protected')

    def test_the_watcher_reads_the_adapters_without_holding_the_presses_lock(self):
        import threading
        busy, held = threading.Lock(), []
        up = [True]

        class Ops:
            on = staticmethod(lambda: True)
            debrid = staticmethod(lambda: '')
            waiting = staticmethod(lambda: False)
            saved = staticmethod(lambda: 0.0)
            read = staticmethod(lambda: found(vc.ON) if up[0] else found(vc.OFF, HOME, False))

            def tunnel(self):
                held.append(busy.locked())      # a press must be able to take the lock during this slow read
                return up[0]
        page = p2p_page.Page(Ops(), lambda view: None)
        page.check()
        self.assertFalse(page.look(busy))
        up[0] = False
        self.assertTrue(page.look(busy))
        self.assertEqual((held, busy.locked(), page.view['props']['p.headline']), ([False, False], False, 'Your VPN is off'))
        with busy:                              # a press is being handled: the watcher leaves it alone
            up[0] = True
            self.assertFalse(page.look(busy))
        self.assertEqual(page.view['props']['p.headline'], 'Your VPN is off')

    def test_try_again_checks_the_vpn_again_when_pressed(self):
        looks, started = [found(vc.ON), found(vc.OFF, HOME, False)], []

        class Ops:
            debrid = staticmethod(lambda: '')
            on = staticmethod(lambda: True)
            saved = staticmethod(lambda: 0.0)
            waiting = staticmethod(lambda: True)
            read = staticmethod(lambda: looks.pop(0))
            retry = staticmethod(lambda: started.append(1))
        page = p2p_page.Page(Ops(), lambda view: None)
        page.check()
        self.assertEqual(page.view['buttons'][0], 'retry')
        self.assertTrue(page.press('retry'))      # the VPN dropped since the page was drawn: it stays open and starts nothing
        self.assertEqual((started, page.view['props']['p.headline']), ([], 'Your VPN is off'))


class Result:
    def __init__(self, kind, why=''):
        self.kind, self.why = kind, why


class Card:
    """The quality card as last_resort sees it: what it said, and the buttons the test presses in turn."""
    def __init__(self, *presses):
        self.presses, self.said, self.lists, self.swap = list(presses), [], [], []

    def search_again(self, line):
        self.swap.append(line)

    def expect_card(self):
        self.swap.append('expect')

    def wait_for_card(self):
        self.swap.append('wait')
        return True

    def message(self, heading, body, buttons, **more):
        self.more = more
        self.said.append((heading, body, buttons))
        return self.presses.pop(0)

    def service_list(self, heading, line, rows, cancel):
        self.lists.append((line, [name for name, _ in rows]))
        return self.presses.pop(0)

    def cancelled(self):
        return False


class Ops:
    def __init__(self, signed=(), current='', state=None):
        self.ids, self.now, self.switch = list(signed), current, state or ('notneeded' if current else 'off')
        self.ran, self.used, self.kept, self.lines = [], [], [], []

    def state(self):
        return self.switch

    def signed(self):
        return self.ids

    def current(self):
        return self.now

    def use(self, service):
        self.used.append(service)
        return True

    def remember(self, values):
        self.kept.append(values)

    def line(self, text):
        self.lines.append(text)

    def run(self, action):
        self.ran.append(action)


class LastResort(unittest.TestCase):
    """Board settings-19: debrid, then a hosted file, and the quality card says what can be done next."""
    VALUES = {'action': 'own_play', 'type': 'movie', 'tmdb': '1', 'title': 'A film', 'year': '2025'}

    def show(self, ops, *presses, kind='none', why='no_sources', values=None):
        card, answered = Card(*presses), []
        shown = p2p_cards.last_resort(values or self.VALUES, Result(kind, why), sheet=card, done=lambda: answered.append(1), ops=ops)
        self.assertEqual(bool(answered), shown)
        return shown, card

    def test_not_signed_in(self):
        for press, ran in ((1, [p2p_cards.P2P_PAGE]), (2, [p2p_cards.SERVICES_PAGE]), (3, []), (0, [])):
            ops = Ops()
            shown, card = self.show(ops, press, why='no_hosted')
            self.assertEqual(card.said, [('P2P needs to be turned on', 'No hosted file was found. Turn on P2P to stream with it. A VPN is needed.',
                                          ['Open P2P settings', 'Sign in to a debrid service', 'Not now'])])
            self.assertEqual((ops.ran, ops.used, ops.kept), (ran, [], [self.VALUES]))
        self.assertEqual(self.show(Ops(signed=['debrid']), 3)[1].said[0][2][1], 'Debrid services')      # signed in, switched off

    def test_debrid_on_and_no_other_service_offers_to_switch_it_off(self):
        ops = Ops(['realdebrid'], 'realdebrid')
        card = self.show(ops, 1)[1]
        self.assertEqual(card.said[0][1:], ('Nothing was found with Real-Debrid or as a hosted file. P2P is the last way.', ['Switch off debrid and use P2P', 'Not now']))
        self.assertEqual((ops.ran, ops.used), ([p2p_cards.SWITCH_OFF_PAGE], []))

    def test_a_search_without_one_torrent_offers_no_p2p(self):
        """P2P plays the same torrents: with none found it is no way at all (tester, 2026-12-30). Season packs that were left out do not count as none."""
        for signed, body, buttons in ((['realdebrid'], 'Nothing was found with Real-Debrid or as a hosted file.', ['Not now']),
                                      (['realdebrid', 'premiumize'], 'Nothing was found with Real-Debrid or as a hosted file. You can try Premiumize.', ['Try Premiumize', 'Not now'])):
            card, result = Card(0), Result('none', 'no_sources')
            result.empty = True
            self.assertTrue(p2p_cards.last_resort(self.VALUES, result, sheet=card, ops=Ops(signed, 'realdebrid')))
            self.assertEqual(card.said[0][1:], (body, buttons))

    def test_one_other_service_is_named_and_tried_without_a_second_hosted_search(self):
        import urllib.parse
        ops = Ops(['debrid', 'premiumize'], 'debrid')
        card = self.show(ops, 1, kind='failed', why='tries=3')[1]
        self.assertEqual(card.said[0][1:], ('Nothing was found with AllDebrid or as a hosted file. You can try Premiumize.', ['Try Premiumize', 'Switch off debrid and use P2P', 'Not now']))
        self.assertEqual((ops.used, ops.lines), (['premiumize'], ['Premiumize is now in use']))
        self.assertEqual(card.swap, ['Premiumize is now in use', 'expect', 'wait'])      # the card searches again and stays until the new one is up
        again = dict(urllib.parse.parse_qsl(ops.ran[0][len('PlayMedia('):-1].split('?', 1)[1]))
        self.assertEqual((again['tried'], again['no_hosted'], again['tmdb']), ('debrid', '1', '1'))

    def test_two_others_are_listed_and_a_tried_service_is_never_offered_again(self):
        ops = Ops(['debrid', 'realdebrid', 'premiumize', 'torbox'], 'debrid')
        card = self.show(ops, 1, 0, 3)[1]      # the list, Cancel, back on the message, Not now
        self.assertEqual(card.lists, [('AllDebrid found nothing', ['TorBox', 'Real-Debrid', 'Premiumize'])])
        self.assertTrue(all(os.path.isfile(p2p_cards.LOGO % logo) for _, logo in p2p_cards.SERVICES.values()))
        self.assertEqual((len(card.said), ops.used, ops.ran), (2, [], []))
        ops = Ops(['debrid', 'realdebrid', 'premiumize'], 'premiumize')
        card = self.show(ops, 2, values=dict(self.VALUES, tried='debrid,realdebrid'), kind='no_service', why='service_refused')[1]
        self.assertEqual(card.said[0][1], 'Nothing was found with AllDebrid, Real-Debrid, Premiumize or as a hosted file. P2P is the last way.')
        self.assertEqual(card.said[0][2], ['Switch off debrid and use P2P', 'Not now'])

    def test_no_card_when_it_does_not_apply(self):
        for ops, kind, why in ((Ops(state='on'), 'failed', 'tries=2'), (Ops(), 'none', 'no_peers'), (Ops(), 'canceled', ''), (Ops(), 'play', ''),
                               (Ops(), 'no_service', ''), (Ops(), 'failed', 'error')):
            self.assertFalse(self.show(ops, kind=kind, why=why)[0], (kind, why))
        card = Card()
        self.assertFalse(p2p_cards.last_resort(self.VALUES, Result('none', 'no_sources'), sheet=card, ops=Ops(), debrid_only=True))
        self.assertEqual(card.said, [])


class LastResortPoster(unittest.TestCase):
    """The last-resort card of a play that had none: it opens at once, and a picture that is not saved yet follows."""
    SAVED, ADDRESS = os.path.join('C:', 'art', 'saved.jpg'), 'https://image.invalid/p.jpg'

    def card(self, cached, later=None):
        import own_play
        self.threads, self.looks, self.shown = [], [], {}
        test = self

        def page_art(values, info=None, cached_only=False):
            test.looks.append(cached_only)
            if cached_only:
                return {'poster': cached}, ''
            if isinstance(later, Exception):
                raise later
            return {'poster': later or ''}, 'line'

        class Thread:
            def __init__(self, target=None, **kw):
                self.target = target

            def start(self):
                test.threads.append(self.target)

        class Window:
            setProperty = staticmethod(self.shown.__setitem__)
            close = staticmethod(lambda: None)
        fake = type('X', (), {'getCondVisibility': staticmethod(lambda c: False)})
        for patcher in (patch.object(own_play, 'page_art', page_art), patch('threading.Thread', Thread), patch.dict(sys.modules, {'xbmc': fake, 'xbmcgui': type('G', (), {})})):
            patcher.start()
            self.addCleanup(patcher.stop)
        sheet = p2p_cards.Last().sheet({'type': 'movie', 'title': 'A film'})
        sheet.window = Window()      # as open() would have set it
        return sheet

    def fetch(self):
        for target in self.threads:
            target()

    def test_a_saved_poster_is_not_looked_up_again(self):
        sheet = self.card(self.SAVED)
        self.assertEqual((self.threads, self.looks, sheet.art['poster']), ([], [True], self.SAVED))

    def test_the_card_comes_first_and_the_picture_follows(self):
        for cached in ('', self.ADDRESS):      # title unknown, or known with its picture not saved yet
            sheet = self.card(cached, later=self.SAVED)
            self.assertEqual((self.looks, sheet.art['poster']), ([True], cached))      # nothing was waited for
            self.fetch()
            self.assertEqual((sheet.art['poster'], self.shown['poster']), (self.SAVED, self.SAVED))

    def test_a_picture_for_a_closed_card_does_nothing(self):
        for leave in (lambda sheet: sheet.close(), lambda sheet: sheet.state.update(closed=True)):      # closed by the app, or Back
            sheet = self.card('', later=self.SAVED)
            leave(sheet)
            self.assertEqual(len(self.threads), 1)
            self.fetch()
            self.assertEqual((sheet.art['poster'], self.shown), ('', {}))

    def test_a_failed_or_empty_lookup_leaves_the_card_as_it_is(self):
        for later in (OSError('offline'), ''):
            sheet = self.card('', later=later)
            self.assertEqual(len(self.threads), 1)
            self.fetch()
            self.assertEqual((sheet.art['poster'], self.shown), ('', {}))


class OnTheCard(unittest.TestCase):
    """Board settings-19, screen 5: the P2P messages stand on the quality card."""
    def test_p2p_found_nothing_too(self):
        for press, again in ((1, 1), (2, 0), (0, 0)):
            ops, card = Ops(state='on'), Card(press)
            self.assertTrue(p2p_cards.last_resort({'tmdb': '1'}, Result('none', 'no_peers'), sheet=card, ops=ops, debrid_only=True))
            self.assertEqual(card.said, [('No sources found', 'Nothing matched this title right now. Try again later.', ['Try again', 'Close'])])
            self.assertEqual((len(ops.ran), ops.used, ops.kept), (again, [], []))      # P2P is never offered a second time

    def test_the_vpn_message_uses_the_card_and_other_cards_stay_pop_ups(self):
        closed, popped = [], []
        card = Card(1, 2)
        card.close = lambda: closed.append(1)
        show = p2p_cards.OnCard(lambda mode, props: popped.append(props['pe.heading']) or 1, lambda: card)
        props = p2p_cards.card('red', 'Turn on your VPN', 'Nothing has been sent.', ['Check again', 'Cancel'])
        self.assertEqual((show('info', props), show('info', props)), (1, 2))
        self.assertEqual((len(card.said), closed, popped), (2, [1], []))
        self.assertEqual(show('info', p2p_cards.card('blue', 'Learn your home network', 'x', ['My VPN is off', 'Later'])), 1)
        self.assertEqual(popped, ['Learn your home network'])
        none = p2p_cards.OnCard(lambda mode, props: popped.append('popup') or 2, lambda: None)      # no quality card in this run
        self.assertEqual(none('info', props), 2)


    def test_screen_4_switches_debrid_off_only_on_its_button_then_shows_the_page_with_p2p_off(self):
        in_use, painted = ['Real-Debrid'], []

        class Ops:
            debrid = staticmethod(lambda: in_use[0])
            on = staticmethod(lambda: False)
            saved = staticmethod(lambda: 0.0)
            waiting = staticmethod(lambda: False)
            turn = staticmethod(lambda value: self.fail('P2P is never turned on for the person'))
            read = staticmethod(lambda: self.fail('nothing is looked up while P2P is off'))

            @staticmethod
            def switch_off():
                in_use[0] = ''
                return True
        page = p2p_page.Page(Ops(), painted.append, switching=True)
        page.check()
        self.assertEqual((page.view['props']['p.headline'], page.view['buttons'], in_use), ('Switch off Real-Debrid to use P2P?', ['switchoff'], ['Real-Debrid']))
        self.assertTrue(page.press('switchoff'))
        self.assertEqual((in_use, page.view['props']['p.headline'], page.view['props']['p.switch']), ([''], 'P2P is off', 'off'))


class NoDownloadWithoutDebridOrP2P(unittest.TestCase):
    """Sir, 2026-12-24: the Download button shows with a debrid service in use or P2P on. Since hosted downloads (Version 1.5) one film or episode also shows it when only free hosted
    files can carry it: nobody without debrid and P2P could reach them (Home PC, 2026-12-30). A season or show needs debrid or P2P as before."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile, self.props = folder.name, {}
        props = self.props

        class Window:
            setProperty = staticmethod(props.__setitem__)
            clearProperty = staticmethod(lambda name: props.pop(name, None))
        self.window = Window()

    def hidden(self, debrid, switch, windows=True):
        with patch.object(p2p_switch, 'windows', lambda: windows), patch.object(p2p_switch, 'debrid_name', lambda profile=None: debrid):
            p2p_switch.write(switch, self.profile)
            answer = p2p_switch.show_download(self.profile, self.window)
        self.assertEqual(self.props.get(p2p_switch.PROPERTY), '1' if answer else None)
        return answer

    def test_every_combination_and_both_ways(self):
        self.assertTrue(self.hidden('', False))
        self.assertFalse(self.hidden('', True))
        self.assertTrue(self.hidden('', False))                       # off again: hidden again
        self.assertFalse(self.hidden('Real-Debrid', False))
        self.assertFalse(self.hidden('Real-Debrid', True))
        self.assertTrue(self.hidden('', False, windows=False))        # a phone has no P2P: only a debrid service shows them
        self.assertTrue(self.hidden('', True, windows=False))
        self.assertFalse(self.hidden('Real-Debrid', False, windows=False))

    def one_hidden(self, debrid='', switch=False, off=(), windows=True, state=None):
        import free_http
        import hosted_providers
        for key in hosted_providers.KEYS:
            hosted_providers.set_off(self.profile, key, key in off)
        with patch.object(free_http, 'p2p_state', state or free_http.p2p_state):
            self.hidden(debrid, switch, windows)
        return self.props.get(p2p_switch.PROPERTY_ONE) == '1'

    def test_one_film_or_episode_shows_it_when_hosted_files_can_carry_it(self):
        import hosted_providers
        for windows in (True, False):
            self.assertFalse(self.one_hidden(windows=windows))
            self.assertEqual(self.props.get(p2p_switch.PROPERTY), '1')      # the season and the show stay without
            self.assertTrue(self.one_hidden(off=hosted_providers.KEYS, windows=windows))
            self.assertFalse(self.one_hidden(off=[k for k in hosted_providers.KEYS if k != 'archive'], windows=windows))
            self.assertFalse(self.one_hidden(debrid='Real-Debrid', off=hosted_providers.KEYS, windows=windows))
        self.assertFalse(self.one_hidden(switch=True, off=hosted_providers.KEYS))
        self.assertFalse(self.one_hidden(state=lambda profile=None: 'unknown'))      # a check that fails shows it

    def test_switching_a_hosted_source_tells_the_buttons_at_once(self):
        import hosted_providers
        window = self.window
        gui = type(sys)('xbmcgui')
        gui.Window = lambda ident: window
        with patch.dict(sys.modules, {'xbmcgui': gui}), patch.object(p2p_switch, 'debrid_name', lambda profile=None: ''):
            for key in hosted_providers.KEYS:
                hosted_providers.set_off(self.profile, key, True)
            self.assertEqual(self.props.get(p2p_switch.PROPERTY_ONE), '1')
            hosted_providers.set_off(self.profile, 'archive', False)
            self.assertNotIn(p2p_switch.PROPERTY_ONE, self.props)

    def test_pressing_it_asks_hosted_files_first_never_p2p(self):
        import free_http
        import own_download
        import peer_download
        asked = []
        with patch.object(free_http, 'route', lambda profile=None, has_debrid=None: 'free'), patch.object(own_download, 'start_one', lambda values, deps=None: asked.append('hosted') or True), \
                patch.object(own_download, '_chooser', lambda *a, **k: asked.append('p2p')):
            self.assertTrue(peer_download.start_one({'type': 'movie', 'tmdb': '1', 'title': 'A'}))
        self.assertEqual(asked, ['hosted'])

    def test_a_check_that_fails_leaves_the_buttons(self):
        def broken(profile=None):
            raise OSError('unreadable')
        with patch.object(p2p_switch, 'windows', lambda: True), patch.object(p2p_switch, 'debrid_name', broken):
            self.assertFalse(p2p_switch.show_download(self.profile, self.window))
        self.assertEqual(self.props, {})

    def test_flipping_either_switch_tells_the_buttons_at_once(self):
        import debrid_choice
        told = []
        with patch.object(p2p_switch, 'path', lambda profile=None: os.path.join(self.profile, p2p_switch.NAME)), \
                patch.object(debrid_choice, 'path', lambda profile=None: os.path.join(self.profile, 'debrid_use')), \
                patch.object(p2p_switch, 'show_download', lambda profile=None, window=None: told.append(1)):
            self.assertTrue(p2p_switch.write(True))
            self.assertTrue(debrid_choice.write(debrid_choice.OFF))
        self.assertEqual(len(told), 2)

    def test_the_p2p_page_names_its_folder_and_the_buttons_still_follow_at_once(self):
        import debrid_choice
        window, profile = self.window, self.profile
        gui = type(sys)('xbmcgui')
        gui.Window = lambda ident: window
        in_use = lambda folder=None: '' if debrid_choice.read(folder) == debrid_choice.OFF else 'Real-Debrid'
        with patch.dict(sys.modules, {'xbmcgui': gui}), patch.object(p2p_switch, 'windows', lambda: True), patch.object(p2p_switch, 'debrid_name', in_use):
            self.assertTrue(debrid_choice.write(debrid_choice.OFF, profile))      # screen 4: Switch off debrid and use P2P
            self.assertEqual(self.props.get(p2p_switch.PROPERTY), '1')
            self.assertTrue(p2p_switch.write(True, profile))                      # the page's switch
            self.assertNotIn(p2p_switch.PROPERTY, self.props)
            self.assertTrue(p2p_switch.write(False, profile))
            self.assertEqual(self.props.get(p2p_switch.PROPERTY), '1')

    def test_the_pc_service_runs_the_refresh_not_the_phones(self):
        """The PC takes the service entry out of the shared add-on, so anything only its service.py starts never runs there."""
        migration = Path(__file__).resolve().parents[1] / 'migration'
        pc = (migration / 'windows/service.kodi.windows.bootstrap/runtime.py').read_text(encoding='utf-8')
        self.assertIn("('p2p_look',p2p_look)", pc)
        self.assertIn('p2p_switch.show_download(window=window)', pc)
        self.assertIn('p2p_waiting.playing(', pc)

    def test_the_favourites_hold_menu_drops_its_download_row(self):
        import favourites_page
        entry = {'kind': 'movie', 'tmdb': '27205', 'title': 'A film', 'removable': True}
        first = lambda kind: favourites_page.menu_options(dict(entry, kind=kind))[0][0]['label']
        with patch.object(p2p_switch, 'no_download', lambda profile=None: True), patch.object(p2p_switch, 'no_download_one', lambda profile=None: True):
            self.assertEqual([o[0]['label'] for o in favourites_page.menu_options(entry)], ['View Details', 'Remove from Favourites'])
        with patch.object(p2p_switch, 'no_download', lambda profile=None: True), patch.object(p2p_switch, 'no_download_one', lambda profile=None: False):
            self.assertEqual((first('movie'), first('tv')), ('Download', 'View Details'))      # hosted files: a film, not a whole show
        with patch.object(p2p_switch, 'no_download', lambda profile=None: False), patch.object(p2p_switch, 'no_download_one', lambda profile=None: False):
            self.assertEqual((first('movie'), first('tv')), ('Download', 'Download'))


class CardHandOver(unittest.TestCase):
    """Another debrid service: the old card stays until the new play's card is on screen."""

    def sheet(self):
        props = {}

        class Home:
            setProperty = staticmethod(props.__setitem__)
            clearProperty = staticmethod(lambda name: props.pop(name, None))
            getProperty = staticmethod(lambda name: props.get(name, ''))
        gui = type(sys)('xbmcgui')
        gui.Window = lambda ident: Home
        slept = []
        kodi = type(sys)('xbmc')
        kodi.sleep = slept.append
        kodi.getCondVisibility = lambda condition: False
        return stream_quality.Sheet([], 'A film', '2025', xbmcgui=gui, xbmc=kodi), props, slept

    def test_it_waits_for_the_next_card_and_no_longer(self):
        sheet, props, slept = self.sheet()
        sheet.tell_up()                      # this card's own flag is cleared before the play starts
        sheet.expect_card()
        self.assertNotIn(stream_quality.CARD_UP, props)
        ticks = iter(range(100))
        self.assertFalse(sheet.wait_for_card(seconds=3, clock=lambda: next(ticks)))
        props[stream_quality.CARD_UP] = '1'
        del slept[:]
        self.assertTrue(sheet.wait_for_card())
        self.assertEqual(slept, [300])

    def test_a_cancelled_card_does_not_wait_and_searching_again_drops_the_message(self):
        sheet, props, slept = self.sheet()
        sheet.state.update(msg={'msg': 'text'}, searching=False)
        sheet.search_again('TorBox is now in use')
        out = sheet.props()
        self.assertEqual((out['msg'], out['hint']), ('', 'TorBox is now in use'))
        sheet.state['closed'] = True
        self.assertFalse(sheet.wait_for_card())
        self.assertEqual(slept, [])


class CardWords(unittest.TestCase):
    def test_the_card_holds_a_message_until_a_button_or_back(self):
        sheet = stream_quality.Sheet([], 'A film', 'Movie', xbmcgui=object(), xbmc=type('X', (), {'getCondVisibility': staticmethod(lambda c: False)}), home='.')
        pressed, seen = [2], {}

        class Shown:
            def setProperty(self, key, value):
                seen[key] = value

            def setFocusId(self, ident):
                seen['focus'] = ident
        sheet.window = Shown()
        answer = sheet.message('No sources found', 'Try again later.', ['Try again', 'Close'], wait=lambda s: s < 0.2 and sheet.state.update(pressed=pressed.pop()))
        self.assertEqual((answer, seen['msg'], seen['msg.n'], seen['msg.size'], seen['msg.b2'], seen['msg.b3'], seen['focus']), (2, 'text', '2', 's', 'Close', '', 9821))
        sheet.state['closed'] = True
        self.assertEqual(sheet.message('x', 'y', ['z']), 0)      # Back already closed it: nothing more is asked


class Redraws(unittest.TestCase):
    """A late redraw (the picture, the glow, the VPN line) runs beside the card putting up a message."""

    def sheet(self, window):
        sheet = stream_quality.Sheet([], 'A film', 'Movie', xbmcgui=object(), xbmc=type('X', (), {'getCondVisibility': staticmethod(lambda c: False)}), home='.')
        sheet.window = window
        return sheet

    def test_an_older_redraw_cannot_write_over_a_newer_message(self):
        import threading
        paused, release, shown = threading.Event(), threading.Event(), {}

        class Slow:
            def setProperty(self, key, value):
                if threading.current_thread().name == 'late' and not paused.is_set():
                    paused.set()      # it has read the card as it was, and has not written it yet
                    release.wait(5)
                shown[key] = value
        sheet = self.sheet(Slow())

        def message():
            sheet.state['msg'] = {'msg': 'text', 'msg.h': 'No sources found'}
            sheet.apply()
        late, newer = threading.Thread(target=sheet.apply, name='late'), threading.Thread(target=message)
        late.start()
        self.assertTrue(paused.wait(5))
        newer.start()
        newer.join(0.5)      # without the lock it finishes here, and the old redraw then writes over it
        release.set()
        late.join(5)
        newer.join(5)
        self.assertEqual((shown['msg'], shown['msg.h']), ('text', 'No sources found'))

    def test_a_glow_ready_at_once_does_not_lock_the_card_out_of_itself(self):
        import threading
        import poster_glow
        shown, calls = {}, []
        sheet = self.sheet(type('W', (), {'setProperty': staticmethod(shown.__setitem__)}))
        sheet.art = {'poster': 'p.jpg'}

        def warm(url, on_ready=None, **kw):
            calls.append(url)
            if len(calls) == 1:
                on_ready('glow.png')
        with patch.object(poster_glow, 'cached_path', lambda url, folder=None: ''), patch.object(poster_glow, 'warm', warm):
            thread = threading.Thread(target=sheet.apply, daemon=True)
            thread.start()
            thread.join(5)
        self.assertEqual((thread.is_alive(), len(calls), shown['poster']), (False, 2, 'p.jpg'))


class LatePosterKept(unittest.TestCase):
    """again() builds a later message's card from what the last one showed."""

    def sheet(self, title, verb='play'):
        return stream_quality.Sheet([], title, 'Movie', xbmcgui=object(), xbmc=type('X', (), {'getCondVisibility': staticmethod(lambda c: False)}), home='.', verb=verb)

    def setUp(self):
        self.addCleanup(stream_quality.LAST_CARD.__setitem__, slice(None), list(stream_quality.LAST_CARD))
        patcher = patch.object(stream_quality.Sheet, 'place_line', lambda self: '')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_late_picture_is_kept_for_the_next_card(self):
        sheet = self.sheet('A film')
        sheet.set_art({'poster': 'late.jpg'}, 'line')
        self.assertEqual(stream_quality.LAST_CARD, [('A film', 'Movie', {'poster': 'late.jpg'}, 'line')])
        sheet.set_art({'poster': 'later.jpg'})
        self.assertEqual(stream_quality.LAST_CARD[0][2:], ({'poster': 'later.jpg'}, 'line'))

    def test_another_card_is_left_alone(self):
        old = self.sheet('A film')
        self.sheet('A film')      # a newer card, even of the same title
        old.set_art({'poster': 'old.jpg'})
        self.assertEqual(stream_quality.LAST_CARD, [('A film', 'Movie', {}, '')])
        self.sheet('Another', verb='download').set_art({'poster': 'download.jpg'})
        self.assertEqual(stream_quality.LAST_CARD, [('A film', 'Movie', {}, '')])


class DirectAdapters(unittest.TestCase):
    """The adapter list asked of Windows directly (made-up tables). Anything unclear goes to the PowerShell read, as before."""

    @staticmethod
    def row(index, name, metric=25, up=True, ip='10.0.0.2', kind=6, description=None):
        return {'index': index, 'guid': '{A%d}' % index, 'name': name, 'description': description or name + ' adapter', 'type': kind, 'up': up, 'ip': ip, 'metric': metric}

    def pick(self, interfaces, routes, hidden=()):
        return vc.pick(interfaces, routes, {r['guid'].lower() for r in interfaces if r['index'] not in hidden})

    def default(self, *args, **kw):
        return [a['name'] for a in self.pick(*args, **kw) if a['default']]

    def test_one_route(self):
        out = self.pick([self.row(5, 'Ethernet'), self.row(1, 'Loopback', ip='127.0.0.1', kind=24)], [(5, 0)], hidden=(1,))
        self.assertEqual(out, [{'name': 'Ethernet', 'description': 'Ethernet adapter', 'type': 6, 'ip': '10.0.0.2', 'default': True}])

    def test_route_and_interface_metric_are_added(self):
        table = [self.row(5, 'Ethernet', metric=25), self.row(9, 'Tunnel', metric=5, kind=53)]
        self.assertEqual(self.default(table, [(5, 0), (9, 0)]), ['Tunnel'])
        self.assertEqual(self.default(table, [(5, 0), (9, 100)]), ['Ethernet'])      # the VPN adapter is up, but its route loses
        self.assertFalse(vc.assess('', '', self.pick(table, [(5, 0)]), '')['vpn'])      # up and not the default route: no VPN, as before

    def test_anything_unclear_is_not_answered(self):
        two = [self.row(5, 'Ethernet'), self.row(9, 'Tunnel', kind=53)]
        for what, args in (('equal metrics', (two, [(5, 0), (9, 0)])), ('no default route (or IPv6 only)', (two, [])), ('a route nobody owns', (two, [(5, 0), (77, 0)])),
                           ('the adapter is down', ([self.row(5, 'Ethernet'), self.row(9, 'Tunnel', metric=1, up=False)], [(5, 0), (9, 0)])),
                           ('no IPv4 address', ([self.row(5, 'Ethernet', ip=None)], [(5, 0)])), ('no description', ([dict(self.row(5, 'Ethernet'), description=None)], [(5, 0)]))):
            with self.assertRaises(ValueError, msg=what):
                self.pick(*args)
        with self.assertRaises(ValueError, msg='a dial-up connection carries the traffic'):
            self.pick([self.row(5, 'Ethernet'), self.row(30, 'My VPN', metric=1, kind=23)], [(5, 0), (30, 0)], hidden=(30,))

    def test_two_routes_on_one_interface_are_one_answer(self):
        self.assertEqual(self.default([self.row(5, 'Ethernet')], [(5, 0), (5, 0)]), ['Ethernet'])

    def test_powershell_is_asked_only_when_the_direct_read_cannot_answer(self):
        asked = []
        with patch.object(vc, 'adapters_ps', lambda: asked.append(1) or ['from PowerShell']):
            with patch.object(vc, 'adapters_direct', lambda: ['direct']):
                self.assertEqual((vc.adapters(), asked), (['direct'], []))
            for error in (OSError('call failed'), ValueError('incomplete'), AttributeError('not Windows')):
                def broken(error=error):
                    raise error
                with patch.object(vc, 'adapters_direct', broken):
                    self.assertEqual(vc.adapters(), ['from PowerShell'])

    def test_both_failing_raises_so_it_counts_as_no_vpn(self):
        def broken():
            raise OSError('no')
        with patch.object(vc, 'adapters_direct', broken), patch.object(vc, 'adapters_ps', broken):
            with self.assertRaises(OSError):
                vc.adapters()
            self.assertTrue(p2p_guard.Guard(vc.adapters, None, None, None, None, None, None).gone())

    def test_the_structures_are_as_windows_lays_them_out(self):
        import ctypes
        if ctypes.sizeof(ctypes.c_void_p) != 8:
            self.skipTest('64-bit layout')
        self.assertEqual((ctypes.sizeof(vc._Sockaddr), ctypes.sizeof(vc._Route), vc._Route.prefix.offset, vc._Route.metric.offset), (28, 104, 12, 84))
        self.assertEqual((vc._Adapter.guid.offset, vc._Adapter.name.offset, vc._Adapter.type.offset, vc._Adapter.status.offset, vc._Adapter.metric.offset), (16, 72, 100, 104, 216))


class Cards(unittest.TestCase):
    def press(self, answer, stream=True, signed=False):
        seen, ran, turned = [], [], []
        p2p_cards.blocked(stream, show=lambda mode, props: seen.append(props) or answer, run=ran.append, ok=lambda *a: self.fail(), name=lambda: '',
                          signed=lambda: signed, turn_on=lambda: turned.append(1))
        return seen[0], ran, len(turned)

    def test_the_card_of_board_17_for_stream_and_download(self):
        props = self.press(0)[0]
        self.assertEqual((props['pe.heading'], props['pe.b1'], props['pe.b2'], props['pe.b3']),
                         ('P2P must be turned on to stream', 'Turn on P2P', 'Sign in to a debrid service', 'Not now'))
        self.assertEqual(self.press(0, stream=False)[0]['pe.heading'], 'P2P must be turned on to download')
        off = self.press(0, signed=True)[0]
        self.assertTrue(off['pe.body'].startswith('Your debrid service is switched off.'))
        self.assertEqual(off['pe.b2'], 'Open Debrid services')

    def test_only_turn_on_flips_the_switch_and_it_only_opens_the_page(self):
        self.assertEqual(self.press(1)[1:], ([p2p_cards.P2P_PAGE], 1))
        self.assertEqual(self.press(2)[1:], ([p2p_cards.SERVICES_PAGE], 0))
        for not_now in (3, 0):
            self.assertEqual(self.press(not_now)[1:], ([], 0))


class Drop(unittest.TestCase):
    def guard(self, state, rows, locked=False, answers=(False,)):
        done, queue = [], list(answers)
        reading = [state]
        g = p2p_guard.Guard(lambda: reading[0], lambda: rows, lambda: locked, lambda: done.append('stop'), lambda: done.append('shut'), lambda: queue.pop(0), lambda: done.append('resume'))
        return g, done, reading

    def test_a_drop_stops_and_shuts(self):
        g, done, _ = self.guard(found(vc.OFF, HOME, False), [{'status': 'Downloading'}])
        self.assertTrue(g.poll())
        self.assertEqual(done, ['stop', 'shut'])

    def test_a_check_that_cannot_tell_counts_as_no_vpn(self):
        g, done, _ = self.guard(found(vc.CANNOT, '', True), [{'status': 'Downloading'}])
        self.assertTrue(g.poll())
        self.assertEqual(done, ['stop', 'shut'])

    def test_nothing_running_or_a_good_vpn_is_left_alone(self):
        for state, rows in ((found(vc.OFF, HOME, False), []), (found(vc.ON), [{'status': 'Downloading'}])):
            g, done, _ = self.guard(state, rows)
            self.assertFalse(g.poll())
            self.assertEqual(done, [])


class DataTest(unittest.TestCase):
    class Engine:
        def __init__(self, rows):
            self.rows, self.dropped = rows, []

        def start(self, magnet):
            pass

        def torrents(self):
            return self.rows

        def drop(self, ident):
            self.dropped.append(ident)

    def test_data_passes_and_the_file_is_removed(self):
        engine = self.Engine([{'id': p2p_test.TEST_HASH, 'rate': 10, 'progress': 0}])
        self.assertTrue(p2p_test.measure(engine, 'magnet:x'))
        self.assertEqual(engine.dropped, [p2p_test.TEST_HASH])

    def test_no_data_fails_and_the_file_is_removed(self):
        engine, now = self.Engine([]), [0]
        self.assertFalse(p2p_test.measure(engine, 'magnet:x', clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s)))
        self.assertEqual(engine.dropped, [p2p_test.TEST_HASH])

    def test_it_runs_again_only_at_a_new_vpn_address(self):
        with tempfile.TemporaryDirectory() as profile:
            ran = []
            run = lambda: ran.append(1) or True
            self.assertTrue(p2p_test.ensure(profile, NOW, run, lambda props: 1))
            self.assertTrue(p2p_test.ensure(profile, NOW, run, lambda props: 1))
            self.assertEqual(len(ran), 1)
            self.assertTrue(p2p_test.ensure(profile, '198.51.100.9', run, lambda props: 1))
            self.assertEqual(len(ran), 2)


if __name__ == '__main__':
    unittest.main()
