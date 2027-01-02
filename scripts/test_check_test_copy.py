import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E402,F401
import tempfile
import unittest
from pathlib import Path

import check_test_copy as c
import shared_files


class Copy(unittest.TestCase):
    def test_an_old_and_a_missing_file_are_named(self):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder) / c.ADDON
            shared_files.lay(shared_files.ROOT, place)
            lib = place / 'resources/lib'
            before = c.compare(folder, 'HEAD')
            (lib / 'hosted_sources.py').write_text('old', encoding='utf-8')
            (lib / 'app_state.py').write_text('Windows has its own', encoding='utf-8')
            (lib / 'device_words.py').unlink()
            same, old, missing = c.compare(folder, 'HEAD')
            self.assertEqual(set(old) - set(before[1]), {'resources/lib/hosted_sources.py'} - set(before[1]))
            self.assertIn('resources/lib/hosted_sources.py', old)
            self.assertIn('resources/lib/device_words.py', missing)
            self.assertGreater(same, 500)

    def test_an_old_addon_xml_is_named_and_the_version_number_is_not_a_difference(self):
        import windows_addon_xml as w
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            for addon, path in w.SOURCES.items():
                source = subprocess.run(['git', 'show', 'HEAD:' + path], cwd=str(shared_files.ROOT), capture_output=True, check=True).stdout
                file = Path(folder) / 'addons' / addon / 'addon.xml'
                file.parent.mkdir(parents=True)
                file.write_bytes(w.wanted(addon, source, b'<addon version="1.5.77"/>'))
            named = lambda: [n for n in c.compare(folder, 'HEAD')[1] if n.endswith('addon.xml')]
            self.assertEqual(named(), [])
            file = Path(folder) / 'addons/service.kodi.ios.bootstrap/addon.xml'
            file.write_bytes(file.read_bytes().replace(b'<visible>', b'<visible>false + ', 1))
            self.assertEqual(named(), ['service.kodi.ios.bootstrap/addon.xml'])


if __name__ == '__main__':
    unittest.main()
