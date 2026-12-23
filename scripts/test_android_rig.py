"""The Android rig's manifest change and its pinned inputs (host test, no emulator)."""
import struct
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import android_rig as rig


def manifest(values, attribute=rig.SCREEN_ORIENTATION):
    chunks = struct.pack('<HHI2I', 0x0180, 8, 16, 0x01010003, attribute)
    for value in values:
        body = struct.pack('<IIIIHHHHHH', 1, 0, 0xffffffff, 0, 20, 20, 1, 0, 0, 0)
        body += struct.pack('<IIIHBBI', 0, 1, 0xffffffff, 8, 0, 0x10, value)
        chunks += struct.pack('<HHI', 0x0102, 16, 8 + len(body)) + body
    return struct.pack('<HHI', 3, 8, 8 + len(chunks)) + chunks


class Upright(unittest.TestCase):
    def test_landscape_becomes_portrait_and_nothing_else_moves(self):
        self.assertEqual(rig.upright(manifest([6, 1, 6])), (manifest([7, 1, 7]), 2))

    def test_another_attribute_with_the_same_value_is_left_alone(self):
        data = manifest([6], attribute=0x0101001d)
        self.assertEqual(rig.upright(data), (data, 0))


class Foundation(unittest.TestCase):
    def test_pins_are_complete(self):
        self.assertRegex(rig.SPEC['base']['commit'], r'^[0-9a-f]{40}$')
        for apk in rig.SPEC['kodi']['apks'].values():
            self.assertRegex(apk['sha256'], r'^[0-9a-f]{64}$')
            self.assertIn('kodi-21.3-', apk['path'])

    def test_root_copy_targets_the_same_kodi_home(self):
        self.assertEqual(rig.LOWER.split('/Android/')[1], rig.DATA.split('/Android/')[1])
        self.assertTrue(rig.LOWER.startswith('/data/media/0/'))

    def test_workflow_checks_out_the_pinned_base(self):
        text = (rig.ROOT / '.github/workflows/android-rig.yml').read_text()
        self.assertIn(rig.SPEC['base']['commit'], text)


if __name__ == '__main__':
    unittest.main()
