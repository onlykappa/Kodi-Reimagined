"""open_trace, startup_timeline and analyze_log (ISSUE-695)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'migration/bundled-bootstrap/resources/lib'));sys.path.insert(0,str(root/'scripts'))
import open_trace,startup_timeline,analyze_log
class Home:
 def __init__(self):self.p={}
 def setProperty(self,k,v):self.p[k]=v
 def getProperty(self,k):return self.p.get(k,'')
 def clearProperty(self,k):self.p.pop(k,None)
class Trace(unittest.TestCase):
 def test_stages_and_facts(self):
  h=Home();open_trace.begin(h,lambda:100.0);open_trace.mark(h,'link',lambda:103.0);open_trace.mark(h,'handover',lambda:104.0)
  out=[];line=open_trace.finish(h,{'route':'cache 6/8','link':'wifi','uploads':True,'p2p':False},out.append,lambda:106.0)
  self.assertEqual(out,[line])
  for part in ('6.0 s to first frame','finding the link 3.0 s','handing over 1.0 s','Kodi starting 2.0 s','route cache 6/8','link wifi','uploads held','p2p no'):self.assertIn(part,line)
  self.assertEqual(h.getProperty(open_trace.PROP),'')
 def test_no_trace_and_stale_trace_say_nothing(self):
  self.assertIsNone(open_trace.finish(Home(),{},lambda t:1,lambda:5.0))
  h=Home();open_trace.begin(h,lambda:0.0);self.assertIsNone(open_trace.finish(h,{},lambda t:1,lambda:open_trace.STALE+1))
 def test_never_raises(self):
  class Bad:
   def getProperty(self,k):raise RuntimeError()
  self.assertIsNone(open_trace.finish(Bad(),{},lambda t:1))
class Timeline(unittest.TestCase):
 def test_line(self):
  text=startup_timeline.line([('prepare',0.1),('skin_preferences',2.0),('generate',9.0)],30.0,2.5,True)
  self.assertIn('30.0 s set-up (first open)',text);self.assertIn('slowest generate 21.0 s',text);self.assertIn('skin_preferences 7.0 s',text);self.assertIn('imports 2.5 s',text)
class Analyze(unittest.TestCase):
 def test_flags(self):
  log='\n'.join([
   '2026-12-07 06:45:00.000 T:1 info <general>: Starting Kodi',
   '2026-12-07 06:45:01.000 T:1 info <general>: Unloaded skin',
   '2026-12-07 06:45:01.100 T:1 info <general>:   load skin from: x',
   '2026-12-07 06:45:04.000 T:1 info <general>: Kodi iOS startup: bootstrap entered (imports 3.000s)',
   '2026-12-07 06:46:00.000 T:1 info <general>: Kodi iOS Drive upload: 4.0 MB piece in 3 s',
   '2026-12-07 06:46:02.000 T:1 info <general>: Kodi iOS own: hand-over: direct in 0.0 s (file .mkv)',
   '2026-12-07 06:46:08.000 T:1 info <general>: Kodi iOS open summary: 9.0 s to first frame | uploads not held | p2p no',
   '2026-12-07 06:46:09.000 T:1 info <general>: Kodi iOS quiet failure: cache reap: OSError boom'])
  text='\n'.join(analyze_log.analyze(log))
  for part in ('BEFORE the service started','slow open (9.0 s','Drive upload piece(s) finished during the open','raw link','hidden failure: cache reap'):self.assertIn(part,text)
 def test_clean_log(self):
  self.assertIn('No known bad patterns',''.join(analyze_log.analyze('2026-12-07 06:45:00.000 T:1 info <general>: hello')))
if __name__=='__main__':unittest.main()
