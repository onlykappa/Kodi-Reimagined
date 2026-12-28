"""What Version 1.4 takes out of the Windows package and what stays (Sir, 2026-12-27: "ok yes take only jacktook and magneto out")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provider_addons      # noqa: E402

OUT = ('plugin.video.jacktook', 'script.jacktook.radar', 'script.module.magneto', 'script.module.routing')
STAY = ('plugin.video.pov', 'plugin.video.otaku', 'context.otaku', 'plugin.video.prism', 'context.prism', 'script.module.resolveurl', 'script.module.jetextractors',
        'script.module.go', 'script.module.pyamf', 'script.module.pyjsparser', 'script.module.defusedxml', 'script.globalsearch', 'script.skinshortcuts',
        'script.module.simpleeval', 'script.skinvariables')


class Packed(unittest.TestCase):
    def test_only_these_four_are_left_out_of_the_windows_lock(self):
        self.assertEqual(provider_addons.WINDOWS_DROPPED, OUT)
        lock = json.loads(provider_addons.LOCK.read_text())
        ours = provider_addons.windows_lock()
        self.assertEqual({p['id'] for p in lock['packages']} - {p['id'] for p in ours['packages']}, set(OUT) & {p['id'] for p in lock['packages']})
        self.assertFalse(set(OUT) & set(ours['roots']))
        for name in STAY:
            if name in {p['id'] for p in lock['packages']}:
                self.assertIn(name, {p['id'] for p in ours['packages']})

    def test_none_of_the_others_is_skipped_or_retired(self):
        import windows_installer
        payload = (Path(__file__).resolve().parent / 'windows_payload.py').read_text(encoding='utf-8')
        skip = payload[payload.index('    skip={'):].splitlines()[0]
        self.assertIn("'script.module.routing'", skip)      # the base plan lists it too: left out of the lock alone, it was still packed
        for name in STAY:
            self.assertNotIn("'%s'" % name, skip)
            self.assertNotIn(name, windows_installer.RETIRED)


if __name__ == '__main__':
    unittest.main()
