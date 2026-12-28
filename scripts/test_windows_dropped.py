"""Windows 1.4 exclusions after the native pack replaces Prism, POV and Otaku."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provider_addons      # noqa: E402

OUT = ('plugin.video.jacktook', 'script.jacktook.radar', 'script.module.magneto', 'script.module.routing', 'plugin.video.pov', 'plugin.video.otaku', 'plugin.video.prism', 'context.prism', 'context.otaku')
STAY = ('script.module.resolveurl', 'script.module.jetextractors',
        'script.module.go', 'script.module.pyamf', 'script.module.pyjsparser', 'script.module.defusedxml', 'script.globalsearch', 'script.skinshortcuts',
        'script.module.simpleeval', 'script.skinvariables')


class Packed(unittest.TestCase):
    def test_only_retired_addons_are_left_out_of_the_windows_lock(self):
        self.assertEqual(provider_addons.WINDOWS_DROPPED, OUT)
        lock = json.loads(provider_addons.LOCK.read_text())
        ours = provider_addons.windows_lock()
        self.assertEqual({p['id'] for p in lock['packages']} - {p['id'] for p in ours['packages']}, set(OUT) & {p['id'] for p in lock['packages']})
        self.assertFalse(set(OUT) & set(ours['roots']))
        self.assertEqual(json.loads(provider_addons.LOCK.read_text()), lock)
        for name in STAY:
            if name in {p['id'] for p in lock['packages']}:
                self.assertIn(name, {p['id'] for p in ours['packages']})

    def test_none_of_the_others_is_skipped_or_retired(self):
        import windows_installer
        payload = (Path(__file__).resolve().parent / 'windows_payload.py').read_text(encoding='utf-8')
        skip = payload[payload.index('    skip={'):].splitlines()[0]
        self.assertIn("'script.module.routing'", skip)      # the base plan lists it too: left out of the lock alone, it was still packed
        self.assertIn('set(provider_addons.WINDOWS_DROPPED)', skip)
        self.assertTrue(set(OUT) <= set(windows_installer.RETIRED))
        for name in STAY:
            self.assertNotIn("'%s'" % name, skip)
            self.assertNotIn(name, windows_installer.RETIRED)


if __name__ == '__main__':
    unittest.main()
