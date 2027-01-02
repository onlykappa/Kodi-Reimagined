"""Foreground HTTP cache reuses Drive ranges without its credentials, throttling or disk storage."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast,io,json,sys,threading,time,types,unittest,urllib.request
from pathlib import Path
from unittest.mock import patch
import shared_files
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(shared_files.LIB))
import remote_media as remote,drive_stream,slowdown
DIRECT=remote.DIRECT_ONLY   # the app's own value, before a test below changes it
DATA=bytes(range(256))*(5*1024*1024//256+1)
class Reply(io.BytesIO):
 def __init__(self,data,start,end):
  super().__init__(data[start:end+1]);self.status=206
  self.headers={'Content-Range':'bytes %d-%d/%d'%(start,min(end,len(data)-1),len(data))}
 def getcode(self):return self.status
class Cache(unittest.TestCase):
 def setUp(self):self.requests=[];self.lock=threading.Lock()
 def open(self,request,timeout):
  with self.lock:self.requests.append(request)
  a,b=map(int,request.get_header('Range')[6:].split('-'))
  return Reply(DATA,a,min(b,len(DATA)-1))
 def source(self,url='https://media.example/episode.mkv'):
  source=remote.Foreground(url,open_url=self.open);self.addCleanup(source.close);return source
 def read(self,source,a,b):
  with urllib.request.urlopen(urllib.request.Request(source.media_url,headers={'Range':'bytes=%d-%d'%(a,b)}),timeout=5) as r:return r.read()
 def test_ranges_are_exact_and_repeated_probe_reads_reuse_blocks(self):
  s=self.source()
  for _ in range(5):self.assertEqual(self.read(s,0,65535),DATA[:65536])
  self.assertEqual(self.read(s,len(DATA)-123,len(DATA)-1),DATA[-123:])
  self.assertLessEqual(len(self.requests),3*remote.SPLIT)   # ISSUE-302: a block is SPLIT ranges; the point is that no block is read twice
  starts=[int(r.get_header('Range')[6:].split('-')[0]) for r in self.requests];self.assertEqual(len(starts),len(set(starts)))
  self.assertTrue(all(r.full_url=='https://media.example/episode.mkv' for r in self.requests))
 def test_source_metrics_explain_cache_and_upstream_reads_without_url_or_headers(self):
  source=self.source('https://media.example/episode.mkv?secret=PRIVATE|Authorization=Bearer%20PRIVATE')
  self.read(source,0,99);self.read(source,0,99)
  stats=source.stats()
  self.assertGreater(stats['cache_hits'],0);self.assertGreater(stats['cache_misses'],0)
  self.assertGreater(stats['http_requests'],0);self.assertEqual(stats['last_status'],206)
  self.assertGreater(stats['read_bytes'],0);self.assertIn('source_read_ms',stats)
  self.assertNotIn('PRIVATE',json.dumps(stats));self.assertNotIn('https://',json.dumps(stats))
 def test_cross_block_and_suffix_ranges(self):
  s=self.source();a=2*1024*1024-10;b=a+99
  self.assertEqual(self.read(s,a,b),DATA[a:b+1])
  with urllib.request.urlopen(urllib.request.Request(s.media_url,headers={'Range':'bytes=-20'})) as r:self.assertEqual(r.read(),DATA[-20:])
 def test_only_the_original_provider_headers_are_forwarded(self):
  s=self.source('https://media.example/episode.mkv|user-agent=TestPlayer&Authorization=Bearer%20test&Cookie=a%3Db&Range=bad')
  self.read(s,0,99);request=self.requests[0]
  self.assertEqual(request.get_header('User-agent'),'TestPlayer')
  self.assertEqual(request.get_header('Authorization'),'Bearer test');self.assertEqual(request.get_header('Cookie'),'a=b')
  self.assertTrue(request.get_header('Range').startswith('bytes=0-'))
 def test_no_drive_authorization_is_sent_to_the_provider(self):
  s=self.source();self.read(s,0,99);self.assertIsNone(self.requests[0].get_header('Authorization'))
 def test_foreground_reads_do_not_use_the_background_download_gate(self):
  s=self.source()
  with patch.object(slowdown.Gate,'after',side_effect=AssertionError('foreground throttled')):
   self.assertEqual(self.read(s,0,99),DATA[:100])
 def test_wrong_upstream_range_is_rejected(self):
  response=Reply(DATA,0,100)
  s=remote.Foreground('https://media.example/file.mkv',open_url=lambda *a:response);self.addCleanup(s.close)
  with self.assertRaisesRegex(ConnectionError,'wrong byte range'):s._fetch('media',2097152,2097251)
 def test_cache_size_and_default_drive_profile_are_unchanged(self):
  # ISSUE-163: 4 MiB blocks, 24 kept, four fetched at once for the TV's source; Drive's own profile unchanged.
  s=self.source();self.assertEqual((s.block_size,s.blocks.keep,s.ahead_blocks),(4*1024*1024,24,4))
  blocks=drive_stream._Blocks(lambda *a:None)
  self.assertEqual((blocks.block_size,blocks.keep),(8*1024*1024,24))
 def test_known_working_local_sources_and_playlists_bypass_the_adapter(self):
  for url in ('http://127.0.0.1:1234/file.mkv','http://localhost:1/x.mkv','http://[::1]:2/x.mkv','https://x.example/a.m3u8','https://x.example/a.mp4'):
   self.assertFalse(remote.eligible(url))
  self.assertTrue(remote.eligible('https://x.example/a.MKV?expires=1'))
class SlowLink(unittest.TestCase):
 """ISSUE-163: a debrid link answers each request slowly; reading the start of an episode in order must keep four
 requests in flight, not one or two (build 224: 2 MiB per 2.6-3 s, 20-50 s before the first picture)."""
 def test_sequential_read_keeps_four_requests_in_flight(self):
  data=bytes(range(256))*(24*1024*1024//256);state={'now':0,'most':0};lock=threading.Lock()
  def slow(request,timeout):
   with lock:state['now']+=1;state['most']=max(state['most'],state['now'])
   try:
    time.sleep(.5);a,b=map(int,request.get_header('Range')[6:].split('-'));return Reply(data,a,min(b,len(data)-1))
   finally:
    with lock:state['now']-=1
  s=remote.Foreground('https://media.example/slow.mkv',open_url=slow);self.addCleanup(s.close)
  began=time.monotonic();got=0
  with urllib.request.urlopen(urllib.request.Request(s.media_url,headers={'Range':'bytes=0-%d'%(len(data)-1)}),timeout=30) as r:
   while True:
    chunk=r.read(1<<20)
    if not chunk:break
    got+=len(chunk)
  took=time.monotonic()-began
  self.assertEqual(got,len(data));self.assertGreaterEqual(state['most'],4)
  self.assertLess(took,3.0)   # 6 blocks at 0.5 s each: about 1 s in parallel, 3 s one after another
class Broker(unittest.TestCase):
 def setUp(self):
  self.sources=[]
  def factory(url):
   def open(request,timeout):
    a,b=map(int,request.get_header('Range')[6:].split('-'));return Reply(DATA,a,min(b,len(DATA)-1))
   source=remote.Foreground(url,open_url=open);self.sources.append(source);return source
  self.broker=remote.Broker(source_factory=factory);self.addCleanup(self.broker.close)
  self.home=type('Home',(),{'getProperty':lambda _,key:self.broker.url})()
 def test_real_service_registers_cache_with_a_path_home_and_closes_on_abort(self):
  tree=ast.parse((shared_files.BOOT/'service.py').read_text())
  fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='drive_uploads')
  setup=next(n for n in fn.body if isinstance(n,ast.Try) and any(isinstance(c,ast.Name) and c.id=='remote_media' for c in ast.walk(n)))
  properties={};stopped=threading.Event();closed=threading.Event();errors=[]
  window=types.SimpleNamespace(setProperty=lambda k,v:properties.update({k:v}),getProperty=lambda k:properties.get(k,''),clearProperty=lambda k:properties.pop(k,None))
  def close():
   try:original_close()
   finally:closed.set()
  original_close=self.broker.close
  self.broker.close=close
  env=dict(home=Path('/synthetic/kodi/home'),remote_media=remote,tls_context=lambda:None,native_reader=None,
           xbmcgui=types.SimpleNamespace(Window=lambda ident:window if ident==10000 else None),
           monitor=types.SimpleNamespace(waitForAbort=lambda delay:stopped.wait(.01)),threading=threading,xbmc=object(),
           diagnostics=types.SimpleNamespace(log_exception=lambda *args:errors.append(args)))
  try:
   with patch.object(remote,'Broker',return_value=self.broker):
    exec(compile(ast.Module(body=[setup],type_ignores=[]),'service-cache-setup','exec'),env)
   self.assertFalse(errors);self.assertEqual(properties[remote.PROPERTY],self.broker.url)
   url,lease=remote.acquire('https://media.example/episode.mkv',window)
   self.assertIsNotNone(lease);self.assertTrue(url.startswith('http://127.0.0.1:'))
   with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=0-9'})) as response:
    self.assertEqual(response.read(),DATA[:10])
  finally:
   stopped.set();self.assertTrue(closed.wait(3))
  self.assertNotIn(remote.PROPERTY,properties);self.assertIsNone(self.broker.current)
 def test_a_bare_debrid_link_is_taken_by_the_broker_when_the_caller_says_bare(self):
  bare='https://cdn.example.net/dl/abc123/video'
  with self.assertRaises(urllib.error.HTTPError):remote._call(self.broker.url,{'action':'open','source':bare,'player':'kodi'})       # build 1082: this 400 sent every own play direct
  answer=remote._call(self.broker.url,{'action':'open','source':bare,'player':'kodi','bare':True})
  self.assertTrue(answer['url'].startswith('http://127.0.0.1:'))
 def test_a_cast_takes_the_apps_own_link_and_asks_for_a_longer_lead(self):
  # owner log bf405ebe: Play on TV did not take a link without a file ending, so the converter read it directly with no cache and no lead
  own='https://cdn.example.net/dl/abc123/video'
  self.assertFalse(remote.eligible(own));self.assertTrue(remote.eligible(own,True))
  self.assertEqual(remote.acquire(own,self.home)[1],None)                       # without bare it stays direct, as before
  url,lease=remote.acquire(own,self.home,True,remote.CAST_AHEAD)
  self.assertIsNotNone(lease);self.assertTrue(url.startswith('http://127.0.0.1:'))
  self.assertEqual(self.broker.current.ahead_blocks,remote.CAST_AHEAD)
  _,other=remote.acquire('https://media.example/two.mkv',self.home,False,99)    # an absurd lead is ignored
  self.assertEqual(self.broker.current.ahead_blocks,remote.AHEAD)
 def test_registration_failure_closes_the_started_server(self):
  window=types.SimpleNamespace(setProperty=lambda *args:(_ for _ in ()).throw(RuntimeError('window unavailable')))
  with patch.object(remote,'Broker',return_value=self.broker),patch.object(self.broker,'close') as close:
   with self.assertRaisesRegex(RuntimeError,'window unavailable'):remote.start(object(),window)
   close.assert_called_once()
 def test_support_sampler_reads_safe_stats_from_the_service_owned_source(self):
  _,lease=remote.acquire('https://media.example/episode.mkv',self.home)
  with urllib.request.urlopen(urllib.request.Request(self.broker.current.media_url,headers={'Range':'bytes=0-99'})) as response:response.read()
  counters=remote.stats(self.home)
  self.assertGreater(counters['http_requests'],0);self.assertGreater(counters['cache_misses'],0)
  self.assertNotIn('media.example',json.dumps(counters));self.assertNotIn(self.broker.ident,json.dumps(counters))
  lease.close();self.assertEqual(remote.stats(self.home),{})
 def test_service_owned_source_and_explicit_close(self):
  url,lease=remote.acquire('https://media.example/episode.mkv',self.home)
  self.assertTrue(url.startswith('http://127.0.0.1:'));self.assertIsNotNone(lease)
  with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=0-9'})) as r:self.assertEqual(r.read(),DATA[:10])
  lease.close();self.assertIsNone(self.broker.current)
 def test_stale_lease_cannot_close_a_new_source(self):
  _,old=remote.acquire('https://media.example/one.mkv',self.home)
  _,new=remote.acquire('https://media.example/two.mkv',self.home)
  current=self.broker.current;old.close();self.assertIs(self.broker.current,current)
  new.close();self.assertIsNone(self.broker.current)
 def test_missing_or_wrong_control_endpoint_preserves_the_original_route(self):
  for endpoint in ('','http://outside.example/api',self.broker.url+'wrong'):
   home=type('Home',(),{'getProperty':lambda _,key:endpoint})()
   self.assertEqual(remote.acquire('https://media.example/episode.mkv',home),('https://media.example/episode.mkv',None))
 def test_control_endpoint_rejects_an_unknown_token(self):
  # Refused before its body is read. Windows sometimes ends such a connection before the 404 arrives (ConnectionAbortedError 10053: 7 of 400 here, 0 of 400 with no body).
  early=(ConnectionAbortedError,) if sys.platform=='win32' else ()
  with self.assertRaises((urllib.error.HTTPError,)+early) as caught:remote._call(self.broker.url+'bad',{'action':'open','source':'https://media.example/a.mkv'})
  if isinstance(caught.exception,urllib.error.HTTPError):self.assertEqual(caught.exception.code,404)
  self.assertIsNone(self.broker.current);self.assertEqual(self.sources,[])      # nothing was opened, whichever answer came
class Warm(Broker):
 """ISSUE-259: the video Kodi plays is read ahead (start and end) so Play on TV takes a warm source."""
 def test_warm_source_is_taken_by_play_on_tv_with_its_blocks(self):
  endpoint=self.broker.url;src='https://media.example/episode.mkv'
  ident=remote._call(endpoint,{'action':'warm','source':src})['id']
  warm=self.broker.current
  for _ in range(100):
   if warm.blocks.misses>=2 and not warm.blocks.pending:break
   time.sleep(.02)
  self.assertIn(('media',0),warm.blocks.data);self.assertIn(('media',(len(DATA)-1)//remote.BLOCK),warm.blocks.data)
  url,lease=remote.acquire(src,self.home)
  self.assertTrue(lease.warmed);self.assertIs(self.broker.current,warm);self.assertNotEqual(lease.ident,ident)
  remote._call(endpoint,{'action':'cool','id':ident});self.assertIs(self.broker.current,warm)   # the TV keeps it
  self.assertEqual(remote._call(endpoint,{'action':'warm','source':'https://media.example/other.mkv'}),{'busy':True})
  lease.close();self.assertIsNone(self.broker.current)
 def test_cool_releases_an_untaken_source_and_another_video_replaces_it(self):
  endpoint=self.broker.url
  one=remote._call(endpoint,{'action':'warm','source':'https://media.example/one.mkv'})['id']
  first=self.broker.current
  remote._call(endpoint,{'action':'warm','source':'https://media.example/two.mkv'})
  self.assertIsNot(self.broker.current,first)
  remote._call(endpoint,{'action':'cool','id':one});self.assertIsNotNone(self.broker.current)   # stale id
  two=self.broker.ident;remote._call(endpoint,{'action':'cool','id':two});self.assertIsNone(self.broker.current)
  _,lease=remote.acquire('https://media.example/three.mkv',self.home);self.assertFalse(lease.warmed);lease.close()
 def run_watch(self,files,steady=True,wifi=True):
  calls=[];ticks=iter(range(10**6));seq=iter(files)
  def call(endpoint,payload):calls.append(payload['action']);return {'id':'w1'} if payload['action']=='warm' else {}
  def wait(_):
   try:self.now=next(seq);return False
   except StopIteration:return True
  clock=lambda:next(ticks)*3
  with patch.object(remote,'_call',call):
   remote.watch(self.home,lambda:self.now,lambda:steady,lambda:wifi,wait,clock=clock)
  return calls
 def test_watch_warms_once_after_steady_play_and_releases_on_stop(self):
  src='https://media.example/episode.mkv|User-Agent=x'
  self.assertEqual(self.run_watch([src]*8+['']),['warm','cool'])
  self.assertEqual(self.run_watch([src]*8+[src]*5),['warm'])   # a pause or more playing keeps it, warmed once
 def test_watch_reads_nothing_on_cellular_buffering_or_local_links(self):
  src='https://media.example/episode.mkv'
  self.assertEqual(self.run_watch([src]*8+[''],wifi=False),[])
  self.assertEqual(self.run_watch([src]*8+[''],steady=False),[])
  self.assertEqual(self.run_watch(['http://127.0.0.1:5000/a.mkv']*8+['']),[])
  self.assertEqual(self.run_watch(['https://media.example/a.m3u8']*8),[])
 def test_service_warms_only_with_a_converting_framework_on_wifi(self):
  text=(shared_files.BOOT/'service.py').read_text()
  self.assertIn("if airplay.converts(playback_lib):",text);self.assertIn("cache_tune.link_kind()=='wifi'",text)
  self.assertIn('target=remote_media.watch',text)
class KodiPlays(Broker):
 def setUp(self):
  super().setUp()
  self._kodi=patch.object(remote,'KODI_PLAYBACK',True);self._kodi.start();self.addCleanup(self._kodi.stop)
  self._direct=patch.object(remote,'DIRECT_ONLY',False);self._direct.start();self.addCleanup(self._direct.stop)
 def test_the_route_is_on_by_default(self):
  # Owner, build 442: no Umbrella stream played. Kodi reads the real link (build 430's route) until proven.
  # ISSUE-300: back on, now that the ISSUE-282 restart loop is fixed and the fallback sees the first answer at once.
  self.assertIn('\nKODI_PLAYBACK=True\n',(shared_files.LIB/'remote_media.py').read_text())
 """ISSUE-280 (owner, build 430 log 72b62563: an Umbrella episode sat at "Getting ready to play… 0%" for 32 s, 19 s of
 it in Kodi's own open of the MKV over one AllDebrid connection): Kodi's player reads it through the cache."""
 SRC='https://media.example/Black.Clover.S02E07.1080p.CR.WEB.mkv'
 def settle(self,source):
  for _ in range(150):
   if source.blocks.misses>=2 and not source.blocks.pending:break
   time.sleep(.02)
 def test_umbrella_link_goes_through_the_cache_with_start_and_end_asked_for(self):
  url=remote.for_kodi(self.SRC,self.home)
  self.assertTrue(url.startswith('http://127.0.0.1:'));self.assertTrue(self.broker.kodi)
  current=self.broker.current;self.settle(current)
  self.assertIn(('media',0),current.blocks.data);self.assertIn(('media',(len(DATA)-1)//remote.BLOCK),current.blocks.data)
  with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=0-9'})) as r:self.assertEqual(r.read(),DATA[:10])
 def test_other_links_and_a_missing_service_keep_the_link(self):
  for src in ('https://media.example/a.mp4','https://media.example/a.m3u8','http://127.0.0.1:9/a.mkv'):
   self.assertEqual(remote.for_kodi(src,self.home),src)
  nobody=type('Home',(),{'getProperty':lambda _,key:''})()
  self.assertEqual(remote.for_kodi(self.SRC,nobody),self.SRC)
  with patch.object(remote,'KODI_PLAYBACK',False):self.assertEqual(remote.for_kodi(self.SRC,self.home),self.SRC)
  with patch.object(remote,'DIRECT_ONLY',True):self.assertEqual(remote.for_kodi(self.SRC,self.home),self.SRC)   # Windows: no cache wait, the link plays at once
  self.assertEqual(DIRECT,__import__('os').name=='nt')
 def test_play_on_tv_gets_the_real_link_and_shares_the_cache(self):
  url=remote.for_kodi(self.SRC,self.home);current=self.broker.current
  self.assertEqual(remote.original(url+'|User-Agent=Kodi',self.home),self.SRC)    # never 127.0.0.1 for a TV
  self.assertEqual(remote.original('https://other.example/x.mkv',self.home),'https://other.example/x.mkv')
  tv,lease=remote.acquire(self.SRC,self.home)
  self.assertTrue(lease.warmed);self.assertIs(self.broker.current,current);self.assertEqual(tv,url)
  lease.close();self.assertIs(self.broker.current,current)          # Kodi may still read it: released when idle
 def test_idle_source_is_released(self):
  remote.for_kodi(self.SRC,self.home);current=self.broker.current;self.settle(current)
  self.assertFalse(self.broker.reap(now=self.broker.opened+5))
  with patch.object(time,'time',return_value=time.time()+remote.KODI_IDLE+1):
   self.assertTrue(self.broker.reap(now=self.broker.opened+remote.KODI_IDLE+1))
  self.assertIsNone(self.broker.current);self.assertFalse(self.broker.kodi)
 def test_a_paused_source_survives_while_kodi_has_it_open(self):
  # ISSUE-281 (owner: stuck, then a crash on Resume): a paused player reads nothing; after KODI_IDLE the source was
  # closed under it and Resume reopened a dead address. Kept while it is Kodi's playing file, up to KODI_CAP.
  url=remote.for_kodi(self.SRC,self.home);current=self.broker.current;self.settle(current)
  self.broker.playing=lambda:url+'|User-Agent=Kodi'
  later=time.time()+remote.KODI_IDLE+60
  with patch.object(time,'time',return_value=later):
   self.assertFalse(self.broker.reap(now=self.broker.opened+remote.KODI_IDLE+60))
  self.assertIs(self.broker.current,current)
  with patch.object(time,'time',return_value=time.time()+remote.KODI_CAP+1):        # open but unread for 30 min
   self.assertTrue(self.broker.reap(now=self.broker.opened+remote.KODI_CAP+1))
  remote.for_kodi(self.SRC,self.home);self.settle(self.broker.current)
  self.broker.playing=lambda:'https://other.example/next.mkv'                         # Kodi moved on: released
  with patch.object(time,'time',return_value=time.time()+remote.KODI_IDLE+1):
   self.assertTrue(self.broker.reap(now=self.broker.opened+remote.KODI_IDLE+1))
  self.broker.playing=lambda:1/0                                                       # unsure: kept
  remote.for_kodi(self.SRC,self.home);self.settle(self.broker.current)
  with patch.object(time,'time',return_value=time.time()+remote.KODI_IDLE+1):
   self.assertFalse(self.broker.reap(now=self.broker.opened+remote.KODI_IDLE+1))
  service=(shared_files.BOOT/'service.py').read_text()
  self.assertIn("playing=lambda:xbmc.Player().getPlayingFile() if xbmc.getCondVisibility('Player.HasVideo') else ''",service)
 def test_size_is_known_from_the_first_answer(self):
  # Keep the useful early size for diagnostics, but never confuse headers/a split piece with usable opening blocks.
  src=remote.Foreground(self.SRC,open_url=lambda req,timeout:Reply(DATA,0,99))
  with self.broker.lock:
   self.broker.current=src;self.broker.ident='headers-only';self.broker.source=self.SRC;self.broker.kodi=True
  response=src.open_url(urllib.request.Request('http://x',headers={'Range':'bytes=0-99'}),5)
  response.close()
  self.assertEqual(src.answered_size,len(DATA))
  stats=remote.stats(self.home)
  self.assertEqual(stats['size'],len(DATA));self.assertEqual(stats['first_block_bytes'],0)
  self.assertFalse(stats['first_block_ready']);self.assertFalse(stats['opening_ready'])
  self.assertEqual(stats['opening_complete'],0);self.assertFalse(src.blocks.data)
 def test_umbrella_unlock_hands_kodi_the_cache(self):
  import umbrella_recovery
  class Home:
   def __init__(self):self.p={}
   def setProperty(self,k,v):self.p[k]=v
   def getProperty(self,k):return self.p.get(k,'')
  home=Home();warmed=[];answer={'link':self.SRC,'filename':'e.mkv','filesize':len(DATA)}
  umbrella_recovery.remember('https://host.example/f/abc',answer,home=home,warm=lambda *a:warmed.append(a),route=lambda src,h:'http://127.0.0.1:1/x/media/source')
  self.assertEqual(answer['link'],'http://127.0.0.1:1/x/media/source');self.assertEqual(warmed,[])
  self.assertEqual(umbrella_recovery.selected(self.SRC,home)['source'],self.SRC)   # renewal keeps the real link
  answer={'link':self.SRC,'filename':'e.mkv','filesize':len(DATA)}
  umbrella_recovery.remember('https://host.example/f/abc',answer,home=home,warm=lambda *a:warmed.append(a),route=lambda src,h:1/0)
  self.assertEqual(answer['link'],self.SRC);self.assertEqual(len(warmed),1)          # any failure: as before
 def test_play_on_tv_translates_what_kodi_plays(self):
  text=(shared_files.BOOT/'cast.py').read_text()
  self.assertIn('playing=remote_media.original(player.getPlayingFile(),home)',text)
  self.assertIn('url,needs_phone=cast.stream_url(playing,phone)',text)
  self.assertNotIn('playing=player.getPlayingFile()',text)
class Controller(Broker):
 def test_airplay_controller_passes_the_cached_source_and_releases_it(self):
  import importlib.util,types
  spec=importlib.util.spec_from_file_location('cache_cast_controller',shared_files.BOOT/'cast.py')
  controller=importlib.util.module_from_spec(spec);spec.loader.exec_module(controller)
  raw='https://media.example/episode.mkv';lib=object()
  gui=types.SimpleNamespace(Window=lambda n:self.home)
  xbmc=types.SimpleNamespace(log=lambda *a:None,LOGINFO=1)
  for fails in (False,True):
   def play(*args):
    self.assertTrue(args[-2].startswith('http://127.0.0.1:'));self.assertIsNotNone(args[-1]);self.assertIsNotNone(self.broker.current)
    if fails:raise RuntimeError('cancelled startup')
   with patch.dict(sys.modules,{'xbmcgui':gui}),patch.object(controller.airplay,'load',return_value=lib),\
        patch.object(controller.airplay,'converts',return_value=True),patch.object(controller.cast,'airplay_source',return_value=raw),\
        patch.object(controller,'_send_airplay',side_effect=play):
    if fails:
     with self.assertRaises(RuntimeError):controller.send_airplay(xbmc,None,None,'lib',raw,'Movie',raw)
    else:controller.send_airplay(xbmc,None,None,'lib',raw,'Movie',raw)
   self.assertIsNone(self.broker.current)
 def test_airplay_playing_handoff_keeps_the_service_cache_alive(self):
  import importlib.util,types
  spec=importlib.util.spec_from_file_location('cache_cast_handoff',shared_files.BOOT/'cast.py')
  controller=importlib.util.module_from_spec(spec);spec.loader.exec_module(controller)
  raw='https://media.example/episode.mkv';gui=types.SimpleNamespace(Window=lambda n:self.home)
  xbmc=types.SimpleNamespace(log=lambda *a:None,LOGINFO=1)
  with patch.dict(sys.modules,{'xbmcgui':gui}),patch.object(controller.airplay,'load',return_value=object()),\
       patch.object(controller.airplay,'converts',return_value=True),patch.object(controller.cast,'airplay_source',return_value=raw),\
       patch.object(controller,'_send_airplay',return_value=True):
   self.assertTrue(controller.send_airplay(xbmc,None,None,'lib',raw,'Movie',raw))
  self.assertIsNotNone(self.broker.current)
  with urllib.request.urlopen(urllib.request.Request(self.broker.current.media_url,headers={'Range':'bytes=0-9'})) as r:
   self.assertEqual(r.read(),DATA[:10])
 def test_tv_handoff_keeps_cache_but_native_failure_closes_it(self):
  import importlib.util,types
  spec=importlib.util.spec_from_file_location('cache_tv_handoff',shared_files.BOOT/'cast.py')
  controller=importlib.util.module_from_spec(spec);spec.loader.exec_module(controller)
  raw='https://media.example/episode.mkv';gui=types.SimpleNamespace(Window=lambda n:self.home)
  xbmc=types.SimpleNamespace(log=lambda *a:None,executebuiltin=lambda *a:None,LOGINFO=1,LOGWARNING=2)
  for result in (2,3,'error'):
   def serve(source,compat,out,size):
    self.assertTrue(source.startswith(b'http://127.0.0.1:'))
    if result=='error':raise RuntimeError('native startup failed')
    out.value=b'http://192.0.2.1:1234/master.m3u8';return result
   lib=types.SimpleNamespace(kodi_airplay_serve=serve,kodi_airplay_close=lambda:None)
   with patch.dict(sys.modules,{'xbmcgui':gui}),patch.object(controller.airplay,'load',return_value=lib),\
        patch.object(controller.airplay,'send_subtitles',return_value=None),patch.object(controller.airplay,'log_lines',return_value=[]):
    link,served=controller.tv_link(xbmc,'lib',raw,raw,'dlna')
   if result==2:self.assertTrue(served);self.assertIsNotNone(self.broker.current)
   else:self.assertIsNone(self.broker.current)

class Preflight(unittest.TestCase):
 """Owner, build 659 (log 4a05fc8f): Kodi waited 27.6 s for the first bytes of a link whose server was not answering, then read an empty file. A link played
 directly is asked for one byte first; a server that does not answer within the limit gets the file unlocked again (another node)."""
 LINK='https://node7.example-debrid.test/dl/abc/file.mkv'
 def fake(self,delays):
  """An opener that answers (200/206) after the given delays in turn, or never (None); the requests it saw are kept."""
  seen=[];order=iter(delays)
  def opener(request,timeout):
   seen.append((request.full_url,dict(request.header_items())));delay=next(order,None)
   if delay is None:time.sleep(timeout+0.2);raise TimeoutError('no answer')
   time.sleep(delay)
   class Answer:
    status=206;left=1<<20
    def getcode(self):return 206
    def read(self,n=-1):
     n=self.left if n is None or n<0 else min(n,self.left);self.left-=n;return b'x'*n
    def __enter__(self):return self
    def __exit__(self,*a):return False
   return Answer()
  opener.seen=seen;return opener
 def home(self,link=LINK,fresh_ok=True):
  return types.SimpleNamespace(getProperty=lambda key:json.dumps({'source':link,'link':'https://debrid.example/locked/abc','size':1,'filename':'f.mkv'}))
 def test_the_first_answer_of_several_connections_counts(self):
  opener=self.fake([None,0.05])
  waited=remote.first_byte(self.LINK,limit=1.0,tries=2,open_url=opener)
  self.assertIsNotNone(waited);self.assertLess(waited,0.5);self.assertEqual(len(opener.seen),2)
  self.assertEqual(opener.seen[0][1].get('Range'),'bytes=0-65535')
 def test_headers_without_data_do_not_count(self):
  # build 660 (log bbd44482): the server answered at once, then sat on the real read for 28 s
  def opener(request,timeout):
   class Slow:
    status=206
    def getcode(self):return 206
    def __enter__(self):return self
    def __exit__(self,*a):return False
    def read(self,n=-1):time.sleep(timeout+0.2);raise TimeoutError('stalled')
   return Slow()
  started=time.monotonic();self.assertIsNone(remote.first_byte(self.LINK,limit=0.3,tries=2,open_url=opener));self.assertLess(time.monotonic()-started,1.5)
 def test_a_server_that_never_answers_gives_none_at_the_limit(self):
  started=time.monotonic();self.assertIsNone(remote.first_byte(self.LINK,limit=0.3,tries=2,open_url=self.fake([None,None])));self.assertLess(time.monotonic()-started,1.5)
 def test_a_refused_connection_is_known_at_once(self):
  def refuses(request,timeout):raise ConnectionRefusedError()
  started=time.monotonic();self.assertIsNone(remote.first_byte(self.LINK,limit=6,tries=2,open_url=refuses));self.assertLess(time.monotonic()-started,1)
 def test_the_silent_link_is_named_and_forgotten_again(self):
  none=self.home()
  with patch.object(remote.umbrella_recovery,'selected',lambda *a:None):remote.preflight(self.LINK,none,check=lambda url,limit:None)
  self.assertEqual(remote.SILENT,[self.LINK])
  remote.preflight(self.LINK,none,check=lambda url,limit:.2);self.assertEqual(remote.SILENT,[])
 def test_kodis_header_suffix_is_sent(self):
  opener=self.fake([0.0]);remote.first_byte(self.LINK+'|User-Agent=Kodi%2F21',limit=1.0,tries=1,open_url=opener)
  self.assertEqual(opener.seen[0][0],self.LINK);self.assertEqual(opener.seen[0][1].get('User-agent'),'Kodi/21')
 def test_a_server_that_answers_keeps_its_link_and_nothing_is_unlocked(self):
  renewed=[];lines=[]
  got=remote.preflight(self.LINK,self.home(),check=lambda url,limit:0.4,renew=lambda record:renewed.append(1) or 'x',log=lines.append)
  self.assertEqual((got,renewed),(self.LINK,[]));self.assertIn('answered in 400 ms',lines[0])
 def test_a_silent_server_gets_the_file_unlocked_again_and_the_new_link_is_used(self):
  fresh='https://node2.example-debrid.test/dl/xyz/file.mkv';lines=[];asked=[]
  def check(url,limit):asked.append(url);return None if url==self.LINK else 0.6
  got=remote.preflight(self.LINK,self.home(),check=check,renew=lambda record:fresh,log=lines.append)
  self.assertEqual(got,fresh);self.assertEqual(asked,[self.LINK,fresh]);self.assertIn('unlocked again answered in 600 ms',lines[0])
 def test_a_server_the_cache_just_read_from_is_not_asked_again_before_a_direct_open(self):
  import types
  logs=[];fake=types.SimpleNamespace(log=lambda text,level=0:logs.append(text),LOGINFO=1)
  with patch.dict(sys.modules,{'xbmc':fake}),patch.object(remote,'preflight',side_effect=AssertionError('asked')):
   self.assertEqual(remote._direct(self.LINK,self.home(),proven=remote.origin_proven({'read_bytes':8<<20,'http_errors':0,'last_status':206})),self.LINK)
  self.assertIn('preflight skipped',logs[0])
  for stats in ({},{'read_bytes':0,'http_errors':0,'last_status':206},{'read_bytes':5,'http_errors':1,'last_status':206},{'read_bytes':5,'http_errors':0,'last_status':403},None):
   self.assertFalse(remote.origin_proven(stats),stats)

 def test_if_the_new_link_is_silent_too_the_old_one_is_played_as_before(self):
  lines=[];got=remote.preflight(self.LINK,self.home(),check=lambda url,limit:None,renew=lambda record:'https://node2.example-debrid.test/x.mkv',log=lines.append)
  self.assertEqual(got,self.LINK);self.assertIn('did not answer either',lines[0])
 def test_no_unlock_possible_or_a_failing_unlock_never_blocks_the_open(self):
  none=types.SimpleNamespace(getProperty=lambda key:'')
  self.assertEqual(remote.preflight(self.LINK,none,check=lambda url,limit:None,renew=lambda r:'y'),self.LINK)
  def boom(record):raise RuntimeError('unlock refused')
  lines=[];self.assertEqual(remote.preflight(self.LINK,self.home(),check=lambda url,limit:None,renew=boom,log=lines.append),self.LINK);self.assertIn('preflight failed',lines[0])
  same=remote.preflight(self.LINK,self.home(),check=lambda url,limit:None,renew=lambda r:self.LINK);self.assertEqual(same,self.LINK)   # the same address again is not another node
 def test_the_log_lines_carry_no_address(self):
  lines=[];remote.preflight(self.LINK,self.home(),check=lambda url,limit:None,renew=lambda r:'https://node2.example-debrid.test/x.mkv',log=lines.append)
  remote.preflight(self.LINK,self.home(),check=lambda url,limit:0.1,log=lines.append)
  for text in lines:self.assertNotIn('http',text);self.assertNotIn('example-debrid',text)
 def test_the_direct_routes_of_for_kodi_go_through_the_check(self):
  text=(shared_files.LIB/'remote_media.py').read_text()
  self.assertEqual(text.count('return _direct(source,home)')+text.count('return _direct(source,home,proven=origin_proven(sample))'),3)         # the slow-server shortcut, the slow first block shortcut (2026-12-14) and the cache that did not answer (skipped when the server just answered the cache)
  self.assertIn('except ImportError:return source',text)                  # outside Kodi nothing is asked of the network

class OwnSlow(unittest.TestCase):
    def test_an_own_link_is_skipped_for_two_minutes_not_thirty(self):
        import tempfile,os
        d=tempfile.mkdtemp();path=os.path.join(d,'s.json');src='https://a.debrid.it/f/x'
        home=type('H',(),{'p':{},'setProperty':lambda s,k,v:s.p.__setitem__(k,v),'getProperty':lambda s,k:s.p.get(k,'')})()
        remote.note_slow(home,src,now=lambda:1000.0,path=path)
        self.assertTrue(remote.slow_recently(home,src,now=lambda:1100.0,path=path,window=remote.OWN_SLOW_SKIP))
        self.assertFalse(remote.slow_recently(home,src,now=lambda:1000.0+remote.OWN_SLOW_SKIP+5,path=path,window=remote.OWN_SLOW_SKIP))
        self.assertTrue(remote.slow_recently(home,src,now=lambda:1000.0+remote.OWN_SLOW_SKIP+5,path=path))

if __name__=='__main__':unittest.main()
