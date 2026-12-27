"""AllDebrid's NO_SERVER on every try is its VPN block (PC 2026-12-18, ProtonVPN on): the person is told that, not "your streaming service said no"."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import alldebrid
import own_pipeline
import own_play

ROWS = [{'hash': 'h%d' % n, 'quality': '4k', 'cache': own_pipeline.UNCHECKED, 'provider': 'p', 'size': 1} for n in range(3)]


def refusing(*codes):
    codes = list(codes)

    def resolve_fn(item, request, token, cancel=None, timeout=None):
        raise alldebrid.Problem('no', code=codes.pop(0))
    return resolve_fn


class Block(unittest.TestCase):
    def test_no_server_on_every_try_is_the_vpn_block(self):
        result = own_pipeline.resolve(ROWS, None, 't', refusing('NO_SERVER', 'NO_SERVER', 'NO_SERVER'), clock=lambda: 0.0)
        self.assertTrue(result.refused)
        self.assertEqual(own_pipeline.refusal(result), 'vpn_blocked')

    def test_other_refusals_stay_service_refused(self):
        result = own_pipeline.resolve(ROWS, None, 't', refusing('NO_SERVER', 'MAGNET_TOO_MANY', 'NO_SERVER'), clock=lambda: 0.0)
        self.assertTrue(result.refused)
        self.assertEqual(own_pipeline.refusal(result), 'service_refused')

    def test_the_text_names_the_vpn_and_where_to_allow_it(self):
        text = own_play.no_service_text('vpn_blocked', 'tunnel', True)
        self.assertEqual(text, 'AllDebrid blocks this VPN. Allow it at alldebrid.com/vpn, or turn the VPN off to stream through AllDebrid.')
        self.assertTrue(own_play.no_service_text('service_refused', 'tunnel', True).startswith('Your streaming service said no'))


if __name__ == '__main__':
    unittest.main()
