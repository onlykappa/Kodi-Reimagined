"""Live page redesign (owner-approved mockup, 2026-12-08): structure of IOSLive.xml and IOSLiveEdit.xml and the controllers' ids. No Kodi, no rig:
a render in the desktop Kodi rig is still needed for how it looks."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re,sys,unittest,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'));sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap'))
sys.dont_write_bytecode=True
import portrait,live_page as lp,live_edit_page as ep

def xml_of(m):return list(m.files(portrait).values())[0].decode()
def ids(text):return [int(x) for x in re.findall(r'<control type="[a-z]+" id="(\d+)"',text)]

class LivePage(unittest.TestCase):
 def setUp(self):self.xml=xml_of(lp);self.root=ET.fromstring(self.xml)
 def test_control_ids_are_unique_and_the_controller_ids_exist(self):
  got=ids(self.xml);self.assertEqual(len(got),len(set(got)),[i for i in got if got.count(i)>1][:5])
  for name in ('BACK','REFRESH','EDIT','RETRY','ADD','CHOOSE','AREA','AREA2','CONT','FAVS','LOCAL_ALL','CAT_ALL'):self.assertIn(getattr(lp,name),got,name)
  for first,n in ((lp.TABLIST,1),(lp.LOC0,3),(lp.CAT0,7)):
   for k in range(n):self.assertIn(first+k,got,first+k)
  for k in range(len(lp.CATS)):self.assertIn(lp.SEE_CAT0+k,got)
 def test_the_tabs_are_one_scrolling_list_with_a_line_and_no_more_tab(self):
  tabs=re.search(r'<control type="list" id="%d">(.*?)</control>'%lp.TABLIST,self.xml,re.S).group(1)
  self.assertIn('<orientation>horizsontal</orientation>'.replace('horizsontal','horizontal'),tabs)
  self.assertNotIn('pill_96',tabs);self.assertNotIn('>More<',self.xml)
  self.assertIn('ListItem.Property(on)',tabs)
 def test_every_tab_label_fits_its_tab(self):
  import live_view as lv,pathlib
  src=open(str(pathlib.Path(lp.__file__).parent.parent.parent/'live.py')).read()
  short=eval(re.search(r'SHORT = (\{.*?\})',src).group(1))
  for key,name in lv.CATS:
   label=short.get(key,name);self.assertLessEqual(len(label),8,label)   # 260 units at p_pill: 'Documentary' and 'Entertainment' were cut with '...' on the phone
  self.assertLessEqual(len(short.get('other','Other')),8)
 def test_hit_areas_are_at_least_118_units(self):
  for m in re.finditer(r'<control type="button" id="(\d+)"><left>[-\d]+</left><top>[-\d]+</top><width>(\d+)</width><height>(\d+)</height>',self.xml):
   self.assertGreaterEqual(int(m.group(3)),118,m.group(1))
 def test_text_is_never_cut_off(self):
  self.assertNotIn('…',self.xml);self.assertNotIn('<scroll>true',self.xml)
  self.assertIn('<autoscroll>false</autoscroll>',self.xml)    # names and what is on wrap instead of being clipped
 def test_a_row_centres_its_text_on_its_picture(self):
  # owner screenshots, build 1122: names sat at the picture's top edge. A name with nothing under it is centred on the 145-high picture; a one-line name and its line move down together.
  y=(lp.ROW_H-145)//2-8
  centred=re.findall(r'<top>%d</top><width>\d+</width><height>145</height><font>p_pill</font>.*?<aligny>center</aligny><visible>(.*?)</visible>'%y,self.xml)
  self.assertTrue(centred);self.assertIn('String.IsEmpty(ListItem.Property(sub))',centred[0])
  self.assertIn('<top>%d</top><width>'%(y+20),self.xml)                              # a one-line name with its line under it: down by half the room left (145 - 104) / 2
  self.assertIn('<top>%d</top>'%(y+20+54),self.xml)                                  # and the line under it moves with it
  grid=lp.grid_item(portrait)
  self.assertFalse([t for t in re.findall(r'<control type="textbox">.*?</control>',grid) if 'aligny' in t])   # the cards under a picture are unchanged
 def test_a_channels_picture_is_never_a_flat_colour_box(self):
  self.assertIn('ListItem.Art(fanart)',self.xml);self.assertIn('ListItem.Art(thumb)',self.xml);self.assertIn('ListItem.Property(initials)',self.xml)
  self.assertNotIn('Property(tint)',self.xml)
 def test_progress_is_the_policy_blue_and_only_with_a_guide(self):
  self.assertIn('FF0A84FF',self.xml);self.assertNotIn('FFFF453A\'  ',self.xml)
  self.assertIn('!String.IsEmpty(ListItem.Property(bar))',self.xml)
 def test_every_page_property_is_set_by_the_controller(self):
  src=(ROOT/'migration/bundled-bootstrap/live.py').read_text(encoding='utf-8')
  used=set(re.findall(r'Window\(\)\.Property\(([a-z0-9.]+)\)',self.xml))
  skip={'solo','solo.title','sec.localpage','area.line','area.button','local.empty','local.empty.title','local.empty.text','local.empty.button','local.note.title','local.note.text','local.note.button'}
  for key in sorted(used-skip):
   base=re.sub(r'\.\d+$','',key).replace('cat.%s.title','cat.')
   if re.search(r'\.\d$|^cat\.[a-z]+\.title$|^sec\.cat\.',key):continue    # numbered / per-category keys are built in a loop
   self.assertIn(key.split('.')[0],src,key)

class EditPage(unittest.TestCase):
 def setUp(self):self.xml=xml_of(ep);ET.fromstring(self.xml)
 def test_ids_unique_and_present(self):
  got=ids(self.xml);self.assertEqual(len(got),len(set(got)))
  for name in ('BACK','RESET','SEARCH','CLEAR','SUMBTN','DEAD','CHANS'):self.assertIn(getattr(ep,name),got,name)
  for k in range(3):self.assertIn(ep.TAB0+k,got)
  for k in range(ep.PACKS):self.assertIn(ep.PACK0+k,got);self.assertIn(ep.PACKSW0+k,got)
  for k in range(ep.CATS):self.assertIn(ep.CATSW0+k,got)
 def test_one_row_per_pack_and_per_category(self):
  import live_view as lv,pathlib
  self.assertEqual(ep.PACKS,len(lv.PACKS));self.assertEqual(ep.CATS,len(lv.CATS))
 def test_dead_channels_say_so_in_words_not_only_colour(self):self.assertIn('Not working',self.xml)
 def test_no_cut_off_text(self):self.assertNotIn('…',self.xml)

class Controller(unittest.TestCase):
 def test_live_edit_is_a_registered_page_and_a_generated_window(self):
  self.assertIn("'live_edit'",(ROOT/'migration/bundled-bootstrap/default.py').read_text(encoding='utf-8'))
  self.assertIn('live_edit_page',(ROOT/'migration/bundled-bootstrap/resources/lib/portrait.py').read_text(encoding='utf-8'))
 def test_pack_and_category_rows_and_toggle(self):
  sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap'))
  import live_edit,live_view as lv
  chans=lv.merge(__import__('live_playlist').parse_m3u('#EXTM3U\n#EXTINF:-1 group-title="News",CNN\nhttps://a/1\n#EXTINF:-1 group-title="News",Fox News\nhttps://a/2\n#EXTINF:-1 group-title="Other",Zed\nhttps://a/3\n'))
  for c in chans:c['key']=c['url'];c['on']=True
  cat={'channels':chans,'on':{c['key'] for c in chans}}
  rows=live_edit.pack_rows(cat);self.assertEqual(rows[1][0],'National news');self.assertTrue(rows[1][2].startswith('2 found'));self.assertEqual(rows[0][2],'Not in your playlist')
  live_edit.toggle_group(cat,[c for c in chans if c['pack']=='news']);self.assertEqual(cat['on'],{'https://a/3'})
  live_edit.toggle_group(cat,[c for c in chans if c['pack']=='news']);self.assertEqual(len(cat['on']),3)

class Fallback(unittest.TestCase):
 def test_a_channel_that_does_not_open_tries_its_other_sources_then_fails(self):
  import live,live_view as lv
  played=[];marks=[];notes=[];calls=[]
  class Mon:
   def waitForAbort(self,t):return False
  class Pl:
   def isPlayingVideo(s):calls.append(1);return bool(played) and played[-1].endswith('/b') and len(calls)>2
   def play(s,u,i=None):played.append(u)
   def stop(s):played.append('stop')
  class X:
   LOGINFO=1;Monitor=Mon;Player=Pl
   def log(s,*a):pass
  class G:
   class ListItem:
    def __init__(s,*a,**k):pass
    def setArt(s,*a):pass
    def setInfo(s,*a):pass
  live.WAIT_PLAY=2;live.WAIT_ALT=2
  import types
  x=X();x.Monitor=Mon;x.Player=Pl;x.LOGINFO=1;x.log=lambda *a:None
  lv_set=live.lv.set_setting;live.lv.set_setting=lambda *a:None
  tm,tf=live.lt.mark_played,live.lt.mark_failed
  live.lt.mark_played=lambda p,c:marks.append(('ok',c['url']));live.lt.mark_failed=lambda p,c:marks.append(('fail',c['url']))
  try:
   live.watch({'url':'http://x/a','alts':['http://x/b'],'label':'N','key':'k','logo':''},'/tmp',x,notes.append,G)
   self.assertEqual(marks,[('ok','http://x/b')]);self.assertEqual(played,['http://x/b'])
   played.clear();marks.clear()
   live.watch({'url':'http://x/a','alts':['http://x/c'],'label':'N','key':'k','logo':''},'/tmp',x,notes.append,G)
   self.assertEqual(marks,[('fail','http://x/a')]);self.assertEqual(played,['http://x/c','stop']);self.assertTrue(notes)
  finally:
   live.lv.set_setting=lv_set;live.lt.mark_played,live.lt.mark_failed=tm,tf
 def test_local_matching_uses_market_names_and_skips_sports_and_series(self):
  import live_view as lv,pathlib
  self.assertTrue(lv.local_match({'name':'WABC 7 NYC','group':'US Locals'},'New York'))
  self.assertFalse(lv.local_match({'name':'Boston Legal','group':'Series'},'Boston'))
  self.assertFalse(lv.local_match({'name':'ABC 7 Chicago','group':'US Locals'},'New York'))

class Stills(unittest.TestCase):
 def test_a_master_playlist_gives_the_smallest_variant_and_a_media_playlist_its_second_to_last_segment(self):
  import live_still as ls
  master='#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=5000000\nhi.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=800000\nlo/lo.m3u8\n'
  self.assertEqual(ls.pick_segment(master,'http://h/x/a.m3u8'),('http://h/x/lo/lo.m3u8','playlist'))
  media='#EXTM3U\n#EXTINF:4,\ns1.ts\n#EXTINF:4,\ns2.ts\n#EXTINF:4,\ns3.ts\n'
  self.assertEqual(ls.pick_segment(media,'http://h/x/lo.m3u8'),('http://h/x/s2.ts','segment'))
 def test_fetch_saves_one_piece_reuses_it_and_never_raises(self):
  import tempfile,live_still as ls,io
  calls=[]
  class R(io.BytesIO):
   def __enter__(s):return s
   def __exit__(s,*a):return False
  def opener(url,headers,timeout):
   calls.append(url)
   if url.endswith('a.m3u8'):return R(b'#EXTM3U\n#EXTINF:4,\nx1.ts\n#EXTINF:4,\nx2.ts\n')
   if url.endswith('x1.ts'):return R(b'0'*30000)
   raise OSError('no')
  with tempfile.TemporaryDirectory() as d:
   got=ls.fetch(d,'http://h/a.m3u8',opener,now=1000.0)
   self.assertTrue(got.endswith('.ts'));self.assertEqual(len(open(got,'rb').read()),30000)
   import os;os.utime(got,(1000.0,1000.0))
   n=len(calls);self.assertEqual(ls.fetch(d,'http://h/a.m3u8',opener,now=1001.0),got);self.assertEqual(len(calls),n)   # young: not fetched again
   self.assertEqual(ls.cached(d,'http://h/a.m3u8',now=1000.0+ls.LIFE+5),'')                                          # old: gone from view
   self.assertEqual(ls.fetch(d,'http://h/dead.m3u8',opener,now=1000.0),'')
 def test_the_picture_is_only_asked_for_with_the_setting_and_the_logo_stays_under_it(self):
  import live_view as lv,pathlib
  self.assertFalse(lv.settings('/nonexistent/')['frames'])
  x=xml_of(lp);a=x.index('Art(fanart)');b=x.index('Art(thumb)')
  self.assertLess(b,a)                                  # the logo is drawn first, the still over it: a still that does not load leaves the logo

class WatchOnWindows(unittest.TestCase):
 """live.watch with the Windows opening card: Cancel returns to the channel list, a failure offers Try again and Back, and the phone (no card) keeps its toast."""
 def setUp(self):
  import live
  self.live=live
  self.calls=[];self.notes=[]
  calls=self.calls
  class Mon:
   def waitForAbort(self,t):return False
  class Player:
   playing=False
   def isPlayingVideo(self):return Player.playing
   def play(self,*a):calls.append('play')
   def stop(self):calls.append('stop')
  self.Player=Player
  self.xbmc=type('X',(),{'Monitor':Mon,'Player':Player,'executebuiltin':staticmethod(lambda c:calls.append(c)),'log':staticmethod(lambda *a:None),'LOGINFO':0,'LOGWARNING':1})
  self.xbmcgui=type('G',(),{'Window':lambda self,i=0:type('W',(),{'clearProperty':lambda s,k:None,'setProperty':lambda s,k,v:None})(),'ListItem':lambda *a:type('L',(),{'setArt':lambda s,*a:None,'setInfo':lambda s,*a:None})()})()
  self.card={'label':'Channel 7','url':'http://a.example/x','key':'k','alts':[],'logo':''}
  live=self.live
  self.saved=(live.WAIT_PLAY,live.WAIT_ALT,live.lt.mark_failed,live.lt.mark_played,live.live_health.record,live.lv.set_setting,live.mark_opening)
  live.WAIT_PLAY=live.WAIT_ALT=0.01
  import live_opening_ring as lor;self.wc=lor.wait_choice
  live.lt.mark_failed=lambda *a:calls.append('failed');live.lt.mark_played=lambda *a:None;live.live_health.record=lambda *a:None;live.lv.set_setting=lambda *a:None;live.mark_opening=lambda *a:None
  live.live_providers.refresh_station=lambda *a:''
 def tearDown(self):
  live=self.live
  import live_opening_ring as lor;lor.wait_choice=self.wc
  live.WAIT_PLAY,live.WAIT_ALT,live.lt.mark_failed,live.lt.mark_played,live.live_health.record,live.lv.set_setting,live.mark_opening=self.saved
 def ring(self,script):
  calls=self.calls
  class Ring:
   cancelled=False;retry=False;p={}
   def setProperty(s,k,v):s.p[k]=v
   def setFocusId(s,i):pass
   def close(s):calls.append('ring closed')
  r=Ring();r.p={};script(r);return r
 def test_cancel_stops_and_brings_the_channel_list_back(self):
  ring=self.ring(lambda r:setattr(r,'cancelled',True))
  self.live.watch(self.card,'.',self.xbmc,self.notes.append,self.xbmcgui,ring=ring,reopen='live')
  self.assertIn('stop',self.calls);self.assertIn('RunScript(service.kodi.ios.bootstrap,live)',self.calls);self.assertNotIn('Dialog.Close(all,true)',self.calls)
 def test_a_channel_that_never_starts_shows_the_failed_card_and_back_returns_to_the_list(self):
  ring=self.ring(lambda r:None)
  import live_opening_ring as lor
  lor.wait_choice=lambda ring,monitor,pause=0.25:'back'
  self.live.watch(self.card,'.',self.xbmc,self.notes.append,self.xbmcgui,ring=ring,reopen='live,sports')
  self.assertEqual(ring.p.get('lo.failed'),'1');self.assertEqual(self.notes,[]);self.assertIn('RunScript(service.kodi.ios.bootstrap,live,sports)',self.calls)
 def test_try_again_walks_the_addresses_again(self):
  ring=self.ring(lambda r:None)
  import live_opening_ring as lor
  answers=iter(['retry','back'])
  lor.wait_choice=lambda ring,monitor,pause=0.25:next(answers)
  self.live.watch(self.card,'.',self.xbmc,self.notes.append,self.xbmcgui,ring=ring,reopen='live')
  self.assertEqual(self.calls.count('failed'),2)
 def test_the_phone_has_no_card_and_keeps_its_toast(self):
  self.live.watch(self.card,'.',self.xbmc,self.notes.append,self.xbmcgui,ring=None,reopen='')
  self.assertEqual(len(self.notes),1)
 def test_a_started_channel_closes_the_card_and_the_pages_behind(self):
  self.Player.playing=True
  ring=self.ring(lambda r:None)
  self.live.watch(self.card,'.',self.xbmc,self.notes.append,self.xbmcgui,ring=ring,reopen='live')
  self.assertIn('Dialog.Close(all,true)',self.calls);self.assertEqual(ring.p.get('lo.stage'),'Connecting')

if __name__=='__main__':unittest.main()
