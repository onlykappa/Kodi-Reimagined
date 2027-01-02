import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import made_up_clock      # noqa: E402  before the code under test
import json,sys,time,unittest
from unittest.mock import patch
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import own_sources as o
import sports_source_probe as probe
import sports_source_rank as rank

NOW=1_800_000_000
def game(start=NOW-600,away='Boston Celtics',home='Miami Heat',league='NBA',state='live'):
 return {'id':'espn:NBA:1','league':league,'state':state,'start':start,'away':{'name':away},'home':{'name':home}}
PL='#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:4,\nseg.ts\n'
UID='12345678-1234-1234-1234-123456789abc'
SC_LIST='<article class="game-card-row"><h3 aria-label="Miami Heat vs Boston Celtics"></h3><a href="/watch/m1">w</a><p class="game-card-league">NBA</p><time dateTime="%s"></time></article>'
def iso(t): return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(t))
def sc_fetch(start=NOW-600,extra=None):
 pages={'https://streamcenter.st/game-cards/embed':SC_LIST%iso(start),
  'https://streamcenter.st/watch/m1':'{"id":"%s","provider":"one"}'%UID}
 def f(url,headers=None,timeout=None):
  if extra and url in extra: return url,extra[url]
  if url in pages: return url,pages[url]
  if '/api/stream-link/' in url: return 'https://emb.invalid/e1','<iframe src="/hop"></iframe>'
  if url=='https://emb.invalid/hop': return url,'<script>var s="https:\\/\\/cdn.invalid\\/live.m3u8?t=1"</script>'
  if url.startswith('https://cdn.invalid/live.m3u8'): return url,PL
  raise OSError('no '+url)
 return f
def streamed_fetch(match_date=(NOW-600)*1000,streams=None):
 def f(url,headers=None,timeout=None):
  if url.endswith('/api/sports'): return url,json.dumps([{'id':'basketball','name':'Basketball'}])
  if url.endswith('popular'): return url,json.dumps([{'id':'x','title':'Boston Celtics vs Miami Heat','category':'basketball','date':match_date,'sources':[{'source':'alpha','id':'a1'}]}])
  if '/api/stream/alpha/a1' in url: return url,json.dumps(streams if streams is not None else [
    {'streamNo':1,'language':'English','hd':True,'viewers':1200,'embedUrl':'https://e1.invalid/p'},
    {'streamNo':2,'language':'Spanish','hd':False,'viewers':30,'embedUrl':'https://embed.st/x'},
    {'streamNo':3,'language':'English','hd':False,'viewers':5,'embedUrl':'https://e3.invalid/p'}])
  if url=='https://e1.invalid/p': return url,'x "https://v1.invalid/a.m3u8" y'
  if url=='https://e3.invalid/p': return url,'<html>nothing</html>'
  if url=='https://v1.invalid/a.m3u8': return url,PL
  raise OSError('no '+url)
 return f
def both(a,b):
 def f(url,headers=None,timeout=None):
  try: return a(url,headers,timeout)
  except OSError: return b(url,headers,timeout)
 return f

class Own(unittest.TestCase):
 def setUp(self): o.BREAKER.state.clear()
 def test_a_refused_thread_means_fewer_at_once_never_a_lost_search(self):
  # Owner logs b6d7dc5c / 2a5e5f82: "can't start new thread" at the second submit raised out of find() and the game showed no sources.
  from concurrent.futures import ThreadPoolExecutor
  real=ThreadPoolExecutor.submit;count=[0]
  def stingy(self,fn,*a,**k):
   count[0]+=1
   if count[0]>1:raise RuntimeError("can't start new thread")
   return real(self,fn,*a,**k)
  notes=[]
  with patch.object(ThreadPoolExecutor,'submit',stingy):
   out=o.find(game(),sc_fetch(),[o.StreamsCenter,o.StreamsCenter],now=NOW,note=notes.append)
  self.assertTrue(out);self.assertTrue(any('thread limit' in n for n in notes));self.assertTrue(any('threads alive' in n for n in notes))
 def test_scrapers_run_in_a_bounded_pool_and_every_one_is_still_asked(self):
  # Owner log 65351c47 (iPhone 7): 17 threads alive, the scrapers took it to 38, the phone refused the next thread. Nothing is trimmed: the rest queue.
  # Counted as they run (2026-12-30: one that hangs past its own time gives its place away, so the pool itself may be larger than what runs at once).
  import threading
  lock,running,most,asked=threading.Lock(),[0],[0],[]
  def one(e,*a,**k):
   with lock:running[0]+=1;most[0]=max(most[0],running[0]);asked.append(1)
   time.sleep(.02)
   with lock:running[0]-=1
   return []
  with patch.object(o,'one_extractor',one),patch.object(o,'WORKERS_MAX',8):
   o.find(game(),sc_fetch(),[o.StreamsCenter]*17,now=NOW)
  self.assertEqual(len(asked),17);self.assertTrue(1<most[0]<=8,most)
 def test_the_thread_note_names_who_holds_the_threads(self):
  self.assertIn(' (',o.thread_names(__import__('threading')))
 def test_on_by_default_and_switch_off(self):
  self.assertTrue(o.enabled({}));self.assertTrue(o.enabled({o.ENV:'1'}));self.assertTrue(o.enabled({},lambda k:'true'));self.assertFalse(o.enabled({o.ENV:'0'},lambda k:''));self.assertFalse(o.enabled({},lambda k:'off'))
  calls=[]
  self.assertEqual(o.sources_for(game(),lambda *a:calls.append(a),env={o.ENV:'0'}),[]);self.assertEqual(calls,[])   # switched off: nothing is fetched
 def test_streamscenter_matches_swapped_order_and_resolves(self):
  out=o.find(game(),sc_fetch(),[o.StreamsCenter],now=NOW)
  self.assertEqual(len(out),1);s=out[0];self.assertTrue(probe.checkable(s))
  play=json.loads(s['play']);self.assertEqual(play['e'],o.NAME)
  self.assertTrue(play['l']['address'].startswith('https://cdn.invalid/live.m3u8?t=1|'));self.assertIn('Referer=',play['l']['address'])
  self.assertEqual(s['addon'],o.ADDON)
 def test_edge_grant_json_becomes_m3u8(self):
  def f(url,headers=None,timeout=None):
   if '/api/stream-link/' in url: return 'https://e.invalid/embed','var u="https://edge.invalid/sh/access/tok/x.json"'
   if url=='https://edge.invalid/sh/access/tok/x.m3u8': return url,PL
   return sc_fetch()(url,headers,timeout)
  out=o.find(game(),f,[o.StreamsCenter],now=NOW);self.assertIn('/sh/access/tok/x.m3u8|',json.loads(out[0]['play'])['l']['address'])
 def test_streamed_viewers_quality_skips_helper_hosts_and_dead_embeds(self):
  out=o.find(game(),streamed_fetch(),[o.Streamed],now=NOW)
  self.assertEqual(len(out),1);s=out[0];self.assertEqual((s['viewers'],s['quality'],s['language']),(1200,'720p','English'))
  self.assertEqual(rank.viewers(s),1200)
 def test_parallel_merge_ordered_by_viewers_and_no_provider_names(self):
  out=o.find(game(),both(streamed_fetch(),sc_fetch()),[o.Streamed,o.StreamsCenter],now=NOW)
  self.assertEqual(len(out),2);self.assertEqual(out[0]['viewers'],1200)
  self.assertEqual(len({s['id'] for s in out}),2)
  for s in out:
   for k in ('id','addon','quality','language','tag'):
    for bad in ('streamed','streamcenter','streamscenter'):self.assertNotIn(bad,str(s[k]).lower())
 def test_never_guesses(self):
  for g in (game(away='Boston Celtics Women'),game(league='NHL'),game(start=NOW-600+3*3600,state='upcoming'),game(state='final')):
   self.assertEqual(o.find(g,both(streamed_fetch(),sc_fetch()),[o.Streamed,o.StreamsCenter],now=NOW),[],g)
  self.assertEqual(o.find(game(),streamed_fetch(match_date=0),[o.Streamed],now=NOW),[])      # no start time: never matched
  ev=[{'title':'Boston Celtics vs Miami Heat','league':'NBA','start':NOW-600},{'title':'Miami Heat vs Boston Celtics','league':'NBA','start':NOW-600+1800}]
  self.assertEqual(o.pick(game(),ev,NOW),[])          # two different matches
  twin=[ev[0],dict(ev[0],start=NOW-560)];self.assertEqual(len(o.pick(game(),twin,NOW)),2)
 def test_failure_and_timeout_are_contained(self):
  def boom(url,headers=None,timeout=None): raise OSError('down')
  notes=[];self.assertEqual(o.find(game(),boom,now=NOW,note=notes.append),[]);self.assertTrue(any('failed' in n for n in notes))
  class Slow:
   key='z'
   def events(self,fetch): time.sleep(1.5);return []
   def streams(self,e,f): return []
  # LATE=0: on a PC the search keeps listening for slow ones when fewer than 3 sources are in (PC #125; what it has is shown at once through emit)
  notes=[]
  with made_up_clock.Clock(),patch.object(o,'LATE',0.0):
   t=time.time();self.assertEqual(o.find(game(),sc_fetch(),[Slow(),o.StreamsCenter],timeout=.3,now=NOW,note=notes.append)[0]['addon'],'Own')
   self.assertLess(time.time()-t,1.2);self.assertIn('z: timed out',notes);time.sleep(5)
 def test_not_a_playlist_is_not_a_source(self):
  f=sc_fetch(extra={'https://cdn.invalid/live.m3u8?t=1':'<html>blocked</html>'})
  self.assertEqual(o.find(game(),f,[o.StreamsCenter],now=NOW),[])
 def test_checker_resolver_reads_own_play(self):
  class W:
   def __init__(s,*a):pass
  class G:Window=W
  src=o.find(game(),sc_fetch(),[o.StreamsCenter],now=NOW)[0]
  l=json.loads(src['play'])['l'];self.assertEqual((l['embed'],l['embed_referer']),('https://streamcenter.st/api/stream-link/one/m1/'+UID,'https://streamcenter.st/watch/m1'))
  import own_proxy
  try:
   address,headers=probe.Resolver(None,G)(src)
   self.assertRegex(address,r'^http://127\.0\.0\.1:\d+/live/[0-9a-f]{12}\.m3u8$');self.assertEqual(headers,{})
  finally: own_proxy.stop_shared()
 def test_find_seeds_the_proxy_with_the_first_body(self):
  class P:
   seeded=[]
   def seed(self,*a):self.seeded.append(a)
  p=P();o.find(game(),sc_fetch(),[o.StreamsCenter],now=NOW,proxy=p)
  self.assertEqual(len(p.seeded),1);self.assertEqual(p.seeded[0][3],PL);self.assertNotIn('body',json.loads(o.find(game(),sc_fetch(),[o.StreamsCenter],now=NOW)[0]['play']))

FAWA_HOME='<div class="user-item --active"><a href="Boston Celtics vs Miami Heat.html"><div class="user-item__name">Miami Heat vs Boston Celtics --- CH 1</div><div class="user-item__playing">NBA Basketball 03:30</b></div></div><div class="user-item"><a href="Boston Celtics vs Miami Heat 2.html"><div class="user-item__name">Miami Heat vs Boston Celtics --- CH 2</div></div><div class="user-item"><a href="http://evil.invalid/x.html"><div class="user-item__name">Miami Heat vs Boston Celtics</div></div>'
def fawa_fetch(playlist=PL,pages=None):
 def f(url,headers=None,timeout=None):
  if url=='http://www.fawanews.sc/':return url,FAWA_HOME
  if url.endswith('.html'):return url,'<script>var d1 = "http://93.184.216.34/hls/"; var d2 = "%s"; var d3 = ".m3u8";</script>'%('F1' if '%202' not in url else 'F2')
  if url.startswith('http://93.184.216.34/hls/F'):return url,playlist
  raise OSError('no '+url)
 return f
TOP_FEED=json.dumps({'matches':[{'timestamp':(NOW-600)*1000,'team1':'Boston Celtics','team2':'Miami Heat','status':'live','league':'NBA'},{'timestamp':0,'team1':'A','team2':'B','status':'live'}]})
TOP_CH=json.dumps({'matches':[{'matchstr':'Miami Heat vs Boston Celtics','channels':[{'name':'Sky HD','language':'GB','links':['https://s3.vertex.st/ch?id=7','https://nizar.nexa.st/ch.php?id=9','http://s3.vertex.st/ch?id=8']}]}]})
def top_fetch(signed=True):
 def f(url,headers=None,timeout=None):
  if url=='https://cdnsport.ru/data.json':return url,TOP_FEED
  if url=='https://topsurge.st/api_proxy.php':return url,TOP_CH
  if url=='https://s3.vertex.st/api/player.php?id=7':return url,'{"url":"https:\\/\\/play.invalid\\/embed.php?code=ab"}'
  if url=='https://play.invalid/embed.php?code=ab':return url,'x{"srcBase":"https:\\/\\/hls.invalid\\/secure.php?path=a%2Findex.m3u8\\u0026e=9\\u0026sig=z"}'
  if url.startswith('https://hls.invalid/secure.php?path=a%2Findex.m3u8&e=9&sig=z'):return url,PL if signed else '<html>no</html>'
  raise OSError('no '+url)
 return f
class MoreSites(unittest.TestCase):
 def setUp(self):o.BREAKER.state.clear()
 def test_fawanews_live_only_direct_address_and_both_channels(self):
  out=o.find(game(),fawa_fetch(),[o.FawaNews],now=NOW)
  self.assertEqual(len(out),2);l=json.loads(out[0]['play'])['l'];self.assertEqual(l['embed'],'');self.assertTrue(l['address'].startswith('http://93.184.216.34/hls/F'));self.assertIn('Referer=',l['address'])
  self.assertTrue(probe.checkable(out[0]))
  self.assertEqual(o.find(game(state='upcoming',start=NOW+600),fawa_fetch(),[o.FawaNews],now=NOW),[])        # a timeless listing never matches a game that is not live
  self.assertEqual(o.find(game(away='Boston Celtics Women'),fawa_fetch(),[o.FawaNews],now=NOW),[])
  self.assertEqual(o.find(game(),fawa_fetch('<html>blocked</html>'),[o.FawaNews],now=NOW),[])
 def test_topsurge_chain_signed_playlist_and_only_the_trusted_host(self):
  out=o.find(game(),top_fetch(),[o.TopSurge],now=NOW);self.assertEqual(len(out),1)
  self.assertEqual((out[0]['language'],out[0]['quality']),('English','720p'))
  address=json.loads(out[0]['play'])['l']['address'].split('|')[0];self.assertEqual(address,'https://hls.invalid/secure.php?path=a%2Findex.m3u8&e=9&sig=z')
  self.assertEqual(o.find(game(),top_fetch(signed=False),[o.TopSurge],now=NOW),[])
 def test_live_only_walks_and_breaker(self):
  notes=[];self.assertEqual(o.find(game(state='upcoming',start=NOW+3*3600),sc_fetch(),[o.StreamsCenter],now=NOW,note=notes.append),[]);self.assertIn('a: not live yet',notes)
  b=o.Breaker(clock=lambda:100.0)
  def boom(url,headers=None,timeout=None):raise OSError('down')
  for _ in range(3):o.find(game(),boom,[o.StreamsCenter],now=NOW,breaker=b)
  notes=[];o.find(game(),boom,[o.StreamsCenter],now=NOW,breaker=b,note=notes.append);self.assertIn('a: resting',notes)
  b.clock=lambda:100.0+o.Breaker.REST*4;self.assertTrue(b.allow('a'))
  class E(Exception):code=429
  b2=o.Breaker(clock=lambda:0.0);b2.fail('x',E());self.assertFalse(b2.allow('x'))      # a 429 rests at once
  b2.ok('x');self.assertTrue(b2.allow('x'))
class WindowsLateAnswers(unittest.TestCase):
  """PC #125: on Windows a scraper that answers after the cut is still listened to and added to the list (it used to be thrown away)."""
  def setUp(self):
    self.addCleanup(made_up_clock.Clock().start().stop);self.addCleanup(time.sleep,60)

  class Fake:
    def __init__(self,key): self.key=key

  def run_find(self,windows,delays,**kw):
    got=[]
    def one(extractor,game_,fetch,now,note,breaker=None,**k):
      time.sleep(delays[extractor.key])
      return [{'address':'http://x.example/%s.m3u8'%extractor.key,'quality':'720p','language':'English'}]
    with patch.object(o,'one_extractor',one),patch.object(o,'_windows',lambda:windows),patch.object(o,'LATE',1.5):
      out=o.find(game(),lambda *a,**k:None,[self.Fake(k) for k in delays],now=NOW,timeout=0.2,step=0.1,emit=got.append,**kw)
    return out,got

  def test_a_late_answer_is_added_on_windows(self):
    out,got=self.run_find(True,{'a':0.0,'b':0.6,'c':0.9})
    self.assertEqual(len(out),3)                    # fewer than 3 at the cut: find() keeps listening
    out,got=self.run_find(True,{'a':0.0,'b':0.0,'c':0.0,'d':0.5})
    self.assertEqual(len(out),3)                    # three came in time: the cut stands, the fourth is added through emit()
    deadline=time.time()+3
    while time.time()<deadline and not (got and len(got[-1])==4):time.sleep(0.05)
    self.assertEqual(len(got[-1]),4)

  def test_phone_keeps_the_cut(self):
    out,got=self.run_find(False,{'a':0.0,'b':0.6})
    self.assertEqual(len(out),1)
    time.sleep(0.8)
    self.assertTrue(all(len(x)<2 for x in got))

  def test_unreadable_answer_rests_a_site_at_once_on_windows(self):
    with patch.object(o,'_windows',lambda:True):
      b=o.Breaker();b.fail('k',json.JSONDecodeError('x','',0));self.assertFalse(b.allow('k'))
    with patch.object(o,'_windows',lambda:False):
      b=o.Breaker();b.fail('k',json.JSONDecodeError('x','',0));self.assertTrue(b.allow('k'))


class CrackStreamsColleges(unittest.TestCase):
    def test_college_games_ask_for_the_pages_the_site_lists_them_on(self):
        # owner 2026-12-15: crackstreams.st lists college basketball on /NBA and college football on /NFL; a college game asked for no page and never matched
        ex = o.CrackStreams()
        self.assertEqual(ex.page_of({'league': 'NCAAB', 'sport': 'Basketball'}), 'NBA')
        self.assertEqual(ex.page_of({'league': 'NCAAF', 'sport': 'American football'}), 'NFL')


if __name__=='__main__':unittest.main()
