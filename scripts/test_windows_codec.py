import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import gpu_probe  # noqa: E402
import own_pipeline as p  # noqa: E402
import own_play  # noqa: E402


def row(name, quality, gb):
    return {'name': name, 'quality': quality, 'cache': p.CACHED, 'size_gb': gb, 'seeders': 10}


class CodecRule(unittest.TestCase):
    """Windows: AV1 (unless the card decodes it) and 10-bit H.264 may decode in software. At 4K they go after files that decode in hardware; at lower resolutions they only lose ties."""

    def order(self, rows, os_name='nt', fit=None):
        with mock.patch.object(p, '_os_name', types.SimpleNamespace(name=os_name)), mock.patch.object(p, 'size_gb', lambda i: i['size_gb']):
            return [i['name'] for i in p.rank(rows, fit=fit)]

    def risk(self, name, quality, fit=None):
        with mock.patch.object(p, '_os_name', types.SimpleNamespace(name='nt')):
            return p.codec_risk({'name': name, 'quality': quality}, fit)

    def test_levels(self):
        self.assertEqual([self.risk('F.2160p.AV1', '4k'), self.risk('F.1080p.AV1', '1080p'), self.risk('S.1080p.10bit.x264', '1080p'), self.risk('S.1080p.Hi10P', '1080p'),
                          self.risk('S.1080p.10bit.x265', '1080p'), self.risk('F.2160p.HEVC.HDR10', '4k'), self.risk('F.1080p.x264', '1080p')], [2, 1, 1, 1, 0, 0, 0])

    def test_av1_is_fine_when_the_card_is_known_to_decode_it(self):
        self.assertEqual((self.risk('F.2160p.AV1', '4k', {'av1': True}), self.risk('F.2160p.AV1', '4k', {'av1': False}), self.risk('F.2160p.AV1', '4k', {})), (0, 2, 2))

    def test_hi10p_stays_risky_even_with_an_av1_card(self):
        self.assertEqual(self.risk('S.1080p.Hi10P', '1080p', {'av1': True}), 1)

    def test_a_4k_av1_goes_after_a_hardware_1080p(self):
        rows = [row('F.2160p.AV1', '4k', 6), row('F.1080p.x264', '1080p', 4)]
        self.assertEqual(self.order(rows), ['F.1080p.x264', 'F.2160p.AV1'])
        self.assertEqual(self.order(rows, fit={'av1': True}), ['F.2160p.AV1', 'F.1080p.x264'])

    def test_at_1080p_it_only_loses_the_tie(self):
        rows = [row('F.1080p.AV1', '1080p', 3), row('F.1080p.x265', '1080p', 3), row('F.720p.x264', '720p', 1)]
        self.assertEqual(self.order(rows), ['F.1080p.x265', 'F.1080p.AV1', 'F.720p.x264'])

    def test_other_systems_keep_the_old_order(self):
        rows = [row('F.2160p.AV1', '4k', 6), row('F.1080p.x264', '1080p', 4)]
        self.assertEqual(self.order(rows, 'posix'), ['F.2160p.AV1', 'F.1080p.x264'])


class GpuProbe(unittest.TestCase):
    def test_cards_with_av1_hardware_decode(self):
        yes = ['Intel(R) Iris(R) Xe Graphics', 'Intel(R) Arc(TM) A370M Graphics', 'Intel(R) UHD Graphics 770', 'NVIDIA GeForce RTX 3060 Laptop GPU', 'NVIDIA GeForce RTX 5070',
               'NVIDIA RTX A2000', 'AMD Radeon RX 6600', 'AMD Radeon RX 7900 XT']
        no = ['Intel(R) UHD Graphics 620', 'NVIDIA GeForce RTX 2060', 'NVIDIA GeForce GTX 1650', 'AMD Radeon RX 580', 'AMD Radeon(TM) Graphics', 'Meta Virtual Monitor',
              'Microsoft Basic Display Adapter']
        self.assertEqual([n for n in yes if not gpu_probe.av1_capable([n])], [])
        self.assertEqual([n for n in no if gpu_probe.av1_capable([n])], [])

    def test_any_capable_adapter_counts(self):
        self.assertTrue(gpu_probe.av1_capable(['Meta Virtual Monitor', 'Intel(R) Iris(R) Xe Graphics']))

    def run_probe(self, names):
        window = types.SimpleNamespace(props={}, setProperty=lambda k, v: window.props.__setitem__(k, v))
        lines = []
        gpu_probe.run(None, types.SimpleNamespace(waitForAbort=lambda t: False), lines.append, window=window, names=lambda: names, wait=0)
        return window.props, lines

    def test_the_property_is_set_when_adapters_are_read(self):
        self.assertEqual(self.run_probe(['Intel(R) Iris(R) Xe Graphics'])[0], {'KodiIOS.GpuAv1': '1'})
        self.assertEqual(self.run_probe(['NVIDIA GeForce GTX 1650'])[0], {'KodiIOS.GpuAv1': '0'})

    def test_nothing_is_set_when_adapters_cannot_be_read(self):
        props, lines = self.run_probe([])
        self.assertEqual(props, {})
        self.assertTrue(any('stays unknown' in t for t in lines))

    def test_the_log_never_names_the_card(self):
        self.assertFalse(any('Iris' in t for t in self.run_probe(['Intel(R) Iris(R) Xe Graphics'])[1]))


class FitCarriesTheCard(unittest.TestCase):
    def fit(self, value):
        fake = types.ModuleType('xbmcgui')
        fake.Window = lambda i: types.SimpleNamespace(getProperty=lambda k: value)
        with mock.patch.dict(sys.modules, {'xbmcgui': fake}), mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='nt')), mock.patch.object(own_play, 'display_hdr', lambda: None):
            return own_play.connection_fit({'media_type': 'movie'})

    def test_known_and_unknown(self):
        self.assertIs(self.fit('1')['av1'], True)
        self.assertIs(self.fit('0')['av1'], False)
        self.assertIs(self.fit('')['av1'], False)


if __name__ == '__main__':
    unittest.main()
