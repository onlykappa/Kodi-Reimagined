"""Video controls › Play on TV: send what's playing to a TV on the same Wi-Fi (Roku, smart TV, Chromecast,
Apple TV / AirPlay TV).

The picker is one AirPlay-style sheet over the video (1080i/IOSPlayOnTV.xml, written by pages.py): This iPhone,
then AirPlay (Choose a TV). It does not search for other TVs (SEARCH_OTHER_TVS): they are reached through AirPlay.
If that page cannot be loaded (an older skin copy), the previous progress box and list are used instead."""
import json,os,re,sys
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))
import airplay,cast,notices,diagnostics
from reimagined_words import t
def say(text):return getattr(__import__('reimagined_words'),'say',str)(text)   # a finished line in the chosen language

KINDS={'roku':'Roku','dlna':'Smart TV','chromecast':'Chromecast','airplay':'AirPlay'}
ICONS={'phone':'mobile-screen-button.png','roku':'tv.png','dlna':'tv.png','chromecast':'tv.png','airplay':'tv.png'}
ROWS=6          # pages.TV_ROWS
ROW_BASE=9600   # row n is button 9600+n
CLOSE=(9500,9099)
BACK=(9,10,92,110)
SEARCHING='Looking for more TVs on this Wi-Fi…'   # no longer shown: the sheet does not search (SEARCH_OTHER_TVS)
AIRPLAY_NOTE='AirPlay streams from this iPhone, so keep Kodi open.'
# Owner (2026-12-06): "airplay works no matter the device ... no need to do more for the airplay": the sheet no longer looks for Roku,
# Chromecast and smart TVs (those TVs are reached through AirPlay). The search code stays, switched off.
SEARCH_OTHER_TVS=False
NONE_FOUND=('No other TV answered on this Wi-Fi. Check the TV is on the same network. On a Roku: Settings › System › '
            'Advanced system settings › Control by mobile apps › Network access: Default.')

def ordered(tvs,last):
 """The TV used last time first, the rest as found."""
 key=lambda t:t['kind']+'|'+t['host']
 return sorted(tvs,key=lambda t:0 if key(t)==last else 1)

def rows(tvs):
 """[{name, kind, icon, on}] for the sheet: This iPhone, then up to ROWS-1 TVs."""
 out=[{'name':'This iPhone','kind':'Playing here','icon':ICONS['phone'],'on':'true'}]
 for tv in tvs[:ROWS-1]:
  if tv['kind']=='airplay':   # owner (2026-12-06): "airplay is quite straightforward": no device names, a blue tile, a chevron
   out.append({'name':'AirPlay','kind':'Choose a TV','icon':ICONS['airplay'],'on':'','accent':'true'});continue
  out.append({'name':tv['name'],'kind':KINDS[tv['kind']],
              'icon':ICONS.get(tv['kind'],'tv.png'),'on':''})
 return out

def properties(tvs,searching,subtitle,note):
 props={'subtitle':subtitle,'note':note,'searching':SEARCHING if searching else ('' if tvs else NONE_FOUND),
        'spin':'true' if searching else ''}
 shown=rows(tvs)
 # The sheet's height follows what it shows: one background per row count (pages.play_on_tv). There is no search row any more.
 props['count']=str(len(shown))
 for n in range(1,ROWS+1):
  r=shown[n-1] if n<=len(shown) else {}
  for key in ('name','kind','icon','on','accent'):props['tv.%d.%s'%(n,key)]=r.get(key,'')
 return props

def run():
 import time,xbmc,xbmcgui,xbmcvfs
 home=xbmcgui.Window(10000)
 with cast.session_lock(xbmcvfs.translatePath('special://profile/')) as owned:
  if not owned:
   # ISSUE-345: the banner at the top already shows the progress and its Stop; a second press only leaves it there.
   xbmc.log('Kodi iOS Play on TV: already starting; second press ignored',xbmc.LOGINFO);return
  home.setProperty(cast.BUSY,str(time.time()))
  try:run_owned()
  finally:home.clearProperty(cast.BUSY)

def slow_on_airplay_ok(xbmc,dialog,playing):
 """ISSUE-256: True to go on. A 10-bit H.264 release (its name says 10-bit / Hi10 and no HEVC/AV1) asks first."""
 name=' %s '%re.sub(r'[^A-Za-z0-9]+',' ',str(playing or '')+' '+(xbmc.getInfoLabel('VideoPlayer.Title') if hasattr(xbmc,'getInfoLabel') else '')).upper()
 ten=' HI10P ' in name or ' HI10 ' in name or ' 10BIT ' in name or ' 10 BIT ' in name
 if not ten or any(w in name for w in (' HEVC ',' X265 ',' H265 ',' AV1 ')):return True
 return dialog.yesno(t('Slow on AirPlay'),t('This version is 10-bit, so the phone converts it while it plays: it takes longer to '
                     'start and the TV may pause now and then. A version without "10-BIT · SLOW ON AIRPLAY" in the version '
                     'list plays on the TV as it is.'),nolabel=t('Cancel'),yeslabel=t('Play Anyway'))


def run_owned():
 import threading,time,xbmc,xbmcaddon,xbmcgui,xbmcvfs
 xbmc.log('Kodi iOS Play on TV: opened',xbmc.LOGINFO)
 try:
  import airplay_timeline;xbmcgui.Window(10000).setProperty('KodiIOS.AirPlay.Pressed','%.0f'%time.time());airplay_timeline.event('Play on TV pressed: the TV list opened')   # the press starts the timeline (airplay_timeline.py)
 except Exception:pass
 dialog=xbmcgui.Dialog();addon=xbmcaddon.Addon('service.kodi.ios.bootstrap');player=xbmc.Player()
 # ISSUE-255 (owner: a plain Stop while the TV starts, with no loading screen): Play on TV tapped again while a start is
 # under way stops it.
 home=xbmcgui.Window(10000)
 starting=home.getProperty(TV_STARTING)
 if starting and time.time()-float(starting.split('|',1)[0] or 0)<180:
  # ISSUE-345 (owner log a83e06c7: 13 presses while one start was under way): a press no longer stops a start; the
  # banner's Stop does.
  xbmc.log('Kodi iOS Play on TV: a start is under way; the banner shows it',xbmc.LOGINFO);return
 if not player.isPlayingVideo():dialog.ok(t('Play on TV'),t('Start a video first.'));return
 # ISSUE-280: an Umbrella MKV that Kodi reads through the service's cache is handed on as its real link (a TV cannot
 # reach 127.0.0.1); the cache is shared, not opened again.
 import remote_media
 playing=remote_media.original(player.getPlayingFile(),home)
 # ISSUE-256 (owner: ask before a version that is slow on AirPlay): 10-bit H.264 is converted on the phone, slowly.
 if not slow_on_airplay_ok(xbmc,dialog,playing):return
 phone=cast.phone_address()
 url,needs_phone=cast.stream_url(playing,phone)
 if not url:dialog.ok(t('Play on TV'),t('This video is not a web stream, so a TV cannot open it by itself.'));return
 title=xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or xbmc.getInfoLabel('VideoPlayer.Title')
 # Owner log bf405ebe (a start at 848 s took 38 s of cold reads): a Drive file starts filling at the place Kodi is the moment the button is tapped, not when the
 # start sequence gets to the cushion wait seconds later (cast_cache.warm; no effect for any other source).
 try:
  import cast_cache,json,urllib.request
  def warm_json(link):
   with urllib.request.urlopen(link,timeout=4) as answer:return json.loads(answer.read().decode('utf-8','replace'))
  cast_cache.warm(playing,float(player.getTime()),float(player.getTotalTime()),warm_json,lambda text:xbmc.log(text,xbmc.LOGINFO))
 except Exception:pass
 library=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'))
 # Roadmap 1G.8: a download that preparation has not finished is offered Prepare first instead of a live conversion.
 try:
  import cast_ready,prepare_downloads
  profile=xbmcvfs.translatePath('special://profile/');ident=cast_ready.item_id(playing)
  if ident and cast_ready.not_ready(prepare_downloads.library_view(prepare_downloads.load(profile)),ident):
   # Owner: "it should say prepare first": no live conversion is offered; it is prepared first, then plays as it is.
   prepare_downloads.request(profile,'now',ident)
   xbmc.log('Kodi iOS Play on TV: not prepared yet; prepared first (front of the queue)',xbmc.LOGINFO)
   dialog.ok(t(cast_ready.MESSAGE[0]),t(cast_ready.MESSAGE[1]))
   return
 except Exception as error:xbmc.log('Kodi iOS Play on TV: preparation check skipped (%s)'%type(error).__name__,xbmc.LOGWARNING)
 extra=[]
 note=AIRPLAY_NOTE
 if library:
  # ISSUE-079: Apple's player opens MP4/MOV/HLS only; ISSUE-083: KodiAirPlay r5 converts MKV/AVI/WebM/TS on the
  # phone; the rest go to Screen Mirroring (Kodi keeps playing).
  try:converting=airplay.converts(airplay.load(library))
  except OSError:converting=False
  direct=cast.apple_playable(url,playing)
  apple=direct or cast.apple_playable(url,playing,converts=converting)
  extra=[{'kind':'airplay','host':'','name':'Apple TV / AirPlay TV'+('' if apple else '  (Screen Mirroring)')}]
  note=AIRPLAY_NOTE   # owner (2026-12-06): one short line in every case
 if DIRECT_AIRPLAY and extra:
  tv=extra[0]
  addon.setSettingString('last_tv',tv['kind']+'|'+tv['host'])
  send(xbmc,dialog,player,library,tv,url,title,needs_phone,playing)
  return
 last=addon.getSettingString('last_tv')
 found={};done=threading.Event()
 diagnostics.attach(os.path.dirname(os.path.abspath(__file__)),xbmcvfs.translatePath('special://profile/'))
 def search():
  try:found['tvs']=cast.find_tvs(phone,cast.http_get)
  except Exception as error:diagnostics.log_exception(xbmc,'tv_discovery',error)
  finally:done.set()
 if SEARCH_OTHER_TVS:threading.Thread(target=search,daemon=True).start()
 else:done.set()
 tv=pick_sheet(xbmc,xbmcgui,os.path.dirname(os.path.abspath(__file__)),title,note,extra,found,done,last)
 if tv=='fallback':tv=pick_dialogs(xbmc,xbmcgui,dialog,extra,found,done,last)
 if not tv:return
 addon.setSettingString('last_tv',tv['kind']+'|'+tv['host'])
 send(xbmc,dialog,player,library,tv,url,title,needs_phone,playing)

def pick_sheet(xbmc,xbmcgui,home,title,note,extra,found,done,last):
 """The TV picked in the sheet, None when closed (or This iPhone), 'fallback' when the sheet cannot load."""
 import threading
 chosen={}
 class Sheet(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.tvs=[];self.stop=threading.Event();self.show(searching=not done.is_set())
   threading.Thread(target=self.wait_search,daemon=True).start()
  def show(self,searching):
   self.tvs=ordered(extra+(found.get('tvs') or []),last)
   for key,value in properties(self.tvs,searching,title or 'What is playing',note).items():self.setProperty(key,value)
  def wait_search(self):
   while not done.wait(0.25):
    if self.stop.is_set():return
   if not self.stop.is_set():self.show(searching=False)
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def finish(self):
   self.stop.set();self.close()
  def onClick(self,control):
   if control in CLOSE or control==ROW_BASE+1:self.finish()
   elif ROW_BASE+1<control<=ROW_BASE+ROWS:
    n=control-ROW_BASE-2
    if n<len(self.tvs):chosen['tv']=self.tvs[n];self.finish()
 try:sheet=Sheet('IOSPlayOnTV.xml',home,'Default','1080i')
 except Exception as error:
  xbmc.log('Kodi iOS Play on TV: sheet unavailable (%s), using the list'%type(error).__name__,xbmc.LOGWARNING);return 'fallback'
 sheet.doModal();sheet.stop.set() if hasattr(sheet,'stop') else None
 del sheet
 return chosen.get('tv')

def pick_dialogs(xbmc,xbmcgui,dialog,extra,found,done,last):
 """The previous picker: a progress box while searching, then a list."""
 import time
 progress=xbmcgui.DialogProgress();progress.create('Play on TV','Looking for TVs on this Wi-Fi...')
 start=time.monotonic()
 try:
  while not done.is_set():
   if progress.iscanceled() or xbmc.Monitor().waitForAbort(0.2):return None
   progress.update(min(95,int((time.monotonic()-start)*12)))
 finally:progress.close()
 tvs=ordered((found.get('tvs') or [])+extra,last)
 if not tvs:dialog.ok(t('Play on TV'),t(NONE_FOUND.replace('No other TV','No TV')));return None
 pick=dialog.select('Play on which TV?',[t['name']+'  ·  '+KINDS[t['kind']] for t in tvs])
 return tvs[pick] if pick>=0 else None

TV_STARTING,TV_STOP='KodiIOS.TV.Starting','KodiIOS.TV.Stop'   # ISSUE-255: a start in progress, and the owner's Stop
QUIET_PROGRESS=True   # ISSUE-251: no "Play on TV" progress card; the system AirPlay list instead
# ISSUE-252 (owner: "remove Media Assistant and just have it open to AirPlay"): Play on TV goes straight to Apple's AirPlay
# list (Roku TVs are in it as AirPlay receivers); the in-app TV list, the Roku search and the switch of a Roku to Media
# Assistant are not used.
DIRECT_AIRPLAY=False   # owner (2026-11-14): keep Media Assistant until AirPlay is confirmed on the Rokus


_BANNER=[None]


def video_on_screen(xbmc):
 """True while Kodi shows the video full screen (landscape). Play on TV's card and banner are landscape (1080i)
 windows: shown over the upright app (the video closed meanwhile) they are drawn stretched (owner screenshot IMG_0156)."""
 try:return bool(xbmc.getCondVisibility('Window.IsVisible(fullscreenvideo)'))
 except Exception:return True


# Owner (2026-12-06, mockups round 2, option C): "i like C": no banner while a start is prepared; Apple's AirPlay list opens
# by itself and only a problem shows a card. The Banner class below stays, switched off, so it can come back.
SHOW_BANNER=False


class Banner:
 """ISSUE-345 (owner-approved mockup C): the slim banner at the top from the moment a TV is picked: the step, a thin
 bar and Stop (which sets TV_STOP, as Play on TV tapped again used to); "Playing on your TV" for two seconds at the end."""
 def __init__(self,xbmc,xbmcgui,tv=''):
  import airplay_flow
  self.xbmc,self.xbmcgui,self.flow,self.win,self.tv=xbmc,xbmcgui,airplay_flow,None,tv
  if not SHOW_BANNER:return   # nothing is drawn (and the 3 s wait for the video below is skipped); stage/progress/done/close are no-ops
  home=xbmcgui.Window(10000)
  def stop():
   home.setProperty(TV_STOP,'1');self.apply({'title':'Stopping…','sub':'','stop':''})
   xbmc.log('Kodi iOS Play on TV: Stop tapped on the banner',xbmc.LOGINFO)
  try:   # Library's Play on TV starts the video, then this: give the full-screen video a moment to come up
   for _ in range(6):
    if video_on_screen(xbmc) or not xbmc.Player().isPlayingVideo():break
    xbmc.sleep(500)
  except Exception:pass
  if not video_on_screen(xbmc):return   # no landscape video to sit on (see video_on_screen)
  try:
   Win=airplay_flow.make_banner(xbmc,xbmcgui,stop);here=os.path.dirname(os.path.abspath(__file__))
   try:self.win=Win(airplay_flow.BANNER,here,'Default','1080i')
   except RuntimeError:
    # Written after Kodi listed the skin (build 200's "XML File for Window is missing", as for the card): re-read once.
    import xbmcvfs
    xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'),'1080i')+'/')
    self.win=Win(airplay_flow.BANNER,here,'Default','1080i')
   self.win.props=airplay_flow.banner_view('opening',tv=tv);self.win.show()
  except Exception as error:
   self.win=None;xbmc.log('Kodi iOS Play on TV: banner unavailable (%s)'%type(error).__name__,getattr(xbmc,'LOGWARNING',2))
 def apply(self,props):
  if self.win is not None and not video_on_screen(self.xbmc):
   self.close();return   # the video was closed: a landscape banner over the upright app would be stretched
  if self.win is not None:
   try:self.win.apply(props)
   except Exception:pass
 def stage(self,stage,converting=False):
  try:self.xbmcgui.Window(10000).setProperty('KodiIOS.AirPlay.Stage',str(stage))
  except Exception:pass
  self.group,self.converting_now=stage,converting
  self.apply(self.flow.banner_view(stage,converting,tv=self.tv,phase=getattr(self,'lastphase','')))
 def progress(self,group,seconds,phase=''):
  """Called twice a second while the start runs: the bar follows the whole wait on one curve, and the first step names what the phone is doing."""
  import time
  now=time.monotonic()
  self.t0=getattr(self,'t0',None) or now
  window=self.xbmcgui.Window(10000) if hasattr(self,'xbmcgui') else None
  expected=self.flow.EXPECTED
  try:expected=float((window.getProperty('KodiIOS.TVStartSeconds') if window else '') or expected)
  except ValueError:pass
  pct=self.flow.progress_pct(now-self.t0,phase,group,getattr(self,'lastpct',0),expected)
  props={}
  if pct!=getattr(self,'lastpct',None):self.lastpct=pct;props['bar']=str(pct)
  if group=='opening' and phase!=getattr(self,'lastphase',''):
   self.lastphase=phase;props.update({k:v for k,v in self.flow.banner_view('opening',getattr(self,'converting_now',False),tv=self.tv,phase=phase).items() if k in ('title','sub')})
  if props:self.apply(props)
 def done(self,at=None):
  # Remember how long this start took (it tunes the next bar), then fill the bar before the "Playing on your TV" line replaces it.
  try:
   import time
   if getattr(self,'t0',None):
    home=self.xbmcgui.Window(10000);previous=float(home.getProperty('KodiIOS.TVStartSeconds') or self.flow.EXPECTED)
    home.setProperty('KodiIOS.TVStartSeconds',str(self.flow.next_expected(time.monotonic()-self.t0,previous)))
  except Exception:pass
  if self.win is None:return
  self.apply({'bar':'100'});self.xbmc.sleep(350)
  self.apply(self.flow.banner_done(at,tv=self.tv));self.xbmc.sleep(2000);self.close()
 def close(self):
  if self.win is not None:
   try:self.win.finish()
   except Exception:pass
   self.win=None


class ConnectCard(Banner):
 """ISSUE-747 (owner, mockup board 2): the connecting card, drawn only once a TV has been chosen in Apple's AirPlay list
 (group 'connecting'); never while the list is open. Same calls as Banner (stage/progress/done/close)."""
 def __init__(self,xbmc,xbmcgui,tv=''):
  self.xbmc,self.xbmcgui,self.win,self.tv=xbmc,xbmcgui,None,tv
  import airplay_flow;self.flow=airplay_flow;self.shown_at=None;self.phase='';self.read=None   # read: (bytes here, bytes wanted) while the phone reads ahead
 def _open(self):
  xbmc,xbmcgui,airplay_flow=self.xbmc,self.xbmcgui,self.flow
  if not video_on_screen(xbmc):return
  home=xbmcgui.Window(10000)
  def stop():
   home.setProperty(TV_STOP,'1');self.apply({'title':'Stopping…','sub':'','note':'','stop':'','dot1':'','dot2':'','dot3':''})
   xbmc.log('Kodi iOS Play on TV: Stop tapped on the connecting card',xbmc.LOGINFO)
  try:
   Win=airplay_flow.make_card(xbmc,xbmcgui,stop);here=os.path.dirname(os.path.abspath(__file__))
   try:self.win=Win(airplay_flow.CARD,here,'Default','1080i')
   except RuntimeError:
    import xbmcvfs
    xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'),'1080i')+'/')
    self.win=Win(airplay_flow.CARD,here,'Default','1080i')
   import time;self.shown_at=time.monotonic()
   self.win.props=airplay_flow.card_view(self.phase,tv=self.tv);self.win.show()
   xbmc.log('Kodi iOS Play on TV: connecting card shown (a TV was chosen)',xbmc.LOGINFO)
   try:__import__('airplay_timeline').event('connecting card shown (a TV was chosen)')
   except Exception:pass
  except Exception as error:
   self.win=None;xbmc.log('Kodi iOS Play on TV: connecting card unavailable (%s)'%type(error).__name__,getattr(xbmc,'LOGWARNING',2))
 # ISSUE-763 (owner, log 29dc0855): with a TV already chosen the native side goes opening -> connecting and never says waiting_tv, so a card that waited for
 # 'connecting' came up 18 s after the tap and half a second before the TV played. The card now opens OPEN_AFTER seconds into 'opening' and steps aside
 # only while Apple's list is open (waiting_tv); it comes back when a TV is chosen. The first 5 s of that log (link check, cushion) ran before any progress
 # tick, so the card also opens at the tap itself (stage 'opening').
 OPEN_AFTER=2.0
 def _side(self):
  if self.win is not None:self.close()
  self.shown_at=None
 def stage(self,stage,converting=False):
  try:self.xbmcgui.Window(10000).setProperty('KodiIOS.AirPlay.Stage',str(stage))
  except Exception:pass
  if stage=='waiting_tv':self._side()
  elif stage in ('opening','connecting') and self.win is None and self.shown_at is None:self._open()   # 'opening' is the tap: the 5 s before the first progress tick (link check, cushion) were blank too
 def progress(self,group,seconds,phase=''):
  self.phase=phase or self.phase
  if group=='waiting_tv':self._side();return
  if group=='connecting' and self.win is None and self.shown_at is None:self._open()
  elif group=='opening' and seconds>=self.OPEN_AFTER and self.win is None and self.shown_at is None:self._open()
  if self.win is None:return
  import time
  slow=time.monotonic()-self.shown_at>=self.flow.SLOW_AFTER
  view=self.flow.card_view(self.phase,tv=self.tv,slow=slow,elapsed=time.monotonic()-self.shown_at,read=self.read)
  try:self.xbmcgui.Window(10000).setProperty('KodiIOS.AirPlay.Card','%s · %s'%(view.get('sub',''),view.get('note','')))
  except Exception:pass
  self.apply({k:v for k,v in view.items() if k in ('sub','note','dot1','dot2','dot3') and view[k]!=getattr(self.win,'props',{}).get(k)})
 def reading(self,seconds,answer):
  """Once a second while the phone reads ahead, before the native side is asked: nothing moved the card then, and it stood at "0 s" (Sir, build 1410)."""
  if answer is not None:self.read=(int(answer.get('ahead') or 0),int(answer.get('need') or 0)) if answer.get('state')!='not used' else None
  self.progress('opening',seconds)
 def done(self,at=None):
  if self.win is None:return   # no TV was ever chosen here: nothing to turn green
  self.apply(self.flow.card_done(at,tv=self.tv));self.xbmc.sleep(2000);self.close()


class FlowUI:
 """Play on TV's card over the video (owner-approved boards, airplay_flow.py); Kodi's own progress box and alerts
 only if that window cannot load."""
 def __init__(self,xbmc,xbmcgui,dialog,title):
  import airplay_flow
  self.xbmc,self.xbmcgui,self.dialog,self.title,self.flow=xbmc,xbmcgui,dialog,title or '',airplay_flow
  self.win=None;self.box=None;self.skipped=()
  # What is playing, for the card: an episode says so, and the show's poster fills the tile.
  info=lambda label:(xbmc.getInfoLabel(label) or '') if hasattr(xbmc,'getInfoLabel') else ''
  self.kind='episode' if info('VideoPlayer.TVShowTitle') else 'movie'
  self.poster=info('Player.Art(tvshow.poster)') or info('Player.Art(poster)') or info('Player.Art(thumb)')
  season,episode=info('VideoPlayer.Season'),info('VideoPlayer.Episode')
  if self.kind=='episode' and season and episode and ' S%s'%season not in self.title:self.title='%s \u00b7 S%s E%s'%(self.title,season,episode)
  try:
   home=os.path.dirname(os.path.abspath(__file__))
   Flow=airplay_flow.make(xbmc,xbmcgui)
   try:self.win=Flow(airplay_flow.WINDOW,home,'Default','1080i')
   except RuntimeError:
    # Build 200 log: written at start-up after Kodi listed the skin, the card was "XML File for Window is missing"
    # (Kodi's directory cache, as for Transfers in build 173). Re-read the landscape folder and try once more.
    import xbmcvfs
    xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'),'1080i')+'/')
    self.win=Flow(airplay_flow.WINDOW,home,'Default','1080i')
  except Exception as error:
   self.win=None;xbmc.log('Kodi iOS Play on TV: card unavailable (%s), using Kodi\'s dialogs'%type(error).__name__,getattr(xbmc,'LOGWARNING',2))
 def show(self,stage,skipped=()):
  # ISSUE-251 (owner, build 393: "I would like this page removed everywhere and have it open straight to the AirPlay list
  # instead of the ugly loading screen"): the progress card is not shown; Apple's AirPlay list opens at once instead
  # (kodi_airplay_open, while the stream is made). Problems still show their card (ask).
  self.skipped=skipped
  if QUIET_PROGRESS:
   if _BANNER[0]:_BANNER[0].stage(stage)
   return
  if self.win is not None:
   self.win.apply(self.flow.stage_view(stage,self.title,skipped=skipped,kind=self.kind,poster=self.poster));self.win.show();self.win.apply({'bar':self.win.props.get('bar','0')})
  else:
   self.box=self.xbmcgui.DialogProgress();self.box.create('Play on TV',cast.AIRPLAY_WORDS[stage])
 def stage(self,stage):
  # Back to opening after the TV was reached: the native player restarted with the H.264 picture (r36).
  self.converting=getattr(self,'converting',False) or (stage=='opening' and getattr(self,'last','') in ('waiting_tv','connecting'))
  self.last=stage
  if QUIET_PROGRESS and _BANNER[0]:_BANNER[0].stage(stage,self.converting)
  if self.win is not None and not QUIET_PROGRESS:self.win.apply(self.flow.stage_view(stage,self.title,skipped=self.skipped,converting=self.converting,kind=self.kind,poster=self.poster))
  elif self.box:self.box.update(0,cast.AIRPLAY_WORDS.get(stage,''))
 def canceled(self):
  if QUIET_PROGRESS:   # ISSUE-255: no card; Play on TV tapped again while it starts is Stop
   try:return self.xbmcgui.Window(10000).getProperty(TV_STOP)=='1'
   except Exception:return False
  if self.win is not None:return self.win.canceled()
  return bool(self.box and self.box.iscanceled())
 def ask(self,props,monitor):
  """Show a problem and wait for its button: 'retry', 'pause_retry', 'settings', 'watch' or 'cancel'."""
  if _BANNER[0]:_BANNER[0].close();_BANNER[0]=None   # ISSUE-345: the problem card replaces the banner
  if not video_on_screen(self.xbmc):
   # ISSUE-348 (owner screenshot IMG_0156): the video was closed while Play on TV was starting; the landscape card
   # would be drawn stretched over the upright app. The portrait choice sheet asks instead.
   self.close()
   try:
    import choice_sheet
    spec,actions=self.flow.sheet_spec(props)
    pick=choice_sheet.choose(spec,xbmcgui=self.xbmcgui,xbmc=self.xbmc)
    return actions[pick] if 0<=pick<len(actions) else 'watch'
   except Exception as error:
    self.xbmc.log('Kodi iOS Play on TV: problem sheet unavailable (%s)'%type(error).__name__,getattr(self.xbmc,'LOGWARNING',2))
    self.dialog.ok(t('Play on TV'),say(props.get('plain')) or '%s. %s'%(t(props['title']),say(props.get('text',''))));return 'watch'
  if self.win is not None:
   self.win.chosen='';self.win.apply(props)
   if not self.shown():self.win.show()
   return self.win.choice(monitor)
  # Kodi's plain alert cannot show the checklist or the buttons: the whole advice in one sentence.
  self.close();self.dialog.ok(t('Play on TV'),say(props.get('plain')) or '%s. %s'%(t(props['title']),say(props.get('text',''))));return 'watch'
 def shown(self):
  try:return bool(self.xbmc.getCondVisibility('Window.IsActive(%d)'%self.win.getId()))
  except Exception:return False
 def close(self):
  if self.win is not None:
   try:self.win.finish()
   except Exception:pass
  if self.box:
   try:self.box.close()
   except Exception:pass
   self.box=None

def send_airplay(xbmc,dialog,player,library,url,title,playing):
 if QUIET_PROGRESS:
  import xbmcgui as _g
  if _BANNER[0]:_BANNER[0].close()   # a Roku that refused hands over to AirPlay: one banner, not two
  _BANNER[0]=ConnectCard(xbmc,_g)   # ISSUE-747: object made at once, drawn only after a TV is chosen (was ISSUE-345's Banner)
 lib=airplay.load(library);lease=None;source=None;retained=False
 import remote_media
 raw=cast.airplay_source(playing,url,airplay.converts(lib))
 # Owner log bf405ebe: the app's own links have no file ending, so this check said no, the converter read the link directly with no cache and no lead, and a
 # stalled read stopped the video for good. bare=True takes them; the cache keeps a lead of CAST_AHEAD blocks.
 if airplay.converts(lib) and remote_media.eligible(raw,True):
  import xbmcgui
  source,lease=remote_media.acquire(cast.with_headers(raw,playing),xbmcgui.Window(10000),True,remote_media.CAST_AHEAD)
  if not lease:source=raw   # the converter's own reader takes a bare link only
  diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','source_cache',enabled=bool(lease),warmed=bool(getattr(lease,'warmed',False)))
 import time as _time,xbmcgui as _gui
 _home=_gui.Window(10000)
 def _mark(key,value=None):
  try:_home.setProperty(key,value) if value else _home.clearProperty(key)
  except Exception:pass
 _mark(TV_STOP);_mark(TV_STARTING,'%f|%s'%(_time.time(),title or ''))
 try:
  retained=bool(_send_airplay(xbmc,dialog,player,library,url,title,playing,lib,source,lease))
  return retained
 finally:
  _mark(TV_STARTING);_mark(TV_STOP)
  if _BANNER[0]:_BANNER[0].close();_BANNER[0]=None
  # Native playback outlives this interpreter after the 45-second settle check. The service owns its cache.
  if lease:
   try:diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','source_link',**lease.status())
   except Exception:pass
   if not retained:lease.close()


_AIR=[None]   # the AirPlay send under way, for its one line in the log (send_log.py); a second try writes a line of its own
def _air(outcome,reason=''):
 if _AIR[0]:_AIR[0].end(outcome,reason)

def _send_airplay(xbmc,dialog,player,library,url,title,playing,lib=None,source_override=None,source_lease=None):
 before=_AIR[0];_AIR[0]=None
 try:
  import send_log
  try:live=player.getTotalTime()<=0
  except Exception:live=False
  line=send_log.Send(xbmc,'airplay',playing or url,live)
  line.fields['format']=line.fields['format'] or send_log.format_of('x.'+str(cast.format_name(url,playing)))
  _AIR[0]=line
 except Exception:pass
 going=False
 try:going=_send_airplay_now(xbmc,dialog,player,library,url,title,playing,lib,source_override,source_lease);return going
 finally:
  if not going:airplay.hold_over()   # the card, Stop or an error: the phone's player reads on at once
  _air('failed','error');_AIR[0]=before   # only when nothing was said on the way out

def _send_airplay_now(xbmc,dialog,player,library,url,title,playing,lib=None,source_override=None,source_lease=None):
 """ISSUE-079: Apple's player for MP4/HLS (Kodi waits paused and carries on if it cannot open the stream);
 ISSUE-083: KodiAirPlay r5 converts MKV/AVI/WebM/TS on the phone first. Screen Mirroring steps for the rest, with
 Kodi still playing."""
 lib=lib if lib is not None else airplay.load(library)
 converting=airplay.converts(lib)
 if not cast.apple_playable(url,playing,converts=converting):
  xbmc.log('Kodi iOS Play on TV: %s cannot go through Apple\'s player; Screen Mirroring steps shown'%cast.format_name(url,playing),xbmc.LOGINFO)
  import xbmcgui,airplay_flow
  ui=FlowUI(xbmc,xbmcgui,dialog,title);ui.ask(airplay_flow.problem_view('mirroring',title,cast.MIRRORING%cast.format_name(url,playing)),xbmc.Monitor());ui.close();return
 if not hasattr(lib,'kodi_airplay_state'):
  __import__('p2p_leave').first(xbmc) or player.stop();xbmc.sleep(500);lib.kodi_airplay_play(url.encode('utf-8'),(title or '').encode('utf-8'));_air('unknown');return
 if not xbmc.getCondVisibility('Player.Paused'):player.pause()
 airplay.hold()
 # Converting reads the video on the phone itself, so it uses the link Kodi plays (Drive's and Elementum's helpers
 # answer on 127.0.0.1 only: owner build-132 log, "Connection refused" on the Wi-Fi address).
 source=source_override or cast.airplay_source(playing,url,converting)
 # A live HLS stream on the phone's own loopback (the Loop add-on's proxy) is unreachable for the TV: give it a Wi-Fi relay.
 try:
  import lan_relay
  relayed=lan_relay.start(source,cast.phone_address())
  if relayed:xbmc.log('Kodi iOS Play on TV: the stream answers on this phone only; the TV gets a Wi-Fi relay',xbmc.LOGINFO);source=relayed
 except Exception as error:diagnostics.log_exception(xbmc,'airplay_relay',error)
 import urllib.parse
 diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','start',format=cast.format_name(playing,url),converts=converting,loopback=urllib.parse.urlsplit(source.split('|',1)[0]).hostname in ('127.0.0.1','localhost','::1'))
 # The subtitle Kodi shows goes along (Sir, 2026-12-30): drawn into the converted picture for a TV's own AirPlay, as WebVTT for an Apple TV.
 try:
  import time,xbmcvfs
  subs=airplay.send_subtitles(lib,xbmc,xbmcvfs,time.time())
  if _AIR[0]:_AIR[0].subtitle(subs)
  if subs is not None:xbmc.log('Kodi iOS Play on TV: subtitles for AirPlay: %s%s'%(subs['kind'],'' if subs['sent'] or subs['kind']=='off' else ', not sent (%s)'%subs['why']),xbmc.LOGINFO)
 except Exception as error:diagnostics.log_exception(xbmc,'airplay_subtitles',error)
 # The AirPlay check (Play on TV › Last time) starts a new record for this Play on TV.
 try:
  import library_tools,xbmcvfs
  profile=xbmcvfs.translatePath('special://profile/');library_tools.begin_airplay(profile,title)
 except Exception:profile=None
 import time,xbmcgui
 # Build 186 (owner: "airplay stops out of nowhere"): the copies, uploads and conversion step aside from now on.
 home=xbmcgui.Window(10000);airplay.mark_busy(home,time.time())
 airplay.remember_kodi(home,player)
 # Roadmap 1G.3: while AirPlay starts, the app's Drive proxy holds Kodi's own read-ahead so the converter has the line.
 airplay.mark_starting(home,time.time())
 # ISSUE-769 (owner, build 1349, log 4ffbc67a): Drive uploads and library preparation ran at 0.3-0.8 MB/s on the same link while the movie
 # was fetched (0.13-0.4 MB/s), so the TV starved ("No response for media file in 14.89 s"). Uploads and conversion now wait for the whole of
 # AirPlay and start again on their own 2 minutes after it ends (release_airplay). The owner's own Pause is never overwritten.
 if profile:
  try:
   import transfer_control
   for kind in transfer_control.KINDS:
    if not transfer_control.paused(profile,kind):transfer_control.set_paused(profile,kind,True,why='airplay')
  except Exception as error:diagnostics.log_exception(xbmc,'airplay_pause_background',error)
 # Owner-approved card (airplay_flow): the steps at once, with Cancel. A direct link has nothing to open first.
 ui=FlowUI(xbmc,xbmcgui,dialog,title)
 ui.show('opening' if converting else 'connecting',() if converting else ('opening','waiting_tv'))
 # Owner 2026-12-05 (log d4a26dc8): a link that cannot keep up (a 20 GB 4K film at 0.3-1 MB/s) played 30 seconds and failed. A short ranged read measures it first;
 # clearly too slow, the person is told now and chooses (cast_preflight).
 slow=None;leading=False
 if source_lease:   # A4: the reader that keeps ahead begins now, and measures the link itself (no second reader beside it)
  try:leading=source_lease.lead(float(player.getTime()),float(player.getTotalTime())).get('state')!='not used'
  except Exception:leading=False
 if not leading and converting and cast.format_name(source)!='M3U8':
  try:
   import cast_preflight
   try:duration=player.getTotalTime()
   except Exception:duration=0
   try:resume_at=player.getTime()
   except Exception:resume_at=0
   slow=cast_preflight.check(source,duration,position=resume_at,note=lambda text:(xbmc.log('Kodi iOS Play on TV: '+text,xbmc.LOGINFO),__import__('airplay_timeline').event(text)))
   if slow:
    _said='link check %.1f MB/s, the film needs %.1f MB/s%s'%(slow['rate']/1048576,slow['need']/1048576,' (too slow)' if slow['slow'] else '')
    xbmc.log('Kodi iOS Play on TV: '+_said,xbmc.LOGINFO);__import__('airplay_timeline').event(_said)
  except Exception as error:diagnostics.log_exception(xbmc,'airplay_preflight',error);slow=None
 if slow and slow['slow']:
  import airplay_flow
  action=ui.ask(airplay_flow.problem_view('too_slow',title,reason=cast_preflight.words(slow)),xbmc.Monitor())
  diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','choice',outcome='too_slow',action=action)
  if action=='go' and QUIET_PROGRESS:_BANNER[0]=ConnectCard(xbmc,xbmcgui)   # the question closed it: after "Cast anyway" nothing was shown
  if action!='go':
   _air('aborted','slow');ui.close();lib.kodi_airplay_close();airplay.clear_busy(home);airplay.clear_starting(home)
   if xbmc.getCondVisibility('Player.Paused'):player.pause()
   return
  ui.show('opening',())
 # Reset evidence before starting; the service may drain native log lines before this script sees them.
 try:__import__('airplay_timeline').event('start: the TV is asked to play (%s)'%('converted on the phone' if converting else 'direct'))
 except Exception:pass
 for key in (airplay.STARTED,airplay.LISTENING,airplay.TV_REQUEST):home.clearProperty(key)
 if converting and cast.format_name(source)!='M3U8':home.setProperty(airplay.STARTED,str(time.time()))
 started=[0.0];monitor=xbmc.Monitor();budget=airplay.startup_budget(lib);last_diagnostic=[-5.0]
 lines=[];endpoint=None;roku_copy={'host':None,'checked':set(),'shared_at':-1,'shared':[]}
 def network():
  nonlocal endpoint
  airplay.hold()   # also in the 45 s the film is watched after it has begun
  new=[airplay.log_text(line) for line in airplay.log_lines(lib)]
  lines.extend(new)
  for line in new:xbmc.log('Kodi iOS AirPlay: '+line,xbmc.LOGINFO)
  airplay.activity(new,home,time.time())
  if profile and new:
   try:library_tools.note_airplay(profile,new)
   except Exception as error:diagnostics.log_exception(xbmc,'airplay_record',error)
  net=airplay.network(lib,home) if converting else None
  if not DIRECT_AIRPLAY and hasattr(lib,'kodi_airplay_serve_copy') and not ui.canceled() and not monitor.abortRequested():
   # The service can drain native logs first. Reuse this session's retained evidence, at most once per second.
   if profile and started[0]-roku_copy['shared_at']>=1:
    roku_copy['shared_at']=started[0]
    try:roku_copy['shared']=library_tools.load_airplay(profile).get('lines') or []
    except Exception:pass
   peer=cast.roku_copy_peer(roku_copy['shared']+lines)
   if peer and peer not in roku_copy['checked']:
    roku_copy['checked'].add(peer)
    if cast.roku_copy_available(peer,cast.http_get):roku_copy['host']=peer
   if roku_copy['host']:net=dict(net or {},roku_copy=True)
  if started[0]-last_diagnostic[0]>=5:
   last_diagnostic[0]=started[0]
   source_stats={}
   if source_lease:
    try:source_stats=source_lease.status().get('stats') or {}
    except Exception:pass
   controls={}
   if profile:
    import transfer_control
    controls={kind:transfer_control.paused(profile,kind) for kind in transfer_control.KINDS}
   diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','startup_progress',
    elapsed_s=started[0],controller_budget_s=budget,background_paused=controls,source=source_stats,
    native={key:net[key] for key in ('phase','start_age_s','tv_requests','tv_video','tv_audio') if net and key in net})
  if net and net.get('host') and net.get('port') and endpoint!=(net['host'],net['port']):
   endpoint=(net['host'],net['port'])
   diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','endpoint',host=endpoint[0],port=endpoint[1])
  return net
 held=[0]
 def wait(seconds):
  started[0]+=seconds;airplay.mark_busy(home,time.time());airplay.hold()
  # Owner log bf405ebe: Kodi's own player was started again during the start (a tap on Play and a skip), so it read the same link as the converter. The
  # controls are off while the start runs (player_osd.LOCK); this is the belt to those braces for a remote or an outside action.
  try:
   if player.isPlayingVideo() and not xbmc.getCondVisibility('Player.Paused'):
    player.pause();held[0]+=1
    if held[0]<=3:xbmc.log('Kodi iOS Play on TV: the phone player was started during the start; paused again (%d)'%held[0],xbmc.LOGINFO)
  except Exception:pass
  return ui.canceled() or monitor.waitForAbort(seconds)
 def card(answer=None):
  if QUIET_PROGRESS and _BANNER[0]:
   try:_BANNER[0].reading(started[0],answer)
   except Exception:pass
 def waiting(seconds):
  over=wait(seconds);card();return over
 def card_again():
  if QUIET_PROGRESS:_BANNER[0]=ConnectCard(xbmc,xbmcgui)
 def stage(phase,words):
  ui.stage(phase)
  diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','phase',phase=phase)
 try:
  # ISSUE-251: Apple's AirPlay list at once, while the stream is made (the TV starts when it is ready). The framework opens the list again when the stream is ready only if no AirPlay
  # device was chosen. Owner logs 2026-12-24 (build 1379, a slow Drive film): the list opened only after the 20 s cushion wait below, the card said "connecting" with nothing to do, and
  # the person pressed Stop, which cancels. So the list opens here, before the wait: kodi_airplay_open only presents Apple's picker and needs no stream.
  going_on=home.getProperty('KodiIOS.AirPlayGoesOn');home.clearProperty('KodiIOS.AirPlayGoesOn')   # the next episode on the same TV: Apple's list only when no TV is chosen any more (the native part looks)
  if QUIET_PROGRESS and not going_on and hasattr(lib,'kodi_airplay_open'):lib.kodi_airplay_open()
  # owner log f93a3233 (build 657): the TV started after one segment and starved at 40 s. A Drive file is filled from where Kodi is and the start waits
  # (at most cast_cache.CUSHION_LIMIT seconds) until about 25 s of it are on the phone; any problem starts the TV at once, as before.
  try:
   import cast_cache,json,urllib.request
   def cushion_json(url):
    with urllib.request.urlopen(url,timeout=4) as answer:return json.loads(answer.read().decode('utf-8','replace'))
   try:position,duration=float(player.getTime()),float(player.getTotalTime())
   except Exception:position,duration=0.0,0.0
   cast_cache.SEEK.fetch=cast_cache.reseek_fetch(cushion_json);cast_cache.SEEK.log=lambda text:xbmc.log(text,xbmc.LOGINFO);cast_cache.SEEK.arm(source,duration)   # a TV seek starts the fill at the new place
   cast_cache.wait_for_cushion(source,position,duration,cushion_json,waiting,lambda text:xbmc.log(text,xbmc.LOGINFO),ui.canceled,lambda need:home.setProperty(cast_cache.CUSHION_PROPERTY,str(need)))
   measured={}
   if leading:cast_cache.wait_for_lead(lambda:source_lease.lead(position,duration),waiting,lambda text:xbmc.log(text,xbmc.LOGINFO),ui.canceled,measured,card)
   if QUIET_PROGRESS and _BANNER[0]:_BANNER[0].read=None
   if measured.get('slow'):
    import airplay_flow,cast_preflight
    action=ui.ask(airplay_flow.problem_view('too_slow',title,reason=cast_preflight.words(measured)),monitor)
    diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','choice',outcome='too_slow',action=action)
    if action=='go':card_again()
    if action!='go':
     _air('aborted','slow');ui.close();lib.kodi_airplay_close();airplay.clear_busy(home);airplay.clear_starting(home);airplay.settle(home)
     if xbmc.getCondVisibility('Player.Paused'):player.pause()
     return
    ui.show('opening',())
  except Exception as error:diagnostics.log_exception(xbmc,'airplay_cushion',error)
  # r39: the TV starts where Kodi is (the native side seeks once the stream is ready).
  if hasattr(lib,'kodi_airplay_start_at'):
   try:lib.kodi_airplay_start_at(float(player.getTime()))
   except Exception:lib.kodi_airplay_start_at(0.0)
  if hasattr(lib,'kodi_airplay_sdr_for_hdr'):   # setting airplay_sdr_copy_for_hdr (default on): an HDR10 film goes to every TV as an H.264 SDR picture; the native log says which copy was offered
   try:
    import xbmcaddon
    lib.kodi_airplay_sdr_for_hdr(1 if xbmcaddon.Addon('service.kodi.ios.bootstrap').getSettingBool('airplay_sdr_copy_for_hdr') else 0)
   except Exception:lib.kodi_airplay_sdr_for_hdr(1)
  airplay.remember_play(home,source,title)   # so a stalled cast can be started again from where the TV was (airplay_recover.py)
  play_began=started[0]
  lib.kodi_airplay_play(source.encode('utf-8'),(title or '').encode('utf-8'))
  def tick(group,seconds,phase):
   if QUIET_PROGRESS and _BANNER[0]:_BANNER[0].progress(group,seconds,phase)
  outcome=cast.airplay_outcome(lib.kodi_airplay_state,wait,60 if converting else 25,network=network,stage=stage,startup_limit=budget,tick=tick)
  why=airplay.message(lib)
  net=network()
  if profile and outcome=='failed':
   # The service can have consumed the player's failure line first.
   for line in library_tools.load_airplay(profile).get('lines') or []:
    if line not in lines:lines.append(line)
  if cast.lost_list(outcome,lines,started[0]-play_began) and not ui.canceled() and not monitor.abortRequested():
   xbmc.log('Kodi iOS Play on TV: the converter had no list of pieces; it is started once more',xbmc.LOGINFO)
   lib.kodi_airplay_play(source.encode('utf-8'),(title or '').encode('utf-8'))   # a new turn inside the framework: same place, same TV
   outcome=cast.airplay_outcome(lib.kodi_airplay_state,wait,60 if converting else 25,network=network,stage=stage,startup_limit=budget,tick=tick);why=airplay.message(lib);net=network()
  connecting=net and (net.get('phase') in ('connecting','playing') or (not net.get('phase') and net.get('listen_age_s',-1)>=0))
  if outcome=='failed' and connecting and net.get('expected') and not net.get('tv_requests') and cast.player_problem(lines)=='the TV could not connect to the phone':outcome='unreachable'
  if profile and net and net.get('tv_requests'):
   import work_state;work_state.need('airplay_network',False,profile)
 except Exception:
  # A logging/controller exception must not strand the native source or Kodi's paused video.
  lib.kodi_airplay_close();ui.close();airplay.clear_busy(home);airplay.clear_starting(home)
  if xbmc.getCondVisibility('Player.Paused'):player.pause()
  raise
 if ui.win is None:ui.close()   # Kodi's own progress box goes before its alert; the card stays for boards 5 and 6
 # r6: the stream's variant line (CODECS), the receiver's requests and Apple's player events so far; the service
 # keeps relaying the rest while it plays (airplay.relay).
 remaining=[airplay.log_text(line) for line in airplay.log_lines(lib)]
 lines.extend(remaining)
 for line in remaining:xbmc.log('Kodi iOS AirPlay: '+line,xbmc.LOGINFO)
 if profile:
  try:library_tools.note_airplay(profile,remaining)
  except Exception:pass
 diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','outcome',outcome=outcome,elapsed_s=round(started[0],2),reason=why)
 played=outcome=='playing'
 if outcome=='playing':
  if _AIR[0]:_AIR[0].playing()
  # Owner build-136 log: stopping Kodi's video here (7 ms after "playing") turned the app back to portrait under
  # Apple's player; the TV then hung up on the video and audio segments and AirPlay switched off 4 s later. Kodi's
  # video stays paused in landscape while AirPlay plays; closing Apple's player returns to it.
  airplay.clear_starting(home)
  for name in ('KodiIOS.AirPlay.Card','KodiIOS.AirPlay.Stage'):home.clearProperty(name)   # A8: the log went on saying "Step 1 of 3" while the film played
  if not xbmc.getCondVisibility('Player.Paused'):player.pause()
  if profile:
   import work_state;work_state.need('airplay_network',False,profile)
  ui.close()
  if _BANNER[0]:   # ISSUE-345: "Playing on your TV" for two seconds, then the banner goes
   try:at=float(player.getTime())
   except Exception:at=None
   _BANNER[0].done(at);_BANNER[0]=None
  notices.note('info','Playing with AirPlay',title or '')
  # r38 (owner's build-201 log): the TV connected, then stopped 13 s later because the phone could not read the movie
  # from Drive fast enough, and Apple's bare "AirPlay stopped" alert said nothing useful. Kodi keeps watching for a
  # while; the native side then leaves a stop to this card.
  settled=cast.airplay_settle(lib.kodi_airplay_state,lambda s:monitor.waitForAbort(s),network)
  if settled=='playing':_air('playing')
  if settled=='playing':return True
  outcome=settled;why=airplay.message(lib);ui=FlowUI(xbmc,xbmcgui,dialog,title)
  diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','outcome',outcome='stopped',reason=why)
 lib.kodi_airplay_close();airplay.clear_busy(home);airplay.clear_starting(home)
 airplay.settle(home)   # also the stage and the card: a failed or stopped cast leaves nothing that still reads as going on (build 1371 log)
 if outcome=='roku_copy' and (ui.canceled() or monitor.abortRequested()):outcome='aborted'
 if outcome=='roku_copy' and roku_copy['host'] and not ui.canceled() and not monitor.abortRequested():
  _air('failed','not_started');ui.close()
  if source_lease:source_lease.close()   # the Roku server acquires its own source lease
  diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'cast','roku_original_picture_fallback')
  tv={'kind':'roku','host':roku_copy['host'],'name':'Roku'}
  send(xbmc,dialog,player,library,tv,url,title,True,playing,preserve_picture=True,restore_on_failure=True)
  return False
 if outcome=='failed':
  # The waits for the movie are logged when its requests end, i.e. after the close above.
  for _ in range(4):
   if monitor.waitForAbort(0.5):break
   network()
  if cast.slow_source(lines):outcome='slow_source'
 if xbmc.getCondVisibility('Player.Paused'):player.pause()   # Kodi carries on (also after Cancel)
 if outcome=='aborted':_air('aborted')
 if outcome=='aborted':ui.close();return
 _air('failed','slow' if outcome=='slow_source' else 'stopped' if played else {'startup_timeout':'not_started','selection_timeout':'no_tv','unreachable':'no_answer'}.get(outcome,'error' if why else 'not_started'))
 # Owner-approved boards 5 and 6: what happened, and buttons that fix it, on the same card.
 import airplay_flow
 if outcome=='startup_timeout':
  busy=''
  if profile:
   try:import work_state;busy=airplay_flow.busy_words(work_state.load(profile))
   except Exception:busy=''
  props=airplay_flow.problem_view('startup_timeout',title,busy=busy)
  notices.note('problem',"AirPlay didn't start",props['text'])
 elif outcome=='slow_source':
  busy=''
  if profile:
   try:import work_state;busy=airplay_flow.busy_words(work_state.load(profile))
   except Exception:busy=''
  props=airplay_flow.problem_view('slow_source',title,busy=busy)
  props['plain']=props['text']
  notices.note('problem',props['title'],props['text'])
 elif outcome=='selection_timeout':props=airplay_flow.problem_view('selection_timeout',title)
 elif outcome=='unreachable':
  import work_state
  if profile:work_state.need('airplay_network',True,profile)
  props=airplay_flow.problem_view('unreachable',title,settings=hasattr(lib,'kodi_airplay_settings'))
  props['plain']=work_state.NEEDS_TEXT['airplay_network']['text']
  notices.note('problem',"Your TV couldn't reach this iPhone",work_state.NEEDS_TEXT['airplay_network']['text'])
 elif why:
  notices.note('problem',"AirPlay couldn't play this",why);props=failure_card(xbmc,home,airplay_flow,title,cast.CONVERT_FAILED%why,lines,net,outcome)
 elif converting:
  # The format was fine (this framework plays or converts it): Apple's player or the TV did not start.
  problem=cast.player_problem(lines) or 'the TV did not answer'
  notices.note('problem',"AirPlay didn't start",problem);props=failure_card(xbmc,home,airplay_flow,title,cast.NOT_STARTED%problem,lines,net,outcome)
 else:props=airplay_flow.problem_view('mirroring',title,cast.MIRRORING%cast.format_name(url,playing))
 action=ui.ask(props,monitor);ui.close()
 diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'airplay','choice',outcome=outcome,action=action)
 if action=='settings' and hasattr(lib,'kodi_airplay_settings'):lib.kodi_airplay_settings()
 elif action=='other_version':
  # The stream, not the connection, was the problem: the version chooser opens for the same title with this version marked, and it is not offered first again.
  try:
   import airplay_failed
   last=airplay_failed.last_played(home)
   if last:
    airplay_failed.remember_failed(home,last[0],last[1])
    xbmc.log("Kodi iOS AirPlay: card: %s did not play on the TV; the version chooser opens for this title"%last[1],xbmc.LOGINFO)
    # Build 1373 log: the chooser's sheet window does not exist in the landscape layout the video is in ("XML File for Window is missing"), so nothing opened and the same
    # version played again with no sign of life. The video stops first (the app returns to portrait), a notice says what is happening, then the chooser opens.
    try:
     xbmcgui_dialog=__import__('xbmcgui').Dialog()
     xbmcgui_dialog.notification('AirPlay',airplay_failed.FINDING,__import__('xbmcgui').NOTIFICATION_INFO,6000)
    except Exception:pass
    xbmc.executebuiltin('PlayerControl(Stop)')
    for _ in range(20):
     if not xbmc.Player().isPlayingVideo():break
     xbmc.sleep(150)
    xbmc.executebuiltin(airplay_failed.choose_source_action(last[0]))
  except Exception as error:diagnostics.log_exception(xbmc,'airplay_other_version',error)
 elif action in ('retry','pause_retry'):
  if action=='pause_retry' and profile:
   # Build 224: an AirPlay pause, lifted on its own two minutes after AirPlay ends (transfer_control.release_airplay);
   # before, it stayed until Resume in Library status and downloads stopped for days.
   import transfer_control
   for kind in transfer_control.KINDS:transfer_control.set_paused(profile,kind,True,why='airplay')
   notices.note('info','Uploads paused for AirPlay','They start again on their own when AirPlay is over.')
  return _send_airplay(xbmc,dialog,player,library,url,title,playing,lib,source_override,source_lease)

def failure_card(xbmc,home,airplay_flow,title,text,lines,net,outcome):
 """The 'AirPlay couldn't play this' card with the buttons its cause calls for (airplay_flow.failure_kind): a stream problem offers another version instead of the same stream again.
 One log line says which set was shown and why."""
 kind,why=airplay_flow.failure_kind(lines,net,outcome)
 other=False;known=''
 try:
  import airplay_failed
  last=airplay_failed.last_played(home)
  other=bool(last and airplay_failed.choose_source_action(last[0]));known='' if other else '; the title is not known, so no other version is offered'
 except Exception:pass
 props=airplay_flow.problem_view('failed',title,text,failure=kind,other=other)
 xbmc.log('Kodi iOS AirPlay: card: buttons %s / %s because the failure looks like %s (%s)%s'%(props['b1.label'],props['b2.label'] or '-',kind,why,known),xbmc.LOGINFO)
 return props

def tv_link(xbmc,library,url,playing,kind,safe=False,preserve_picture=False,start=0):
 """r40 (owner, build 203: "work on any tv thats connected to the same wifi"): the link a TV's own player opens. Kodi's
 link for Drive and Elementum answers on the phone only (127.0.0.1), so the phone's server serves the TV the same
 playlist the Apple TV gets (prepared movies as byte ranges, other files remuxed) on the Wi-Fi address. DLNA TVs get
 the prepared MP4 itself (few take HLS). Returns (link, served); served None: the server is unavailable, Kodi's link
 is kept."""
 if not library:return url,None
 source_lease=None
 try:
  import ctypes
  lib=airplay.load(library)
  if not hasattr(lib,'kodi_airplay_serve'):return url,None
  if preserve_picture and not hasattr(lib,'kodi_airplay_serve_copy'):return url,None
  try:lib.kodi_airplay_close()
  except Exception:pass
  # The TV's own player needs the same current choice as native AirPlay. Otherwise this path inherits
  # a previous AirPlay session's choice (or the initial automatic/off value), losing selected captions.
  try:
   import time,xbmcvfs
   subs=airplay.send_subtitles(lib,xbmc,xbmcvfs,time.time())
   if _SENT[0]:_SENT[0].subtitle(subs)
   if subs is not None:xbmc.log('Kodi iOS Play on TV: TV subtitles %s'%('selected' if subs['sent'] else 'off'),xbmc.LOGINFO)
  except Exception as error:diagnostics.log_exception(xbmc,'tv_subtitles',error)
  try:
   import time,xbmcgui;airplay.mark_serve(xbmcgui.Window(10000),time.time())
  except Exception:pass
  out=ctypes.create_string_buffer(512)
  xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
  raw_source=cast.phone_source(playing,url)
  import remote_media
  if remote_media.eligible(raw_source):
   import xbmcgui
   raw_source,source_lease=remote_media.acquire(raw_source,xbmcgui.Window(10000))
   diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'cast','source_cache',enabled=bool(source_lease),receiver=kind,warmed=bool(getattr(source_lease,'warmed',False)))
  source=raw_source.encode('utf-8')
  # r41 (ISSUE-138, owner's build-209 log: a Roku read the prepared playlists and the init, then nothing): Roku's own
  # player does not take HLS whose fragments carry audio and video together, and wants 4-6 s chunks (Roku's streaming
  # specifications); the prepared playlist has both in fragments of up to 70 s. A Roku gets the movie remuxed
  # (picture copied, keyframe-aligned segments, audio apart) when the framework can; an older one keeps the prepared playlist.
  segmented=kind=='roku' and hasattr(lib,'kodi_airplay_serve_segmented')
  if hasattr(lib,'kodi_airplay_start_at'):lib.kodi_airplay_start_at(float(start))
  try:r=lib.kodi_airplay_serve_copy(source,out,len(out)) if preserve_picture else lib.kodi_airplay_serve(source,3,out,len(out)) if safe and kind=='roku' else lib.kodi_airplay_serve_segmented(source,out,len(out)) if segmented else lib.kodi_airplay_serve(source,0,out,len(out))
  finally:xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
  for line in airplay.log_lines(lib):xbmc.log('Kodi iOS AirPlay: '+airplay.log_text(line),xbmc.LOGINFO)
  if r==2 and out.value:
   link=out.value.decode('utf-8')
   if kind=='dlna' and link.endswith('/prepared.m3u8'):link=link[:-len('.m3u8')]+'.mp4'
   xbmc.log('Kodi iOS Play on TV: %s gets the phone\'s %s'%(kind,link.rsplit('/',1)[-1]),xbmc.LOGINFO)
   # Build 211: the background slows while this TV plays from the phone, as for AirPlay.
   try:
    import time,xbmcgui;airplay.mark_serve(xbmcgui.Window(10000),time.time())
   except Exception:pass
   return link,True
  if source_lease:source_lease.close()
  if r==3:return url,False
  xbmc.log('Kodi iOS Play on TV: phone server unavailable (%d: %s); Kodi\'s link goes to the TV'%(r,airplay.message(lib)),xbmc.LOGWARNING)
 except Exception as error:
  if source_lease:source_lease.close()
  diagnostics.log_exception(xbmc,'tv_link',error,receiver=kind)
 return url,None

_SENT=[None]   # the send under way, for its one line in the log (send_log.py); AirPlay writes its own
def _sent(outcome,reason=''):
 if _SENT[0]:_SENT[0].end(outcome,reason)

def send(xbmc,dialog,player,library,tv,url,title,needs_phone,playing='',preserve_picture=False,restore_on_failure=False):
 before=_SENT[0];_SENT[0]=None
 if tv['kind'] in ('roku','dlna','chromecast'):
  try:
   import send_log
   try:live=player.getTotalTime()<=0
   except Exception:live=False
   _SENT[0]=send_log.Send(xbmc,tv['kind'],playing or url,live)
  except Exception:pass
 try:return _send(xbmc,dialog,player,library,tv,url,title,needs_phone,playing,preserve_picture,restore_on_failure)
 finally:_sent('failed','error');_SENT[0]=before   # only when nothing was said on the way out

def _send(xbmc,dialog,player,library,tv,url,title,needs_phone,playing='',preserve_picture=False,restore_on_failure=False):
 if tv['kind'] in ('roku','dlna','chromecast') and QUIET_PROGRESS and not _BANNER[0]:
  # Owner (2026-11-15: "make airplay work seemless on any device mainly roku"): a TV's own player gets the same banner
  # (ISSUE-345) from the tap until it plays; a second tap only shows it, Stop stops.
  import xbmcgui as _g
  _BANNER[0]=Banner(xbmc,_g,tv.get('name') or 'your TV')
  _g.Window(10000).setProperty(TV_STOP,'');_g.Window(10000).setProperty(TV_STARTING,'%f|%s'%(__import__('time').time(),title or ''))
  try:return _send_tv(xbmc,dialog,player,library,tv,url,title,needs_phone,playing,preserve_picture,restore_on_failure)
  finally:
   _g.Window(10000).clearProperty(TV_STARTING);_g.Window(10000).clearProperty(TV_STOP)
   if _BANNER[0]:_BANNER[0].close();_BANNER[0]=None
 return _send_tv(xbmc,dialog,player,library,tv,url,title,needs_phone,playing,preserve_picture,restore_on_failure)

def tell(xbmc,dialog,title,text,tv='',heading="Play on TV couldn't start",again=True):
 """The app's own card for a word about a send to a TV, the one its other TV problems have (Sir, 2027-01-01: "we need a better screen for that as it used the old arctic fuse"); over no video the
 app's sheet. Kodi's own box only when neither can open. -> the button: 'retry', else anything."""
 plain=(tv+': ' if tv else '')+say(text)
 try:
  import xbmcgui,airplay_flow
  props=airplay_flow.problem_view('failed' if again else 'mirroring',title,say(text));props.update(title=t(heading),plain=plain)
  ui=FlowUI(xbmc,xbmcgui,dialog,title)
  try:return ui.ask(props,xbmc.Monitor())
  finally:ui.close()
 except Exception as error:
  diagnostics.log_exception(xbmc,'play_on_tv_card',error)
  if _BANNER[0]:_BANNER[0].close();_BANNER[0]=None
  dialog.ok(t('Play on TV'),plain);return 'watch'

def _send_tv(xbmc,dialog,player,library,tv,url,title,needs_phone,playing='',preserve_picture=False,restore_on_failure=False):
 def problem(text,name=''):
  if tell(xbmc,dialog,title,text,name)=='retry':send(xbmc,dialog,player,library,tv,original_url,title,needs_phone,playing,preserve_picture=preserve_picture,restore_on_failure=restore_on_failure)
 original_url=url;served=None;paused_here=False;safe=False
 def restore_phone():
  if (paused_here or restore_on_failure) and xbmc.getCondVisibility('Player.Paused'):player.pause()
 if tv['kind'] in ('roku','dlna','chromecast'):
  try:start=float(player.getTime())
  except Exception:start=0
  if library:
   paused_here=not xbmc.getCondVisibility('Player.Paused')
   if paused_here:player.pause()
  if tv['kind']=='roku':
   model=cast.roku_model(tv['host'],cast.http_get)
   if model:diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'cast','roku_model',**model)
   safe=cast.roku_needs_compatibility(model)
  if preserve_picture:url,served=tv_link(xbmc,library,url,playing,tv['kind'],preserve_picture=True,start=start)
  else:url,served=tv_link(xbmc,library,url,playing,tv['kind'],safe=True,start=start) if safe else tv_link(xbmc,library,url,playing,tv['kind'],start=start)
  if served is None and needs_phone and library:
   try:
    lib=airplay.load(library);why=airplay.message(lib);lib.kodi_airplay_close()
    import xbmcgui;airplay.clear_serve(xbmcgui.Window(10000))
   except Exception:why=''
   _sent('failed','error')
   restore_phone()
   text=why or 'The movie could not be prepared for the TV. Try again.'
   notices.note('problem',"Play on TV couldn't start",text);problem(text);return
 try:
  if tv['kind']=='roku':
   if preserve_picture:cast.assistant_play(tv['host'],url,title,cast.http_post);route='media-assistant'
   else:route=cast.roku_play(tv['host'],url,title,cast.http_post)
   xbmc.log('Kodi iOS Play on TV: Roku took the link via '+route,xbmc.LOGINFO)
  elif tv['kind']=='dlna':cast.dlna_play(tv['control'],url,title,cast.http_post_body)
  elif tv['kind']=='chromecast':cast.chromecast_play(tv['host'],url,title,start=start)
  else:send_airplay(xbmc,dialog,player,library,url,title,playing);return
 except cast.TVRefused as error:
  _sent('failed',error.reason_word)
  restore_phone()
  diagnostics.log_exception(xbmc,'play_on_tv',error,receiver=tv['kind'])
  # Owner (build-138): a Roku TV without "Play on Roku" (404) goes straight to AirPlay (Roku TVs have AirPlay built
  # in) instead of a message; Apple's device sheet then lists that TV.
  if tv['kind']=='roku' and library and not preserve_picture:
   xbmc.log('Kodi iOS Play on TV: %s -> AirPlay'%tv['name'],xbmc.LOGINFO)
   send_airplay(xbmc,dialog,player,library,url,title,playing);return
  notices.note('problem',"Play on TV couldn't start",tv['name']+': '+str(error))
  problem(str(error),tv['name']);return
 except Exception as error:
  _sent('failed',__import__('send_log').reason_of(error))
  restore_phone()
  diagnostics.log_exception(xbmc,'play_on_tv',error,receiver=tv['kind'])
  notices.note('problem',"Play on TV couldn't start",tv['name']+' did not accept the video. Make sure the TV is on.')
  problem(t('%s did not accept the video. Make sure the TV is on, then try again.')%tv['name']);return
 if served:
  import time,xbmcgui
  lib=airplay.load(library);home=xbmcgui.Window(10000);monitor=xbmc.Monitor()
  ui=FlowUI(xbmc,xbmcgui,dialog,title);ui.show('connecting',('opening','waiting_tv'))
  receiver={'next':0,'status':{},'logged':None,'last_network':{}}
  def network():
   lines=[airplay.log_text(line) for line in airplay.log_lines(lib)]
   for line in lines:xbmc.log('Kodi iOS AirPlay: '+line,xbmc.LOGINFO)
   airplay.activity(lines,home,time.time());airplay.mark_serve(home,time.time())
   net=airplay.network(lib,home) or {}
   if tv['kind']=='roku':
    if time.monotonic()>=receiver['next']:
     receiver['status']=cast.roku_player(tv['host'],cast.http_get);receiver['next']=time.monotonic()+2
     if receiver['status']!=receiver['logged']:
      diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'cast','roku_player',**receiver['status'])
      receiver['logged']=receiver['status']
    status=receiver['status']
    if status.get('player_id') in (cast.MEDIA_ASSISTANT,'15985'):
     net['receiver_state']=status.get('state');net['receiver_error']=status.get('error',False)
   receiver['last_network']=net
   return net
  outcome=cast.receiver_outcome(network,lambda s:ui.canceled() or monitor.waitForAbort(s))
  ui.close()
  if outcome=='failed' and tv['kind']=='roku' and not safe and not preserve_picture and receiver['last_network'].get('tv_requests',0)>0:
   # One bounded retry after an actual connected-receiver failure. Preserve the caller's phone pause state.
   diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'cast','roku_compatibility_retry')
   lib.kodi_airplay_close()
   try:
    url,served=tv_link(xbmc,library,original_url,playing,'roku',safe=True,start=start)
    if served:
     cast.roku_play(tv['host'],url,title,cast.http_post)
     receiver.update(next=0,status={},logged=None,last_network={})
     ui=FlowUI(xbmc,xbmcgui,dialog,title);ui.show('connecting',('opening','waiting_tv'))
     outcome=cast.receiver_outcome(network,lambda s:ui.canceled() or monitor.waitForAbort(s));ui.close()
   except Exception as error:
    diagnostics.log_exception(xbmc,'roku_compatibility_retry',error);outcome='failed'
  _sent(outcome if outcome in ('playing','aborted') else 'failed','' if outcome in ('playing','aborted') else 'no_answer' if outcome=='unreachable' else 'not_started')
  if outcome!='playing':
   why=airplay.message(lib);lib.kodi_airplay_close();airplay.clear_busy(home);airplay.clear_serve(home)
   restore_phone()
   if outcome=='aborted':return
   props=__import__('airplay_flow').problem_view(outcome,title,why or 'The TV connected, but the video did not start.')
   notices.note('problem',props['title'],props['text'])
   ui=FlowUI(xbmc,xbmcgui,dialog,title);choice=ui.ask(props,monitor);ui.close()
   if choice=='retry':send(xbmc,dialog,player,library,tv,original_url,title,needs_phone,playing,preserve_picture=preserve_picture,restore_on_failure=restore_on_failure)
   return
 if _BANNER[0]:   # "Playing on <TV>" for two seconds while the phone's video is still on screen, then it goes
  try:_BANNER[0].done(start if tv['kind'] in ('roku','dlna','chromecast') else None)
  except Exception:pass
  _BANNER[0]=None
 _sent('playing' if tv['kind']=='chromecast' else 'unknown')   # a Roku or smart TV that only took the link has not said that it plays
 __import__('p2p_leave').first(xbmc) or player.stop();notices.note('info',('Streaming to ' if served else 'Sent to ')+tv['name'],title or '')
 if served:
  import time,xbmcgui
  airplay.mark_busy(xbmcgui.Window(10000),time.time())
  xbmcgui.Dialog().notification('Streaming to '+tv['name'],'From this iPhone: keep Kodi open and on Wi-Fi.',xbmcgui.NOTIFICATION_INFO,6000)
 elif needs_phone:tell(xbmc,dialog,title,t('Playing on %s. This stream comes from the phone: keep Kodi open and on Wi-Fi.')%tv['name'],heading='Play on TV',again=False)

if __name__=='__main__':run()
