import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_mfra_patch as mp  # noqa: E402

BASE, RVA, RAW = 0x140000000, 0x1000, 0x400


def fake_exe(default=-1, entry=True, high=2.0):
    """A tiny PE32+ image: one section holding the option name and, if asked, an AVOption entry that points at it."""
    header = bytearray(RAW)
    header[0:2] = b'MZ'
    struct.pack_into('<I', header, 0x3C, 0x80)
    header[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<H', header, 0x80 + 6, 1)
    struct.pack_into('<H', header, 0x80 + 20, 240)
    struct.pack_into('<Q', header, 0x80 + 24 + 24, BASE)
    section = 0x80 + 24 + 240
    struct.pack_into('<IIII', header, section + 8, 0x1000, RVA, 0x400, RAW)
    body = bytearray(0x400)
    body[0:len(mp.NAME)] = mp.NAME
    if entry:
        struct.pack_into('<Q', body, 0x100, BASE + RVA)
        struct.pack_into('<iiq', body, 0x110, 232, 1, default)
        struct.pack_into('<dd', body, 0x120, -1.0, high)
    return bytes(header + body)


class Patch(unittest.TestCase):
    def run_on(self, blob):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'kodi.exe'
            path.write_bytes(blob)
            try:
                return mp.patch(path), path.read_bytes()
            except ValueError as error:
                return str(error), path.read_bytes()

    def test_the_default_becomes_pts_and_only_that(self):
        blob = fake_exe()
        result, after = self.run_on(blob)
        self.assertEqual(result, 'patched')
        changed = [i for i in range(len(blob)) if blob[i] != after[i]]
        self.assertTrue(changed and all(RAW + 0x118 <= i < RAW + 0x120 for i in changed))   # only the 8-byte default
        self.assertEqual(struct.unpack_from('<q', after, RAW + 0x118)[0], 2)

    def test_a_second_run_changes_nothing(self):
        once = self.run_on(fake_exe())[1]
        result, again = self.run_on(once)
        self.assertEqual((result, again), ('already', once))

    def test_a_file_without_the_option_is_refused_untouched(self):
        blob = fake_exe(entry=False)
        result, after = self.run_on(blob)
        self.assertIn('found 0 times', result)
        self.assertEqual(blob, after)

    def test_an_entry_with_other_limits_is_not_touched(self):
        blob = fake_exe(high=5.0)
        result, after = self.run_on(blob)
        self.assertIn('found 0 times', result)
        self.assertEqual(blob, after)


if __name__ == '__main__':
    unittest.main()
