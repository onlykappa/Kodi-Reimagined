"""3D versions are left out before the card, the ranking and the link; the log says what kind of release played (release_kind)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import sys
import unittest

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline as o  # noqa: E402
import p2p_rules  # noqa: E402
import release_kind as r  # noqa: E402


class Names(unittest.TestCase):
    def test_versions_in_3d(self):
        for name in ('Mad.Max.Fury.Road.2015.1080p.3D.HSBS.BluRay.x264', 'Mad Max Fury Road (2015) 3D Half-SBS 1080p', 'Mad.Max.Fury.Road.2015.3D.1080p.BluRay.H-SBS', 'Mad.Max.Fury.Road.2015.1080p.BluRay.SBS.x264',
                     'Mad Max Fury Road 2015 3D H-OU 1080p', 'Mad.Max.Fury.Road.3D.2015.1080p.BluRay.x264', 'Mad.Max.Fury.Road.2015.BD3D.1080p', 'Mad.Max.Fury.Road.2015.1080p.MVC.Remux', 'Mad.Max.Fury.Road.2015.1080p.mk3d',
                     'Mad.Max.Fury.Road.2015.1080p.3-D.BluRay', 'Mad.Max.Fury.Road.2015.1080p.3D.TAB', 'Mad.Max.Fury.Road.2015.Half.OU.1080p', '[site.org] Mad Max: Fury Road 2015 1080p Side-by-Side'):
            self.assertTrue(r.three_d(name, ['Mad Max: Fury Road']), name)
            if '3D.2015' not in name:
                self.assertTrue(r.three_d(name), name)      # also without knowing the title

    def test_films_that_are_only_called_so(self):
        for name, title in (('Step.Up.3D.2010.1080p.BluRay.x264', 'Step Up 3D'), ('Step.Up.3D.2010.1080p.BluRay.x264', 'Step Up 3'), ('Spy.Kids.3-D.Game.Over.2003.1080p', 'Spy Kids 3-D: Game Over'),
                            ('Piranha 3D 2010 720p BluRay', 'Piranha 3D'), ('Ou.sont.passees.2020.1080p.FRENCH', 'Ou sont passees'), ('Le.Tab.2019.1080p.OU.WEB', 'Le Tab'), ('Mad.Max.Fury.Road.2015.1080p.BluRay-3DMAN', 'Mad Max: Fury Road')):
            self.assertFalse(r.three_d(name, [title]), name)
            self.assertFalse(r.three_d(name), name)
        self.assertTrue(r.three_d('Step.Up.3D.2010.3D.HSBS.1080p', ['Step Up 3D']))

    def test_episodes(self):
        self.assertFalse(r.three_d('Running.Man.S01E500.SBS.1080p.WEB'))          # the channel
        self.assertFalse(r.three_d('Bones.S02E05.The.3D.Printer.1080p.WEB'))
        self.assertTrue(r.three_d('Planet.S01E05.1080p.3D.BluRay'))
        self.assertTrue(r.three_d('Planet.S01E05.HSBS.1080p'))

    def test_the_log_line_has_no_title(self):
        self.assertEqual(r.kind('Mad.Max.Fury.Road.2015.1080p.3D.Half-SBS.BluRay.x264-GROUP', ['Mad Max: Fury Road']), '1080p 3d half-sbs bluray x264')
        self.assertEqual(r.kind('[Group] Bleach - 12 [1080p][HEVC][CHS]', ['Bleach']), '1080p hevc chs')
        self.assertEqual(r.kind('Something else'), 'no words about it')


class AfterTheStart(unittest.TestCase):
    def test_a_picture_that_is_not_what_the_box_said_is_logged_once(self):
        import open_trace
        said = 'Kodi iOS open: the picture is 4k, the box said sd'
        self.assertEqual(open_trace.compare('debrid sd', '4K'), said)
        self.assertEqual([open_trace.compare(k, v) for k, v in (('debrid 1080p', '1080'), ('hosted sd', '576'), ('other 720p', '720'), ('debrid ?', '4K'), ('', '1080'), ('debrid sd', ''))], [None] * 6)
        lines = []
        kodi = type('K', (), {'sleep': staticmethod(lambda ms: None), 'getInfoLabel': staticmethod(lambda label: '4K')})
        open_trace.look('debrid sd', lines.append, kodi).join(5)
        self.assertEqual(lines, [said])

    def test_kodi_shows_one_picture_when_only_3d_exists_and_a_choice_stays(self):
        import json
        for at, wanted in ((0, 2), (1, 1), (100, 100)):
            box = {'v': at}

            def rpc(text, box=box):
                call = json.loads(text)
                if call['method'] == 'Settings.SetSettingValue':
                    box['v'] = call['params']['value']
                    return json.dumps({'result': True})
                return json.dumps({'result': {'value': box['v']}})
            r.one_picture(type('K', (), {'executeJSONRPC': staticmethod(rpc)}))
            self.assertEqual(box['v'], wanted)


def row(name, quality='1080p', cache=o.CACHED):
    return {'name': name, 'quality': quality, 'size': 5, 'seeders': 50, 'cache': cache, 'torrent_hash': '%040x' % abs(hash(name))}


THREE = row('Avatar.3D.2009.1080p.BluRay.x264')
FLAT = row('Avatar.2009.1080p.BluRay.x264', cache=o.UNCACHED)


class Choice(unittest.TestCase):
    request = {'media_type': 'movie', 'title': 'Avatar', 'year': '2009'}

    def run_it(self, rows, answer='1080p', starts=True):
        shown, tried = [], []

        def choose(ranked):
            shown.append([i['name'] for i in ranked])
            return answer

        def resolve(item, request, token, cancel=None, timeout=0):
            tried.append(item['name'])
            return 'https://x/y' if starts else ''
        return o.run(self.request, None, [object()], 't', resolve, choose=choose, saved=rows, log=lambda text: None), shown, tried

    def test_it_is_not_on_the_card_and_not_tried(self):      # a stored 3D version stood before the one that must still be fetched
        result, shown, tried = self.run_it([THREE, FLAT])
        self.assertEqual((result.item['name'], shown, tried), (FLAT['name'], [[FLAT['name']]], [FLAT['name']]))

    def test_it_is_used_when_there_is_nothing_else(self):
        self.assertEqual(self.run_it([THREE])[0].kind, o.PLAY)

    def test_only_the_file_inside_says_it(self):      # review H19: the release is called 1080p, the file in it HSBS
        inside = dict(THREE, name='Avatar.2009.1080p.BluRay.x264', file_name='Avatar.2009.1080p.HSBS.mkv')
        result, shown, tried = self.run_it([inside, FLAT])
        self.assertEqual((shown, tried), ([[FLAT['name']]], [FLAT['name']]))
        self.assertEqual([i['name'] for i in p2p_rules.rank([dict(inside, seeders=900), dict(FLAT)])], [FLAT['name']])

    def test_each_name_is_read_by_itself(self):      # the title stands in both names: the second one is no word about the picture
        self.assertFalse(r.stereo({'name': 'Step Up 3D 1080p WEB-DL', 'file_name': 'Step Up 3D 1080p.mkv'}, ['Step Up 3D']))
        self.assertTrue(r.stereo({'name': '', 'file_name': 'Step Up 3D 1080p H-SBS.mkv'}, ['Step Up 3D']))
        self.assertFalse(r.stereo({}, ['Step Up 3D']))

    def test_the_peers_too(self):
        strong = dict(THREE, name='Avatar.2009.1080p.3D.HSBS', seeders=900)
        self.assertEqual([i['name'] for i in p2p_rules.rank([strong, dict(FLAT)])], [FLAT['name']])


if __name__ == '__main__':
    unittest.main()
