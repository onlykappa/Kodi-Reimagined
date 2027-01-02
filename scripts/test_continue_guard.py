"""Continue is never a dead end (owner, build 634 log 4b37fc5b: the remembered Umbrella link sat 30 s and "could not open file", and nothing else was tried)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,sys,types,unittest
from pathlib import Path
import shared_files
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(shared_files.LIB))
import continue_guard as g
WATCH=ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
sys.path.insert(0,str(WATCH))
import ios_continue as c

PARAMS={'tmdb_type':'tv','tmdb_id':'73223','season':'2','episode':'8','ios_continue':'1'}
class Home:
    def __init__(self):self.p={}
    def getProperty(self,k):return self.p.get(k,'')
    def setProperty(self,k,v):self.p[k]=v
    def clearProperty(self,k):self.p.pop(k,None)

class OpenedAndCircle(unittest.TestCase):
    """Build 663 log 63e92ff2: the open was cut 3 s after Kodi had its streams, and nothing showed that the video was opening."""
    def test_an_open_whose_streams_are_there_is_not_cut_at_the_short_limit(self):
        mark=g.note(PARAMS,lambda:1000.0)
        self.assertEqual(g.decide(mark,1000+g.LIMIT,False,False,opened=True),'wait')
        self.assertEqual(g.decide(mark,1000+g.LIMIT_OPENED,False,False,opened=True),'fallback')
        self.assertEqual(g.decide(mark,1000+g.LIMIT,False,False,opened=False),'fallback')
        self.assertEqual(g.decide(mark,1000+g.LIMIT,False,True,opened=True),'fallback')   # a failure box still ends it
    def test_the_fallback_keeps_the_circle_flag(self):
        home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0);played=[]
        g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda t:None,now=lambda:1000+g.LIMIT,opened=lambda:False)
        self.assertEqual(home.getProperty(g.OPENING),'1');self.assertEqual(len(played),1)
    def circle(self,playing=False,box=False,visible=False,clock=None):
        self.home=Home();self.calls=[];self.t=[1000.0]
        return g.Circle(self.home,lambda:playing,lambda:box,lambda:visible,lambda:self.calls.append('raise'),lambda:self.calls.append('close'),
                        lambda t:self.calls.append('log'),lambda:self.t[0])
    def test_nothing_is_raised_without_the_flag(self):
        c=self.circle();self.assertEqual(c.tick(),'idle');self.assertEqual(self.calls,[])
    def test_the_circle_is_raised_again_when_kodi_has_closed_its_own(self):
        c=self.circle();self.home.p[g.OPENING]='1'
        self.assertEqual(c.tick(),'keep');self.assertEqual(self.calls,['raise'])
        c.visible=lambda:True;self.calls.clear();self.assertEqual(c.tick(),'keep');self.assertEqual(self.calls,[])
    def test_a_picture_or_a_failure_box_closes_it_and_clears_the_flag(self):
        for kw,word in (({'playing':True},'playing'),({'box':True},'failed')):
            c=self.circle(**kw);self.home.p[g.OPENING]='1'
            self.assertEqual(c.tick(),word);self.assertEqual(self.calls,['close']);self.assertEqual(self.home.getProperty(g.OPENING),'')
    def test_it_is_never_kept_longer_than_the_cap(self):
        c=self.circle();self.home.p[g.OPENING]='1';c.tick();self.t[0]+=g.CIRCLE_CAP
        self.assertEqual(c.tick(),'gave up');self.assertIn('close',self.calls);self.assertEqual(self.home.getProperty(g.OPENING),'')

class Rules(unittest.TestCase):
    def test_the_retry_address_is_the_same_title_without_the_remembered_link(self):
        url=g.retry_url(PARAMS);self.assertTrue(url.startswith('plugin://plugin.video.themoviedb.helper/?'))
        for part in ('info=play','tmdb_type=tv','tmdb_id=73223','season=2','episode=8','ios_continue=1','ios_fast=0'):self.assertIn(part,url)
        movie=g.retry_url({'tmdb_type':'movie','tmdb_id':'5','ios_continue':'1'});self.assertNotIn('season',movie);self.assertIn('ios_fast=0',movie)
    def test_what_each_moment_means(self):
        mark=g.note(PARAMS,lambda:1000.0)
        self.assertEqual(g.decide('',1001,False,False),'none')
        self.assertEqual(g.decide(mark,1005,False,False),'wait')
        self.assertEqual(g.decide(mark,1005,True,False),'ok')                 # a picture is up: done
        self.assertEqual(g.decide(mark,1005,False,True),'fallback')           # Kodi's failure box
        self.assertEqual(g.decide(mark,1000+g.LIMIT,False,False),'fallback')  # no picture in time
        self.assertEqual(g.decide(mark,1000+g.LIMIT+9,True,False),'ok')       # a slow open that did start is left alone
        self.assertEqual(g.decide('junk',1,False,False),'ok');self.assertEqual(g.decide(json.dumps({'at':1,'retry':'http://x'}),99,False,False),'ok')   # never run an address that is not a plugin's
    def test_a_fallback_stops_closes_and_plays_once(self):
        home=Home();home.setProperty(g.MARK,g.note(PARAMS,lambda:1000.0));did=[];logs=[]
        v=g.step(home,lambda:False,lambda:True,lambda:did.append('stop'),lambda:did.append('close'),lambda u:did.append(('play',u)),logs.append,lambda:1012.0)
        self.assertEqual(v,'fallback');self.assertEqual(did[:2],['stop','close']);self.assertEqual(did[2],('play',g.retry_url(PARAMS)+',resume'));self.assertEqual(home.getProperty(g.MARK),'')
        self.assertIn('12 s, failure box up',logs[0]);self.assertNotIn('http',logs[0])
        self.assertEqual(g.step(home,lambda:False,lambda:True,lambda:1,lambda:1,lambda u:self.fail('twice'),logs.append,lambda:1013.0),'none')   # the note is gone: nothing runs again
    def test_a_film_started_meanwhile_is_never_stopped(self):
        """Review H18: film A does not open; while its rescue reads and writes files, the person starts film B, by any way."""
        for name,value in ((g.MARK,g.note(dict(PARAMS,tmdb_id='2'),lambda:1011.0)),('KodiIOS.OpenWanted','1011.0'),('KodiIOS.Open',json.dumps({'t':1011.0,'via':'live'})),('playing','1')):
            for when in ('before','forget','stop','close'):
                home=Home();mark=g.note(PARAMS,lambda:1000.0,'','k');home.setProperty(g.MARK,mark);home.setProperty('KodiIOS.OpenWanted','999.0');did=[]
                def newer(step):
                    if step==when:home.setProperty(name,value)
                def do(step):did.append(step);newer(step)
                newer('before')
                verdict=g.step(home,lambda:bool(home.getProperty('playing')),lambda:True,lambda:do('stop'),lambda:do('close'),lambda url:did.append(url),lambda text:None,lambda:1012.0,forget=lambda key:newer('forget'))
                with self.subTest(name=name,when=when):
                    if when=='before' and name==g.MARK:self.assertIn('tmdb_id=2',did[-1]);continue      # its own note, its own rescue
                    self.assertEqual(did,{'before':[],'forget':[],'stop':['stop','close'],'close':['stop','close']}[when]);self.assertIn(verdict,('newer','ok'))
                    self.assertEqual(home.getProperty(g.MARK),value if name==g.MARK else '')
    def test_a_picture_clears_the_note(self):
        home=Home();home.setProperty(g.MARK,g.note(PARAMS,lambda:1000.0))
        self.assertEqual(g.step(home,lambda:True,lambda:False,lambda:self.fail('stop'),lambda:1,lambda u:self.fail('play'),lambda t:1,lambda:1003.0),'ok');self.assertEqual(home.getProperty(g.MARK),'')
    def test_the_loop_survives_errors_and_ends_when_kodi_closes(self):
        home=Home();home.setProperty(g.MARK,'x');ticks=iter([False,False,True]);logs=[]
        def bad(*a):raise RuntimeError('x')
        g.watch(home,bad,bad,bad,bad,bad,logs.append,lambda s:next(ticks))
        self.assertTrue(any('RuntimeError' in l for l in logs))

class Wiring(unittest.TestCase):
    def load(self):
        spec=importlib.util.spec_from_file_location('watch_guard',WATCH/'ios_watch_dialog.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
    def seeded(self):
        box={'t':'{}'};read=lambda l:box['t'];write=lambda l,t:box.__setitem__('t',t)
        pl=types.SimpleNamespace(tmdb_type='tv',tmdb_id='73223',season='2',episode='8',details=types.SimpleNamespace(infolabels={'title':'t','tvshowtitle':'s'},art={}))
        c.record(pl,read,write,choice='umbrella');c.update(read,write,600,1400,now=lambda:1000.0,stream='https://dl.example.invalid/f.mkv');return read
    def test_the_second_try_never_uses_the_remembered_link(self):
        m=self.load();read=self.seeded()
        never=lambda *a:self.fail('played the remembered link')
        self.assertFalse(m.fast_stream(7,dict(PARAMS,ios_fast='0'),read,alive=lambda u:True,play=never,now=lambda:1500.0))
        played=[];self.assertTrue(m.fast_stream(7,PARAMS,read,alive=lambda u:True,play=lambda *a:played.append(a),now=lambda:1500.0));self.assertEqual(len(played),1)
    def test_the_service_runs_the_guard_and_the_plugin_leaves_the_note(self):
        svc=(shared_files.BOOT/'service.py').read_text();self.assertIn('continue_guard.watch(home,',svc);self.assertIn("Window.IsActive(yesnodialog) | Window.IsActive(okdialog)",svc)
        self.assertIn('continue_guard.note(params,now,remembered,item_key)',(WATCH/'ios_watch_dialog.py').read_text())
    def test_the_source_search_waits_three_seconds_for_a_page_that_is_opening(self):
        svc=(shared_files.BOOT/'service.py').read_text();self.assertIn('if opened<3:return False',svc)
class ForgetsTheSavedVersion(unittest.TestCase):
    """Owner 2026-11-25 (build 698 log f12dfcdd): the guard's second try replayed the same saved version through Umbrella at once, no list, the same slow server; and the loading circle sat over the list."""
    def run_fallback(self,key='episode:73223:2:8',forget=None):
        home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0,'https://x/y.mkv',key);played=[];logs=[];calls=[]
        g.step(home,lambda:False,lambda:False,lambda:calls.append('stop'),lambda:calls.append('close'),lambda url:(calls.append('play'),played.append(url)),logs.append,
               now=lambda:1000+g.LIMIT,opened=lambda:False,forget=forget);return home,played,logs,calls
    def test_the_second_try_answers_kodis_own_question(self):
        """Laptop tester 2026-12-30: after a dead link Kodi asked "Resume from / Play from beginning" a second time, and nothing went on until it was answered."""
        import from_start,time
        for chosen,word in ((False,',resume'),(True,',noresume')):
            home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0,'u','k');played=[]
            if chosen:home.p[from_start.NOTE]='k@%d'%time.time()
            g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda x:None,now=lambda:1000+g.LIMIT)
            self.assertEqual(played,[g.retry_url(PARAMS)+word])
    def test_the_note_carries_the_title_key(self):
        self.assertEqual(json.loads(g.note(PARAMS,lambda:1.0,'u','k1'))['key'],'k1');self.assertEqual(json.loads(g.note(PARAMS,lambda:1.0))['key'],'')
    def test_a_dead_link_makes_the_guard_forget_the_saved_version_before_the_second_try(self):
        forgotten=[];home,played,logs,calls=self.run_fallback(forget=forgotten.append)
        self.assertEqual(forgotten,['episode:73223:2:8']);self.assertEqual(len(played),1);self.assertIn('ios_fast=0',played[0])
        self.assertLess(calls.index('stop'),calls.index('play'));self.assertTrue(any('saved version is forgotten' in l for l in logs))
    def test_nothing_is_forgotten_without_a_key_and_a_failure_never_blocks_the_second_try(self):
        forgotten=[];self.run_fallback(key='',forget=forgotten.append);self.assertEqual(forgotten,[])
        def broken(key):raise OSError('disk')
        home,played,logs,calls=self.run_fallback(forget=broken);self.assertEqual(len(played),1);self.assertTrue(any('could not forget' in l for l in logs))
    def test_the_overlay_passes_the_key_and_the_service_wires_forget_and_the_picker_closes_the_circle(self):
        overlay=(WATCH/'ios_watch_dialog.py').read_text();service=(shared_files.BOOT/'service.py').read_text()
        picker=(shared_files.LIB/'umbrella_picker.py').read_text()
        self.assertIn('continue_guard.note(params,now,remembered,item_key)',overlay);self.assertIn('forget=forget',service);self.assertIn('ios_continue.forget_choice(read,write,item_key)',service)
        self.assertLess(picker.index(' share(meta)\n close_circle()'),picker.index('choice=deck.run('))   # closed before the list opens
        self.assertIn("clearProperty('KodiIOS.ContinueOpening')",picker)

class SmarterLimits(unittest.TestCase):
    """The guard needs to work (owner 2026-11-25): 30 s of nothing is too long, a slow open that has begun still gets its time."""
    def test_a_continue_whose_open_never_began_is_given_up_after_ten_seconds(self):
        mark=g.note(PARAMS,lambda:1000.0)
        self.assertEqual(g.decide(mark,1000+g.NOTHING-1,False,False,opened=False,has_media=False),'wait')
        self.assertEqual(g.decide(mark,1000+g.NOTHING,False,False,opened=False,has_media=False),'fallback')
        self.assertEqual(g.decide(mark,1000+g.NOTHING,False,False,opened=False,has_media=True),'wait')    # Kodi is opening: the longer limit
        self.assertEqual(g.decide(mark,1000+g.NOTHING,False,False,opened=True,has_media=False),'wait')
    def test_the_plain_limit_is_twenty_seconds_and_an_open_with_streams_keeps_its_longer_one(self):
        mark=g.note(PARAMS,lambda:1000.0)
        self.assertEqual((g.LIMIT,g.NOTHING,g.LIMIT_OPENED),(20.0,10.0,45.0))
        self.assertEqual(g.decide(mark,1000+g.LIMIT,False,False,opened=False,has_media=True),'fallback')
        self.assertEqual(g.decide(mark,1000+g.LIMIT,False,False,opened=True,has_media=True),'wait')
    def test_step_asks_kodi_whether_it_has_media(self):
        home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0);played=[]
        verdict=g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda t:None,now=lambda:1000+g.NOTHING,opened=lambda:False,has_media=lambda:False)
        self.assertEqual(verdict,'fallback');self.assertEqual(len(played),1)


class ProgressAwareGuard(unittest.TestCase):
    """Owner log, build 1065: every debrid open sat about 24 s after "Creating Demuxer", so a flat 20 s cut every Continue and the second try stalled again."""
    def stamp(self,when):
        import time
        return time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(when))+'.123'
    def test_a_slow_open_that_is_reading_the_link_is_not_cut_at_twenty_seconds(self):
        mark=g.note(PARAMS,lambda:1000.0,'u','k')
        self.assertEqual(g.decide(mark,1000+24.5,False,False,opened=False,has_media=True,demuxing=True),'wait')
        self.assertEqual(g.decide(mark,1000+g.DEMUXING,False,False,opened=False,has_media=True,demuxing=True),'fallback')    # the hard ceiling
        self.assertEqual(g.decide(mark,1000+24.5,False,False,opened=False,has_media=True,demuxing=False),'fallback')        # nothing is reading: stuck
        self.assertEqual(g.decide(mark,1000+24.5,False,True,opened=False,has_media=True,demuxing=True),'fallback')          # a failure box always ends it
        self.assertGreater(g.DEMUXING,30.0)      # longer than Kodi's own give-up, and than the slowest good open seen (24.5 s)
    def test_the_log_is_read_only_after_the_plain_limit_and_decides_progress(self):
        asked=[];home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0,'u','k');played=[]
        def demuxing(since):asked.append(since);return True
        for t in (1005,1015):
            g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda x:None,now=lambda t=t:t,demuxing=demuxing)
        self.assertEqual(asked,[]);self.assertEqual(played,[])
        g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda x:None,now=lambda:1024.5,demuxing=demuxing)
        self.assertEqual((len(asked),played),(1,[]))      # asked once the plain limit had passed, and the open was left alone
    def test_a_truly_dead_open_still_falls_back_at_twenty_seconds(self):
        home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0,'u','k');played=[]
        g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda x:None,now=lambda:1000+g.LIMIT,demuxing=lambda since:False)
        self.assertEqual(len(played),1)
    def test_the_log_reader(self):
        text='\n'.join(['%s T:1 info <general>: x'%self.stamp(990),'%s T:2 debug <general>: Creating Demuxer'%self.stamp(1003)])
        self.assertTrue(g.demuxer_started(text,1000.0))
        self.assertFalse(g.demuxer_started(text,1010.0))                       # that demuxer belongs to an older open
        self.assertFalse(g.demuxer_started('no such line\nCreating Demuxer without a stamp',0.0))
        self.assertFalse(g.demuxer_started(None,0.0))
    def test_the_guard_keeps_the_resume_point_across_the_stop(self):
        home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0,'u','episode:1:2:8');order=[];logs=[]
        g.step(home,lambda:False,lambda:False,lambda:order.append('stop'),lambda:order.append('close'),lambda url:order.append('play'),logs.append,now=lambda:1000+g.LIMIT,
               resume=lambda key:(order.append('read'),(1098.0,2400.0))[1],restore=lambda key,held:order.append(('restore',key,held[0])))
        self.assertEqual(order,['read','stop','close',('restore','episode:1:2:8',1098.0),'play'])
        self.assertTrue(any('resume point is kept (1098 s)' in l for l in logs));self.assertFalse(any('Umbrella' in l for l in logs))
    def test_a_resume_that_cannot_be_read_or_put_back_never_blocks_the_second_try(self):
        def broken(*a):raise OSError('disk')
        home=Home();home.p[g.MARK]=g.note(PARAMS,lambda:1000.0,'u','k');played=[]
        g.step(home,lambda:False,lambda:False,lambda:None,lambda:None,played.append,lambda x:None,now=lambda:1000+g.LIMIT,resume=broken,restore=broken)
        self.assertEqual(len(played),1)
    def test_ios_continue_never_lowers_a_resume_point(self):
        import importlib.util,json
        spec=importlib.util.spec_from_file_location('ios_continue',WATCH/'ios_continue.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        store={m.STORE:json.dumps({'items':{'k':{'position':0,'total':2400}}})}
        read=lambda loc:store.get(loc,'');write=lambda loc,text:store.__setitem__(loc,text)
        self.assertTrue(m.keep_resume(read,write,'k',1098,2400));self.assertEqual(m.resume_of(read,'k'),(1098.0,2400.0))
        self.assertFalse(m.keep_resume(read,write,'k',500,2400));self.assertEqual(m.resume_of(read,'k')[0],1098.0)      # a later, higher point stays
        self.assertFalse(m.keep_resume(read,write,'missing',500,2400));self.assertIsNone(m.resume_of(read,'missing'))
    def test_the_service_wires_the_log_reader_and_the_resume_helpers(self):
        svc=(shared_files.BOOT/'service.py').read_text()
        for text in ('demuxing=lambda since:continue_guard.demuxer_started(log_tail(),since)','resume=resume,restore=restore','ios_continue.keep_resume'):self.assertIn(text,svc)

if __name__=='__main__':unittest.main()
