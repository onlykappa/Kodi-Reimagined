"""The phone's quality card says what Windows' card says after hosted files (approved board v1.5/mobile-02-quality-hosted), with no P2P choice anywhere."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.path.insert(0, str(shared_files.LIB))

import hosted_vpn
import p2p_cards
import p2p_switch
import pages
import portrait
import stream_quality


class Card(object):
    def __init__(self, *answers):
        self.answers, self.said = list(answers), []

    def cancelled(self):
        return False

    def message(self, heading, body, buttons, **more):
        self.said.append((heading, body, buttons))
        return self.answers.pop(0) if self.answers else 0

    def close(self):
        pass


class Window(unittest.TestCase):
    def test_every_message_button_is_on_the_phone_card_and_the_boxes_step_aside(self):
        root = ET.fromstring(pages.stream_quality_sheet(portrait).encode())
        ids = {int(c.get('id')) for c in root.iter('control') if c.get('id')}
        self.assertTrue(set(stream_quality.MESSAGE_IDS + stream_quality.SERVICE_IDS + (stream_quality.LIST_CANCEL,)) <= ids)
        shown = [v.text for v in root.iter('visible') if v.text and 'Window().Property(busy)' in v.text]
        self.assertTrue(shown and all('String.IsEmpty(Window().Property(msg))' in text for text in shown if text.startswith(('!String.IsEmpty(Window().Property(busy))', 'String.IsEmpty(Window().Property(busy))'))))


class Last(unittest.TestCase):
    def say(self, current, signed, why='no_hosted'):
        card = Card()
        ops = types.SimpleNamespace(state=lambda: p2p_switch.OFF, remember=lambda v: None, signed=lambda: list(signed), current=lambda: current)
        with patch.object(p2p_switch, 'windows', lambda: False):
            took = p2p_cards.last_resort({'title': 'A film'}, types.SimpleNamespace(kind='none', why=why), sheet=card, ops=ops)
        self.assertTrue(took)
        return card.said[0]

    def test_not_signed_in(self):
        self.assertEqual(self.say('', ()), ('No hosted file found', 'Pick another stream.', ['Sign in to a debrid service', 'Not now']))

    def test_signed_in_with_one_other_service_and_with_none(self):
        heading, body, buttons = self.say('debrid', ('debrid', 'torbox'))
        self.assertEqual((heading, body, buttons), (p2p_cards.LAST_RESORT, 'Nothing was found with AllDebrid or as a hosted file.', ['Try TorBox', 'Not now']))
        self.assertEqual(self.say('debrid', ('debrid',))[2], ['Not now'])


class Failed(unittest.TestCase):
    def test_a_stream_that_failed_and_a_title_with_nothing(self):
        sys.path.append(str(shared_files.BOOT))
        import source_watch
        for no_sources, pressed, answer, buttons in ((False, 1, 'another', ['Try another version', 'Try again', 'Close']), (True, 1, 'again', ['Try again', 'Close'])):
            card = Card(pressed)
            self.assertEqual(source_watch.phone_failed(no_sources, {'title': 'A film'}, types.SimpleNamespace(sheet=lambda values: card)), answer)
            self.assertEqual(card.said[0][2], buttons)


class Vpn(unittest.TestCase):
    def test_a_phone_says_it_on_the_card_and_never_looks_for_an_engine(self):
        card = Card(2)
        ops = hosted_vpn.Ops(sheet=card, phone=True)
        with patch.object(hosted_vpn.Ops, 'engine_up', side_effect=AssertionError('no engine on a phone')):
            hosted_vpn.show({'title': 'A film'}, ops)
        self.assertEqual(card.said, [(hosted_vpn.OFF_TITLE, hosted_vpn.OFF_BODY + '\n' + hosted_vpn.HOME_LINE, ['Try again', 'Close'])])


if __name__ == '__main__':
    unittest.main()
