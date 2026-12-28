"""The VPN reminder for torrent add-ons (board addon-windows-08): which add-ons, the few lines in their program, when it asks and what the card's buttons do.

A pretend add-ons folder and a pretend Kodi only; no add-on is run in Kodi, nothing is asked over the internet."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(BOOT), str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/windows/ui')]
import install_card                                       # noqa: E402
import vpn_gate                                           # noqa: E402
import vpn_remind                                         # noqa: E402

ADDON_XML = ('<?xml version="1.0"?><addon id="%s" name="%s" version="1.0.0"><requires><import addon="xbmc.python" version="3.0.0"/>%s</requires>'
             '<extension point="xbmc.python.pluginsource" library="default.py"><provides>%s</provides></extension></addon>')
PLAIN = b'import sys\nprint(sys.argv)\n'
ENGINE = b'import sys\n\ndef play(magnet):\n    return "plugin://plugin.video.elementum/play?uri=" + magnet\n'


class Folder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.addons, self.state = self.home / 'addons', self.home / 'state'
        self.addons.mkdir()

    def addon(self, ident, code=PLAIN, needs=(), provides='video', name=None):
        folder = self.addons / ident
        folder.mkdir()
        (folder / 'addon.xml').write_text(ADDON_XML % (ident, name or ident, ''.join('<import addon="%s"/>' % n for n in needs), provides), encoding='utf-8')
        (folder / 'default.py').write_bytes(code)
        return folder / 'default.py'

    def book(self, shipped=()):
        return vpn_remind.Reminders(str(self.addons), str(self.state), shipped)


class Which(Folder):
    def test_on_for_add_ons_that_use_torrents_off_for_the_rest(self):
        self.addon('plugin.video.torrenter2', ENGINE)
        self.addon('plugin.video.needs', needs=['plugin.video.torrest'])
        self.addon('plugin.video.own', b'import libtorrent\n')
        self.addon('plugin.video.vstream')
        self.addon('plugin.video.debrid', b'def resolve():\n    return "magnet:?xt=urn:btih:abc"\n')      # a magnet alone goes to a debrid service
        book = self.book()
        self.assertEqual({i: book.on(i) for i in sorted(os.listdir(str(self.addons)))},
                         {'plugin.video.debrid': False, 'plugin.video.needs': True, 'plugin.video.own': True, 'plugin.video.torrenter2': True, 'plugin.video.vstream': False})

    def test_built_in_add_ons_and_other_kinds_have_nothing_to_do_with_it(self):
        self.addon('plugin.video.elementum', ENGINE)          # its own, stricter rule
        self.addon('plugin.video.themoviedb.helper', ENGINE)      # came with the app (POV no longer does: since 1.4 it is the person's own)
        self.addon('plugin.audio.radio', ENGINE, provides='audio')
        self.addon('plugin.video.brought', ENGINE)
        book = self.book(shipped=['plugin.video.brought'])
        for ident in os.listdir(str(self.addons)):
            self.assertIsNone(book.on(ident), ident)
        self.assertEqual(book.sync(), [])

    def test_the_row_flips_it_either_way_and_the_choice_stays(self):
        torrent, plain = self.addon('plugin.video.t', ENGINE), self.addon('plugin.video.p')
        book = self.book()
        book.choose('plugin.video.t', False)
        book.choose('plugin.video.p', True)
        self.assertEqual((book.on('plugin.video.t'), book.on('plugin.video.p')), (False, True))
        self.assertEqual(torrent.read_bytes(), ENGINE)
        self.assertIn(vpn_remind.BEGIN, plain.read_bytes())
        self.assertEqual(self.book().on('plugin.video.p'), True)


class Lines(unittest.TestCase):
    SHAPES = [b'import sys\nprint(1)\n',
              b'# -*- coding: utf-8 -*-\r\n"""An add-on."""\r\nfrom __future__ import absolute_import\r\n\r\nimport sys\r\n',
              b'\xef\xbb\xbfimport sys\n',
              b'#!/usr/bin/python\n\n@decorator\ndef main():\n    pass\n\nmain()',
              b'# -*- coding: latin-1 -*-\nname = "caf\xe9"\n']

    def test_they_go_in_after_the_header_and_come_out_byte_for_byte(self):
        for data in self.SHAPES:
            out = vpn_remind.with_block(data, 'plugin.video.t')
            self.assertIsNotNone(out, data)
            compile(out, 'addon', 'exec')
            self.assertEqual(vpn_remind.without_block(out), data)
            self.assertEqual(vpn_remind.with_block(out, 'plugin.video.t'), out)       # once, however often

    def test_a_program_that_cannot_take_them_is_left_alone(self):
        for data in (b'print "python two"\n', b'"""only words"""\n', b''):
            self.assertIsNone(vpn_remind.with_block(data, 'plugin.video.t'), data)
        half = vpn_remind.BEGIN + b'\nimport sys\n'                                  # no end marker: nothing is cut away
        self.assertEqual(vpn_remind.without_block(half), half)


class UpdatedAddon(Folder):
    def test_the_lines_come_back_after_an_update_and_a_new_add_on_gets_them(self):
        program = self.addon('plugin.video.t', ENGINE)
        book = self.book()
        self.assertEqual(book.sync(), ['plugin.video.t'])
        self.assertEqual(book.sync(), [])
        before = book.signature()
        program.write_bytes(ENGINE)                                                  # Kodi put a new version in
        os.utime(str(program.parent / 'addon.xml'), (1000, 1000))
        self.assertNotEqual(book.signature(), before)
        self.assertEqual(book.sync(), ['plugin.video.t'])


class Kodi:
    """What the add-on's program sees: the focused item, the window properties and the card's answer."""

    def __init__(self, answer='go', **item):
        self.props, self.ran, self.answer, self.item = {}, [], answer, item
        kodi = self

        class Window:
            def __init__(self, ident):
                pass

            def getProperty(self, key):
                return kodi.props.get(key, '')

            def setProperty(self, key, value):
                kodi.props[key] = value

            def clearProperty(self, key):
                kodi.props.pop(key, None)

        class Monitor:
            def waitForAbort(self, seconds):
                return False

        def run(text):
            kodi.ran.append(text)
            token = text.split(',')[3]
            kodi.props[vpn_gate.ANSWER + token] = kodi.answer

        self.resolved = []
        self.modules = {'xbmc': types.SimpleNamespace(getInfoLabel=lambda key: kodi.item.get(key, ''), executebuiltin=run, Monitor=Monitor),
                        'xbmcgui': types.SimpleNamespace(Window=Window, ListItem=lambda: None),
                        'xbmcplugin': types.SimpleNamespace(setResolvedUrl=lambda handle, ok, item: kodi.resolved.append((handle, ok)))}

    def open(self, url, seen=False, folder='', **item):
        self.item = dict(item, **{'Container.FolderPath': folder})
        base, mark, query = url.partition('?')
        look = seen if callable(seen) else lambda: seen
        with patch.dict(sys.modules, self.modules):
            return vpn_gate.allow('plugin.video.t', [base, '7', mark + query], seen=look)


def movie(url):
    return {'ListItem.FolderPath': url, 'ListItem.FileNameAndPath': url, 'ListItem.DBTYPE': 'movie'}


BASE = 'plugin://plugin.video.t/'
FILM = BASE + 'movie?id=1'
SOURCE = BASE + 'play?src=2'
PLAYABLE = {'ListItem.FileNameAndPath': SOURCE, 'ListItem.Property(IsPlayable)': 'true'}


class WhenItAsks(unittest.TestCase):
    def test_never_for_the_add_ons_menus(self):
        kodi = Kodi()
        self.assertTrue(kodi.open(BASE))
        menu = BASE + 'movies/popular'
        self.assertTrue(kodi.open(menu, **{'ListItem.FolderPath': menu, 'ListItem.Label': 'Popular'}))
        settings = BASE + 'settings'
        self.assertTrue(kodi.open(settings, **{'ListItem.FileNameAndPath': settings}))
        self.assertTrue(kodi.open(BASE + 'torrents/list'))                             # a widget's listing
        self.assertEqual(kodi.ran, [])

    def test_a_film_a_source_and_a_search_are_asked_about(self):
        for url, item in ((FILM, movie(FILM)), (SOURCE, PLAYABLE), (BASE + 'search', {'ListItem.FolderPath': BASE + 'search'}), (BASE + 'play?src=9', {})):
            kodi = Kodi()
            self.assertTrue(kodi.open(url, **item), url)
            self.assertEqual(len(kodi.ran), 1, url)
            self.assertTrue(kodi.ran[0].startswith('RunScript(service.kodi.windows.bootstrap,vpn_gate,plugin.video.t,'), url)

    def test_adapters_that_cannot_be_read_count_as_no_vpn_so_the_card_shows(self):
        def unreadable():
            raise OSError('no adapter list')
        kodi = Kodi(answer='stop')
        self.assertFalse(kodi.open(FILM, seen=unreadable, **movie(FILM)))
        self.assertEqual(len(kodi.ran), 1)

    def test_with_a_vpn_seen_there_is_no_card(self):
        kodi = Kodi()
        self.assertTrue(kodi.open(FILM, seen=True, **movie(FILM)))
        self.assertEqual(kodi.ran, [])

    def test_the_answer_covers_that_videos_own_list_and_the_next_press_is_asked_again(self):
        kodi = Kodi()
        self.assertTrue(kodi.open(FILM, **movie(FILM)))
        self.assertTrue(kodi.open(SOURCE, folder=FILM, **PLAYABLE))                    # a source inside the film's list
        self.assertTrue(kodi.open(BASE + 'play?next=1'))                               # the add-on going on by itself
        self.assertEqual(len(kodi.ran), 1)
        self.assertTrue(kodi.open(FILM, folder=BASE + 'movies', **movie(FILM)))        # the same film pressed again: next time
        self.assertEqual(len(kodi.ran), 2)

    def test_back_or_close_stops_the_add_on(self):
        kodi = Kodi(answer='stop')
        self.assertFalse(kodi.open(SOURCE, **PLAYABLE))
        self.assertEqual(kodi.resolved, [(7, False)])
        self.assertFalse(kodi.open(SOURCE, **PLAYABLE))                                # and nothing was remembered
        self.assertEqual(len(kodi.ran), 2)

    def test_the_lines_in_the_program_stop_it_on_no_and_carry_on_when_anything_fails(self):
        program = vpn_remind.with_block(b'ran.append(1)\n', 'plugin.video.t')
        for allowed, ran in ((True, [1]), (False, [])):
            out = []
            modules = {'xbmcaddon': types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda key: str(BOOT))),
                       'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: path)}
            with patch.dict(sys.modules, modules), patch('runpy.run_path', lambda path: {'allow': lambda ident: allowed}):
                try:
                    exec(compile(program, 'addon', 'exec'), {'ran': out})
                except SystemExit:
                    pass
            self.assertEqual(out, ran)
        out = []
        with patch.dict(sys.modules, {'xbmcaddon': None}):                              # our app is gone, or anything else
            exec(compile(program, 'addon', 'exec'), {'ran': out})
        self.assertEqual(out, [1])


class TheCard(unittest.TestCase):
    def run_flow(self, presses, vpn=(False,), playing=False, torrents=True):
        shown, seen, off = [], list(vpn), []

        class Env:
            def ask(self, spec):
                shown.append(spec)
                return presses.pop(0)

            def show(self, spec, seconds):
                shown.append(spec)

            def vpn_on(self):
                return seen.pop(0)

            def never_again(self):
                off.append(True)
        return vpn_remind.flow(Env(), 'Torrenter', '', playing, torrents), shown, off

    def test_the_first_card_has_the_boards_words_and_buttons(self):
        answer, shown, off = self.run_flow([1])
        self.assertEqual((answer, off), ('go', []))
        card = shown[0]
        self.assertEqual(card['title'], 'Use a VPN with Torrenter?')
        self.assertEqual(card['body'], "Torrenter gets its videos from other people's computers (torrents). They can see your home address, and no VPN seems to be on.")
        self.assertEqual((card['buttons'], card['link']), (['Turn on my VPN first', 'Stream directly anyway'], "Don't ask again for Torrenter"))
        self.assertEqual(install_card.focus_of(card), install_card.TOP)

    def test_an_add_on_without_torrents_gets_the_other_sentence_and_the_same_buttons(self):
        """Board addon-windows-08b: the reminder switched on by hand."""
        card = self.run_flow([1], torrents=False)[1][0]
        self.assertEqual(card['body'], 'Torrenter plays videos over the internet. Your internet provider can see which sites it uses, and no VPN seems to be on.')
        self.assertEqual((card['title'], card['buttons'], card['link']),
                         ('Use a VPN with Torrenter?', ['Turn on my VPN first', 'Stream directly anyway'], "Don't ask again for Torrenter"))

    def test_dont_ask_again_turns_it_off_and_carries_on_and_back_plays_nothing(self):
        self.assertEqual(self.run_flow([2])[0::2], ('go', [True]))
        self.assertEqual(self.run_flow([None])[0::2], ('stop', []))

    def test_check_again_waits_until_a_vpn_is_seen_then_carries_on(self):
        answer, shown, _off = self.run_flow([0, 0, 0], vpn=(False, True), playing=True)
        self.assertEqual(answer, 'go')
        self.assertEqual([c['title'] for c in shown], ['Use a VPN with Torrenter?', 'Turn on your VPN app, then come back', 'Turn on your VPN app, then come back', 'A VPN seems to be on'])
        self.assertEqual([c['rows'][0][1] for c in shown[1:3]], ['Not seen yet', 'Still not seen. Turn it on, then press Check again.'])
        self.assertEqual((shown[1]['buttons'], shown[3]['buttons'], shown[3]['body']), (['Check again', 'Close'], [], 'Opening your video...'))
        self.assertEqual(self.run_flow([0, 1])[0], 'stop')
        self.assertIsNone(install_card.focus_of(shown[3]))

    def test_every_card_can_be_laid_out_and_filled(self):
        for spec in (vpn_remind.first_card('Torrenter'), vpn_remind.waiting_card(True), vpn_remind.found_card()):
            height, tops = install_card.layout(spec)
            self.assertLess(height, 1080)
            self.assertEqual(install_card.STACKED in tops, bool(spec.get('stack')))
            self.assertEqual(install_card.BUTTONS in tops, bool(spec['buttons']) and not spec.get('stack'))
            install_card.properties(spec)
        self.assertEqual(install_card.properties(vpn_remind.waiting_card())['r0.icon'], 'vpn')
        self.assertEqual(install_card.pressed_of(install_card.LINK), 2)

    def test_a_card_that_fails_lets_the_add_on_carry_on(self):
        props = {}
        home = types.SimpleNamespace(setProperty=props.__setitem__)

        def broken(*args):
            raise RuntimeError('no window')
        with patch.object(vpn_remind, 'reminders', broken):
            vpn_remind.run(types.SimpleNamespace(log=lambda *a: None, LOGWARNING=2, LOGINFO=1), types.SimpleNamespace(Window=lambda i: home), None, None,
                           ['plugin.video.t', '123', 'play'])
        self.assertEqual(props[vpn_gate.ANSWER + '123'], 'go')

    def test_the_add_on_page_row(self):
        props = {}
        gui = types.SimpleNamespace(Window=lambda i: types.SimpleNamespace(setProperty=props.__setitem__, clearProperty=lambda k: props.pop(k, None)))
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / 'addons' / 'plugin.video.t'
            folder.mkdir(parents=True)
            (folder / 'addon.xml').write_text(ADDON_XML % ('plugin.video.t', 'Torrenter', '', 'video'), encoding='utf-8')
            (folder / 'default.py').write_bytes(ENGINE)
            book = vpn_remind.Reminders(str(Path(d) / 'addons'), str(Path(d) / 'state'))
            vpn_remind.row(gui, book, 'plugin.video.t')
            self.assertEqual(props, {'kr.vr.on': 'yes', 'kr.vr.sub': 'Ask before Torrenter plays without a VPN.'})
            vpn_remind.flip(gui, book, 'plugin.video.t')
            self.assertEqual(props, {'kr.vr.on': 'no', 'kr.vr.sub': 'Torrenter plays without asking.'})
            vpn_remind.row(gui, book, 'plugin.video.nothing')
            self.assertEqual(props, {})


class Pages(unittest.TestCase):
    def test_the_add_on_page_has_the_row_and_the_app_starts_the_watcher(self):
        import addondetail
        page = addondetail.page()
        self.assertIn('vpn_flip,$INFO[ListItem.Property(Addon.ID)]', page)
        self.assertLess(page.index('ClearProperty(kr.vr.on,home)</onload>'), page.index('same_addon'))
        self.assertIn("('vpn_reminder',vpn_reminder)", (BOOT / 'runtime.py').read_text(encoding='utf-8'))
        self.assertIn("('vpn_gate', 'vpn_flip', 'same_addon')", (BOOT / 'service.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
