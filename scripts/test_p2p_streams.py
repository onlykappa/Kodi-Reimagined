import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,tempfile,unittest
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import p2p_streams as ps, p2p_engine_rest as eng


def setUpModule():      # the engine is the PC's; a phone is never let near one (test_phone_no_p2p.py)
    import p2p_switch
    from unittest import mock
    pc = mock.patch.object(p2p_switch, 'windows', lambda: True)
    pc.start()
    unittest.addModuleCleanup(pc.stop)

class Streams(unittest.TestCase):
 def test_note_discard_and_split(self):
  with tempfile.TemporaryDirectory() as d:
   ps.note(d,'AB12');ps.note(d,'cd34');self.assertEqual(ps.hashes(d),{'ab12','cd34'})
   streamed,others=ps.split([{'id':'ab12'},{'id':'ee99'}],d)
   self.assertEqual(([t['id'] for t in streamed],[t['id'] for t in others]),(['ab12'],['ee99']))
   ps.discard(d,'AB12');self.assertEqual(ps.hashes(d),{'cd34'});self.assertEqual(ps.hashes(d+'/none'),set())
 def test_forget_uses_the_cancel_route_and_the_end_of_a_stream_calls_done(self):
  urls=[]
  class R:
   def close(s):pass
  op=lambda url,timeout=3:(urls.append(url),R())[1]
  self.assertTrue(eng.forget('AB12',op));self.assertTrue(urls[0].endswith('/torrents/delete/ab12?files=true&torrent=true'));self.assertFalse(eng.forget('',op))
  state=iter([False,True,True,False]);done=[]
  eng.rest_when_done(lambda:next(state),lambda s:False,open_url=op,sleep=lambda s:False,done=lambda:done.append(1))
  self.assertEqual(done,[1])
class Buffer(unittest.TestCase):
 def test_default_buffer_is_lowered_once_and_an_owner_value_stays(self):
  import bootstrap
  seen={}
  for current,changed in (('',True),('20',True),('40',False),('8',False)):
   seen.clear();self.assertEqual(bootstrap.elementum_stream_buffer(lambda k:current,lambda k,v:seen.update({k:v})),changed)
   self.assertEqual(seen,{'buffer_size':'12'} if changed else {})
if __name__=='__main__':unittest.main()
