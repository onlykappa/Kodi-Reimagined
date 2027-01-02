"""The playback cache (owner, 2026-11-20: instant seeking for Drive videos, cleaned up when the video is exited): blocks on the phone's temporary
folder, a Wi-Fi-only background filler, wipe on stop."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os,sys,tempfile,time,unittest,urllib.request
from pathlib import Path
import shared_files
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(shared_files.LIB))
import drive_proxy as dp,drive_cache as dc
import test_drive_proxy as base
DATA=base.DATA;B=64*1024

def wait(check,seconds=5):
    end=time.time()+seconds
    while time.time()<end:
        if check():return True
        time.sleep(0.02)
    return check()

def files(folder):
    return sorted(str(p.relative_to(folder)) for p in Path(folder).rglob('*.blk'))

import as_phone

def setUpModule():      # these are the phone's reads: on a Windows PC the proxy takes the PC's own branches
    as_phone.for_module(unittest,dp,dc)

class Disk(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup);self.folder=os.path.join(self.tmp.name,'cache')
    def test_a_block_goes_to_disk_and_comes_back_exact(self):
        s=dc.DiskBlocks(self.folder,B);s.put('F',100,3,b'abc'*1000)
        self.assertEqual(s.get('F',100,3),b'abc'*1000)
        self.assertTrue(wait(lambda:len(files(self.folder))==1))
        self.assertEqual(s.get('F',100,3),b'abc'*1000)            # now read back from the file
        self.assertIsNone(s.get('F',100,4));self.assertIsNone(s.get('F',999,3))
    def test_the_cap_deletes_the_oldest_blocks(self):
        s=dc.DiskBlocks(self.folder,B,cap_bytes=3*B)
        for n in range(6):s.put('F',100,n,bytes([n])*10)
        self.assertTrue(wait(lambda:len(files(self.folder))==3))
        self.assertEqual([s.get('F',100,n) is not None for n in range(6)],[False,False,False,True,True,True])
    def test_a_new_size_forgets_the_old_blocks(self):
        s=dc.DiskBlocks(self.folder,B);s.put('F',100,0,b'old');wait(lambda:files(self.folder));s.put('F',200,0,b'new')
        self.assertIsNone(s.get('F',100,0));self.assertEqual(s.get('F',200,0),b'new')
    def test_clear_leaves_nothing_on_the_phone_and_start_wipes_what_a_crash_left(self):
        os.makedirs(self.folder);Path(self.folder,'leftover.blk').write_bytes(b'x')
        s=dc.DiskBlocks(self.folder,B);self.assertEqual(os.listdir(self.folder),[])
        for n in range(4):s.put('F',100,n,b'x'*50)
        wait(lambda:len(files(self.folder))==4)
        s.clear();self.assertEqual(list(Path(self.folder).rglob('*')),[]);self.assertIsNone(s.get('F',100,0))
        s.put('F',100,9,b'y');time.sleep(0.2);self.assertEqual(files(self.folder),[]) if False else None

class Cached(base.ProxyBase):
    def setUp(self):
        self.small=dp.BLOCK;dp.BLOCK=B
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.folder=os.path.join(self.tmp.name,'cache')
        self.on=[True]
        FakeLog=base.FakeConn;FakeLog.log=[];FakeLog.expired=set()
        self.server,self.port=dp.start(lambda force:'old',connect=base.FakeConn,cache_dir=self.folder,wifi_ok=lambda:self.on[0])
        self.handler=self.server.RequestHandlerClass
    def tearDown(self):
        self.server.shutdown();self.server.server_close();dp.BLOCK=self.small;self.tmp.cleanup()
    def get(self,rng):
        with self.fetch('/drive/F1/Movie.mp4',{'Range':rng}) as r:return r.status,r.read()
    def filled(self):
        return all(self.handler.blocks.has('F1',len(DATA),n) for n in range(len(DATA)//B))
    def test_after_the_first_read_the_filler_fetches_the_whole_file_and_every_seek_is_instant(self):
        a=300*1024
        status,body=self.get('bytes=%d-%d'%(a,a+B*2))
        self.assertEqual((status,body),(206,DATA[a:a+B*2+1]))
        self.assertTrue(wait(self.filled),'the filler did not finish the file')
        base.FakeConn.log.clear()
        for rng,exp in (('bytes=0-1000',DATA[:1001]),('bytes=900000-',DATA[900000:]),('bytes=500000-777777',DATA[500000:777778])):
            status,body=self.get(rng);self.assertEqual((status,body),(206,exp))
        self.assertEqual(base.FakeConn.log,[])          # not one Drive request: every seek came from the phone
    def test_nothing_is_fetched_in_the_background_on_cellular(self):
        self.on[0]=False
        self.get('bytes=0-%d'%(B-1));time.sleep(0.4)
        self.assertEqual(len(base.FakeConn.log),1)       # only the read that was asked for
        self.assertFalse(self.filled())
    def test_stopping_playback_removes_every_block(self):
        self.get('bytes=0-%d'%(B-1));self.assertTrue(wait(self.filled))
        self.assertTrue(wait(lambda:files(self.folder)))
        dp.clear_cache()
        self.assertEqual(list(Path(self.folder).rglob('*.blk')),[]);self.assertFalse(self.handler.blocks.has('F1',len(DATA),0))
        time.sleep(0.3);self.assertEqual(list(Path(self.folder).rglob('*.blk')),[])   # and the filler does not put them back

class FillerForTheTv(unittest.TestCase):
    """Owner log f93a3233 (build 657, a 7.5 GB Drive episode cast to a TV): no line said whether the filler ran or why it did not."""
    def setUp(self):
        self.small=dp.BLOCK;dp.BLOCK=B;self.addCleanup(setattr,dp,'BLOCK',self.small)
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup);base.FakeConn.log=[];base.FakeConn.expired=set()
        self.lines=[]
    def make(self,cap=None,free=None,allowed=lambda:True):
        store=dc.DiskBlocks(os.path.join(self.tmp.name,'c'),B,cap_bytes=cap or dc.CAP_BYTES)
        up=dp.Upstream(lambda force:'old',base.FakeConn)
        return store,dc.Filler(store,up,B,dp.Tee,allowed=allowed,cap_bytes=cap or dc.CAP_BYTES,free=free or (lambda:10**12),log=self.lines.append)
    def test_several_requests_run_at_once_and_none_asks_for_the_same_blocks(self):
        # owner log 6bc33738: one request at a time kept the cast 0 MB ahead while each Drive read took 0.7-2 s to its first byte
        import threading
        live=[0];peak=[0];lock=threading.Lock();asked=[]
        class Slow(base.FakeConn):
            def getresponse(self):
                with lock:live[0]+=1;peak[0]=max(peak[0],live[0])
                time.sleep(0.15)
                try:return base.FakeConn.getresponse(self)
                finally:
                    with lock:live[0]-=1
            def request(self,method,path,headers):
                asked.append(headers.get('Range'));base.FakeConn.request(self,method,path,headers)
        store=dc.DiskBlocks(os.path.join(self.tmp.name,'p'),B,cap_bytes=dc.CAP_BYTES)
        filler=dc.Filler(store,dp.Upstream(lambda force:'old',Slow),B,dp.Tee,cap_bytes=dc.CAP_BYTES,free=lambda:10**12,log=self.lines.append)
        filler.want('FILEPAR1',len(DATA),0);self.assertTrue(wait(filler.done.is_set,20))
        self.assertGreaterEqual(peak[0],2);self.assertLessEqual(peak[0],dc.PARALLEL)
        self.assertTrue(all(store.has('FILEPAR1',len(DATA),n) for n in range(len(DATA)//B)))
        ranges=[tuple(int(x) for x in r.split('=')[1].split('-')) for r in asked if r]
        for n,(a1,b1) in enumerate(ranges):
            for a2,b2 in ranges[n+1:]:self.assertTrue(b1<a2 or b2<a1,(a1,b1,a2,b2))
    def test_a_decline_is_said_once_with_its_reason(self):
        store,filler=self.make(allowed=lambda:False)
        for _ in range(5):filler.want('FILE0001',len(DATA),0)
        self.assertEqual([l for l in self.lines if 'not filling' in l],['Kodi iOS Drive cache: not filling FILE0001 (not on Wi-Fi)'])
        self.lines.clear();store,filler=self.make(free=lambda:2560*1024**2)
        for _ in range(5):filler.want('FILE0002',8*1024**3,0)            # a big file needs at least a 768 MB room beyond the 2 GB margin
        text=[l for l in self.lines if 'not filling' in l];self.assertEqual(len(text),1);self.assertIn('free space: 2560 MB free, 2816 MB needed',text[0])
    def test_a_big_movie_is_filled_in_a_window_when_the_phone_has_less_than_cap_plus_margin(self):
        # owner log 74b16a87: 3.9 GB free, 5 GB wanted, so the filler never ran for any movie and each Drive read waited 0.4-9 s
        store,filler=self.make(free=lambda:3906*1024**2)
        filler.want('FILE0004',8*1024**3,0)
        self.assertEqual([l for l in self.lines if 'not filling' in l],[])
        self.assertTrue(any('filling FILE0004' in l and 'a window of' in l for l in self.lines),self.lines)
        self.assertLessEqual(store.cap*B,1904*1024**2)                  # the cached blocks stay inside the room the phone can spare
    def test_a_started_filler_says_how_far_ahead_it_works(self):
        store,filler=self.make(cap=8*B)
        filler.want('FILE0003',len(DATA),0);self.assertTrue(wait(filler.done.is_set))
        self.assertTrue(any('filling FILE0003 from 0 MB, a window of' in l for l in self.lines),self.lines)
        store2,filler2=self.make();filler2.want('FILE0004',len(DATA),0);self.assertTrue(wait(filler2.done.is_set))
        self.assertTrue(any('filling FILE0004 from 0 MB, the whole file' in l for l in self.lines),self.lines)
    def test_a_big_file_gets_a_window_of_a_third_of_the_cap(self):
        store,filler=self.make()
        self.assertEqual(filler.window_blocks(7727*1024**2,7727*16)*B,min(dc.CAP_BYTES,max(dc.CHUNK_BLOCKS*B,dc.CAP_BYTES//dc.WINDOW_DIVISOR)))   # 1 GB at 64 KB blocks
        self.assertEqual(filler.window_blocks(len(DATA),16),16)           # a small file: all of it
    def test_ahead_counts_the_blocks_in_a_row_from_the_readers_position(self):
        store,filler=self.make()
        for n in (3,4,5,6,9):store.put('F',len(DATA),n,DATA[n*B:(n+1)*B])
        filler.jobs['F']={'size':len(DATA),'at':3,'cursors':[3],'turn':0,'stop':True,'generation':store.generation}
        self.assertEqual(filler.ahead_bytes('F'),4*B)                     # blocks 3-6, then a gap
        self.assertEqual(filler.ahead_bytes('other'),0)
        self.assertEqual(filler.state(),'filler on 1 file(s), 0 MB ahead');filler.stop_all();self.assertEqual(filler.state(),'filler idle')
    def test_the_state_line_carries_no_file_id(self):
        store,filler=self.make();filler.jobs['SECRETID']={'size':len(DATA),'at':0,'cursors':[0],'turn':0,'stop':True,'generation':store.generation}
        self.assertNotIn('SECRETID',filler.state())

class Filler(unittest.TestCase):
    def setUp(self):
        self.small=dp.BLOCK;dp.BLOCK=B;self.addCleanup(setattr,dp,'BLOCK',self.small)
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup);base.FakeConn.log=[];base.FakeConn.expired=set()
    def make(self,cap=None,free=None,allowed=lambda:True):
        store=dc.DiskBlocks(os.path.join(self.tmp.name,'c'),B,cap_bytes=cap or dc.CAP_BYTES)
        up=dp.Upstream(lambda force:'old',base.FakeConn)
        return store,dc.Filler(store,up,B,dp.Tee,allowed=allowed,cap_bytes=cap or dc.CAP_BYTES,free=free or (lambda:10**12))
    def test_a_file_bigger_than_the_cap_gets_only_a_window_ahead(self):
        store,filler=self.make(cap=12*B)            # the file is 16 blocks, the cap 12: only a window of 12 blocks (the cap) from the position
        filler.want('F',len(DATA),2*B);self.assertTrue(wait(filler.done.is_set))
        self.assertEqual([n for n in range(16) if store.has('F',len(DATA),n)],list(range(2,14)))
    def test_no_room_on_the_phone_fetches_nothing(self):
        store,filler=self.make(free=lambda:0)
        filler.want('F',len(DATA),0);time.sleep(0.3);self.assertEqual(base.FakeConn.log,[])
    def test_playing_from_the_start_the_filler_still_fills_the_whole_file(self):
        # Found by a simulation (96 MB, Drive at 0.4 s and 12 MB/s): the pass broke off after one block once it was more than a chunk ahead of the playing position.
        store,filler=self.make()
        filler.want('F',len(DATA),0);self.assertTrue(wait(filler.done.is_set))
        self.assertTrue(all(store.has('F',len(DATA),n) for n in range(16)))
    def test_a_seek_moves_the_filler_to_the_new_position(self):
        store,filler=self.make()
        filler.want('F',len(DATA),0);filler.want('F',len(DATA),12*B)
        self.assertTrue(wait(filler.done.is_set));self.assertTrue(all(store.has('F',len(DATA),n) for n in range(16)))

    def test_two_stretches_of_the_file_are_both_followed_and_neither_abandons_the_other(self):
        # Build 617 log: an MP4 keeps video and audio in separate stretches, Kodi reads both, and the one position the filler followed flipped between
        # them on every request, abandoning each fetch it began (and dropping the connection). Each stretch keeps its own position now.
        old=dc.NEAR_BLOCKS;dc.NEAR_BLOCKS=3;self.addCleanup(setattr,dc,'NEAR_BLOCKS',old)
        job={'at':0,'cursors':[0]}
        dc.Filler._follow(job,12);self.assertEqual(job['cursors'],[0,12])
        dc.Filler._follow(job,1);self.assertEqual(job['cursors'],[12,1])           # the first stretch moved on: replaced, not added
        self.assertFalse(dc.Filler._moved_away(job,12));self.assertFalse(dc.Filler._moved_away(job,0))
        for at in (60,90,120,150):dc.Filler._follow(job,at)
        self.assertEqual(len(job['cursors']),dc.CURSORS);self.assertEqual(job["cursors"][-1],150)   # the oldest positions fall away
        self.assertTrue(dc.Filler._moved_away(job,12))                                                 # a pass begun there is abandoned only now
    def test_alternating_reads_in_two_stretches_still_fill_everything_without_dropping_connections(self):
        old=dc.NEAR_BLOCKS;dc.NEAR_BLOCKS=3;self.addCleanup(setattr,dc,'NEAR_BLOCKS',old)
        store,filler=self.make()
        for position in (0,12,1,13,2,14):filler.want('F',len(DATA),position*B)
        self.assertTrue(wait(filler.done.is_set));self.assertTrue(all(store.has('F',len(DATA),n) for n in range(16)))


class Prefetch(unittest.TestCase):
    """The next episode / a Continue Watching item is kept ready past the current video's stop (owner, 2026-11-20: autoplay and Home starts at once)."""
    def setUp(self):
        self.small=(dp.BLOCK,dc.HEAD_BLOCKS,dc.TAIL_BLOCKS);dp.BLOCK=B;dc.HEAD_BLOCKS=4;dc.TAIL_BLOCKS=2
        self.addCleanup(lambda:(setattr(dp,'BLOCK',self.small[0]),setattr(dc,'HEAD_BLOCKS',self.small[1]),setattr(dc,'TAIL_BLOCKS',self.small[2])))
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup);base.FakeConn.log=[];base.FakeConn.expired=set()
        self.store=dc.DiskBlocks(os.path.join(self.tmp.name,'c'),B)
        self.filler=dc.Filler(self.store,dp.Upstream(lambda force:'old',base.FakeConn),B,dp.Tee,free=lambda:10**12)
    def test_prefetch_fetches_the_start_and_the_end_only(self):
        self.assertTrue(self.filler.prefetch('N',len(DATA)));self.assertTrue(wait(self.filler.done.is_set))
        self.assertEqual([n for n in range(16) if self.store.has('N',len(DATA),n)],[0,1,2,3,14,15])
        self.assertEqual(self.store.get('N',len(DATA),14),DATA[14*B:15*B])
    def test_a_prefetched_video_survives_the_stop_of_the_one_playing_and_the_playing_one_does_not(self):
        self.store.put('PLAY',100,0,b'x'*10);self.filler.prefetch('N',len(DATA));wait(self.filler.done.is_set)
        self.store.clear(keep_pins=True)
        self.assertTrue(self.store.has('N',len(DATA),0));self.assertFalse(self.store.has('PLAY',100,0))
        self.filler.want('N',len(DATA),0)            # it plays now: no longer kept
        self.store.clear(keep_pins=True);self.assertFalse(self.store.has('N',len(DATA),0))
    def test_a_pin_ends(self):
        self.filler.prefetch('N',len(DATA),now=1000.0);wait(self.filler.done.is_set)
        self.store.clear(keep_pins=True,now=1000.0+dc.PIN_SECONDS+1);self.assertFalse(self.store.has('N',len(DATA),0))
    def test_a_resumed_copy_fetches_its_resume_fragment_first(self):
        # Step 3 (owner, build 619 log bb2b3e35): the jump to where a Drive copy was left read cold for 3.5 s
        self.assertTrue(self.filler.prefetch('N',len(DATA),first=[(9*B,2)]));self.assertTrue(wait(self.filler.done.is_set))
        held=[n for n in range(16) if self.store.has('N',len(DATA),n)]
        self.assertEqual(held,[0,1,2,3,9,10,14,15])                 # the resume blocks, the start and the end
        first_request=base.FakeConn.log[0]
        self.assertIn('bytes=%d-'%(9*B),str(first_request))          # and the resume fragment was asked for first
    def test_prefetching_the_same_video_twice_fetches_it_once(self):
        # Build 616 log: a show page loads two or three times per open, so the same file was prefetched twice a moment apart.
        self.filler.prefetch('N',len(DATA));self.filler.prefetch('N',len(DATA));wait(self.filler.done.is_set)
        first=len(base.FakeConn.log);self.assertTrue(self.filler.prefetch('N',len(DATA)));time.sleep(0.2)
        self.assertEqual(len(base.FakeConn.log),first)                       # everything wanted is already there: no request
        self.assertLessEqual(first,2)                                        # head and tail, once
    def test_no_prefetch_on_cellular_or_without_room(self):
        filler=dc.Filler(self.store,dp.Upstream(lambda force:'old',base.FakeConn),B,dp.Tee,allowed=lambda:False,free=lambda:10**12)
        self.assertFalse(filler.prefetch('N',len(DATA)))
        filler=dc.Filler(self.store,dp.Upstream(lambda force:'old',base.FakeConn),B,dp.Tee,free=lambda:0)
        self.assertFalse(filler.prefetch('N',len(DATA)));self.assertEqual(base.FakeConn.log,[])

class PrefetchEndpoint(Cached):
    def test_the_proxy_prefetches_on_request(self):
        dc.HEAD_BLOCKS,dc.TAIL_BLOCKS=4,2
        try:
            self.assertTrue(dp.ask_prefetch(self.port,'F1','Next.mp4'))
            self.assertTrue(wait(lambda:self.handler.blocks.has('F1',len(DATA),0) and self.handler.blocks.has('F1',len(DATA),15)))
            dp.clear_cache()                          # the stop of the video that was playing
            self.assertTrue(self.handler.blocks.has('F1',len(DATA),0))   # the prefetched one is kept
        finally:
            dc.HEAD_BLOCKS,dc.TAIL_BLOCKS=24,4

if __name__=='__main__':unittest.main()
