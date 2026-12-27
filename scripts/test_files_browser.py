"""The files browser page (Premiumize Browse My Files, Google Drive My Drive / Search / Exports): rows from a directory listing, the commands, and the Windows layouts' contract."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import files_browser_rules as rules
import premiumize_cloud_ui as ui

spec = importlib.util.spec_from_file_location('win_cloudpages', ROOT / 'migration/windows/ui/cloudpages.py')
cloud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)


def ids(xml):
    return [c.get('id') for c in ET.fromstring(xml.split('\n', 2)[2]).iter('control') if c.get('id')]


class Rows(unittest.TestCase):
    def test_folders_come_first_then_videos_with_their_size(self):
        got = rules.rows([{'label': 'b.mkv', 'file': 'x1', 'filetype': 'file', 'size': 2.5e9}, {'label': 'Movies', 'file': 'x2', 'filetype': 'directory'},
                          {'label': 'small.mp4', 'file': 'x3', 'filetype': 'file', 'size': 120e6}, {'label': '', 'file': 'x4'}, {'label': 'no path'}])
        self.assertEqual([(r['name'], r['kind'], r['detail']) for r in got], [('Movies', 'folder', ''), ('b.mkv', 'video', '2.5 GB'), ('small.mp4', 'video', '120 MB')])
        self.assertEqual(rules.rows(None), [])

    def test_search_adds_the_words_to_the_plugin_path(self):
        self.assertEqual(rules.with_query('plugin://plugin.googledrive/?action=_search&driveid=1', 'dune part'), 'plugin://plugin.googledrive/?action=_search&driveid=1&query=dune+part')

    def test_the_command_survives_commas_and_ampersands_in_the_path(self):
        command = rules.command('A, B', 'plugin://x/?action=_list_folder&path=%2F,y', search=True)
        parts = command[len('RunScript('):-1].split(',')
        self.assertEqual((parts[1], parts[-1]), ('files_browser', 'search'))
        self.assertEqual(urllib.parse.unquote(parts[3]), 'plugin://x/?action=_list_folder&path=%2F,y')

    def test_browse_my_files_uses_the_app_page_on_windows_and_the_old_window_on_the_phone(self):
        self.assertIn('files_browser,Premiumize cloud', ui.browse_command(True))
        self.assertEqual(ui.browse_command(False), ui.BROWSE_PATH)


class Layouts(unittest.TestCase):
    def test_the_browser_has_the_list_and_back(self):
        self.assertEqual(ids(cloud.files_browser_xml()), ['9300', '9001'])
        self.assertIn('ListItem.Property(kind)', cloud.files_browser_xml())

    def test_the_drive_account_page_keeps_the_phone_page_ids(self):
        self.assertEqual(sorted(ids(cloud.drive_account_xml())), sorted(['9300', '9611', '9612', '9613', '9614', '9002', '9001']))
        text = cloud.drive_account_xml()
        for prop in ('name', 'initial', 'tint', 'multi', 'here', 'other'):
            self.assertIn('Property(%s)' % prop, text)


if __name__ == '__main__':
    unittest.main()
