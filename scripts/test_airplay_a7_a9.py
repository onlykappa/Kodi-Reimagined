"""A7 to A9 of the AirPlay list (2026-12-28) had no test of their own. A7: the seek pictures wait while a send is on. A8: an honest log (bytes counted, the step card
cleared, "TV moving" only for real movement). A9: a link that needs headers keeps them on the phone's own reader. Pretend server, no TV and no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,textwrap,time,unittest
from pathlib import Path
import shared_files
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
BOOT=shared_files.BOOT
sys.path[:0]=[str(BOOT/'resources/lib'),str(ROOT/'scripts'),str(BOOT)]
import airplay,airplay_timeline,cast,remote_media,umbrella_recovery  # noqa: E402
from test_cast_lead import Case,LINK,MB,SIZE,Server,body  # noqa: E402

class Window:
 def __init__(self):self.values={}
 def getProperty(self,name):return self.values.get(name,'')
 def setProperty(self,name,value):self.values[name]=value
 def clearProperty(self,name):self.values.pop(name,None)

class SeekPictures(unittest.TestCase):
 """The lines of portrait.py's strip worker that hold the pictures back, run as they are written."""
 SRC=(BOOT/'resources/lib/portrait.py').read_text(encoding='utf-8')
 def worker(self,home,local,looks):
  start=self.SRC.index('     import airplay,time as _time\n');end=self.SRC.index('     def position():',start)
  code='def held(xbmc,home,local,player,mon):\n'+textwrap.indent(textwrap.dedent(self.SRC[start:end]),' ')+' return "opened"\n'
  space={};exec(code,space)
  class Player:
   def isPlayingVideo(self):return True
  class Monitor:
   def waitForAbort(self,seconds):
    looks.append(seconds)
    if len(looks)==3:home.values.clear()   # the send is over
    return False
  return space['held'](None,home,local,Player(),Monitor())
 def test_a_send_that_is_starting_or_playing_keeps_the_film_closed(self):
  for mark in (airplay.STARTING,airplay.BUSY):
   home=Window();home.setProperty(mark,'%.0f'%(time.time()-2));looks=[]
   self.assertEqual(self.worker(home,False,looks),'opened')
   self.assertEqual(looks,[5.0,5.0,5.0],mark)
 def test_no_send_and_a_downloaded_file_do_not_wait(self):
  looks=[];self.assertEqual(self.worker(Window(),False,looks),'opened')
  home=Window();home.setProperty(airplay.BUSY,'%.0f'%(time.time()-2))
  self.assertEqual(self.worker(home,True,looks),'opened');self.assertEqual(looks,[])
 def test_pictures_already_running_stop_reading_during_a_send(self):
  self.assertIn('healthy=lambda:local or not (caching() or sending()),',self.SRC)

class HonestLog(Case):
 def test_bytes_given_to_a_tv_are_counted(self):
  source=self.source(Server(delay=0))
  self.assertEqual(source.stats()['read_bytes'],0)
  got,_=self.read(source,32*MB,2*MB,patience=5)
  self.assertEqual(got,body(32*MB,2*MB))
  self.assertGreaterEqual(source.stats()['read_bytes'],2*MB)
 def test_the_step_card_is_cleared_once_it_plays(self):
  text=(BOOT/'cast.py').read_text(encoding='utf-8')
  playing=text[text.index(" if outcome=='playing':"):]
  self.assertLess(playing.index("for name in ('KodiIOS.AirPlay.Card','KodiIOS.AirPlay.Stage'):home.clearProperty(name)"),playing.index('return True'))
 def test_tv_moving_needs_the_tv_and_a_position_that_moved(self):
  def run(*players):
   airplay_timeline._events.clear();state={'active':True,'pressed':0,'network':{},'player':{},'source':{},'paused':{}};clock=[100.0];lines=[]
   timeline=airplay_timeline.Timeline(lambda:dict(state),lines.append,lambda:clock[0])
   for player in players:state['player']=dict({'generation':1,'rate':1.0,'external':1},**player);timeline.step();clock[0]+=1
   return 'TV moving' in timeline.milestones
  self.assertFalse(run({'position':257.0},{'position':257.0}),'a send that begins at 257 s has not moved yet')
  self.assertFalse(run({'position':0.0,'external':0},{'position':5.0,'external':0}),'playing on the phone is not the TV')
  self.assertTrue(run({'position':257.0},{'position':258.0}))

class HeadersKept(Case):
 PLAYING=LINK+'|Referer=https%3A%2F%2Fsite.example%2F&User-Agent=Kodi'
 def test_only_the_link_kodi_plays_gets_its_headers(self):
  self.assertEqual(cast.with_headers(LINK,self.PLAYING),self.PLAYING)
  self.assertEqual(cast.with_headers(LINK,LINK),LINK)
  self.assertEqual(cast.with_headers('https://other.example/a.mkv',self.PLAYING),'https://other.example/a.mkv')
 def test_the_phone_reader_sends_them_to_the_server(self):
  seen=[]
  server=Server(delay=0)
  def open_url(request,timeout):seen.append(dict(request.header_items()));return server(request,timeout)
  source=remote_media.Foreground(cast.with_headers(LINK,self.PLAYING),open_url=open_url);self.addCleanup(self.shut,source)
  source.blocks.sizes['media']=SIZE;source.answered_size=SIZE;source.for_tv(remote_media.CAST_AHEAD)
  self.read(source,0,MB,patience=5)
  self.assertTrue(seen)
  self.assertEqual(seen[0]['Referer'],'https://site.example/')
  self.assertEqual(seen[0]['User-agent'],'Kodi')
 def test_the_cache_is_asked_with_them_and_the_renewal_still_found(self):
  home=Window();home.setProperty(remote_media.PROPERTY,'http://127.0.0.1:1/x');asked=[]
  old=remote_media._call,umbrella_recovery.selected
  self.addCleanup(lambda:(setattr(remote_media,'_call',old[0]),setattr(umbrella_recovery,'selected',old[1])))
  remote_media._call=lambda endpoint,request,timeout=5:asked.append(request) or {'url':'http://127.0.0.1:2/s/media/a.mkv','id':'i'}
  umbrella_recovery.selected=lambda source,window:{'title':'t'} if source==LINK else None
  remote_media.acquire(self.PLAYING,home,True,remote_media.CAST_AHEAD)
  self.assertEqual(asked[0]['source'],self.PLAYING)
  self.assertEqual(asked[0]['renewal'],{'title':'t'})

if __name__=='__main__':unittest.main()
