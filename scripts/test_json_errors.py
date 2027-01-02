"""A cut JSON text is a ValueError in every Python of Kodi, also when the script whose error class json's C part keeps is long gone (json_errors.py).
Proven with Kodi's own python3.8.dll and several Pythons one after another (laptop, 2026-12-31): 3 of 5 broken texts were missed before, none after. Here that dead class is built by hand."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import json
import sys
import types
import unittest
from unittest import mock

import shared_files  # noqa: E402

WATCH = shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
sys.path.insert(0, str(WATCH / 'resources/lib'))
import ios_continue  # noqa: E402
import json_errors  # noqa: E402

REAL = json.loads
CODE = json.JSONDecodeError.__init__.__code__


def error_class(gone):
    """json's error class of another Python: `gone`, its names are emptied."""
    names = {'__name__': 'json.decoder', '__builtins__': {} if gone else {'ValueError': ValueError}}
    return type('JSONDecodeError', (ValueError,), {'__init__': types.FunctionType(CODE, names, '__init__')})


class Heal(unittest.TestCase):
    def kodi(self, gone):
        kind = error_class(gone)

        def loads(text, *a, **k):
            try:
                return REAL(text, *a, **k)
            except ValueError as error:
                where = error.msg, error.doc, error.pos
            raise kind(*where)
        patcher = mock.patch.object(json, 'loads', loads)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_dead_class_is_brought_back_with_its_words_and_place(self):
        self.kodi(gone=True)
        with self.assertRaises(NameError):
            json.loads('{"a": "b')
        self.assertTrue(json_errors.heal())
        with self.assertRaises(ValueError) as caught:
            json.loads('{"a": "b')
        self.assertEqual((caught.exception.pos, caught.exception.lineno), (6, 1))
        self.assertIn('Unterminated string', str(caught.exception))
        self.assertFalse(json_errors.heal(), 'once is enough')

    def test_a_living_class_no_longer_needs_the_python_it_came_from(self):
        self.kodi(gone=False)
        self.assertTrue(json_errors.heal())
        with self.assertRaises(ValueError) as caught:
            json.loads('{"a')
        self.assertEqual(set(type(caught.exception).__init__.__globals__), {'ValueError', '__builtins__'})

    def test_anything_unexpected_is_left_alone(self):
        for error in (ValueError('other'), NameError('other'), RuntimeError('other')):
            with mock.patch.object(json, 'loads', mock.Mock(side_effect=error)):
                self.assertFalse(json_errors.heal())

    def test_every_row_of_home_starts_with_it(self):
        text = (WATCH / 'default.py').read_text(encoding='utf-8')
        self.assertLess(text.index('json_errors.heal()'), text.index('def run('))

    def test_continue_watching_reads_its_second_copy_even_so(self):
        self.kodi(gone=True)
        self.assertIsNone(ios_continue._good('{"items": {"movie:1::": {"ti'))
        self.assertEqual(ios_continue._good('{"items": {}}'), {'items': {}})


if __name__ == '__main__':
    unittest.main()
