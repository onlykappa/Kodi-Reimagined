"""The scroll probe: frame rates are kept while the screen moves (a touch is seen or the rate shows animation), per window, one line each."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import scroll_probe as sp

class Lines(list):
    """The scroll lines only; the probe's own diagnostics are checked separately."""
    def __init__(self,raw):self.raw=raw
    def _only(self):return [l for l in self.raw if 'scroll:' in l]
    def __eq__(self,other):return self._only()==other
    def __len__(self):return len(self._only())
    def __getitem__(self,i):return self._only()[i]
    def __iter__(self):return iter(self._only())

class Phone:
    """Kodi's number: new once a second of drawing, and it stands still while nothing is drawn. script: (seconds, number), None: nothing is drawn."""
    def __init__(self,script,touched=False,window=lambda:(13005,'Home'),busy=lambda:False):
        self.now=0.0;self.steps=[];shown='3.00'
        for seconds,number in script:
            for k in range(seconds):
                if number is not None:shown='%.2f'%(number+k%7*0.01)      # two seconds of drawing never come out the same to two places
                self.steps+=[shown]*5
        self.raw=[];self.lines=Lines(self.raw)
        self.probe=sp.Probe(lambda:self.steps[self.at],lambda:touched,window,self.raw.append,busy,clock=lambda:self.now)
    def run(self,start=0,end=None):
        for self.at in range(start,len(self.steps) if end is None else end):
            self.now+=0.2;self.probe.tick()
        return self
    def said(self):
        self.probe.flush();return list(self.lines)

class Tests(unittest.TestCase):
    def test_the_line_names_the_typical_and_slowest_tenth(self):
        self.assertEqual(Phone([(9,60),(2,20),(9,60)]).run().said(),["Kodi iOS scroll: window 13005 'Home': 60 fps typical, 20 fps slowest tenth, 18 whole seconds of moving"])
    def test_one_old_number_is_not_counted_again_and_again(self):
        """Sir's iPhone, build 1388: 16 to 24 fps, the typical equal to the slowest. The page had stopped in that second and nothing was drawn after it."""
        self.assertEqual(Phone([(3,3),(1,16),(12,None)]).run().said(),[])
        self.assertEqual(Phone([(3,3),(1,35),(4,60),(1,22),(20,None),(1,18),(9,None)]).run().said(),["Kodi iOS scroll: window 13005 'Home': 60 fps typical, 60 fps slowest tenth, 4 whole seconds of moving"])
    def test_a_page_that_is_really_slow_is_still_named(self):
        self.assertIn('24 fps typical, 24 fps slowest tenth, 8 whole',Phone([(10,24)]).run().said()[0])
    def test_too_few_seconds_say_nothing(self):
        self.assertEqual(Phone([(4,60)]).run().said(),[])
    def test_nothing_is_sampled_while_idle_or_during_video(self):
        self.assertEqual(Phone([(20,3.12)]).run().probe.samples,{})   # build 619: an idle page reads about 3 fps
        self.assertEqual(Phone([(20,30)],busy=lambda:True).run().probe.samples,{})
    def test_a_window_change_reports_the_window_left(self):
        state={'w':(13002,'Upcoming')};phone=Phone([(10,40),(10,60)],window=lambda:state['w'])
        phone.run(0,50);state['w']=(10000,'Home');phone.run(50)
        self.assertEqual(len(phone.lines),1);self.assertIn("window 13002 'Upcoming': 40 fps",phone.lines[0])
        said=phone.said();self.assertEqual(len(said),2);self.assertIn("window 10000 'Home': 60 fps",said[1]);self.assertIn('60 fps slowest',said[1])
    def test_a_broken_reader_never_raises(self):
        logs=[];probe=sp.Probe(lambda:'n/a',lambda:True,lambda:(1,''),logs.append);probe.tick();self.assertEqual(probe.samples,{})
    def test_an_idle_probe_says_what_it_read_once(self):
        logs=[];probe=sp.Probe(lambda:'3.12',lambda:False,lambda:(1,''),logs.append)
        for _ in range(400):probe.tick()
        self.assertEqual(len(logs),1);self.assertIn("System.FPS '3.12'",logs[0])
    def test_the_first_touched_reading_is_logged_raw(self):
        self.assertTrue(any("first moving reading System.FPS '48.00' (touch)" in l for l in Phone([(1,48)],touched=True).run().raw))
    def test_watch_samples_until_abort_and_flushes_at_the_end(self):
        phone=Phone([(12,50)]);phone.at=-1
        def wait(step):
            phone.at+=1;phone.now+=step;return phone.at>=len(phone.steps)
        sp.watch(phone.probe,wait,flush_every=1e9);self.assertEqual(len(phone.lines),1)
    def test_scrolling_counts_without_a_touch_reading(self):   # build 619, log d366ccf2: System.IdleTime(1) never saw a touch
        phone=Phone([(5,3.1),(10,52),(5,3)]).run();said=phone.said()
        self.assertEqual(len(said),1);self.assertIn("52 fps typical",said[0]);self.assertIn("8 whole seconds of moving",said[0])
        self.assertTrue(any('(animating)' in l for l in phone.raw))
    def test_a_slow_scroll_still_counts_when_touched(self):
        self.assertIn("9 fps typical",Phone([(10,9)],touched=True).run().said()[0])
    def test_a_dialog_on_top_is_the_page_named_by_its_skin_file(self):   # build 621 log 5b1f4222: every Sports line said window 11103
        info=lambda label:{'Window(13010).Property(xmlfile)':'/var/x/portrait/IOSSportsUpcoming.xml','Window(10000).Property(xmlfile)':'Home.xml'}.get(label,'')
        self.assertEqual(sp.page(11103,13010,info),(13010,'IOSSportsUpcoming'))
        self.assertEqual(sp.page(10000,9999,info),(10000,'Home'))          # no dialog: the window itself
        self.assertEqual(sp.page(10000,0,lambda l:1/0),(10000,''))          # a failing reading never raises
    def test_the_service_starts_it(self):
        text=(shared_files.BOOT/'service.py').read_text()
        self.assertIn('scroll_probe.watch',text);self.assertIn("System.IdleTime(1)",text)

if __name__=='__main__':unittest.main()
