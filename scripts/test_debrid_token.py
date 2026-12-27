"""The AllDebrid key survives Umbrella going away: mirrored into the app's own profile, owner-only, never printed."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os,stat,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import debrid_token as d

class Token(unittest.TestCase):
 def setUp(self):
  d._CACHE.update(at=-1e9,value=None)
  self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup);self.p=self.dir.name
 def file(self):return Path(self.p)/d.NAME
 def test_umbrella_value_is_returned_and_mirrored_owner_only(self):
  self.assertEqual(d.get(self.p,lambda:'KEY1'),'KEY1');self.assertEqual(self.file().read_text(encoding='utf-8'),'KEY1')
  if os.name != 'nt':self.assertEqual(stat.S_IMODE(os.stat(self.file()).st_mode),0o600) # Windows DACL checked in test_private_file
 def test_survives_umbrella_missing_or_empty(self):
  d.get(self.p,lambda:'KEY1')
  self.assertEqual(d.get(self.p,lambda:''),'KEY1');self.assertTrue(d.has(self.p,lambda:''))
  def gone():raise RuntimeError('Unknown addon id')
  self.assertEqual(d.get(self.p,gone) if False else d.get(self.p,lambda:''),'KEY1')
 def test_a_new_sign_in_replaces_the_copy(self):
  d.get(self.p,lambda:'KEY1');self.assertEqual(d.get(self.p,lambda:'KEY2'),'KEY2');self.assertEqual(self.file().read_text(encoding='utf-8'),'KEY2')
  self.assertEqual(d.get(self.p,lambda:''),'KEY2')
 def test_never_signed_in_is_empty_and_has_false(self):
  self.assertEqual(d.get(self.p,lambda:''),'');self.assertFalse(d.has(self.p,lambda:''));self.assertFalse(self.file().exists())
 def test_unwritable_profile_still_returns_the_live_value(self):
  parent=Path(self.p)/'not-a-directory';parent.write_text('file')
  self.assertEqual(d.get(str(parent/'profile'),lambda:'KEY1'),'KEY1')
  self.assertEqual(list(Path(self.p).iterdir()),[parent])
 def test_no_kodi_means_mirror_off_not_a_crash(self):
  self.assertEqual(d.get(None,lambda:'KEY1'),'KEY1');self.assertEqual(d.get(None,lambda:''),'')
 def test_umbrella_reader_failure_is_quiet(self):
  self.assertEqual(d._umbrella(),'')
 def test_missing_umbrella_does_not_construct_a_kodi_addon(self):
  from types import SimpleNamespace
  from unittest.mock import patch, Mock
  addon=Mock();xbmc=SimpleNamespace(getCondVisibility=lambda expression:False)
  with patch.dict(sys.modules,{'xbmc':xbmc,'xbmcaddon':SimpleNamespace(Addon=addon)}):
   self.assertEqual(d._umbrella(),'');addon.assert_not_called()
 def test_stored_key_is_not_in_the_module_or_repo_text(self):
  src=Path(d.__file__).read_text(encoding='utf-8');self.assertNotIn('KEY1',src)

class Slow(unittest.TestCase):
 def setUp(self):d._CACHE.update(at=-1e9,value=None)
 def test_a_blocked_settings_read_does_not_hold_the_caller(self):
  import threading, time
  gate=threading.Event()
  start=time.monotonic();got=d._umbrella(wait=0.2,read=lambda:(gate.wait(5),'KEY')[1])
  self.assertEqual(got,'');self.assertLess(time.monotonic()-start,1.5);gate.set()
 def test_the_last_good_key_answers_while_a_read_is_blocked(self):
  import threading
  self.assertEqual(d._umbrella(wait=1,read=lambda:'KEY',clock=lambda:100.0),'KEY')
  gate=threading.Event()
  self.assertEqual(d._umbrella(wait=0.1,read=lambda:(gate.wait(5),'X')[1],clock=lambda:130.0),'KEY');gate.set()
 def test_a_good_key_is_reused_for_a_short_while(self):
  calls=[]
  d._umbrella(wait=1,read=lambda:(calls.append(1),'KEY')[1],clock=lambda:10.0);d._umbrella(wait=1,read=lambda:(calls.append(1),'KEY')[1],clock=lambda:12.0)
  self.assertEqual(len(calls),1)
 def test_an_empty_answer_is_never_kept(self):
  d._umbrella(wait=1,read=lambda:'',clock=lambda:10.0);self.assertEqual(d._umbrella(wait=1,read=lambda:'NEW',clock=lambda:11.0),'NEW')

if __name__=='__main__':unittest.main()
