"""Live TV part 1 (owner, 2026-12-04, DEC-082): the playlist and guide readers, on small fixtures (no network)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import gzip,sys,unittest
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
sys.dont_write_bytecode=True
import live_playlist as lp,live_tmdb as tm

M3U='''#EXTM3U x-tvg-url="https://example.test/guide.xml.gz"
#EXTINF:-1 tvg-id="a.us@SD" tvg-logo="https://x/a.png" group-title="Sports",Match Day (1080p)
https://s.test/a.m3u8
#EXTINF:-1 tvg-id="b.us@SD" group-title="News",News One (720p) [Not 24/7]
http://s.test/b.m3u8
#EXTINF:-1 group-title="News",News Two
https://s.test/c.m3u8
#EXTINF:-1 group-title="News",News Three
https://s.test/d.m3u8
#EXTINF:-1 group-title="Undefined",Mystery
https://s.test/e.m3u8
#EXTINF:-1 group-title="Opera",Opera One
https://s.test/f.m3u8
#EXTINF:-1 group-title="News",Bad Scheme
rtmp://s.test/x
#EXTINF:-1 group-title="News",No address
'''
def xml(*programmes):return ('<tv><channel id="a.us@SD"/>'+''.join(programmes)+'</tv>').encode()
def prog(ch,start,stop,title,extra=''):return '<programme start="%s" stop="%s" channel="%s"><title>%s</title>%s</programme>'%(start,stop,ch,title,extra)

class FirstDraw(unittest.TestCase):
 """The Live page draws before the guide arrives: with network=False the guide is never fetched (a 5 MB download must not keep the page on "Loading")."""
 def test_no_network_means_no_guide_request_and_the_saved_one_is_used(self):
  import tempfile,live_tv
  asked=[]
  def request(url,*a):asked.append(url);return gzip.compress(xml(prog('a.us@SD','20261204190000 +0000','20261205000000 +0000','Big Game')))
  pl={'url':'https://p.test/l.m3u','guide':'https://g.test/g.xml.gz'};ch=[{'id':'a.us@SD'}];now=1796414400.0
  with tempfile.TemporaryDirectory() as d:
   self.assertEqual(live_tv.guide_for(d,pl,ch,request,now,network=False),{});self.assertEqual(asked,[])
   got=live_tv.guide_for(d,pl,ch,request,now,network=True);self.assertEqual(len(asked),1)
   self.assertEqual(live_tv.guide_for(d,pl,ch,request,now+7200,network=False).keys(),got.keys())   # stale but saved: shown at once

class AllDayLoop(unittest.TestCase):
 def test_a_show_that_runs_all_day_has_no_times_and_no_bar(self):
  import live_tv
  c={'name':'Loop TV','url':'https://x/a.m3u8'}
  day={'title':'Loop','start':1000.0,'stop':1000.0+24*3600};one={'title':'News','start':1000.0,'stop':1000.0+3600}
  self.assertEqual((live_tv.card(c,day,2000.0)['times'],live_tv.card(c,day,2000.0)['bar']),('',''))
  self.assertNotEqual(live_tv.card(c,one,2000.0)['times'],'')

class Playlist(unittest.TestCase):
 def setUp(self):self.ch=lp.parse_m3u(M3U)
 def test_parse_keeps_http_channels_and_cleans_names(self):
  self.assertEqual([c['name'] for c in self.ch],['Match Day','News One','News Two','News Three','Mystery','Opera One'])
  self.assertEqual(self.ch[0]['quality'],'1080p');self.assertEqual(self.ch[0]['logo'],'https://x/a.png');self.assertEqual(self.ch[1]['quality'],'720p Not 24/7')
 def test_sports_only_from_the_sports_group(self):self.assertEqual([c['name'] for c in lp.sports(self.ch)],['Match Day'])
 def test_no_sports_gives_an_empty_list_so_the_row_is_hidden(self):self.assertEqual(lp.sports([c for c in self.ch if c['group']!='Sports']),[])
 def test_groups_leave_sports_out_fold_small_ones_and_keep_other_last(self):
  g=lp.groups(self.ch);self.assertEqual([n for n,_ in g],['News','Other']);self.assertEqual(len(g[1][1]),2)
 def test_empty_or_garbage_playlist(self):self.assertEqual(lp.parse_m3u(''),[]);self.assertEqual(lp.parse_m3u('hello\nworld'),[]);self.assertEqual(lp.groups([]),[])

class Guide(unittest.TestCase):
 NOW=lp._stamp('20261204200000 +0000')
 def test_now_and_next_only_for_wanted_channels(self):
  data=xml(prog('a.us@SD','20261204190000 +0000','20261204210000 +0000','Premier Night'),prog('a.us@SD','20261204210000 +0000','20261204230000 +0000','Late Show'),
           prog('a.us@SD','20261204230000 +0000','20261205010000 +0000','Later'),prog('z','20261204190000 +0000','20261204210000 +0000','Other channel'),prog('a.us@SD','20261204170000 +0000','20261204190000 +0000','Over'))
  got=lp.now_next(data,['a.us@SD'],self.NOW)
  self.assertEqual(list(got),['a.us@SD']);self.assertEqual(got['a.us@SD']['now']['title'],'Premier Night');self.assertEqual(got['a.us@SD']['next']['title'],'Late Show')
 def test_gzip_and_time_zones(self):
  data=gzip.compress(xml(prog('a.us@SD','20261204210000 +0100','20261204230000 +0100','Local')))
  self.assertEqual(lp.now_next(data,['a.us@SD'],self.NOW)['a.us@SD']['now']['title'],'Local')
 def test_nothing_on_now_still_gives_next(self):
  got=lp.now_next(xml(prog('a.us@SD','20261204210000 +0000','20261204220000 +0000','Soon')),['a.us@SD'],self.NOW)['a.us@SD'];self.assertIsNone(got['now']);self.assertEqual(got['next']['title'],'Soon')
 def test_unreadable_times_are_skipped(self):self.assertEqual(lp.now_next(xml(prog('a.us@SD','soon','later','X')),['a.us@SD'],self.NOW),{})

class Hints(unittest.TestCase):
 def show(self,**k):return dict({'title':'X','date':'','category':[],'episode':''},**k)
 def test_episode_numbers_make_a_series_hint(self):
  self.assertEqual(lp.match_hint(self.show(title='Harbor Lights',episode='1.4.')),('tv','Harbor Lights','',2,5));self.assertEqual(lp.match_hint(self.show(title='Flatmates',episode='S4E11'))[3:],(4,11))
 def test_first_episode_with_a_year_is_tried_as_a_film_first(self):self.assertEqual(lp.match_hint(self.show(title='Murder on the Orient Express',date='1974',episode='0.0.'))[0],'either');self.assertEqual(lp.match_hint(self.show(title='Pilot Show',episode='0.0.'))[0],'tv')
 def test_movie_category_or_year_in_title(self):
  self.assertEqual(lp.match_hint(self.show(title='The Long Road (2019)',category=['Movie'])),('movie','The Long Road','2019',None,None));self.assertEqual(lp.match_hint(self.show(title='Old Film',date='1954',category=['Film']))[2],'1954')
 def test_news_and_sports_get_no_hint(self):self.assertIsNone(lp.match_hint(self.show(title='Evening Bulletin',category=['News'])));self.assertIsNone(lp.match_hint(None))

class Tmdb(unittest.TestCase):
 FILM=[{'title':'The Long Road','year':2019,'rating':7.24,'plot':'A courier.','art':{'poster':'p.jpg'},'genre':['Drama'],'runtime':6720}]
 def test_a_film_matches_on_title_and_year(self):
  r=tm.lookup(('movie','The Long Road','2019',None,None),lambda d:self.FILM)
  self.assertEqual((r['kind'],r['rating'],r['poster']),('movie',7.2,'p.jpg'));self.assertEqual(tm.line(r,None),'2019 · ★ 7.2');self.assertEqual(tm.meta(r,None),'2019 · ★ 7.2 · 1 h 52 min · Drama')
 def test_a_wrong_year_or_title_is_no_match(self):
  self.assertIsNone(tm.lookup(('movie','The Long Road','1999',None,None),lambda d:self.FILM));self.assertIsNone(tm.lookup(('movie','Long Road 2','2019',None,None),lambda d:self.FILM))
 def test_either_tries_film_then_series(self):
  asked=[];ser=[{'title':'Flatmates','year':2015,'rating':7.6}]
  def rpc(d):asked.append('movie' if 'tmdb_type=movie' in d else 'tv');return [] if 'tmdb_type=movie' in d else ser
  r=tm.lookup(('either','Flatmates','2015',1,1),rpc);self.assertEqual((asked,r['kind']),(['movie','tv'],'tv'));self.assertEqual(tm.line(r,('either','Flatmates','2015',1,1)),'S1 E1 · ★ 7.6')
 def test_episode_line_uses_season_and_episode(self):
  r={'kind':'tv','rating':8.1,'year':'2020'};self.assertEqual(tm.line(r,('tv','X','',2,5)),'S2 E5 · ★ 8.1')
 def test_answers_are_cached_so_a_title_is_asked_once(self):
  import tempfile;d=tempfile.mkdtemp();calls=[]
  def rpc(u):calls.append(u);return self.FILM
  h=('movie','The Long Road','2019',None,None);self.assertEqual(tm.fill(d,[h,h],rpc),1);self.assertEqual(tm.fill(d,[h],rpc),0);self.assertEqual(len(calls),1)
  self.assertTrue(tm.cached(tm.load(d),h)[0])
 def test_a_failing_service_gives_no_details_not_an_error(self):
  def boom(u):raise OSError('x')
  self.assertIsNone(tm.lookup(('movie','X','2019',None,None),boom))

class WatchLiveClosesThePage(unittest.TestCase):
 """Owner log ed915187: the Live page is a modal window; left open it sat over the video (weird, in landscape) and back did not stop playback. Since 2026-12-31 a phone's page
 stays until the picture is there, and closes then (its behaviour: test_live_back.PhoneOpening)."""
 SRC=(shared_files.BOOT/'live.py').read_text()
 def test_watch_live_closes_the_page_then_watches_for_the_start(self):
  s=self.SRC
  self.assertIn("self.started = play(card, profile, xbmc, xbmcgui, notify, None, ring=getattr(self, 'ring', None))\n            self.finish()",s)
  self.assertIn("            if xbmc.Player().isPlayingVideo():\n                live_opening_ring.close(ring, xbmc)",s)                    # a phone: at the first picture
  self.assertIn("self.watch_now(card)",s)                          # a tap plays at once (2026-12-10); holding a channel opens its menu instead
  self.assertIn("Dialog.Close(all,true)",s)
  self.assertIn("watch(started, profile, xbmc, notify",s)                  # Windows adds ring= and reopen= (the opening card)
  self.assertNotIn("threading.Thread(target=watch",s)
 def test_a_slow_channel_gets_time_to_open(self):
  import re;self.assertGreaterEqual(int(re.search(r'WAIT_PLAY = \d+ if os.name == .nt. else (\d+)',self.SRC).group(1)),30)        # the phone's wait: Windows has its own, shorter one on the same line (WAIT_PLAY = 16 if os.name == 'nt' else 30)

class GuideInOneGo(unittest.TestCase):
 """2026-12-29, desktop rig: five guides of 95 MB were built whole for 58 channels and held every other page up. The quick way gives the same answer."""
 def guide(self,extra=b'',head=b'<?xml version="1.0" encoding="UTF-8"?>'):
  import time
  stamp=lambda t:time.strftime('%Y%m%d%H%M%S +0000',time.gmtime(t)).encode();self.now=1800000000;out=[]
  for c in (b'a.us',b'b&amp;c.us',b'other'):
   for k in range(-3,12):out.append(b'<programme start="%s" stop="%s" channel="%s"><title>T%d \xc3\xa9</title><desc>x</desc></programme>\n'%(stamp(self.now+k*3600),stamp(self.now+k*3600+3600),c,k+3))
  return head+b'<tv><channel id="a.us"/>'+b''.join(out)+extra+b'</tv>'
 def test_same_answer_however_the_pieces_are_cut(self):
  import io
  data=self.guide(b'<programme channel="a.us" start="1" stop="2"/>');want={'a.us','b&c.us'};old=lp._every(io.BytesIO(data),want,self.now,8*3600);self.assertEqual(set(old),want)
  for size in (7,64,1000,1<<20):self.assertEqual(lp._quick(io.BytesIO(data),want,self.now,8*3600,size),old)
  self.assertEqual(lp.upcoming(gzip.compress(data),want,self.now)['b&c.us'][0]['title'],'T3 \u00e9')
 def test_another_encoding_is_read_the_old_way(self):
  data=self.guide(head=b'<?xml version="1.0" encoding="UTF-8"?>').decode('utf-8').replace('UTF-8','ISO-8859-1').encode('latin-1')
  self.assertEqual(lp.upcoming(data,{'a.us'},self.now)['a.us'][0]['title'],'T3 \u00e9')
 def test_a_cut_off_guide_still_fails(self):
  with self.assertRaises(Exception):lp.upcoming(self.guide()[:900],{'a.us'},1800000000)

if __name__=='__main__':unittest.main()
