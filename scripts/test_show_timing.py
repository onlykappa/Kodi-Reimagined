import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os,sys,unittest
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import show_timing

class Fake:
 def __init__(self):self.t=0.0;self.shown=True;self.tmdb='';self.items=set();self.lines=[]
 def clock(self):return self.t
 def info(self,label):return '' if 'NumItems' in label else 'f' if label=='Container.FolderPath' else (self.tmdb if 'tmdb_id' in label else '')
 def cond(self,c):
  if c=='Window.IsActive(videos)' or c=='Container.Content(seasons)':return self.shown
  if c.endswith('IsUpdating)'):return False
  if c.startswith('Integer.IsGreater'):return int(c.split('(')[2].split(')')[0]) in self.items
  return False

class Timing(unittest.TestCase):
 def test_one_line_with_the_seconds_each_row_took(self):
  f=Fake();s=show_timing.ShowTimes(f.info,f.cond,f.lines.append,f.clock)
  s.step();f.t=2;f.tmdb='1';s.step();f.t=3;f.items={5301,5302};s.step();f.t=6;f.items={5301,5302,5305,5306};s.step();s.step()
  summary=[l for l in f.lines if 'timing' in l];self.assertEqual(len(summary),1);self.assertIn('after 2.0 s',summary[0]);self.assertIn('Starring 3.0 s',summary[0]);self.assertIn('Videos & Trailers 6.0 s',summary[0])
  seconds=[l for l in f.lines if 'show page second' in l];self.assertEqual(len(seconds),4);self.assertIn('TMDb id yes',seconds[1]);self.assertIn('Starring 0',seconds[0])
 def test_gives_up_and_names_the_rows_that_never_came(self):
  f=Fake();s=show_timing.ShowTimes(f.info,f.cond,f.lines.append,f.clock)
  s.step();f.t=50;s.step();self.assertIn('never arrived',f.lines[-1]);self.assertIn('Crew not shown',f.lines[-1])
 def test_silent_off_a_show_page(self):
  f=Fake();f.shown=False;s=show_timing.ShowTimes(f.info,f.cond,f.lines.append,f.clock);s.step();f.t=99;s.step();self.assertEqual(f.lines,[])
unittest.main() if __name__=='__main__' else None
