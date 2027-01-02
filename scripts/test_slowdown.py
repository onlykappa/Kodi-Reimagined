"""Build 193, Phase 3 (owner: "stuff should ALWAYS be moving even if an AirPlay movie is playing, just slower … AirPlay
must not stutter … Pause stays a real pause"): slowdown.py, its use by every worker, and the build-192 log's cause 1
(the converter's own log lines counted as AirPlay playing and held everything)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,threading,time,unittest
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.BOOT;LIB=BOOT/'resources/lib'
sys.dont_write_bytecode=True
sys.path.insert(0,str(LIB))
import slowdown,airplay,app_state

class Window:
 def __init__(self):self.p={}
 def setProperty(self,k,v):self.p[k]=v
 def getProperty(self,k):return self.p.get(k,'')

class Reset(unittest.TestCase):
 def setUp(self):slowdown._state.update(strain_until=0.0);slowdown.configure(lambda:'')
 def tearDown(self):slowdown._state.update(strain_until=0.0);slowdown.configure(lambda:'')

class Rule(Reset):
 def test_reason_only_from_the_service(self):
  self.assertEqual(slowdown.reason(),'')
  slowdown.configure(lambda:'video');self.assertEqual(slowdown.reason(),'video')
  slowdown.configure(lambda:'airplay');self.assertEqual(slowdown.reason(),'airplay')
  slowdown.configure(lambda:'nonsense');self.assertEqual(slowdown.reason(),'')   # only the two reasons exist
  def broken():raise RuntimeError('player gone')
  slowdown.configure(broken);self.assertEqual(slowdown.reason(),'')               # never stops work on an error
 def test_share_per_reason(self):
  self.assertEqual(slowdown.share(''),1.0)
  self.assertEqual(slowdown.share('video'),0.35);self.assertEqual(slowdown.share('airplay'),0.25)
  self.assertGreater(slowdown.share('airplay'),0)    # slowed, never stopped
 def test_a_sports_page_slows_background_work_but_never_beats_a_video(self):
  # owner log 31acf32c (iPhone 16): a Drive preparation began one second before the Sports tap and the hub's first frame took 4.9 s
  slowdown._play.update(video_since=None,asked=0.0)
  self.assertEqual(slowdown.play_reason(False,False,False,'',now=100,sports=True),'sports')
  self.assertEqual(slowdown.play_reason(False,False,False,'',now=100),'')
  self.assertEqual(slowdown.play_reason(False,False,True,'',now=100,sports=True),'video')
  self.assertEqual(slowdown.play_reason(True,False,False,'',now=100,sports=True),'airplay')
  self.assertEqual(slowdown.share('sports'),0.10);self.assertGreater(slowdown.share('sports'),0)
  self.assertNotIn('sports',slowdown.HOLD)   # slowed, never held
 def test_rest_keeps_the_share(self):
  self.assertEqual(slowdown.rest_for(2.0,1.0),0.0)
  self.assertAlmostEqual(slowdown.rest_for(1.0,0.25),3.0)        # busy 1 s of every 4
  self.assertAlmostEqual(slowdown.rest_for(1.0,0.35),1/0.35-1)
  self.assertEqual(slowdown.rest_for(30.0,0.25),slowdown.MAX_REST)   # a Stop or Pause is noticed within MAX_REST
 def test_gate_rests_only_while_slowed_and_ends_early(self):
  slept=[];g=slowdown.Gate(why=lambda:'',sleep=slept.append)
  self.assertEqual(g.after(1.0),0.0);self.assertEqual(slept,[])
  g=slowdown.Gate(why=lambda:'airplay',sleep=slept.append);self.assertAlmostEqual(g.after(1.0),3.0)
  self.assertAlmostEqual(sum(slept),3.0);self.assertTrue(all(s<=1.0 for s in slept))
  slept.clear();going=[True,False]
  g=slowdown.Gate(why=lambda:'airplay',sleep=slept.append,keep_going=lambda:going.pop(0) if going else False)
  g.after(2.0);self.assertEqual(len(slept),1)    # Pause / Stop pressed during the rest: it ends at once

class AirPlayNotStutter(Reset):
 def test_slow_tv_read_cuts_the_share(self):
  now=1000.0
  self.assertFalse(slowdown.note_served(['GET /video/prepared.mp4 bytes=0-4194303 206 4194304 B 310 ms'],now))
  self.assertFalse(slowdown.note_served(['GET /video/prepared.mp4 bytes=0-1 206 2 B 4000 ms'],now))   # a tiny probe
  self.assertEqual(slowdown.share('airplay',now),0.25)
  self.assertTrue(slowdown.note_served(['GET /video/prepared.mp4 bytes=0-4194303 206 4194304 B 2600 ms'],now))
  self.assertEqual(slowdown.share('airplay',now+10),slowdown.STRAINED)
  self.assertEqual(slowdown.share('airplay',now+slowdown.STRAIN_HOLD+1),0.25)   # back once the TV keeps up again
  self.assertEqual(slowdown.share('video',now+10),0.35)                          # strain is about AirPlay only

class TVShortOfTheMovie(Reset):
 """ISSUE-261 (owner log dd13eb14, build 406): the Apple TV spun while the phone sent it seg0 at ~1 Mbit/s."""
 def test_failed_and_starved_lines_mark_strain(self):
  now=1000.0
  self.assertTrue(slowdown.note_served(['GET /video/seg0.m4s -200 786432 B 11995 ms: Receiver write failed (32)'],now))
  slowdown._state['strain_until']=0.0
  self.assertFalse(slowdown.note_served(['GET /video/seg0.m4s -200 131072 B 38 ms: Receiver write failed (32)'],now))  # the TV's first probe
  self.assertTrue(slowdown.note_served(['player: error log: -16830 CoreMediaErrorDomain Media file not received in 29s (seg0.m4s)'],now))
 def test_background_work_waits_while_the_tv_is_short(self):
  slowdown._state['strain_until']=2000.0;slept=[]
  g=slowdown.Gate(why=lambda:'airplay',sleep=slept.append,now=lambda:1000.0)
  g.after(1.0,nbytes=1024*1024,download=True)
  self.assertGreaterEqual(sum(slept),slowdown.STRAIN_WAIT)            # waited first
  slowdown._state['strain_until']=0.0;slept.clear()
  g=slowdown.Gate(why=lambda:'airplay',sleep=slept.append,now=lambda:1000.0)
  g.after(1.0);self.assertAlmostEqual(sum(slept),3.0)                  # the TV keeps up: the usual share again

class Build192Cause1(Reset):
 def test_converter_lines_are_not_airplay(self):
  """Build-192 log 13:10:00-13:10:36: 'prepare: unit started …' marked AirPlay busy; 16 s later the conversion said
  'Paused while a video plays' with nothing playing."""
  w=Window()
  airplay.activity(['prepare: unit started via hardware HDR (av1 decoder to hevc_videotoolbox)',
                    'prepare: video 1/297 made in 16.4 s for 30 s of film (1.82x real time)'],w,500)
  self.assertFalse(airplay.busy(w,501))
  airplay.activity(['  prepare: fragments of about 60 s (source 7.0 Mbit/s), samples interleaved'],w,510)
  self.assertFalse(airplay.busy(w,511))
  airplay.activity(['prepare: unit started','GET /video/prepared.mp4 bytes=0-1 206 2 B 12 ms'],w,520)
  self.assertTrue(airplay.busy(w,521))          # the AirPlay server's own lines still count
  airplay.activity(['player: closed at 812.0 s'],w,530);self.assertFalse(airplay.busy(w,531))

class Workers(Reset):
 def test_pace_slows_the_converter_on_screen(self):
  clock=[0.0];slept=[]
  def sleep(s):slept.append(s);clock[0]+=s
  pace=app_state.Pace(on_screen=lambda:True,cpu_clock=lambda:0.0,clock=lambda:clock[0],sleep=sleep)
  clock[0]+=1.0;self.assertEqual(pace.tick(),0.0)       # nothing plays: flat out on screen (build 168)
  slowdown.configure(lambda:'video');slowdown._state['at']=-10
  clock[0]+=1.0;self.assertAlmostEqual(pace.tick(),1/0.35-1)   # a video plays: a share, never a hold
 def test_every_worker_uses_the_gate(self):
  self.assertIn('self.gate.after(time.monotonic() - began)',(LIB/'drive_prepare.py').read_text())
  stream=(LIB/'drive_stream.py').read_text()
  self.assertIn('self.gate.after(time.monotonic() - began, sum(len(x) for x in parts), download=True)',stream)
  self.assertIn('ahead_count(stream.playback, slowdown.reason(), stream.wide or item in stream.wide_items, len(stream.wide_items))',stream)
  up=(LIB/'driveupload.py').read_text()
  self.assertEqual(up.count('slowdown.Gate(keep_going=keep_going)'),3)   # phone uploads, AllDebrid copies and the native resumable copy (eef4910)
  self.assertIn('gate.after(put_s,len(chunk),download=True)',up)
  self.assertIn('pause = max(pause, self.slow(wall))',(LIB/'app_state.py').read_text())
 def test_sink_hold_is_only_the_owners_pause(self):
  import drive_prepare
  sink=drive_prepare.Sink(None,'p','n',lambda:True,hold=lambda:False,background=False)
  self.assertIsInstance(sink.gate,slowdown.Gate)
 def test_service_never_waits_for_playback(self):
  svc=(BOOT/'service.py').read_text()
  self.assertIn("idle=lambda:not monitor.abortRequested() and not sports_focus()",svc)   # a new preparation does not start while a Sports page is open
  self.assertNotIn('and not airplay_busy()',svc)
  self.assertNotIn('isPlayingVideo() or transfer_control',svc)
  self.assertIn("preparation.paused=lambda:(not monitor.abortRequested() and transfer_control.paused(profile,'conv') and",svc)
  self.assertEqual(svc.count('slowdown.configure(lambda:slowdown.play_reason('),2)
  # The owner's Pause reaches the converter's hold loop (its words: "Paused by you").
  self.assertIn("not transfer_control.paused(profile,'conv')",svc.split('converting=lambda:')[1].split('\n')[0])
  cloud=(LIB/'prepare_cloud.py').read_text()
  self.assertIn("runtime.phase('Paused by you',False,item['name'])",cloud)
  self.assertNotIn("phase('Paused while a video plays'",cloud)

class WideReadAhead(unittest.TestCase):
 """F3 (PR #24): a re-package reads Drive with twice the blocks in flight; playback and slowdowns keep their rules."""
 def test_ahead_count(self):
  import drive_stream as ds
  self.assertEqual(ds.ahead_count(False,'',False),ds.READ_AHEAD)
  self.assertEqual(ds.ahead_count(False,'',True),ds.READ_AHEAD_WIDE)
  self.assertGreater(ds.READ_AHEAD_WIDE,ds.READ_AHEAD);self.assertLess(ds.READ_AHEAD_WIDE,ds.KEEP)   # memory stays bounded
  self.assertEqual(ds.ahead_count(False,'video',True),1)   # a video or AirPlay plays: work slows as before
  self.assertEqual(ds.ahead_count(True,'',True),2)         # Kodi's own playback stream
 def test_only_a_repackage_reads_wide(self):
  src=(LIB/'prepare_downloads.py').read_text()
  self.assertIn("if self.stream:self.stream.wide=bool(before.get('copy_video'))",src)
  self.assertIn("if self.stream:self.stream.wide=False",src)
  cloud=(LIB/'prepare_cloud.py').read_text()   # the path the phone runs (native outputs)
  self.assertIn("if before.get('copy_video') and hasattr(q.stream,'widen'):q.stream.widen(item['id'])",cloud)
  self.assertIn("if hasattr(q.stream,'unwide'):q.stream.unwide(item['id'])",cloud)


class DownloadCap(unittest.TestCase):
 """Build 206 (owner, build 205: seeking an Umbrella episode "nearly broke the app ... it should use download speeds"):
 an AllDebrid copy read 32 MB in 2.4 s while the episode played. Downloads keep under CAP while something plays and
 wait while Kodi buffers; uploads keep the time share."""
 def gate(self,whys):
  slept=[];seq=list(whys)
  why=lambda:seq.pop(0) if len(seq)>1 else seq[0]
  return slowdown.Gate(why=why,sleep=slept.append),slept
 def test_a_download_keeps_under_the_cap_while_airplay_plays(self):
  g,slept=self.gate(['airplay'])
  rested=g.after(0.08,1024*1024,download=True)   # 1 MB read in 0.08 s = 12.5 MB/s
  self.assertAlmostEqual(rested,1.0-0.08,places=2)    # held to 1 MB/s
  self.assertAlmostEqual(sum(slept),rested,places=2)
 def test_uploads_keep_the_time_share_under_airplay(self):
  g,_=self.gate(['airplay']);self.assertAlmostEqual(g.after(1.0),1.0/0.25-1.0,places=2)
 def test_uploads_are_capped_under_airplay(self):
  text=(LIB/'driveupload.py').read_text()
  self.assertIn('gate.after(time.monotonic()-began,len(chunk),download=True)',text)
  self.assertIn('gate.after(put_s,len(chunk),download=True)',text)
  g,_=self.gate(['airplay']);self.assertAlmostEqual(g.after(1.0,32*1024*1024,download=True),31.0,places=2)
 def test_every_worker_waits_while_kodi_plays_or_buffers(self):
  # Build 208 (owner, build 207: seeking froze for 100 s while an upload, a copy and the converter ran): while Kodi
  # plays a video (Umbrella stream, Drive download, anything) all background work waits until it stops.
  for whys in (['buffering']*5+[''],['video']*3+['buffering']*2+['']):
   g,slept=self.gate(whys)
   g.after(1.0);self.assertEqual(slept,[1.0]*4)
   g,slept=self.gate(whys)
   g.after(0.08,1024*1024,download=True);self.assertEqual(slept,[1.0]*4)
 def test_a_stop_ends_the_wait(self):
  going=[True,False];slept=[]
  g=slowdown.Gate(why=lambda:'video',sleep=slept.append,keep_going=lambda:going.pop(0) if going else False)
  g.after(2.0);self.assertEqual(slept,[1.0])
 def test_preparation_goes_on_while_kodi_plays_and_waits_while_it_buffers(self):
  # Owner (2026-11-13): "ready before i watch ... preparing in the background if im watching something else".
  self.assertIn("hold=lambda:paused() or __import__('slowdown').preparation_holding()",(LIB/'prepare_cloud.py').read_text())
  self.assertIn('preparation.stream.hold=lambda:preparation.paused() or slowdown.preparation_holding()',(BOOT/'service.py').read_text())
  for why,prep,others in (('video',False,True),('buffering',True,True),('airplay',False,False),('',False,False)):
   slowdown.configure(lambda why=why:why);slowdown._state['at']=-10
   self.assertEqual((slowdown.preparation_holding(),slowdown.holding()),(prep,others),why)   # copies and uploads keep HOLD
  slowdown.configure(lambda:'');slowdown._state['at']=-10
 def test_the_first_check_runs_when_the_app_opens(self):
  self.assertIn("force=bool(count) or not getattr(preparation,'checked_at_start',False)",(BOOT/'service.py').read_text())
 def test_full_speed_when_nothing_plays(self):
  g,slept=self.gate(['']);self.assertEqual(g.after(0.08,1024*1024,download=True),0.0);self.assertEqual(slept,[])
 def test_the_service_reports_buffering(self):
  text=(BOOT/'service.py').read_text()
  self.assertEqual(text.count("xbmc.getCondVisibility('Player.Caching')"),3)   # the busy watchdog also reads it
  self.assertIn("reader_gate.after(time.monotonic()-piece,len(data),download=True)",(LIB/'driveupload.py').read_text())

class Watched(Reset):
 """Build 207 (build-206 log d85fe349): 1.3 MB/s from AllDebrid with nothing playing, 13-16 MB/s in build 205. The
 download asked Kodi's GUI (Player.HasVideo) after every 1 MB; in the background that waits for the GUI lock."""
 def tearDown(self):
  if hasattr(self,'t'):self.stop.set();self.t.join(2)
  super().tearDown()
 def start(self,fn):
  self.stop=threading.Event();self.lines=[]
  slowdown.configure(fn)
  self.t=threading.Thread(target=slowdown.watch,args=(lambda s:self.stop.wait(0.02),),kwargs={'log':self.lines.append},daemon=True)
  self.t.start()
  deadline=time.monotonic()+2
  while not slowdown._state['watched'] and time.monotonic()<deadline:time.sleep(0.01)
 def test_workers_never_ask_kodi(self):
  calls=[];me=threading.current_thread()
  def slow():
   calls.append(threading.current_thread());time.sleep(0.05);return ''
  self.start(slow)
  gate=slowdown.Gate(sleep=lambda s:None)
  began=time.monotonic()
  for _ in range(200):gate.after(0.01,1024*1024,download=True)   # 200 MB read with nothing playing
  self.assertLess(time.monotonic()-began,0.5)
  self.assertEqual(gate.rested,0.0)
  self.assertNotIn(me,calls)                                       # only the watcher asked
 def test_watcher_follows_playback_and_logs_it(self):
  now={'v':''}
  self.start(lambda:now['v'])
  now['v']='video';time.sleep(0.15)
  self.assertEqual(slowdown.reason(),'video')
  now['v']='';time.sleep(0.15)
  self.assertEqual(slowdown.reason(),'')
  self.assertEqual(self.lines,['Kodi iOS slowdown: Slower while a video plays','Kodi iOS slowdown: full speed'])
 def test_service_starts_the_watcher(self):
  svc=(BOOT/'service.py').read_text()
  self.assertIn('target=slowdown.watch',svc)

if __name__=='__main__':unittest.main()
