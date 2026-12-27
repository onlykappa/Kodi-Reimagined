"""The no-streaming-service notification follows the VPN check (ISSUE-698)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import own_play
class Text(unittest.TestCase):
 def test_with_a_vpn_it_never_asks_for_one(self):
  for why,key in (('',True),('',False),('service_refused',True)):
   t=own_play.no_service_text(why,'tunnel',key);self.assertNotIn('VPN',t);self.assertTrue(t.endswith('Trying peers'),t)
 def test_without_a_vpn_it_says_so(self):
  self.assertEqual(own_play.no_service_text('','direct',True),'No streaming service could play this. A VPN is needed to stream from peers')
 def test_unknown_state_is_soft(self):
  self.assertIn('Use a VPN',own_play.no_service_text('','unknown',True))
 def test_no_key_and_refused_are_named(self):
  self.assertTrue(own_play.no_service_text('','tunnel',False).startswith('No streaming service is signed in'))
  self.assertTrue(own_play.no_service_text('service_refused','tunnel',True).startswith('Your streaming service said no'))
 def test_a_slow_fetch_is_named(self):
  self.assertEqual(own_play.no_service_text('slow_fetch','tunnel',True),'Your streaming service is still fetching this. Trying peers')
 def test_the_pc_shows_no_toast_but_keeps_the_vpn_block_one(self):
  said=[]
  for why in ('','slow_fetch','service_refused'):
   self.assertFalse(own_play.no_service_notice(why,'unknown',False,windows=True,say=said.append))
  self.assertEqual(said,[])
  self.assertTrue(own_play.no_service_notice('vpn_blocked','unknown',True,windows=True,say=said.append))
  self.assertTrue(said[0].startswith('AllDebrid blocks this VPN'))
 def test_the_phone_text_is_unchanged(self):
  said=[]
  self.assertTrue(own_play.no_service_notice('','unknown',False,windows=False,say=said.append))
  self.assertEqual(said,['No streaming service is signed in. Use a VPN to stream from peers'])
if __name__=='__main__':unittest.main()
