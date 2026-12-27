import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import gzip,struct,sys,threading,time,unittest,zlib,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import own_proxy as op
import own_sources as o

def ts_bytes(n,packets=40):
 return b''.join(b'\x47'+bytes([n&255])+bytes(186) for _ in range(packets))
def chunk(kind,data): return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
def png(pixels,width=64):
 stride=width*3;pixels=pixels+bytes(-len(pixels)%stride);h=len(pixels)//stride
 raw=b''.join(b'\x00'+pixels[i*stride:(i+1)*stride] for i in range(h))
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
def wrapped(n):
 ts=ts_bytes(n);shape=n%3
 if shape==0:
  gz=gzip.compress(ts);return png(bytes(range(16))+b'TIKTIKPX'+len(gz).to_bytes(4,'big')+gz)
 if shape==1: return png(bytes(range(16))+b'TIKTIKTRAW'+ts)
 return png(b'\x00'*30)+ts                           # TS appended after IEND

class Fake:
 """An embed page that mints a grant each time it is asked, a grant that dies after 2 hits, a CDN with PNG-wrapped segments."""
 def __init__(self):
  self.embed_hits=self.grant_hits=self.refused=0;self.mint=0;self.embed_fails=False;self.lock=threading.Lock();self.hits={}
  fake=self
  class H(BaseHTTPRequestHandler):
   def log_message(s,*a):pass
   def send(s,code,body,kind='text/plain'):
    s.send_response(code);s.send_header('Content-Length',str(len(body)));s.send_header('Content-Type',kind);s.end_headers();s.wfile.write(body)
   def do_GET(s):
    p=s.path
    with fake.lock:
     if p=='/embed/ch':
      fake.embed_hits+=1
      if fake.embed_fails: return s.send(500,b'down')
      fake.mint+=1;tok='t%d'%fake.mint
      return s.send(200,('<script>const cdnUrl="http://127.0.0.1:%d/sh/access/%s.json";</script>'%(fake.port,tok)).encode())
     if p.startswith('/sh/access/') and p.endswith('.m3u8'):
      tok=p.split('/')[-1];fake.hits[tok]=fake.hits.get(tok,0)+1;fake.grant_hits+=1
      if fake.hits[tok]>2: fake.refused+=1;return s.send(403,b'no')
      first=fake.mint*2
      lines=['#EXTM3U','#EXT-X-VERSION:3','#EXT-X-TARGETDURATION:4','#EXT-X-MEDIA-SEQUENCE:%d'%first]+['#EXTINF:4,\nhttp://127.0.0.1:%d/cdn/%d.image'%(fake.port,first+i) for i in range(3)]
      return s.send(200,('\n'.join(lines)+'\n').encode())
    if p.startswith('/cdn/'):
     n=int(p.split('/')[-1].split('.')[0])
     if n==999: return s.send(200,b'\x00'*(op.SEGMENT_MAX+10))
     if n==998: return s.send(200,b'not a picture at all'*100)
     return s.send(200,wrapped(n))
    s.send(404,b'')
  self.server=ThreadingHTTPServer(('127.0.0.1',0),H);self.port=self.server.server_address[1]
  threading.Thread(target=self.server.serve_forever,daemon=True).start()
 def stop(self):self.server.shutdown();self.server.server_close()

def raw_fetch(url,headers=None,timeout=5):
 req=urllib.request.Request(url,headers=headers or {})
 with urllib.request.urlopen(req,timeout=timeout) as a: return a.geturl(),a.read().decode('utf-8','replace')
def raw_bytes(url,headers,timeout,limit):
 with urllib.request.urlopen(url,timeout=timeout) as a: return a.read(limit+1)
def get(url):
 try:
  with urllib.request.urlopen(url,timeout=10) as a: return a.status,a.read()
 except urllib.error.HTTPError as e: return e.code,e.read()

class Clock:
 t=1000.0
 def __call__(s):return s.t

class Proxy(unittest.TestCase):
 def setUp(self):
  self.fake=Fake();self.clock=Clock();f=self.fake
  self.proxy=op.Proxy(o.walk,raw_fetch,raw_bytes,allow=lambda u:u.startswith('http://127.0.0.1:%d/'%f.port),clock=self.clock,workers=False,parallel=1,rate=1000)
  self.url=self.proxy.open('http://127.0.0.1:%d/embed/ch'%f.port,'http://127.0.0.1:%d/'%f.port)
 def tearDown(self):self.proxy.stop();self.fake.stop()
 def segs(self,body):return [l for l in body.decode().splitlines() if l.startswith('/seg/')]
 def base(self):return self.url.rsplit('/live/',1)[0]

 def test_listens_on_loopback_only_and_stops_cleanly(self):
  self.assertEqual(self.proxy.server.server_address[0],'127.0.0.1');self.assertRegex(self.url,r'^http://127\.0\.0\.1:\d+/live/[0-9a-f]{12}\.m3u8$')
  self.proxy.stop();self.assertIsNone(self.proxy.server)
  with self.assertRaises(OSError):get(self.url)
 def test_twenty_playlist_pulls_and_ten_segments_burn_few_grants(self):
  for _ in range(20):
   code,body=get(self.url);self.assertEqual(code,200);names=self.segs(body)
  self.assertEqual(len(names),3);self.assertTrue(body.startswith(b'#EXTM3U'));self.assertNotIn(b'127.0.0.1',body)
  got=0
  for i in range(10):
   self.clock.t+=3.0                                   # past the cache: a new playlist, a new walk, a new grant
   code,body=get(self.url);self.assertEqual(code,200)
   for name in self.segs(body)[:1]:
    c,ts=get(self.base()+name);self.assertEqual(c,200);self.assertTrue(op.ts_ok(ts));self.assertEqual(ts[0],0x47);got+=1
  self.assertEqual(got,10)
  self.assertEqual(self.fake.refused,0)                # never reused a spent grant
  self.assertLessEqual(self.fake.embed_hits,11);self.assertLessEqual(self.fake.grant_hits,11)   # 1 walk per cache window, not per request
 def test_segments_all_three_wrap_shapes_and_lru(self):
  _,body=get(self.url)
  for name in self.segs(body):
   c,ts=get(self.base()+name);self.assertEqual(c,200,name);self.assertTrue(op.ts_ok(ts))
  before=self.proxy.hits['segment'];get(self.base()+self.segs(body)[0]);self.assertEqual(self.proxy.hits['segment'],before)   # served from the LRU
 def test_seed_spends_no_grant(self):
  f=self.fake;pl,tok=raw_fetch('http://127.0.0.1:%d/embed/ch'%f.port)[1],None
  found=o.walk(raw_fetch,'http://127.0.0.1:%d/embed/ch'%f.port,'http://127.0.0.1:%d/'%f.port)
  hits=(f.embed_hits,f.grant_hits);self.proxy.seed('http://127.0.0.1:%d/embed/ch'%f.port,'http://127.0.0.1:%d/'%f.port,found[0],found[2])
  self.assertEqual(get(self.url)[0],200);self.assertEqual((f.embed_hits,f.grant_hits),hits)
 def test_failing_refresh_serves_last_playlist_briefly_then_502(self):
  self.assertEqual(get(self.url)[0],200);self.fake.embed_fails=True
  self.clock.t+=3;self.assertEqual(get(self.url)[0],200)
  self.clock.t+=op.DEAD+1;self.assertEqual(get(self.url)[0],502)
  self.fake.embed_fails=False;self.assertEqual(get(self.url)[0],200)           # recovers
 def test_oversized_and_non_video_segments_are_refused(self):
  _,body=get(self.url);sid=self.url.rsplit('/',1)[-1][:12]
  stream=self.proxy.streams[sid]
  for n,addr in ((90,'http://127.0.0.1:%d/cdn/999.image'%self.fake.port),(91,'http://127.0.0.1:%d/cdn/998.image'%self.fake.port)):
   stream.numbers[addr]=n;c,_=get('%s/seg/%s/%d.ts'%(self.base(),sid,n));self.assertEqual(c,502,addr)
 def test_ids_and_paths_cannot_reach_anything_else(self):
  for p in ('/live/../../etc/passwd.m3u8','/live/ZZZZZZZZZZZZ.m3u8','/live/000000000000.m3u8','/seg/000000000000/1.ts','/seg/abc/1.ts','/seg/%s/-1.ts'%('a'*12),
            '/seg/%s/1.ts?url=http://127.0.0.1:1/x'%('a'*12),'/other','/live/%2e%2e%2f.m3u8','/'):
   self.assertEqual(get(self.base()+p)[0],404,p)
  _,body=get(self.url);sid=self.url.rsplit('/',1)[-1][:12]
  self.assertEqual(get('%s/seg/%s/777.ts'%(self.base(),sid))[0],404)         # a number the playlist never gave out
 def test_non_public_hosts_are_never_followed(self):
  for bad in ('http://127.0.0.1/x','https://127.0.0.1/x','https://10.0.0.5/x','https://localhost/x','https://[::1]/x','file:///etc/passwd','https://u%s@example.com/x'%chr(58)+'p'):
   self.assertFalse(op.default_allow(bad),bad)
  self.assertTrue(op.default_allow('https://cdn.example.com/a.image'))
  walk=lambda fetch,embed,ref:('https://good.example/p.m3u8',ref,'#EXTM3U\n#EXTINF:4,\nhttps://127.0.0.1/seg.image\n')
  p=op.Proxy(walk,raw_fetch,raw_bytes,workers=False,parallel=1,rate=1000);sid=p.open_stream('https://e.example/x','https://e.example/').sid
  try:self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],502)                  # one private address refuses the whole playlist
  finally:p.stop()
 def test_encrypted_or_init_playlists_are_not_served(self):
  walk=lambda fetch,embed,ref:('https://good.example/p.m3u8',ref,'#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="k"\n#EXTINF:4,\nhttps://good.example/a.image\n')
  p=op.Proxy(walk,raw_fetch,raw_bytes,clock=self.clock,workers=False,parallel=1,rate=1000);sid=p.open_stream('https://e.example/x','https://e.example/').sid
  self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],502)
 def test_master_playlist_picks_the_best_variant(self):
  def fetch(url,headers=None,timeout=5):return url,'#EXTM3U\n#EXTINF:4,\nseg1.image\n'
  walk=lambda f,e,r:('https://good.example/m.m3u8',r,'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=4000\nhigh.m3u8\n')
  seen=[];p=op.Proxy(walk,lambda u,h=None:(seen.append(u),fetch(u))[1],raw_bytes,allow=lambda u:u.startswith('https://good.example/'),clock=self.clock,workers=False,parallel=1,rate=1000)
  sid=p.open_stream('https://e.example/x','https://e.example/').sid;self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],200);self.assertEqual(seen,['https://good.example/high.m3u8'])
 def test_shortcut_page_then_full_chain_fallback(self):
  calls=[]
  def walk(fetch,embed,ref):
   calls.append(embed)
   if embed=='https://page.example/hls' and len(calls)>3: return None
   return ('https://good.example/p.m3u8','https://page.example/hls','#EXTM3U\n#EXTINF:4,\nhttps://good.example/a%d.image\n'%len(calls))
  p=op.Proxy(walk,raw_fetch,raw_bytes,allow=lambda u:u.startswith('https://good.example/'),clock=self.clock,workers=False,parallel=1,rate=1000)
  sid=p.open_stream('https://e.example/x','https://e.example/').sid
  self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],200);self.clock.t+=3
  self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],200);self.clock.t+=3
  self.assertEqual(calls,['https://e.example/x','https://page.example/hls'])      # second refresh started at the page
  self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],200);self.assertEqual(calls[2:],['https://page.example/hls'])
  self.clock.t+=3;self.assertEqual(p.handle('/live/%s.m3u8'%sid)[0],200);self.assertEqual(calls[3:],['https://page.example/hls','https://e.example/x'])   # page failed: the full chain
 def test_threads_are_bounded(self):
  p=op.Proxy(o.walk,raw_fetch,raw_bytes,workers=False,parallel=1,rate=1000)
  for _ in range(op.MAX_THREADS):self.assertTrue(p.slots.acquire(blocking=False))
  p.start()
  try:self.assertEqual(get('http://127.0.0.1:%d/anything'%p.port)[0],503)
  finally:p.stop()

class Workers(unittest.TestCase):
 def setUp(self):
  self.fake=Fake();f=self.fake;self.saved=(op.REFRESH,op.IDLE);op.REFRESH=.3
  self.proxy=op.Proxy(o.walk,raw_fetch,raw_bytes,allow=lambda u:u.startswith('http://127.0.0.1:%d/'%f.port),rate=1000)
  self.url=self.proxy.open('http://127.0.0.1:%d/embed/ch'%f.port,'http://127.0.0.1:%d/'%f.port)
 def tearDown(self):op.REFRESH,op.IDLE=self.saved;self.proxy.stop();self.fake.stop()
 def until(self,check,limit=8):
  end=time.time()+limit
  while time.time()<end:
   if check():return True
   time.sleep(.05)
  return False
 def test_player_never_waits_on_a_walk_and_segments_are_ready_ahead(self):
  code,body=get(self.url);self.assertEqual(code,200)
  self.assertTrue(self.until(lambda:self.proxy.hits['prefetched']>=3))
  base=self.url.rsplit('/live/',1)[0];names=[l for l in body.decode().splitlines() if l.startswith('/seg/')]
  before=self.proxy.hits['seg_miss']
  for n in names[-3:]:self.assertEqual(get(base+n)[0],200)
  self.assertEqual(self.proxy.hits['seg_miss'],before)               # all three came from the prefetch, none waited on the CDN
  self.fake.embed_fails=True                                           # every refresh from now on fails
  slowest=0
  for _ in range(15):
   t=time.time();c,_=get(self.url);slowest=max(slowest,time.time()-t);self.assertEqual(c,200);time.sleep(.05)
  self.assertLess(slowest,.5)                                          # the last playlist, at once, while the worker keeps trying
  self.assertTrue(self.until(lambda:self.proxy.hits['refresh_fail']>=1))
 def test_window_grows_past_the_edge_window_with_consecutive_numbers(self):
  get(self.url);self.assertTrue(self.until(lambda:self.proxy.hits['refresh_ok']>=3))
  _,body=get(self.url);lines=body.decode().splitlines()
  seq=int(next(l for l in lines if l.startswith('#EXT-X-MEDIA-SEQUENCE')).split(':')[1]);nums=[int(l.split('/')[-1].split('.')[0]) for l in lines if l.startswith('/seg/')]
  self.assertGreater(len(nums),3);self.assertLessEqual(len(nums),op.WINDOW);self.assertEqual(nums,list(range(seq,seq+len(nums))))
 def test_background_refresh_stops_when_nobody_pulls(self):
  op.IDLE=.5;get(self.url);time.sleep(1.2);n=self.proxy.hits['refresh_ok']+self.proxy.hits['refresh_fail'];time.sleep(.8)
  self.assertEqual(self.proxy.hits['refresh_ok']+self.proxy.hits['refresh_fail'],n)
 def test_parallel_walks_beat_random_refusals(self):
  calls=[]
  def walk(fetch,embed,ref):
   calls.append(1)
   if len(calls)%3: time.sleep(.05);return None                       # two of every three walks are refused
   return ('https://good.example/p.m3u8',ref,'#EXTM3U\n#EXTINF:4,\nhttps://good.example/a%d.image\n'%len(calls))
  p=op.Proxy(walk,raw_fetch,raw_bytes,allow=lambda u:u.startswith('https://good.example/'),workers=False,parallel=3)
  sid=p.open_stream('https://e.example/x','https://e.example/').sid
  self.assertTrue(p.tick(p.streams[sid]));self.assertEqual(p.hits['refresh_ok'],1)
  p1=op.Proxy(lambda f,e,r:None,raw_fetch,raw_bytes,workers=False,parallel=1,rate=1000);s1=p1.open_stream('https://e.example/y','https://e.example/')
  self.assertFalse(p1.tick(s1));self.assertEqual(p1.hits['walk'],op.ROUNDS)

class Politeness(unittest.TestCase):
 def test_gate_caps_requests_per_second_across_threads(self):
  t=[0.0];slept=[]
  g=op.Gate(2.0,clock=lambda:t[0],sleep=lambda d:slept.append(d))
  for _ in range(5):g.wait()
  self.assertAlmostEqual(sum(slept),0.5+1.0+1.5+2.0);self.assertEqual(len(slept),4)       # a request every 0.5 s, the first at once
 def test_429_pauses_the_stream_and_failures_back_off(self):
  class E(Exception):code=429
  calls=[]
  def walk(fetch,embed,ref):
   calls.append(1)
   try:fetch('https://e.example/x',None)
   except E:return None
  def fetch(url,headers=None):raise E()
  clock=type('C',(),{'t':1000.0,'__call__':lambda s:s.t})()
  p=op.Proxy(walk,fetch,raw_bytes,clock=clock,workers=False,parallel=1,rate=1000);s=p.open_stream('https://e.example/x','https://e.example/')
  self.assertFalse(p.tick(s));n=len(calls);self.assertGreater(s.pause_until,clock.t)
  self.assertFalse(p.tick(s));self.assertEqual(len(calls),n)                      # paused: nothing asked
  clock.t+=op.RATE_REST+1;self.assertFalse(p.tick(s));self.assertGreater(len(calls),n)
  self.assertEqual(s.fails,2)
if __name__=='__main__':unittest.main()
