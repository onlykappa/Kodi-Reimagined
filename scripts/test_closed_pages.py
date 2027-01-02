"""No script holds a window that Kodi may free (the two crashes of Version 1.2 beta 3, 2026-12-23).

xbmcgui.Window(id) of a page a script opened (13000-13099) is a bare pointer. TMDb Helper's two background threads read the page on screen through one, with an id read a
moment earlier; the page closed in between and Kodi crashed. addon_repairs.leave_script_pages asks Kodi by number instead; nothing of ours opens a window by a changing id."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import addon_repairs  # noqa: E402
import windows_payload  # noqa: E402
import shared_files

WORDS = '''import xbmc
import xbmcgui
from jurialmunkey.parser import try_type, try_int


DIALOG_ID_EXCLUDELIST = (9999, None, )


class WindowChecker():
    current_window = 10000

    def get_window_property(self, key, is_type=None, is_home=False, is_id=0):
        try:
            window = xbmcgui.Window(is_id or 10000) if is_home or is_id else xbmcgui.Window(self.current_window)
        except RuntimeError:
            return
        if not window:
            return
        return try_type(window.getProperty(f'TMDbHelper.{key}'), is_type or str)


def get_current_window(get_dialog=True):
    dialog = xbmcgui.getCurrentWindowDialogId() if get_dialog else None
    return dialog if dialog not in DIALOG_ID_EXCLUDELIST else xbmcgui.getCurrentWindowId()


def get_property(name, set_property=None, clear_property=False, window_id=None, prefix=None, is_type=None):
    if window_id == 'current':
        window_id = get_current_window()
    try:
        window = xbmcgui.Window(window_id or 10000)  # Fallback to home window id=10000
    except RuntimeError:  # If window id does not exist
        return
    return try_type(window.getProperty(name), is_type or str)


class WindowPropertySetter():
    window_id = 10000

    @property
    def property_window(self):
        return xbmcgui.Window(self.window_id)

    def get_window(self, use_current_window=False, get_dialog=False):
        """Windows other than Home can be deleted"""
        try:
            return xbmcgui.Window(get_current_window(get_dialog=get_dialog)) if use_current_window else self.property_window
        except RuntimeError:
            return
'''
TOOLS = '''import xbmc
import xbmcgui


class Functions:
    cur_window = 0
    _listcontainer = 5

    def add_item_listcontainer(self, listitem, window_id=None, container_id=None):
        try:
            _win = xbmcgui.Window(window_id or self.cur_window)
            _lst = _win.getControl(container_id or self._listcontainer)
        except Exception:
            _lst = None
        if not _lst:
            return
        _lst.addItem(listitem)
        return listitem
'''
POLLER = '''import xbmcgui
from jurialmunkey.parser import try_int
from jurialmunkey.window import DIALOG_ID_EXCLUDELIST


class State:
    is_local_widget_container = True

    def __init__(self, window_id):
        self.current_window_id = window_id

    @property
    def widget_window(self):
        return xbmcgui.Window(self.current_window_id)

    def get_widget_container(self):
        try:
            return try_int(self.widget_window.getProperty('TMDbHelper.WidgetContainer'))
        except RuntimeError:  # Window closed
            return
'''
FILES = ('script.module.jurialmunkey/resources/modules/jurialmunkey/window.py', 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/monitor/listitemtools.py',
         'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/monitor/pollerstate.py')


class Crash(BaseException):
    """What Kodi does when a freed window is read; nothing catches it."""


class Kodi:
    """Pages of scripts come and go; reading one through a window object that outlived it is the crash."""
    def __init__(self):
        self.props = {10000: {'TMDbHelper.WidgetContainer': '301'}, 13001: {}}
        self.asked, self.on = [], 13001
        kodi = self

        class Window:
            def __init__(self, ident):
                if ident not in kodi.props:
                    raise RuntimeError('Window id does not exist')
                self.ident = ident
                kodi.asked.append(ident)
                if ident >= 13000:
                    kodi.props.pop(ident)            # the page closes right after it was opened by number

            def getProperty(self, name):
                if self.ident not in kodi.props:
                    raise Crash
                return kodi.props[self.ident].get(name, '')

            def getControl(self, ident):
                if self.ident not in kodi.props:
                    raise Crash
                return types.SimpleNamespace(addItem=lambda item: None)
            setProperty = clearProperty = lambda self, *args: self.getProperty('')
        self.xbmcgui = types.SimpleNamespace(Window=Window, getCurrentWindowDialogId=lambda: self.on, getCurrentWindowId=lambda: self.on)
        look = lambda text: self.props.get(int(re.search(r'Window\((\d+)\)', text).group(1)), {}).get(re.search(r'Property\((.*?)\)', text).group(1), '')
        self.xbmc = types.SimpleNamespace(getInfoLabel=look, getCondVisibility=lambda text: bool(look(text)))


def patched():
    with tempfile.TemporaryDirectory() as folder:
        for name, text in zip(FILES, (WORDS, TOOLS, POLLER)):
            path = Path(folder) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.replace('\n', '\r\n').encode('utf-8'))      # as the makers save them
        windows_payload.leave_script_pages(Path(folder))
        return [(Path(folder) / name).read_text(encoding='utf-8') for name in FILES]


def run(text, kodi):
    parser = types.SimpleNamespace(try_type=lambda value, kind: kind(value), try_int=lambda value: int(value) if value else 0)
    names = {}
    with mock.patch.dict(sys.modules, {'xbmc': kodi.xbmc, 'xbmcgui': kodi.xbmcgui, 'jurialmunkey': types.SimpleNamespace(parser=parser), 'jurialmunkey.parser': parser}):
        exec(compile(text, 'window.py', 'exec'), names)
    return types.SimpleNamespace(**names)


class Helper(unittest.TestCase):
    def test_the_fault_is_real_in_the_original(self):
        module = run(WORDS, Kodi())
        checker = module.WindowChecker()
        checker.current_window = 13001
        with self.assertRaises(Crash):
            checker.get_window_property('ServicePause')

    def test_a_script_page_is_never_opened(self):
        kodi = Kodi()
        words, tools, poller = patched()
        module = run(words, kodi)
        checker = module.WindowChecker()
        for page in (13001, 13099, 13050):                      # open, gone, never there
            checker.current_window = page
            for name in ('ServicePause', 'WidgetContainer'):
                self.assertFalse(checker.get_window_property(name))
        self.assertIsNone(module.get_property('TMDbHelper.x', window_id='current'))
        window = module.WindowPropertySetter().get_window(use_current_window=True)
        window.setProperty('a', 'b'), window.clearProperty('a')
        self.assertEqual(window.getProperty('a'), '')
        functions = run(tools, kodi).Functions()
        functions.cur_window = 13001
        self.assertIsNone(functions.add_item_listcontainer('item'))
        with mock.patch.dict(sys.modules, {'jurialmunkey.window': module}):
            state = run(poller, kodi).State
        self.assertFalse(state(13001).get_widget_container())
        self.assertEqual(kodi.asked, [])
        self.assertEqual(state(10000).get_widget_container(), 301)

    def test_kodis_own_windows_work_as_before(self):
        kodi = Kodi()
        module = run(patched()[0], kodi)
        checker = module.WindowChecker()
        checker.current_window = 13001
        self.assertEqual(checker.get_window_property('WidgetContainer', is_home=True), '301')
        self.assertEqual(checker.get_window_property('WidgetContainer', is_id=10000), '301')
        checker.current_window = 10000
        self.assertEqual(checker.get_window_property('WidgetContainer'), '301')
        self.assertEqual(module.WindowPropertySetter().get_window().ident, 10000)

    def test_its_own_pages_can_still_pause_it(self):
        kodi = Kodi()
        kodi.props[13001]['TMDbHelper.ServicePause'] = 'True'
        checker = run(patched()[0], kodi).WindowChecker()
        checker.current_window = 13001
        self.assertEqual(checker.get_window_property('ServicePause'), 'True')
        self.assertEqual(kodi.asked, [])

    def test_a_changed_file_stops_the_build_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in zip(FILES, (WORDS, TOOLS.replace('add_item_listcontainer', 'other'), POLLER)):
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode('utf-8'))
            with self.assertRaises(ValueError):
                windows_payload.leave_script_pages(Path(folder))
            self.assertEqual((Path(folder) / FILES[0]).read_bytes(), WORDS.encode('utf-8'))

    def test_the_build_runs_it(self):
        text = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertIn("\n    addon_repairs.run(addons,'windows',only=addon_repairs.FIRST)", text)
        self.assertIn('leave_script_pages', addon_repairs.FIRST)


class Ours(unittest.TestCase):
    def test_nothing_of_ours_opens_a_window_by_a_changing_id(self):
        # live_window.py opens its own page, which it keeps alive itself, under the lock its close() takes.
        fixed = re.compile(r'^(1\d{4}|WINDOW|SEARCH_WINDOW)$')
        for folder in ('migration/bundled-bootstrap', 'migration/windows'):
            for path in (shared_files.path(folder)).rglob('*.py'):
                if path.name == 'live_window.py':
                    continue
                for asked in re.findall(r'gui\.Window\(([^()]*(?:\([^()]*\))?[^()]*)\)', path.read_text(encoding='utf-8')):
                    self.assertRegex(asked.strip(), fixed, path.name)


if __name__ == '__main__':
    unittest.main()
