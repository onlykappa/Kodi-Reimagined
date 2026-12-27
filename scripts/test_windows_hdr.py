import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import own_pipeline as p  # noqa: E402
import own_play  # noqa: E402


def row(name, quality='4k', gb=10):
    return {'name': name, 'quality': quality, 'cache': p.CACHED, 'size_gb': gb, 'seeders': 10}


class HdrAndDolbyVision(unittest.TestCase):
    """Windows: Dolby Vision with no HDR10 layer goes after files that show right colours; the HDR bonus needs a display in HDR mode (unknown keeps it); other systems unchanged."""

    def order(self, rows, os_name='nt', fit=None):
        with mock.patch.object(p, '_os_name', types.SimpleNamespace(name=os_name)), mock.patch.object(p, 'size_gb', lambda i: i['size_gb']):
            return [i['name'] for i in p.rank(rows, fit=fit)]

    def test_dv_only_is_named_as_such(self):
        with mock.patch.object(p, '_os_name', types.SimpleNamespace(name='nt')):
            self.assertEqual([p.dv_risk({'name': n}) for n in ('Film.2160p.WEB-DL.DV.H265', 'Film.2160p.DoVi', 'Film.2160p.Dolby.Vision', 'Film.2160p.WEB-DL.DV.HDR10', 'Film.2160p.HDR.DV',
                                                                  'Film.2160p.UHD.HDR10+', 'Film.1080p.DTS-HD')], [1, 1, 1, 0, 0, 0, 0])

    def test_a_dv_only_4k_goes_after_a_plain_1080p(self):
        rows = [row('Film.2160p.WEB-DL.DV', '4k', 18), row('Film.1080p.WEB-DL', '1080p', 4)]
        self.assertEqual(self.order(rows), ['Film.1080p.WEB-DL', 'Film.2160p.WEB-DL.DV'])

    def test_a_dv_file_with_an_hdr10_layer_keeps_its_place(self):
        rows = [row('Film.2160p.WEB-DL.DV.HDR10', '4k', 18), row('Film.1080p.WEB-DL', '1080p', 4)]
        self.assertEqual(self.order(rows), ['Film.2160p.WEB-DL.DV.HDR10', 'Film.1080p.WEB-DL'])

    def test_other_systems_keep_the_old_order(self):
        rows = [row('Film.2160p.WEB-DL.DV', '4k', 18), row('Film.1080p.WEB-DL', '1080p', 4)]
        self.assertEqual(self.order(rows, 'posix'), ['Film.2160p.WEB-DL.DV', 'Film.1080p.WEB-DL'])

    def test_the_hdr_bonus_needs_a_display_in_hdr_mode(self):
        rows = [row('Film.2160p.WEB-DL', '4k', 10), row('Film.2160p.WEB-DL.HDR', '4k', 10)]
        self.assertEqual(self.order(rows, fit={'hdr': True})[0], 'Film.2160p.WEB-DL.HDR')
        self.assertEqual(self.order(rows, fit={}), ['Film.2160p.WEB-DL.HDR', 'Film.2160p.WEB-DL'])      # unknown: the bonus stays
        self.assertEqual(self.order(rows, fit={'hdr': False}), ['Film.2160p.WEB-DL', 'Film.2160p.WEB-DL.HDR'])      # SDR screen: no bonus, the order is the input order

    def test_display_hdr_reads_kodi_and_is_none_elsewhere(self):
        fake = types.ModuleType('xbmc')
        fake.getCondVisibility = lambda cond: cond == 'System.HasHDR'
        with mock.patch.dict(sys.modules, {'xbmc': fake}):
            with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='nt')):
                self.assertIs(own_play.display_hdr(), True)
                fake.getCondVisibility = lambda cond: False
                self.assertIs(own_play.display_hdr(), False)
            with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='posix')):
                self.assertIsNone(own_play.display_hdr())

    def test_the_fit_carries_the_display_state(self):
        with mock.patch.object(own_play, 'display_hdr', lambda: False):
            self.assertIs(own_play.connection_fit({'media_type': 'movie'})['hdr'], False)
        with mock.patch.object(own_play, 'display_hdr', lambda: None):
            self.assertNotIn('hdr', own_play.connection_fit({'media_type': 'movie'}))


if __name__ == '__main__':
    unittest.main()
