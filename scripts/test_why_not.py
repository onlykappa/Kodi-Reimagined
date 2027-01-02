"""Phones say why nothing plays (approved board v1.5/mobile-17): one sure reason, in the board's order, with the name and logo of the service in use. The PC too since board windows-17."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a real engine
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.dont_write_bytecode = True
import more_stream
import own_pipeline
import own_play
import p2p_cards
import torbox
import alldebrid
import why_not as w

R = own_pipeline.Result


class Ops(object):
    def __init__(self, signed=('realdebrid',), current='realdebrid'):
        self._signed, self._current, self.ran, self.used, self.lines, self.cards = list(signed), current, [], [], [], []

    def signed(self): return self._signed
    def current(self): return self._current
    def use(self, service): self.used.append(service); return True
    def line(self, text): self.lines.append(text)
    def run(self, action): self.ran.append(action)
    def sheet(self, values): self.cards.append(Card()); return self.cards[-1]


class Card(object):
    def __init__(self, answer=0): self.answer, self.said, self.closed, self.searching = answer, [], False, None
    def message(self, heading, body, buttons, logo='', **_): self.said.append((heading, body, buttons, logo)); return self.answer
    def cancelled(self): return False
    def search_again(self, line): self.searching = line
    def expect_card(self): pass
    def wait_for_card(self): pass
    def end(self, kind): self.said.append(('end', kind))
    def wait_closed(self): pass
    def close(self): self.closed = True


def no(service, code):
    return more_stream.Problem('their words', code, service) if service in more_stream.TABLES else {'debrid': alldebrid, 'torbox': torbox}[service].Problem('their words', code)


class Reasons(unittest.TestCase):
    def test_no_internet_only_when_two_places_are_unreachable(self):
        asked = []
        def connect(address, seconds):
            asked.append(address[0])
            if address[0] == w.HOSTS[0][0]:
                raise OSError('no')
            return NS(close=lambda: None)
        self.assertFalse(w.offline(connect))
        self.assertEqual(len(asked), 2)
        def none(address, seconds): raise OSError('no')
        self.assertTrue(w.offline(none))

    def test_an_ended_sign_in_names_the_service_in_use(self):
        for service, code in (('debrid', 'AUTH_BAD_APIKEY'), ('torbox', 'BAD_TOKEN'), ('realdebrid', 8), ('premiumize', 'authentication_failed')):
            facts = w.of_service([no(service, code)], service)
            self.assertEqual(facts, {'signin': service})
            heading, body, buttons, logo = w.words('signin', facts)
            self.assertEqual((heading, body), ('Sign in to %s again' % p2p_cards.SERVICES[service][0], 'Your sign-in has run out.'))
            self.assertEqual((buttons[0], logo), (('services', 'Debrid services'), service))
            self.assertTrue(Path(w._logo(service)).is_file(), service)

    def test_the_services_own_no(self):
        facts = w.of_service([no('realdebrid', 23)], 'realdebrid')
        self.assertEqual(w.words('says', facts)[:2], ('Real-Debrid says no', 'Today’s traffic is used up. Try again tomorrow.'))
        self.assertEqual(w.of_service([no('torbox', 'ACTIVE_LIMIT')], 'torbox'), {'says': 'torbox', 'said': 'their words'})

    def test_a_no_about_one_file_or_another_service_is_no_reason(self):
        for error in (no('realdebrid', 28), no('realdebrid', 24), no('debrid', 'NO_SERVER'), RuntimeError('x'), TimeoutError()):
            self.assertEqual(w.of_service([error], 'realdebrid' if getattr(error, 'service', '') else 'debrid'), {}, error)
        self.assertEqual(w.of_service([no('realdebrid', 8)], 'debrid'), {})

    def test_what_happened_to_the_file(self):
        self.assertEqual(w.of_file([('limited', 830)]), {'pause': 14})
        self.assertEqual(w.of_file([('refused 403', 0), ('limited', 40)]), {'pause': 1})
        self.assertEqual(w.of_file([('refused 403', 0)]), {'refused': True})
        for unsure in ([], None, [('no answer', 0)], [('refused 404', 0)], [('refused 403', 0), ('no answer', 0)], [('another video by its length', 0)]):
            self.assertEqual(w.of_file(unsure), {}, unsure)
        self.assertEqual(w.words('pause', {'pause': 14})[1], 'Try again in about 14 minutes.')
        self.assertEqual(w.words('pause', {'pause': 1})[1], 'Try again in about a minute.')

    def test_the_first_reason_of_the_boards_order_wins(self):
        everything = dict.fromkeys(w.ORDER, 'realdebrid')
        for key in w.ORDER:
            self.assertEqual(w.first(everything), key)
            del everything[key]
        self.assertEqual(w.first(everything), '')

    def test_at_most_two_buttons_and_try_another_only_with_another_source(self):
        facts = dict.fromkeys(w.ORDER, 'realdebrid'); facts.update(pause=5, heavy=(12, 4))
        for key in w.ORDER + ('unknown',):
            for others in ((), ('torbox',)):
                self.assertLessEqual(len(w.words(key, facts, others)[2]), 2, key)
        for key in ('says', 'pause', 'refused'):
            self.assertEqual([a for a, _ in w.words(key, facts)[2]], ['close'])
            self.assertEqual([a for a, _ in w.words(key, facts, ('torbox',))[2]], ['another', 'close'])

    def test_switched_off_only_when_nothing_was_found(self):
        ops = Ops(signed=['premiumize'], current='')
        self.assertEqual(w.of_play(R(own_pipeline.NONE, why='no_hosted'), [], None, [], ops)[0], {'off': 'premiumize'})
        self.assertEqual(w.of_play(R(own_pipeline.FAILED, why='hosted'), [], [('no answer', 0)], [], ops)[0], {})
        self.assertEqual(w.of_play(R(own_pipeline.NONE, why='no_sources'), [], None, [], Ops())[0], {})


class Taps(unittest.TestCase):
    def tap(self, key, facts, answer, others=(), values=None):
        ops, card, order = Ops(signed=['realdebrid', 'torbox']), Card(answer), []
        action = w.say(key, facts, values or {'action': 'own_play', 'tmdb': '1'}, card, ops, lambda: order.append('done'), lambda: order.append('shown'), others)
        self.assertEqual(order, ['done', 'shown'])
        self.assertFalse(card.closed)      # the play's own card is closed by the play
        return action, ops, card

    def test_keep_waiting_asks_for_the_same_quality(self):
        action, ops, _ = self.tap('fetching', {'fetching': 'realdebrid', 'quality': '1080p', 'choices': 3}, 1)
        self.assertEqual(action, 'wait'); self.assertIn('wait_for=1080p', ops.ran[0]); self.assertTrue(ops.ran[0].startswith('PlayMedia(plugin://'))

    def test_try_another_version_asks_for_the_quality(self):
        action, ops, _ = self.tap('fetching', {'fetching': 'realdebrid', 'quality': '1080p', 'choices': 3}, 2, values={'tmdb': '1', 'wait_for': '1080p'})
        self.assertEqual(action, 'choose'); self.assertIn('choose=1', ops.ran[0]); self.assertNotIn('wait_for', ops.ran[0])

    def test_try_another_goes_to_the_other_signed_in_service(self):
        action, ops, card = self.tap('says', {'says': 'realdebrid', 'said': 'x'}, 1, ['torbox'])
        self.assertEqual((action, ops.used, card.searching), ('another', ['torbox'], 'TorBox is now in use')); self.assertIn('tried=realdebrid', ops.ran[0])

    def test_close_and_back_start_nothing(self):
        for answer in (0, 2):
            self.assertEqual(self.tap('offline', {}, answer)[1].ran, [])

    def test_debrid_services_opens_its_page(self):
        self.assertEqual(self.tap('signin', {'signin': 'realdebrid'}, 1)[1].ran, ['RunScript(service.kodi.ios.bootstrap,debrid_choose_page)'])


class InThePlay(unittest.TestCase):
    def say(self, result, only='', **deps):
        card, calls = Card(), []
        told = own_play.say_why({'action': 'own_play', 'tmdb': '1'}, result, {'sheet': card}, dict({'last_ops': Ops(), 'log': calls.append}, **deps), lambda: calls.append('done'), lambda: calls.append('closed'), only=only)
        return told, card, calls

    def test_a_refused_hosted_file_is_said(self):
        told, card, calls = self.say(R(own_pipeline.FAILED, item={'source': 'hosted', 'stopped': [('refused 403', 0)]}, why='hosted'))
        self.assertTrue(told); self.assertEqual(card.said[0][0], 'The site won’t give us the file'); self.assertEqual(calls[-1], 'closed')

    def test_nothing_sure_says_nothing_and_answers_nobody(self):
        told, card, calls = self.say(R(own_pipeline.NONE, why='no_sources'))
        self.assertFalse(told); self.assertEqual((card.said, calls), ([], []))

    def test_offline_and_unknown(self):
        self.assertFalse(self.say(R(own_pipeline.NONE), 'offline', offline=lambda: False)[0])
        self.assertEqual(self.say(R(own_pipeline.NONE), 'offline', offline=lambda: True)[1].said[0][0], 'No internet connection')
        self.assertEqual(self.say(R(own_pipeline.FAILED), 'unknown')[1].said[0][0], 'It didn’t start')

    def test_a_card_that_fails_lets_the_old_answer_follow(self):
        card = Card(); card.message = None
        told = own_play.say_why({}, R(own_pipeline.FAILED), {'sheet': card}, {'last_ops': Ops(), 'log': lambda _: None}, lambda: None, lambda: None, only='unknown')
        self.assertFalse(told)

    def test_the_hosted_look_keeps_what_each_file_answered(self):
        item = {'source': 'hosted'}
        result = R(own_pipeline.PLAY, url='http://a.example/1', item=item)
        self.assertIsNone(own_play.open_hosted(result, lambda _: None, route=lambda url: ('', 'refused 403', 0)))
        self.assertEqual(item['stopped'], [('refused 403', 0)])

    def test_the_pc_says_it_too_with_its_own_words_and_page(self):      # board windows-17
        for pc, words_, page in ((True, 'A whole season can\u2019t be streamed', 'service.kodi.windows.bootstrap,report'), (False, 'Phones can\u2019t', 'service.kodi.ios.bootstrap,report_page')):
            with mock.patch('p2p_switch.windows', lambda pc=pc: pc):
                self.assertTrue(w.words('packs', {})[1].startswith(words_))
                ops = Ops()
                w.say('unknown', {}, {'tmdb': '1'}, Card(1), ops)
                self.assertEqual(ops.ran, ['RunScript(%s)' % page])

    def test_where_a_play_asks_for_the_reason(self):
        lib = shared_files.LIB
        play = (lib / 'own_play.py').read_text(encoding='utf-8')
        calls = [line for line in play.splitlines() if 'say_why(' in line and 'def say_why' not in line]
        self.assertEqual(len(calls), 3)
        self.assertTrue(all('if say_it and' in line for line in calls))
        self.assertIn('if say_it and not peers_next and say_why(', play)      # P2P that follows on a PC is not stopped by a reason about the services
        self.assertIn("os.name != 'nt' and _no_internet(", (lib / 'own_download.py').read_text(encoding='utf-8'))
        live = (shared_files.BOOT / 'live.py').read_text(encoding='utf-8')
        self.assertLess(live.index("if os.name == 'nt':      # its opening card"), live.index('import why_not'))      # live channels keep the PC's own card
        users = [p.name for p in (p for _, p in shared_files.walk()) if re.search(r'\bimport why_not\b', p.read_text(encoding='utf-8', errors='replace'))]
        self.assertEqual(sorted(users), ['live.py', 'own_download.py', 'own_play.py', 'source_watch.py', 'stream_recovery.py'])      # stream_recovery: only the look at the connection, no card

    def test_the_two_cards_that_lead_to_p2p_start_on_not_now_on_a_pc(self):
        import p2p_switch
        for current, pc, ring in (('realdebrid', True, 'last'), ('', True, 'last'), ('realdebrid', False, None)):
            rings = []

            class Ring(Card):
                def message(self, heading, body, buttons, ring=None, **_):
                    rings.append('last' if ring == len(buttons) and buttons[-1] == 'Not now' else ring)
                    return 0
            ops = Ops(current=current)
            ops.state, ops.remember = lambda: p2p_switch.OFF, lambda values: None
            with mock.patch('p2p_switch.windows', lambda pc=pc: pc):
                self.assertTrue(p2p_cards.last_resort({'tmdb': '1'}, R(own_pipeline.NONE, why='no_sources'), sheet=Ring(), ops=ops))
            self.assertEqual(rings, [ring])


class Words(unittest.TestCase):
    def test_every_sentence_of_the_card_is_in_the_pc_s_six_languages(self):
        import ast
        tree = ast.parse((shared_files.LIB / 'why_not.py').read_text(encoding='utf-8'))
        said = {n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 't' and n.args and isinstance(n.args[0], ast.Constant)}
        only_phone = {'It won\u2019t give us the picture.', 'The site refused this channel', 'This channel did not start', 'Channels can be off air for a few minutes.', 'Phones can\u2019t stream a whole season, but you can download it.'}
        for file in sorted((ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language').glob('*/strings.po')):
            text = file.read_text(encoding='utf-8')
            self.assertEqual([x for x in sorted(said - only_phone) if 'msgid "%s"' % x not in text], [], file.parent.name)


class Live(unittest.TestCase):
    def test_reasons(self):
        self.assertEqual(w.live_reason(['u'], net=lambda: True, ask=lambda u: 403), 'offline')
        self.assertEqual(w.live_reason(['u', 'v'], net=lambda: False, ask=lambda u: 403), 'refused')
        self.assertEqual(w.live_reason(['u', 'v'], net=lambda: False, ask={'u': 403, 'v': 200}.get), '')
        self.assertEqual(w.live_reason([], net=lambda: False), '')

    def test_the_card(self):
        made = []
        def factory(cards, title, sub, art, verb=''): made.append((title, sub, art, verb)); made.append(Card(1)); return made[-1]
        self.assertTrue(w.live({'label': 'NASA TV', 'logo': 'nasa.png'}, 'refused', factory))
        self.assertEqual(made[0], ('NASA TV', 'Live', {'poster': 'nasa.png', 'fit': '1'}, 'live'))
        self.assertEqual(made[1].said[0][:3], ('The site refused this channel', 'It won’t give us the picture.', ['Try again', 'Close']))
        self.assertTrue(made[1].closed)


class LiveAddress(unittest.TestCase):
    def test_the_live_check_gives_our_own_name_unless_the_list_has_one(self):
        import web_name
        asked = []
        class Answer(object):
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with mock.patch.object(web_name.urllib.request, 'urlopen', lambda request, **kw: asked.append(request.get_header('User-agent')) or Answer()):
            self.assertEqual([w.status(u) for u in ('https://tv.example/a.m3u8', 'https://tv.example/a.m3u8|User-Agent=Box')], [200, 200])
        self.assertEqual(asked, [web_name.NAME, 'Box'])


if __name__ == '__main__':
    unittest.main()
