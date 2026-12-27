import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import upload_policy as up

NOW=1000.0
class Policy(unittest.TestCase):
 def test_wifi_and_quiet_goes_on(self):
  self.assertEqual(up.wait_reason('wifi','','','',0.0,NOW),'')
 def test_cellular_waits_unless_resume_now(self):
  self.assertEqual(up.wait_reason('cellular','','','',0.0,NOW),'cellular')
  self.assertEqual(up.wait_reason('cellular','','','',NOW+60,NOW),'')
  self.assertEqual(up.wait_reason('other','','','',0.0,NOW),'')
 def test_playing_or_buffering_waits(self):
  for reason in ('video','buffering'):self.assertEqual(up.wait_reason('wifi',reason,'','',0.0,NOW),'playing')
  self.assertEqual(up.wait_reason('wifi','airplay','','',0.0,NOW),'')
 def test_an_opening_mark_or_a_fresh_choice_sheet_waits(self):
  self.assertEqual(up.wait_reason('wifi','',json.dumps({'t':NOW-5}),'',0.0,NOW),'opening')
  self.assertEqual(up.wait_reason('wifi','','',json.dumps({'time':NOW-20}),0.0,NOW),'opening')
  self.assertEqual(up.wait_reason('wifi','',json.dumps({'t':NOW-500}),json.dumps({'time':NOW-300}),0.0,NOW),'')
  self.assertEqual(up.wait_reason('wifi','','not json','{',0.0,NOW),'')
if __name__=='__main__':unittest.main()
