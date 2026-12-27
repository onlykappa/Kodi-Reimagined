"""The scroll probe: frame rates are kept while the screen moves (a touch is seen or the rate shows animation), per window, one line each."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import scroll_probe as sp

class Lines(list):
    """The scroll lines only; the probe's own diagnostics are checked separately."""
    def __init__(self,raw):self.raw=raw
    def _only(self):return [l for l in self.raw if 'scroll:' in l]
    def __eq__(self,other):return self._only()==other
    def __len__(self):return len(self._only())
    def __getitem__(self,i):return self._only()[i]
    def __iter__(self):return iter(self._only())

def make(fps_values,touched=lambda:True,window=lambda:(13005,'Home'),busy=lambda:False):
    logs=[];values=iter(fps_values)
    return sp.Probe(lambda:next(values),touched,window,logs.append,busy),Lines(logs)

class Tests(unittest.TestCase):
    def test_the_line_names_the_typical_and_slowest_tenth(self):
        probe,logs=make([60]*18+[20,20])
        for _ in range(20):probe.tick()
        probe.flush();self.assertEqual(logs,["Kodi iOS scroll: window 13005 'Home': 60 fps typical, 20 fps slowest tenth, 20 samples while moving"])
    def test_too_few_samples_say_nothing(self):
        probe,logs=make([60]*5)
        for _ in range(5):probe.tick()
        probe.flush();self.assertEqual(logs,[])
    def test_nothing_is_sampled_while_idle_or_during_video(self):
        probe,logs=make([3.12]*20,touched=lambda:False)   # build 619: an idle page reads about 3 fps
        for _ in range(20):probe.tick()
        self.assertEqual(probe.samples,{})
        probe,_=make([30]*20,busy=lambda:True)
        for _ in range(20):probe.tick()
        self.assertEqual(probe.samples,{})
    def test_a_window_change_reports_the_window_left(self):
        state={'w':(13002,'Upcoming')};raw=[];logs=Lines(raw);values=iter([40]*10+[60]*10)
        probe=sp.Probe(lambda:next(values),lambda:True,lambda:state['w'],raw.append)
        for _ in range(10):probe.tick()
        state['w']=(10000,'Home')
        for _ in range(10):probe.tick()
        self.assertEqual(len(logs),1);self.assertIn("window 13002 'Upcoming': 40 fps",logs[0])
        probe.flush();self.assertIn("window 10000 'Home': 60 fps",logs[1])
    def test_a_broken_reader_never_raises(self):
        logs=[];probe=sp.Probe(lambda:'n/a',lambda:True,lambda:(1,''),logs.append);probe.tick();self.assertEqual(probe.samples,{})
    def test_an_idle_probe_says_what_it_read_once(self):
        logs=[];probe=sp.Probe(lambda:'3.12',lambda:False,lambda:(1,''),logs.append)
        for _ in range(400):probe.tick()
        self.assertEqual(len(logs),1);self.assertIn("System.FPS '3.12'",logs[0])
    def test_the_first_touched_reading_is_logged_raw(self):
        probe,lines=make([48]);probe.tick();self.assertTrue(any('first moving reading System.FPS 48 (touch)' in l for l in lines.raw))
    def test_watch_samples_until_abort_and_flushes_at_the_end(self):
        probe,logs=make([50]*12);calls=[0]
        def wait(step):
            calls[0]+=1;return calls[0]>12
        sp.watch(probe,wait,flush_every=1e9,step=0.0);self.assertEqual(len(logs),1)
    def test_scrolling_counts_without_a_touch_reading(self):   # build 619, log d366ccf2: System.IdleTime(1) never saw a touch
        probe,logs=make([3.1]*5+[52]*10+[3.0]*5,touched=lambda:False)
        for _ in range(20):probe.tick()
        probe.flush();self.assertEqual(len(logs),1);self.assertIn("52 fps typical",logs[0]);self.assertIn("10 samples while moving",logs[0])
        self.assertTrue(any('(animating)' in l for l in logs.raw))
    def test_a_slow_scroll_still_counts_when_touched(self):
        probe,logs=make([9]*10)
        for _ in range(10):probe.tick()
        probe.flush();self.assertIn("9 fps typical",logs[0])
    def test_a_dialog_on_top_is_the_page_named_by_its_skin_file(self):   # build 621 log 5b1f4222: every Sports line said window 11103
        info=lambda label:{'Window(13010).Property(xmlfile)':'/var/x/portrait/IOSSportsUpcoming.xml','Window(10000).Property(xmlfile)':'Home.xml'}.get(label,'')
        self.assertEqual(sp.page(11103,13010,info),(13010,'IOSSportsUpcoming'))
        self.assertEqual(sp.page(10000,9999,info),(10000,'Home'))          # no dialog: the window itself
        self.assertEqual(sp.page(10000,0,lambda l:1/0),(10000,''))          # a failing reading never raises
    def test_the_service_starts_it(self):
        text=(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/service.py').read_text()
        self.assertIn('scroll_probe.watch',text);self.assertIn("System.IdleTime(1)",text)

if __name__=='__main__':unittest.main()
