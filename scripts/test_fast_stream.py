"""Continue resumes an Umbrella title from the link it was playing (owner, build 618: continuing took 15 s because Umbrella ran again)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,sys,time,unittest,unittest.mock
from pathlib import Path
LIB=Path(__file__).resolve().parents[1]/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
sys.path.insert(0,str(LIB))
import ios_continue as c
import shared_files

def store():
    box={'text':'{}'}
    return (lambda location:box['text']),(lambda location,text:box.__setitem__('text',text)),box

def player(tmdb='312359',season='1',episode='1'):
    import types
    return types.SimpleNamespace(tmdb_type='tv',tmdb_id=tmdb,season=season,episode=episode,details=types.SimpleNamespace(infolabels={'title':'The God Who Destroys','tvshowtitle':'Dragon Ball Super: Beerus'},art={'poster':'p.jpg'}))

class Record(unittest.TestCase):
    def test_the_link_is_kept_for_umbrella_titles_only_and_never_the_phones_own_proxy(self):
        read,write,box=store();c.record(player(),read,write,choice='umbrella')
        c.update(read,write,120,1400,stream='http://127.0.0.1:50465/x');self.assertNotIn('stream',json.loads(box['text'])['items']['episode:312359:1:1'])
        c.update(read,write,130,1400,stream='https://dl.example.invalid/f.mkv');entry=json.loads(box['text'])['items']['episode:312359:1:1']
        self.assertEqual(entry['stream']['url'],'https://dl.example.invalid/f.mkv')
        read2,write2,box2=store();c.record(player(),read2,write2,choice='elementum');c.update(read2,write2,5,10,stream='https://x.invalid/a')
        self.assertNotIn('stream',json.loads(box2['text'])['items']['episode:312359:1:1'])
    def test_the_site_of_a_free_film_is_kept_with_its_link(self):
        read,write,box=store();c.record(player(),read,write,choice='own');stream=lambda:json.loads(box['text'])['items']['episode:312359:1:1']['stream']
        c.update(read,write,10,100,now=lambda:1.0,stream='https://x.invalid/a',site='111477');c.update(read,write,20,100,now=lambda:2.0,stream='https://x.invalid/a')
        self.assertEqual(stream(),{'url':'https://x.invalid/a','at':1.0,'site':'111477'})
        c.update(read,write,30,100,now=lambda:3.0,stream='https://x.invalid/b');self.assertEqual(stream(),{'url':'https://x.invalid/b','at':3.0})
    def test_the_age_is_the_links_age_and_starting_again_keeps_it(self):
        read,write,box=store();c.record(player(),read,write,choice='umbrella')
        c.update(read,write,10,100,now=lambda:1000.0,stream='https://x.invalid/a');c.update(read,write,20,100,now=lambda:5000.0,stream='https://x.invalid/a')
        self.assertEqual(json.loads(box['text'])['items']['episode:312359:1:1']['stream']['at'],1000.0)
        c.record(player(),read,write,choice='umbrella',preserve_player=True)
        self.assertIn('stream',json.loads(box['text'])['items']['episode:312359:1:1'])

class Fast(unittest.TestCase):
    def load(self):
        spec=importlib.util.spec_from_file_location('watch_fast2',LIB/'ios_watch_dialog.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
    def seeded(self,position=300,total=1400,at=1000.0,player_name='umbrella',url='https://dl.example.invalid/f.mkv'):
        read,write,box=store();c.record(player(),read,write,choice=player_name)
        c.update(read,write,position,total,now=lambda:at,stream=url);return read
    PARAMS={'tmdb_type':'tv','tmdb_id':'312359','season':'1','episode':'1','ios_continue':'1'}
    def test_a_fresh_working_link_resumes_without_umbrella(self):
        m=self.load();played=[];read=self.seeded()
        self.assertTrue(m.fast_stream(7,self.PARAMS,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append((h,url,pos,total)),now=lambda:1500.0))
        self.assertEqual(played,[(7,'https://dl.example.invalid/f.mkv',300.0,1400.0)])
    def test_a_link_that_may_be_another_show_goes_the_normal_way_unless_it_was_chosen_since(self):   # HOME PC, 2027-01-01
        import types
        from unittest import mock
        m=self.load();said=[]
        for doubt,since,plays in ((True,0,False),(True,1200,False),(True,900,True),(False,0,True)):
            played=[];lib=types.SimpleNamespace(other_show=lambda *a:said.append(a) or doubt);choice=types.SimpleNamespace(taken_since=lambda folder,values:since)
            fake=types.SimpleNamespace(translatePath=lambda p:p);library=types.SimpleNamespace(boot_path=lambda v:None)
            with mock.patch.dict(sys.modules,{'source_match':lib,'stream_quality':choice,'xbmcvfs':fake,'ios_library':library,'xbmcgui':types.SimpleNamespace(Window=lambda i:types.SimpleNamespace(getProperty=lambda n:''))}),mock.patch.object(m,'_two_pictures',lambda *a:False),mock.patch.object(m,'_held_back',lambda u:False),\
              mock.patch.object(m,'_opening_kept',lambda u:False),mock.patch.object(m,'_from_start',lambda k:False),mock.patch.object(m,'_too_heavy',lambda *a:''),mock.patch.object(m,'_silent',lambda u:False):
                self.assertEqual(m.fast_stream(7,self.PARAMS,self.seeded(),alive=lambda url:True,play=lambda *a:played.append(1),now=lambda:1500.0),plays,(doubt,since))
            self.assertEqual(bool(played),plays)
        self.assertEqual(said[0],('https://dl.example.invalid/f.mkv','Dragon Ball Super: Beerus','312359','1','1',2.5))
    def test_an_outage_of_tmdb_is_waited_for_once_in_ten_minutes(self):
        import types
        from unittest import mock
        m=self.load();waits=[];kept={};home=types.SimpleNamespace(getProperty=lambda n:kept.get(n,''),setProperty=kept.__setitem__)
        lib=types.SimpleNamespace(other_show=lambda *a:waits.append(a[-1]));clock=[10000.0]
        with mock.patch.dict(sys.modules,{'source_match':lib,'xbmcgui':types.SimpleNamespace(Window=lambda i:home),'xbmcvfs':types.SimpleNamespace(),'ios_library':types.SimpleNamespace(boot_path=lambda v:None)}),mock.patch('time.time',lambda:clock[0]):
            for clock[0] in (10000.0,10060.0,10599.0,10700.0):self.assertFalse(m._other_show('https://x.invalid/a.mkv',{'tvshowtitle':'T'},'1','1','1'))
        self.assertEqual(waits,[2.5,0.3,0.3,2.5])
    def test_any_play_of_a_title_streamed_lately_reopens_from_its_link(self):   # owner, 2026-11-21: "same logic ... after it has been opened the first time"
        m=self.load();played=[];read=self.seeded()
        params={k:v for k,v in self.PARAMS.items() if k!='ios_continue'}   # a show page's Play, Next Episode: not started by Continue
        self.assertTrue(m.fast_stream(7,params,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append((h,url,pos)),now=lambda:1500.0))
        self.assertEqual(played,[(7,'https://dl.example.invalid/f.mkv',300.0)])
        self.assertFalse(m.fast_stream(7,dict(params,ios_choose='1'),read,alive=lambda url:True,play=lambda *a:played.append('x'),now=lambda:1500.0))   # asked to choose
        self.assertEqual(len(played),1)
    def test_our_own_sources_get_the_same_reopen_and_record_their_link(self):   # DEC-098: an own-route title resumes from its link, no new search
        m=self.load();played=[];read=self.seeded(player_name='own')
        self.assertTrue(m.fast_stream(7,self.PARAMS,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append(url),now=lambda:1500.0))
        self.assertEqual(played,['https://dl.example.invalid/f.mkv'])
    def test_a_title_without_a_link_is_looked_for_once_per_tap(self):
        import types;from unittest import mock
        m=self.load();kept={};home=types.SimpleNamespace(getProperty=lambda n:kept.get(n,''),setProperty=kept.__setitem__,clearProperty=lambda n:kept.pop(n,None))
        key=c.key({'kind':'episode','tmdb_id':'312359','season':'1','episode':'1'});other=c.key({'kind':'episode','tmdb_id':'312359','season':'1','episode':'2'})
        with mock.patch.dict(sys.modules,{'xbmcgui':types.SimpleNamespace(Window=lambda n:home)}):
            self.assertFalse(m.fast_stream(7,self.PARAMS,self.seeded(),alive=lambda url:False,now=lambda:1500.0));self.assertEqual(kept,{})      # there is one, it did not answer: looked at again
            self.assertFalse(m.fast_stream(7,self.PARAMS,self.seeded(player_name='elementum'),now=lambda:1500.0))
            self.assertTrue(c.had_no_link(key));self.assertFalse(c.had_no_link(key))      # believed once
            for asked,later in ((other,0),(key,901),(key,-5),('',0)):
                c.no_link(key,home,lambda:1000);self.assertFalse(c.had_no_link(asked,home,lambda later=later:1000+later),(asked,later))
            self.assertEqual(kept,{})
        plugin=(LIB.parents[1]/'default.py').read_text(encoding='utf-8')
        self.assertLess(plugin.index('no_link=ios_continue.had_no_link(item_key)'),plugin.index('     if not no_link:'))
        looked=plugin.index('if ios_watch_dialog.fast_stream(handle,mapped):return')      # a play without the sheet says it itself: used up at once, or the next Play searches anew
        self.assertIn('ios_continue.had_no_link(item_key)',plugin[looked:].splitlines()[1])
    def test_every_reason_to_use_the_normal_way(self):
        m=self.load();never=lambda *a:self.fail('must not play')
        run=lambda read,params=None,**k:m.fast_stream(7,params or self.PARAMS,read,alive=k.get('alive',lambda url:True),play=never,now=k.get('now',lambda:1500.0))
        self.assertFalse(run(self.seeded(),dict(self.PARAMS,ios_choose='1')))             # the person asked to choose a source
        self.assertFalse(run(self.seeded(player_name='elementum')))                       # not an Umbrella title
        self.assertFalse(run(self.seeded(),now=lambda:1000.0+m.STREAM_FRESH+1))           # the link is too old
        self.assertFalse(run(self.seeded(),alive=lambda url:False))                       # it no longer answers
        self.assertFalse(run(self.seeded(position=1350)))                                 # finished: the next episode is the normal way
        self.assertFalse(run(self.seeded(),dict(self.PARAMS,episode='2')))                # another episode has no link
        sys.path.append(str(shared_files.LIB))
        self.assertFalse(run(self.seeded(url='https://dl.example.invalid/x/The.Show.S01E01.1080p.3D.HSBS.mkv')))      # two pictures side by side, kept from before
    def test_a_title_stopped_within_seconds_reopens_from_its_link_at_the_start(self):
        # ISSUE-489: ten fresh titles opened and stopped within seconds all took the whole way again on their second open
        m=self.load();played=[]
        play=lambda handle,entry,url,position,total:played.append((url,position))
        for stopped_at in (0,2,4):
            played.clear()
            ok=m.fast_stream(7,self.PARAMS,self.seeded(position=stopped_at),alive=lambda url:True,play=play,now=lambda:1500.0)
            self.assertTrue(ok,stopped_at)
            self.assertEqual(played[0][1],0.0)
        self.assertFalse(m.fast_stream(7,self.PARAMS,self.seeded(position=1350),alive=lambda url:True,play=play,now=lambda:1500.0))   # finished: the normal way
        self.assertFalse(m.fast_stream(7,self.PARAMS,self.seeded(position=2),alive=lambda url:False,play=play,now=lambda:1500.0))     # a dead link still goes the normal way
    def test_the_fast_copy_door_tries_a_stream_after_a_local_copy(self):
        text=(LIB/'ios_watch_dialog.py').read_text()
        door=text.split('def fast_copy(',1)[1].split('\ndef ',1)[0]
        order=[door.index(part) for part in ('if _fast_local(handle,params,read_art,find,play,resume):return True','if fast_stream(handle,params):return True','return early_sheet(params) or episode_tap(handle,params)')]
        self.assertEqual(order,sorted(order))
    def test_continue_plays_the_link_directly_by_default(self):   # build 622 log ac85bba1: the cache route made the debrid server refuse Kodi
        m=self.load();played=[];read=self.seeded()
        self.assertTrue(m.fast_stream(7,self.PARAMS,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append(url),now=lambda:1500.0))
        self.assertEqual(played,['https://dl.example.invalid/f.mkv'])
    def test_continue_goes_through_the_services_cache_with_the_resume_point(self):
        # Step 2 (owner, build 620 log 80ea6c76): Continue took 12.3 s; Kodi read the debrid link over one connection because Continue skipped Umbrella's cache
        m=self.load();played=[];asked=[];read=self.seeded(position=350,total=1400)
        route=lambda url,resume:(asked.append((url,resume)),'http://127.0.0.1:5555/media')[1]
        self.assertTrue(m.fast_stream(7,self.PARAMS,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append(url),now=lambda:1500.0,route=route))
        self.assertEqual(asked,[('https://dl.example.invalid/f.mkv',0.25)]);self.assertEqual(played,['http://127.0.0.1:5555/media'])
    def test_without_the_cache_the_link_itself_plays(self):
        m=self.load();played=[];read=self.seeded()
        self.assertTrue(m.fast_stream(7,self.PARAMS,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append(url),now=lambda:1500.0,route=lambda url,resume:url))
        self.assertEqual(played,['https://dl.example.invalid/f.mkv'])
        self.assertEqual(m._cache_route('https://dl.example.invalid/f.mkv',0.5),'https://dl.example.invalid/f.mkv')   # no Kodi, no service: unchanged
    def test_a_link_whose_server_sends_nothing_is_not_given_to_kodi(self):
        """Tester, 2026-12-31: the look before the hand-over got no byte in 6 s, Kodi got the link all the same and stood still for 22 s."""
        sys.path.insert(0,str(shared_files.LIB))
        import remote_media
        link='https://dl.example.invalid/f.mkv'
        for silent,windows,plays in ((True,True,False),(True,False,True),(False,True,True)):
            m=self.load();played=[];read=self.seeded()
            def route(url,resume):
                remote_media.preflight(url,None,check=lambda link,limit:None if silent else .4)
                return url
            with unittest.mock.patch.object(remote_media.umbrella_recovery,'selected',lambda *a:None),unittest.mock.patch('os.name','nt' if windows else 'posix'):
                self.assertEqual(m.fast_stream(7,self.PARAMS,read,alive=lambda url:True,play=lambda h,entry,url,pos,total:played.append(url),now=lambda:1500.0,route=route),plays)
            self.assertEqual(played,[link] if plays else [])
    def test_the_resume_blocks(self):
        sys.path.insert(0,str(shared_files.LIB))
        import remote_media as rm
        mb=1024*1024
        self.assertEqual(rm.resume_blocks(0.5,400*mb,4*mb),[49,50,51])
        self.assertEqual(rm.resume_blocks(None,400*mb,4*mb),[]);self.assertEqual(rm.resume_blocks(0,400*mb,4*mb),[]);self.assertEqual(rm.resume_blocks(1.2,400*mb,4*mb),[])
        self.assertEqual(rm.resume_blocks(0.999,400*mb,4*mb),[98])   # never the last block (asked for already) or past it
        text=(Path(rm.__file__)).read_text()
        self.assertIn("kwargs={'blocks':OPEN_BLOCKS,'extra':KODI_AHEAD,'resume':resume}",text)
    def test_a_link_check_never_raises_or_logs_the_address(self):
        m=self.load();self.assertFalse(m._link_alive('http://127.0.0.1:9/x|User-Agent=a'))
    def test_a_slow_server_is_not_a_dead_link_but_a_refusal_is(self):
        import socket,threading
        m=self.load()
        silent=socket.socket();silent.bind(('127.0.0.1',0));silent.listen(1)   # accepts the connection, never answers
        self.addCleanup(silent.close)
        self.assertTrue(m._link_alive('http://127.0.0.1:%d/x'%silent.getsockname()[1],timeout=0.3))
        refuse=socket.socket();refuse.bind(('127.0.0.1',0));refuse.listen(1)
        def answer():
            c,_=refuse.accept();c.recv(2048);c.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n');c.close()
        threading.Thread(target=answer,daemon=True).start();self.addCleanup(refuse.close)
        self.assertFalse(m._link_alive('http://127.0.0.1:%d/x'%refuse.getsockname()[1],timeout=3))
    def test_a_busy_server_is_not_a_dead_link(self):   # 429 / 503
        import socket,threading
        m=self.load()
        for code,alive in ((429,True),(503,True),(404,False),(410,False)):
            server=socket.socket();server.bind(('127.0.0.1',0));server.listen(1);self.addCleanup(server.close)
            def answer(server=server,code=code):
                c,_=server.accept();c.recv(2048);c.sendall(('HTTP/1.1 %d X\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'%code).encode());c.close()
            threading.Thread(target=answer,daemon=True).start()
            self.assertEqual(m._link_alive('http://127.0.0.1:%d/x'%server.getsockname()[1],timeout=3),alive,code)
    def test_continue_says_why_it_took_the_normal_way(self):
        text=(Path(self.load().__file__)).read_text()
        for reason in ('no remembered Umbrella link','older than','finished','was refused'):self.assertIn(reason,text)
        self.assertIn("setProperty('KodiIOS.OpenWanted'",text)
    def test_the_tap_names_the_title_so_the_search_starts_at_once(self):
        m=self.load()
        class Win:
            def __init__(self):self.p={}
            def setProperty(self,k,v):self.p[k]=v
        w=Win()
        self.assertTrue(m.title_hint({'tmdb_type':'tv','tmdb_id':'68315','season':'1','episode':'9'},w,100.0))
        hint=json.loads(w.p['KodiIOS.TitleHint'])
        self.assertEqual((hint['type'],hint['tmdb'],hint['season'],hint['episode'],hint['time']),('episode','68315','1','9',100.0))
        w2=Win()
        for bad in ({'tmdb_type':'tv','tmdb_id':'1'},{'tmdb_type':'tv','tmdb_id':'x','season':'1','episode':'1'},{'tmdb_type':'person','tmdb_id':'5'},{'tmdb_type':'movie','tmdb_id':'603'},{}):
            self.assertFalse(m.title_hint(bad,w2,1.0),bad)
        self.assertEqual(w2.p,{})
        import own_prefetch
        self.assertEqual(own_prefetch.key_of(own_prefetch.hint_values(lambda:w.p['KodiIOS.TitleHint'],now=lambda:100.5)),'episode:68315:1:9')


if __name__=='__main__':unittest.main()
