"""The feed behind gostreameast.one (own_strm) and its extractor (own_sources.GolyGoals)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'scripts'))
import own_sources as o  # noqa: E402
import own_strm  # noqa: E402

# a small feed made with the real key and table (AES-256-GCM, 12 byte nonce, reversed and letter-swapped base64)
FEED_TEXT = 'k1cCyg0NEUu9Pdofnf92E9tfrmH7KtIuoaiaT0qrXIMw6YmnNGAOBAXGDOVpnRMY8hO5z7ZY9roWWpTPoi0SjTgh8W9FdX92Lom_j0iFcjoQZkuOg4WlX5gngBDmKQ947-Mt-UexP-Of6tVIpMFQcZkdEsh8QmhLdLiYdc_x7vndMKhbt1wNX_Ad0sXDvV_CKDoKpW-5KbAOPU4Pt2KGzL1MbxfcqeIky-J9L-IXZ_asrPKYvT1ssBADLMiMD-DoSEMhDWyLjVo6UFsxejX9_1pTw0cnF9npwrRtOq405DSZ8mfcODpDz1gZ89pTSvM3Ko0Fkvi03GxWhW6FAAvtsGimx9WZxDlu-smJoKVT6B0nT0Yu9LqR1Ct25sm3FF5rNSxQRNdIiyTIxoK72Y0-L2t-jQJkR3NTJuoQaZKebrtLZs0V3vSfjFo6w9tlbTFG_gZgUe9Dt_yhzBxx1h-MlTbo3lxGYTlyMM7V-5SEew6UZaEW2EurYVX2JY8bdt53hSIQjQbPJKDL7zC2A6LM_va09O-OTQF1E301_8B9PzCeEWn7zrvjqFn-5DroVmd1Ax9mx477qb7XwqighMGYvGCBpWFWHapjWT_PA36mE5qMcvBy1iGViBuG3sTsSzLuD6lNxgyW038zGH0UmIoJ1zsuY1eMFZXFxodBlPr_iIBDMlRMM'

PLAYLIST = '#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:2.0,\nseg1.ts\n'


class Decode(unittest.TestCase):
    def test_a_feed_made_with_the_real_key_is_read(self):
        data = own_strm.decode(FEED_TEXT)
        self.assertEqual([m['title'] for m in data['matches']], ['Team A at Team B', 'Later'])

    def test_plain_json_passes_and_garbage_is_a_value_error(self):
        self.assertEqual(own_strm.decode('{"matches": []}'), {'matches': []})
        for bad in ('', 'k1', 'k1!!!!', FEED_TEXT[:-5], 'k1' + FEED_TEXT[2:][::-1], 'k1' + 'A' * 100):
            with self.assertRaises(ValueError):
                own_strm.decode(bad)

    def test_a_changed_byte_fails_the_tag(self):
        text = FEED_TEXT[:40] + ('a' if FEED_TEXT[40] != 'a' else 'b') + FEED_TEXT[41:]
        with self.assertRaises(ValueError):
            own_strm.decode(text)

    def test_aes_gcm_matches_the_published_test_vector(self):
        # NIST GCM test case 15 (256 bit key, 12 byte nonce, no associated data)
        key = bytes.fromhex('feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308')
        nonce = bytes.fromhex('cafebabefacedbaddecaf888')
        cipher = bytes.fromhex('522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662898015ad')
        tag = bytes.fromhex('b094dac5d93471bdec1a502270e3cc6c')
        plain = bytes.fromhex('d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b391aafd255')
        self.assertEqual(own_strm.gcm_decrypt(key, nonce, cipher + tag), plain)


class Extractor(unittest.TestCase):
    def fetch(self, url, headers=None):
        if url.startswith(own_strm.FEED):
            return url, FEED_TEXT
        if url == 'https://gooz.example.net/new-stream-embed/9':
            return url, '<script>player(window.atob("aHR0cHM6Ly9ob3N0LmV4YW1wbGUubmV0L3BsYXlsaXN0Lm0zdTg="))</script>'
        if url == 'https://host.example.net/playlist.m3u8':
            return url, PLAYLIST
        raise ValueError('not found ' + url)

    def test_only_live_games_with_streams_are_listed(self):
        events = o.GolyGoals().events(self.fetch)
        self.assertEqual([e['title'] for e in events], ['Team A at Team B'])
        self.assertEqual(events[0]['start'], 1796482800.0)

    def test_a_streameast_embed_is_walked_to_its_playlist(self):
        ext = o.GolyGoals()
        event = ext.events(self.fetch)[0]
        with unittest.mock.patch.object(o.si, 'public_url', lambda url: True):
            found = ext.streams(event, self.fetch)
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]['address'], found[0]['language']), ('https://host.example.net/playlist.m3u8', 'English'))
        self.assertIn('#EXTM3U', found[0]['body'])

    def test_it_is_one_of_the_extractors(self):
        self.assertIn(o.GolyGoals, o.EXTRACTORS)
        keys = [e.key for e in o.EXTRACTORS]
        self.assertEqual(len(keys), len(set(keys)), 'two extractors share a key, so their results, rest timers and source ids collide')


if __name__ == '__main__':
    import unittest.mock  # noqa: F401
    unittest.main()
