import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'migration/bundled-bootstrap/resources/lib'))
import ticker,background_box,install_progress,perf_summary
class Clock:
 def __init__(self):self.t=0.0
 def __call__(self):return self.t
class Ticks(unittest.TestCase):
 def test_runs_each_task_when_due_and_honours_returned_interval(self):
  c=Clock();k=ticker.Ticker(lambda s:False,c);hits={'a':0,'b':0}
  def a():hits['a']+=1;return 5
  def b():hits['b']+=1
  k.add('a',2,a);k.add('b',10,b)
  c.t=2.0;wait=k.run_once();self.assertEqual(hits,{'a':1,'b':0});self.assertAlmostEqual(wait,5.0)
  c.t=7.0;k.run_once();self.assertEqual(hits['a'],2);c.t=10.0;k.run_once();self.assertEqual(hits['b'],1)
 def test_a_failing_step_is_logged_once_and_does_not_stop_others(self):
  c=Clock();out=[];k=ticker.Ticker(lambda s:False,c,out.append);ran=[]
  def bad():raise ValueError('x')
  k.add('bad',1,bad);k.add('good',1,lambda:ran.append(1))
  import quiet;quiet._SEEN.clear()
  for i in range(3):c.t+=1.0;k.run_once()
  self.assertEqual(len(ran),3);self.assertEqual(len(out),1);self.assertIn('ticker bad',out[0])
 def test_run_stops_when_wait_says_so(self):
  calls=[];k=ticker.Ticker(lambda s:calls.append(s) or len(calls)>=2);k.add('x',0.1,lambda:None);k.run()
  self.assertEqual(len(calls),2)
class Steppers(unittest.TestCase):
 def test_background_box_reports_once_and_speeds_up_while_shown(self):
  boxes=[('Error','Elementum Burst: boom'),('Error','Elementum Burst: boom'),None];told=[]
  step=background_box.stepper(lambda:boxes.pop(0),told.append)
  first=step();step();last=step()
  self.assertEqual(first,1.0);self.assertEqual(last,background_box.IDLE);self.assertLessEqual(len(told),1)
 def test_install_progress_polls_fast_only_while_an_install_shows(self):
  props={};seq=[('Installing X','Downloading',40),None]
  step=install_progress.stepper(lambda:seq.pop(0),props.__setitem__,props.pop)
  self.assertEqual(step(),0.7);self.assertEqual(step(),3.0)
 def test_perf_summary_logs_only_when_something_happened(self):
  class W:
   def __init__(s):s.p={}
   def getProperty(s,k):return s.p.get(k,'')
   def setProperty(s,k,v):s.p[k]=v
  out=[];step=perf_summary.stepper(W(),lambda:[],lambda:{},out.append,every=60,clock=Clock())
  self.assertEqual(step(),60);self.assertEqual(out,[])
class Stuck(unittest.TestCase):
 def test_a_step_that_never_returns_is_named_and_a_slow_one_is_logged(self):
  c=Clock();out=[];k=ticker.Ticker(lambda s:False,c,out.append)
  def slow():c.t+=2.5
  k.add('slow',1,slow);c.t=1.0;k.run_once();self.assertTrue(any('step slow took 2500 ms' in x for x in out),out)
  k.running=('hung',c.t-12.0);said=[];ticks=iter([False,True])
  k.wait=lambda s:next(ticks);k.watch()
  self.assertTrue(any('step hung has not returned for 12 s' in x for x in out),out)

if __name__=='__main__':unittest.main()
