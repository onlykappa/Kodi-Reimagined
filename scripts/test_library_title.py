"""WIN-162 (Sir's list, items 1 and 4): while a Library page loads, its heading is the row's name, never the add-on's own name.

Kodi names a plugin folder after the add-on until the plugin sets a category: "Kodi iOS Watch Options" in 1.3, "Kodi Reimagined" in 1.5.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import re
import sys
import unittest
import xml.etree.ElementTree as ET
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait


def title_values():
    root = ET.fromstring('<v>%s</v>' % portrait.SHOW_VARS)
    variable = next(v for v in root.iter('variable') if v.get('name') == 'Portrait_Page_Title')
    return [(v.get('condition') or '', v.text) for v in variable.findall('value')]


def pick(values, props):
    """The first value whose conditions all hold, evaluated the way Kodi does for the conditions this variable uses."""
    for condition, text in values:
        parts = [p.strip() for p in condition.split(' + ')] if condition else []
        ok = True
        for part in parts:
            m = re.match(r'(!?)String\.(IsEmpty|IsEqual|StartsWith)\((.*)\)$', part)
            kind, args = m[2], m[3]
            if kind == 'IsEmpty':
                held = not props.get(args, '')
            elif kind == 'IsEqual':
                a, b = args.split(',', 1)
                held = props.get(a, '') == b
            else:
                a, b = args.split(',', 1)
                held = props.get(a, '').startswith(b)
            if held == bool(m[1]):
                ok = False
        if ok:
            return text
    return None


LIBRARY = 'plugin://plugin.video.kodi.ios.watch/?action=library&type=movie'


class LibraryHeading(unittest.TestCase):
    def loading(self, **more):
        props = {'Window(Home).Property(Portrait.Title)': 'Movies', 'Container.FolderName': 'Kodi Reimagined', 'Container.PluginCategory': '',
                 'Container.FolderPath': LIBRARY}
        props.update(more)
        return pick(title_values(), props)

    def test_a_loading_library_page_is_headed_by_the_row_name(self):
        self.assertEqual(self.loading(), '$INFO[Window(Home).Property(Portrait.Title)]')

    def test_a_library_page_opened_without_the_row_says_what_it_is_while_it_loads(self):
        """Seen live 2026-12-30: opened by a command, so no row name; while it loads or refreshes there is no category yet, and the page said "Kodi Reimagined"."""
        for kind, words in (('movie', 'Movies'), ('tv', 'TV Shows')):
            for more in ('', '&fresh=1'):
                path = LIBRARY.replace('=movie', '=' + kind) + more
                self.assertEqual(self.loading(**{'Window(Home).Property(Portrait.Title)': '', 'Container.FolderPath': path}), words)

    def test_a_loaded_library_page_keeps_its_own_category(self):
        self.assertEqual(self.loading(**{'Container.PluginCategory': 'Downloaded Movies'}), '$INFO[Container.PluginCategory]')

    def test_other_folders_keep_their_own_name(self):
        text = self.loading(**{'Container.FolderPath': 'plugin://plugin.video.other/', 'Container.FolderName': 'Other'})
        self.assertEqual(text, '$INFO[Container.FolderName]')

    def test_tmdb_helper_folders_still_use_the_row_name(self):
        text = self.loading(**{'Container.FolderPath': 'plugin://plugin.video.themoviedb.helper/', 'Container.FolderName': 'TMDb Helper'})
        self.assertEqual(text, '$INFO[Window(Home).Property(Portrait.Title)]')


if __name__ == '__main__':
    unittest.main()
