"""Umbrella is no longer packed in the IPA (owner, 2026-12-06: "lets get umbrella gone"). A fresh start without it must be clean:
the build has no Umbrella package or hook, and no bundled module reads Umbrella's files while starting."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast,json,sys,unittest
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
BOOT=shared_files.BOOT
sys.path.insert(0,str(ROOT/'scripts'))

class NotBundled(unittest.TestCase):
 def test_the_lock_has_no_umbrella_and_jet_stays_for_sports(self):
  lock=json.loads((ROOT/'migration/provider-fallback/source-lock.json').read_text())
  ids=[p['id'] for p in lock['packages']]
  self.assertNotIn('plugin.video.umbrella',ids);self.assertEqual(lock['sports_roots'],[])
  self.assertIn('script.module.jetextractors',ids)
 def test_the_build_has_no_umbrella_hook(self):
  import build_customized_ipa as build
  self.assertFalse(hasattr(build,'hook_umbrella'))
 def test_service_start_does_not_read_umbrella_files(self):
  # No path under the add-ons folder named for Umbrella is opened at start: the only names left are the retirement list and the key hand-over.
  text=(BOOT/'service.py').read_text()
  for needle in ("addons/plugin.video.umbrella","'plugin.video.umbrella'/","addon_data/plugin.video.umbrella"):
   self.assertNotIn(needle,text)
 def test_startup_modules_parse_and_import_without_umbrella(self):
  lib=str(BOOT/'resources/lib')
  sys.path.insert(0,lib)
  for name in ('retired_addons','debrid_token','torbox_token'):
   mod=__import__(name)   # importing must not need the add-on
  self.assertTrue(hasattr(mod,'__name__'))

if __name__=='__main__':unittest.main()
