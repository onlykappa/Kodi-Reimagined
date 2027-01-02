import json,os,sys,time,threading
_IMPORT_STARTED=time.monotonic()
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
try:   # first thing: every add-on builds its SSL contexts later, and the phone's default has no CA roots (tls_roots.py: Crew's streamers failed TLS, build 623)
 import tls_roots;_TLS_ROOTS=tls_roots.apply()
except Exception:_TLS_ROOTS=''
from pathlib import Path
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))
from reimagined_words import t
# Request the navigation UI before importing the setup/generator/provider stack. Recovery runs beside the existing
# service and must not create a second owner. Every controller/action still has one implementation.
_EARLY_UI_STARTED=False
if __name__=='__main__' and not (len(sys.argv)>1 and sys.argv[1]=='--recover'):
 import xbmc,xbmcvfs
 if xbmc.getCondVisibility('System.Platform.IOS'):
  # The reload lock goes up before the first import (iPhone 7 fresh install: imports and the retired add-on sweep ran for seconds with the lock still down, and the patched Home scheduled
  # ReloadSkin() in that gap, so the skin reloaded while rows and the hero were still being built). run() sets it again and clears it when set-up ends.
  try:
   import xbmcgui;xbmcgui.Window(10000).setProperty('KodiIOS.Activating','true')
  except Exception:pass
  try:   # before Home's rows can ask: TMDb Helper's question about a sync provider stopped the first setup (provider_question.py)
   import provider_question;provider_question.later(xbmcgui.Window(10000))
  except Exception:pass
  # Fresh profiles already have Addons33.db here. Protect the patched copies before
  # the generator imports/copies take time and the repository updater can replace them.
  import pinned_addons
  pinned_addons.block_updates(pinned_addons.addons_database(xbmcvfs.translatePath('special://database/')),
                             log=lambda text:xbmc.log(text,xbmc.LOGINFO))
  import native_ui
  threading.Thread(target=native_ui.run,args=(xbmc,xbmcvfs,xbmc.Monitor()),daemon=True).start()
  _EARLY_UI_STARTED=True
_PARTS=[('start',time.monotonic())]   # build 623 log f5848994: imports took 2.06 s on the phone (0.08 s on a computer) and a Sports tap in that time waited for them; this says which line
from bootstrap import initialize,restore,ensure_enabled,install_players,elementum_defaults,elementum_upload_cap,elementum_stream_buffer,media_folders,elementum_library,elementum_prompts,phone_housekeeping,brand_writable_skin
_PARTS.append(('bootstrap',time.monotonic()))
from navigation import upgrade,sync_skin_preferences,update_nodes,phone_defaults,REVISION
_PARTS.append(('navigation',time.monotonic()))
from startup import generate,failure,LOCK,FUSE
_PARTS.append(('startup',time.monotonic()))
import airplay,notices,updates,threading,diagnostics,transfer_control
_PARTS.append(('airplay..transfer_control',time.monotonic()))
class _Late:
 """A module imported on first use (performance 1E.4: 1.74 s of imports before the service ran; portrait.py alone is
 147 KB). Each of these is first used in a worker thread or well after start-up, so the import leaves the main path."""
 def __init__(self,name):self._name=name;self._module=None
 def __getattr__(self,attribute):
  if self._module is None:
   import importlib;self._module=importlib.import_module(self._name)
  return getattr(self._module,attribute)
background,calibration,driveupload,portrait=[_Late(n) for n in ('background','calibration','driveupload','portrait')]
_IMPORT_SECONDS=time.monotonic()-_IMPORT_STARTED

def run():
 import xbmc,xbmcaddon,xbmcgui,xbmcvfs
 if not xbmc.getCondVisibility('System.Platform.IOS'):return
 begun=time.monotonic()
 xbmc.log('Kodi iOS startup: TLS roots %s'%('set from certifi for every add-on' if _TLS_ROOTS else 'left as they were (SSL_CERT_FILE %s)'%('is a file' if os.path.isfile(os.environ.get('SSL_CERT_FILE','')) else 'is not set; certifi not found')),xbmc.LOGINFO)
 xbmc.log('Kodi iOS startup: bootstrap entered (imports %.3fs: %s)'%(_IMPORT_SECONDS,', '.join('%s %.2f'%(b[0],b[1]-a[1]) for a,b in zip(_PARTS,_PARTS[1:]))),xbmc.LOGINFO)
 monitor=xbmc.Monitor()
 import ticker;housekeeping=ticker.Ticker(monitor.waitForAbort,log=lambda text:xbmc.log(text,xbmc.LOGINFO))   # ISSUE-696: the slow pollers share this one thread, started below
 try:
  import subtitle_fonts;subtitle_fonts.run(xbmc,xbmcvfs)   # Kodi lists subtitle fonts only from special://home/media/Fonts, read at its start
 except Exception as error:
  xbmc.log('Kodi iOS subtitle fonts: %s'%diagnostics.error_text(error),xbmc.LOGWARNING)   # NOT "import diagnostics" here: that made it a local of run() and, when the fonts step worked, diagnostics.configure() below failed and the whole service died (owner log, build 874)
 root=Path(__file__).resolve().parent;profile=Path(xbmcvfs.translatePath('special://profile/')).resolve()
 diagnostics.configure(root,profile)
 diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'startup','installed_build',
  kodi=xbmc.getInfoLabel('System.BuildVersion'),os=xbmc.getInfoLabel('System.OSVersion'),python=sys.version.split()[0])
 window=xbmcgui.Window(10000);state={'stage':'prepare'};generated=False;stage_times=[]
 try:
  import hosted_transport;hosted_transport.start(xbmc,xbmcgui,xbmcvfs,monitor)
 except Exception as error:xbmc.log('Kodi hosted transport: not started (%s)'%type(error).__name__,xbmc.LOGWARNING)
 # TMDb Helper updates itself (Version 1.5, as on the PC): what is on trial is judged, what is ready comes in, before the clean-up below looks at Kodi's add-ons folder.
 updates_of_ours=None
 try:
  import phone_addon_updates
  updates_of_ours=phone_addon_updates.start(xbmc,xbmcvfs,profile,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
  if updates_of_ours:phone_addon_updates.run(xbmc,xbmc.Monitor(),updates_of_ours,profile)
 except Exception as error:xbmc.log('Kodi iOS add-on updates not started (%s)'%type(error).__name__,xbmc.LOGWARNING)
 import youtube_quiet;youtube_quiet.quiet(xbmcaddon.Addon,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))      # its first video is a trailer, not its set-up
 # The Loop, The Crew and Umbrella are retired (owner, 2026-12-06: "we can uninstall them", "lets get umbrella gone"): the IPA does not carry them, and a phone that still has them gets them removed once
 # (retired_addons.remove_once: switched off, folder and saved data deleted, Kodi asked to rescan). Nothing else of theirs is read, installed or hidden.
 try:
  import retired_addons,debrid_token,torbox_token;_home=Path(xbmcvfs.translatePath('special://home/'))
  def _keys_saved():
   # Umbrella held the AllDebrid and TorBox keys for people who signed in there: save each in the app's own profile first, and only then let it go.
   for module in (debrid_token,torbox_token):
    module.get();live=module._umbrella()
    if live and not module.own() and module.get(umbrella=lambda:'')!=live:return False
   return True
  retired_addons.remove_once(lambda method,params:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}))).get('result') or {},
   profile/'addon_data'/'service.kodi.ios.bootstrap',lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),_home/'addons',profile/'addon_data',lambda:xbmc.executebuiltin('UpdateLocalAddons'),safe=_keys_saved)
 except Exception as error:xbmc.log('Kodi iOS retired add-ons: not removed (%s)'%type(error).__name__,xbmc.LOGINFO)
 # A phone has no P2P (Version 1.5): the engine add-ons of an older build go once, and the Download button follows the signed-in debrid service (on Windows runtime.py does that).
 try:
  import p2p_switch
  if not p2p_switch.windows():
   import retired_addons
   retired_addons.remove_p2p_once(lambda method,params:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}))).get('result') or {},
    profile/'addon_data'/'service.kodi.ios.bootstrap',lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),Path(xbmcvfs.translatePath('special://home/'))/'addons',profile/'addon_data',lambda:xbmc.executebuiltin('UpdateLocalAddons'),translate=xbmcvfs.translatePath)
   def _leave_skin():      # ours on, and Kodi's "keep this skin?" answered
    xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Settings.SetSettingValue','params':{'setting':'lookandfeel.skin','value':'skin.arctic.fuse.3'}}))
    for _ in range(80):
     if monitor.waitForAbort(0.25):return False
     if xbmc.getCondVisibility('Window.IsVisible(yesnodialog)'):xbmc.executebuiltin('SendClick(10100,11)')
     elif xbmc.getSkinDir()=='skin.arctic.fuse.3':return True
    return False
   retired_addons.remove_dropped_once(lambda method,params:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}))).get('result') or {},
    profile/'addon_data'/'service.kodi.ios.bootstrap',lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),Path(xbmcvfs.translatePath('special://home/'))/'addons',lambda:xbmc.executebuiltin('UpdateLocalAddons'),_leave_skin)
   retired_addons.remove_repos_once(lambda method,params:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}))).get('result') or {},
    profile/'addon_data'/'service.kodi.ios.bootstrap',lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),Path(xbmcvfs.translatePath('special://home/'))/'addons',profile/'addon_data',lambda:xbmc.executebuiltin('UpdateLocalAddons'))
   def _download_shown():
    while True:
     p2p_switch.show_download()
     if monitor.waitForAbort(5):return
   threading.Thread(target=_download_shown,daemon=True).start()
 except Exception as error:xbmc.log('Kodi iOS phone P2P clean-up skipped (%s)'%type(error).__name__,xbmc.LOGWARNING)
 # AI Upscale is coming soon on phones (Sir, 2026-12-28): a choice saved by the older app must not switch it on.
 try:
  import p2p_switch
  if not p2p_switch.windows():
   import picture as _off_picture,upscale_queue as _off_queue      # own names: run() imports these two again further down (test_service_scoping)
   if _off_picture.turn_off(str(profile)) | bool(_off_queue.drop_waiting(str(profile))):xbmc.log('Kodi iOS AI Upscale: switched off for now',xbmc.LOGINFO)
 except Exception as error:xbmc.log('Kodi iOS AI Upscale not switched off (%s)'%type(error).__name__,xbmc.LOGWARNING)
 # A phone checks the free providers once by itself after a new install or an update, as the PC does (provider_autocheck.py).
 try:
  import p2p_switch
  if not p2p_switch.windows():
   import provider_autocheck,provider_starter
   _boot=xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path');_build=updates.installed_build(_boot)
   if _build:threading.Thread(target=provider_autocheck.run,args=(xbmc,xbmcgui,xbmc.Monitor(),xbmcvfs.translatePath('special://home/'),str(profile/'addon_data'/'service.kodi.ios.bootstrap'),
    lambda text:xbmc.log(text,xbmc.LOGINFO),_build,str(Path(_boot)/provider_starter.FILE)),daemon=True).start()
 except Exception as error:xbmc.log('Kodi iOS own provider check skipped (%s)'%type(error).__name__,xbmc.LOGWARNING)
 # Auto-play the next episode (binge.py): the Next Episode button's work, started by the natural end of an episode. Its own guard: it never depends on the Drive proxy.
 try:
  import binge,next_episode
  _rpc=lambda method,params:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
  def _auto(item):
   import airplay_next
   threading.Thread(target=next_episode.play_after,args=(item,lambda target:airplay_next.expect(xbmcgui.Window(10000),target)),daemon=True).start()
  import up_next
  cards=up_next.Cards(xbmcgui,xbmc)
  def _still(item):
   # DEC-101: the Still watching card (owner-approved); Keep Watching plays the next one and the count starts again.
   def ask():
    try:
     if cards.ask_still(item):_auto(item)
    except Exception as error:xbmc.log('Kodi iOS binge: still-watching card failed (%s)'%type(error).__name__,xbmc.LOGWARNING)
   threading.Thread(target=ask,daemon=True).start()
  binger=binge.Binge(_rpc,xbmc.getCondVisibility,_auto,lambda text:xbmc.log(text,xbmc.LOGINFO),pause=_still,card=cards,early=lambda:__import__('stream_recovery').ended_early(xbmcgui.Window(10000)),
                     ahead=lambda item,total:__import__('next_ahead').start(item,total,lambda text:xbmc.log(text,xbmc.LOGINFO)))
  import airplay_next;airplay_next.BINGER[0]=binger
  def _to_the_tv():
   # The next episode after one that ended on the TV: sent on once its picture is there (airplay_next.py).
   home_=xbmcgui.Window(10000)
   if airplay_next.wanted(home_,binger.item):
    home_.setProperty('KodiIOS.AirPlayGoesOn','1')
    import navigation;xbmc.executebuiltin(navigation.CAST_SCRIPT)
  class BingeWatcher(xbmc.Monitor):
   def onNotification(self,sender,method,data):
    if method=='Player.OnAVStart':binger.started(data);_to_the_tv()
    elif method=='Player.OnStop':
     binger.stopped(data)
     __import__('p2p_ask').stopped(data)
  watcher=BingeWatcher()   # kept referenced for the life of run()
 except Exception as error:xbmc.log('Kodi iOS binge: not started (%s)'%type(error).__name__,xbmc.LOGWARNING)
 # The patched Fuse Home schedules ReloadSkin() on every load while Home.FirstRun is unset unless this lock is set: on a fresh install that reloaded the skin about once a second (iPhone 7 log,
 # build 925: 244 reloads in 19 minutes) for as long as the first-run page was waiting. Set it before anything can load Home.
 window.setProperty(LOCK,'true')
 try:   # Kodi's debug logging starts off once per phone; the owner switches it on in System > Logging when needed (debug_default.py)
  import debug_default;debug_default.reset_once(debug_default.kodi_rpc(xbmc),profile/'addon_data'/'service.kodi.ios.bootstrap',lambda text:xbmc.log(text,xbmc.LOGINFO))
 except Exception as _e:__import__('quiet').note('debug logging reset',_e)
 home=Path(xbmcvfs.translatePath('special://home/')).resolve()
 # Downloads and Drive uploads keep going when Kodi leaves the screen (KodiAirPlay r3 plays silence meanwhile).
 try:
  path=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'))
  lib=airplay.cached_load(path)
  if lib is not None and hasattr(lib,'kodi_background_keep'):
   kept=str(updates.updates_folder(home).with_name('Kodi Downloads'))
   def why():
    # AirPlay playback has its own lifetime, even when background downloads are switched off.
    if airplay.playback_active(lib,xbmcgui.Window(10000),time.time()):return 'AirPlay'
    try:   # a Google sign-in is open (google_direct.py): Safari reaches its one-time page on this phone only while the app is awake
     if 0<=time.time()-float(xbmcgui.Window(10000).getProperty('KodiIOS.GoogleSignIn') or 0)<300:return t('Google sign-in')
    except ValueError:pass
    if not xbmcaddon.Addon().getSettingBool('background_transfers'):return ''
    if xbmc.Player().isPlayingAudio():return ''  # Kodi's own music keeps it running; the silence would make it mixable
    # Build 188 (owner: "airplay also stops if my screen turns off"): the TV reads the movie from Kodi's own server,
    # so Kodi stays awake while AirPlay plays, even with nothing else to do.
    uploading=xbmcaddon.Addon().getSettingBool('drive_upload') and xbmc.getCondVisibility('System.HasAddon(plugin.googledrive)')
    import prepare_downloads,preparation_runtime,debrid_drive
    if debrid_drive.active(profile):return t('AllDebrid download or Drive transfer')
    preparing=xbmcaddon.Addon().getSettingBool('prepare_downloads') and (preparation_runtime.active() or preparation_runtime.pending(prepare_downloads.load(profile)))
    return ('video preparation' if preparing else background.reason(notices.downloads(),notices.uploads(profile),uploading and background.videos_waiting(kept)))
   threading.Thread(target=background.watch,args=(lib.kodi_background_keep,why,monitor.waitForAbort,lambda m:xbmc.log(m,xbmc.LOGINFO)),kwargs={"status":getattr(lib,"kodi_background_state",lambda:0),"notify":lambda title,text:notices.note("info",title,text)},daemon=True).start()
 except Exception as error:xbmc.log('Kodi iOS background transfers unavailable: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
 # ESPN's games, scores and times are fetched here and kept on the phone, so every Sports page opens on a current answer without asking ESPN itself
 # (owner, build 619: "it should always know what is live and upcoming ... load instantly ... never need to refresh"). Faster while Sports is in use.
 def sports_data_loop():
  import sports_provider,cache_tune
  home=xbmcgui.Window(10000)
  # Build 623 (owner: the Sports hub must be instant after a force-quit): this thread starts first thing, loads the hub's modules so the first page open
  # finds them ready, and asks ESPN at once (build 622 waited 0.5 s, and the thread itself only started at the end of set-up).
  try:
   import sports,sports_upcoming,sports_live,sports_leagues,sports_rows,sports_filter,sports_hybrid,sports_espn
  except Exception as _e:__import__('quiet').note('sports modules import',_e)
  said=[False,False]
  while True:
   live=False
   try:
    if xbmc.Player().isPlayingVideo():raise RuntimeError('video playing')
    provider=sports_provider.real()
    began=time.time();provider.refresh(block=True)
    live=bool(provider.live_games())
    if not live:   # a game about to kick off, or kicked off and still "pre" at ESPN: look every 10 s so it shows as live the moment ESPN says so
     now=time.time();live=any(now-600<=g['start']<=now+120 for g in provider.upcoming_games())
    if not said[1]:   # build 620 log had no sign of this loop: say once that it saved an answer, and how long ESPN took
     said[1]=True;xbmc.log('Kodi iOS Sports: background refresh: ESPN saved in %.1f s (%d live)'%(time.time()-began,len(provider.live_games())),xbmc.LOGINFO)
   except Exception as error:
    if not said[0]:said[0]=True;xbmc.log('Kodi iOS Sports: background refresh: %s'%type(error).__name__,xbmc.LOGINFO)
   try:idle=time.time()-float(home.getProperty('KodiIOS.SportsSeen') or 0)
   except ValueError:idle=1e9
   wait=(10 if live else 30) if idle<900 else 60 if idle<6*3600 else 300
   try:
    if cache_tune.link_kind()=='cellular':wait*=3   # cellular: a third of the requests
    if xbmc.Player().isPlayingVideo():wait=max(wait,60)   # never competes with a video for the connection
   except Exception as _e:__import__('quiet').note('upscale pacing',_e)
   if monitor.waitForAbort(wait):return
 threading.Thread(target=sports_data_loop,daemon=True).start()
 def continue_guard_loop():
  # Build 634 log 4b37fc5b: Continue's remembered Umbrella link did not open (30 s, then "could not open file") and the person was left with nothing: when the
  # link has not put a picture up in 25 s, or Kodi shows its failure box, play the title the normal way (continue_guard.py)
  import continue_guard
  home=xbmcgui.Window(10000);player=xbmc.Player()
  box=lambda:xbmc.getCondVisibility('Window.IsActive(yesnodialog) | Window.IsActive(okdialog)')
  def close_boxes():
   for name in ('yesnodialog','okdialog'):xbmc.executebuiltin('Dialog.Close(%s,true)'%name)
  playing=lambda:bool(player.isPlayingVideo()) and xbmc.getCondVisibility('Player.HasVideo') and player.getTime()>0.5
  circle=continue_guard.Circle(home,playing,box,lambda:xbmc.getCondVisibility('Window.IsVisible(busydialognocancel)'),
   lambda:xbmc.executebuiltin('ActivateWindow(busydialognocancel)'),lambda:__import__('busy_hold').close_circle(xbmc,home,'busydialognocancel'),lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
  def continue_store():
   import importlib.util,xbmcaddon
   lib=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path'))+'/resources/lib/ios_continue.py'
   spec=importlib.util.spec_from_file_location('ios_continue',lib);ios_continue=importlib.util.module_from_spec(spec);spec.loader.exec_module(ios_continue)
   return (ios_continue,)+ios_continue.files(xbmcvfs)
  def forget(item_key):
   ios_continue,read,write=continue_store();return ios_continue.forget_choice(read,write,item_key)
  def log_tail():
   # the end of kodi.log, only when the guard asks (once the plain 20 s have passed): is Kodi reading this link yet?
   try:
    handle=xbmcvfs.File(xbmcvfs.translatePath('special://logpath/kodi.log'))
    try:text=handle.read()
    finally:handle.close()
    return text[-200000:] if isinstance(text,str) else ''
   except Exception:return ''
  def resume(item_key):
   ios_continue,read,_=continue_store();return ios_continue.resume_of(read,item_key)
  def restore(item_key,held):
   ios_continue,read,write=continue_store();return ios_continue.keep_resume(read,write,item_key,held[0],held[1])
  def recovery_wiring():
   # One line for how each play opened, and pause/resume times. A stream that stops half way is the lost_stream thread's (stream_recovery.py).
   class RecoveryMonitor(xbmc.Monitor):
    def onNotification(self,sender,method,data):
     try:
      if method=='Player.OnAVStart':
       try:   # ISSUE-695: one line for where the seconds of this open went
        import open_trace,cache_tune
        _home=xbmcgui.Window(10000)
        open_trace.finish(_home,lambda:{'route':_home.getProperty('KodiIOS.OpenRoute'),'link':cache_tune.link_kind(),'uploads':bool(_home.getProperty('KodiIOS.UploadsHeld')),'p2p':bool(_home.getProperty('IOSTorrent.Pct'))},lambda text:xbmc.log(text,xbmc.LOGINFO))
       except Exception as _e:__import__('quiet').note('open summary',_e)
      elif method in ('Player.OnPause','Player.OnResume'):
       xbmc.log('Kodi iOS player: %s'%('paused' if method.endswith('Pause') else 'resumed'),xbmc.LOGINFO)   # owner build 1322: pause felt ~1 s late; compare with the Click line's time
     except Exception as error:xbmc.log('Kodi iOS player notice: %s'%type(error).__name__,xbmc.LOGWARNING)
   return RecoveryMonitor()
  recovery_monitor=recovery_wiring()   # kept referenced while the guard loop below runs
  continue_guard.watch(home,playing,box,
   lambda:__import__('p2p_leave').stop(xbmc,player),close_boxes,lambda url:xbmc.executebuiltin('PlayMedia(%s)'%url),lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),monitor.waitForAbort,
   opened=lambda:bool(xbmc.getCondVisibility('Player.HasVideo')),circle=circle,probe=continue_guard.Probe(__import__('link_warm').link_answers),forget=forget,has_media=lambda:bool(xbmc.getCondVisibility('Player.HasMedia')),
   demuxing=lambda since:continue_guard.demuxer_started(log_tail(),since),resume=resume,restore=restore)
 threading.Thread(target=continue_guard_loop,daemon=True).start()
 def lost_stream_loop():
  # A debrid or hosted film whose host stops sending: a fresh link, another link, then a card (stream_recovery.py). The same rules as on the PC.
  import stream_recovery,app_state
  watch=stream_recovery.kodi_watch(xbmc,xbmcgui,lambda text:xbmc.log(text,xbmc.LOGINFO),t,background=app_state.background)   # locked or not in front: it goes on when the person is back
  while not watch.waitForAbort(watch.pace()):watch.tick()
 threading.Thread(target=lost_stream_loop,daemon=True).start()
 def link_warm_loop():
  # Owner, 2026-11-23, log d78de521 (Wi-Fi): reading 1.3 MB of a link did nothing (the first Continue took 24.4 s to a picture); the kept opening (resume_cache)
  # made the next two 6.6 s and 7.2 s. So the first 3 Continue Watching titles get their opening kept (resume_cache.capture), on Wi-Fi, only while nothing plays
  # and the person has not touched the screen for 6 s, two blocks at a time (link_warm.watch picks the titles).
  import link_warm,importlib.util,xbmcaddon,resume_cache,remote_media,cache_tune
  lib=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path'))+'/resources/lib/ios_continue.py'
  spec=importlib.util.spec_from_file_location('ios_continue',lib);ios_continue=importlib.util.module_from_spec(spec);spec.loader.exec_module(ios_continue)
  read,_=ios_continue.files(xbmcvfs)
  home=xbmcgui.Window(10000);log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)
  busy=lambda:bool(xbmc.getCondVisibility('Player.HasVideo') or home.getProperty('KodiIOS.ContinueOpening'))
  def keep(url,size,fraction=None,seconds=None):
   began=home.getProperty('KodiIOS.OpenWanted')
   return resume_cache.capture(url,fraction,lambda link:remote_media.Foreground(link),log=log,stop=lambda:busy() or home.getProperty('KodiIOS.OpenWanted')!=began,
                               idle=lambda:xbmc.getGlobalIdleTime()>=resume_cache.IDLE_SECONDS,seconds=seconds)
  link_warm.watch(lambda:ios_continue.entries(ios_continue.load(read),'all'),busy,monitor.waitForAbort,log,warm_it=keep,
   allowed=lambda:cache_tune.link_kind()=='wifi')
 threading.Thread(target=link_warm_loop,daemon=True).start()
 def thumb_strip_loop():
  # Owner, 2026-11-23: the seek bar's card shows the real frame near the finger. The first Continue Watching titles get their preview strip made in the background
  # (thumb_strip.py; the AirPlay framework's kodi_thumbs_make), on Wi-Fi, only while nothing plays or opens.
  import thumb_strip,airplay,importlib.util,xbmcaddon,cache_tune
  lib_py=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path'))+'/resources/lib/ios_continue.py'
  spec=importlib.util.spec_from_file_location('ios_continue',lib_py);ios_continue=importlib.util.module_from_spec(spec);spec.loader.exec_module(ios_continue)
  read,_=ios_continue.files(xbmcvfs)
  home=xbmcgui.Window(10000);log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)
  busy=lambda:bool(xbmc.getCondVisibility('Player.HasVideo') or home.getProperty('KodiIOS.ContinueOpening') or home.getProperty('KodiIOS.OpenWanted') and time.time()-float(home.getProperty('KodiIOS.OpenWanted') or 0)<30)
  path=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'));root=thumb_strip.root_folder();said=[]
  def make_it(link,total=0):
   lib=airplay.cached_load(path)
   if not thumb_strip.available(lib):
    if not said:said.append(1);log('preview strip: this AirPlay framework cannot make them yet')
    return
   thumb_strip.make(lib,link,root,log,stop=lambda:busy() or cache_tune.link_kind()!='wifi',duration=total)   # a build that began on Wi-Fi ends when the phone leaves it (build 679 log: 25 MB on mobile data)
  def drive_link(row):
   # A Drive copy in Continue Watching: the app's own proxy's address for it (the same name the player uses, so the strip's folder is the one the card reads).
   import drivelibrary
   port=home.getProperty('KodiIOS.DriveProxy')
   path=row.get('download_path') or row.get('path') or row.get('file') or ''
   if not port.isdigit() or not path:return ''
   return drivelibrary.direct_url(path,xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'),int(port),ours=True) or ''
  thumb_strip.watch(lambda:ios_continue.entries(ios_continue.load(read),'all'),busy,monitor.waitForAbort,log,make_it,root,
   allowed=lambda:cache_tune.link_kind()=='wifi',drive_link=drive_link)
 threading.Thread(target=thumb_strip_loop,daemon=True).start()
 def ends_at_loop():
  # The video controls' "Ends at" under the finger (ends_at.py): Kodi's own end time ignores a drag until it lands.
  import ends_at,json
  home=xbmcgui.Window(10000);player=xbmc.Player()
  def tempo():
   try:
    answer=json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Player.GetProperties','params':{'playerid':1,'properties':['tempo']}})))
    return float(answer['result']['tempo'])
   except Exception:return 1.0
  ends_at.run(lambda:player.isPlayingVideo(),lambda:xbmc.getCondVisibility('Player.Seeking + Control.HasFocus(7131)'),lambda:xbmc.getInfoLabel('Player.SeekTime'),
   lambda:player.getTotalTime(),tempo,lambda:xbmc.getRegion('time'),lambda text:home.setProperty(ends_at.PROPERTY,text),monitor.waitForAbort)
 threading.Thread(target=ends_at_loop,daemon=True).start()
 def jump_loop():
  import jump_log
  jump_log.run(xbmc,monitor,lambda text:xbmc.log(text,xbmc.LOGINFO))
 threading.Thread(target=jump_loop,daemon=True).start()
 if os.name!='nt':   # inside an outside add-on: its one line, and TMDb's posters where it gives none (board v1.5/mobile-23)
  try:
   import phone_addon_pages
   phone_addon_pages.start(xbmc,xbmcgui,monitor,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),profile/'addon_data'/'service.kodi.ios.bootstrap')
  except Exception as error:xbmc.log('Kodi iOS add-on pages: '+type(error).__name__,xbmc.LOGWARNING)
  try:   # TMDb Helper in Kodi's language: the phones have no language page, so a change made in Kodi's own settings is looked for (helper_language.py)
   import helper_language
   threading.Thread(target=helper_language.watch,args=(xbmc,monitor),daemon=True).start()
  except Exception as error:xbmc.log('Kodi iOS helper language: '+type(error).__name__,xbmc.LOGWARNING)
 keys={'changed':False}   # roadmap 3.6: Kodi reads the keymaps at launch; they are reloaded only when a file changed
 # Settings shows it beside Kodi's version: "Kodi 21.3 (build 157)" (owner request).
 window.setProperty('KodiIOS.Build',updates.installed_build(root))
 if not window.getProperty('KodiIOS.Began'):window.setProperty('KodiIOS.Began',str(time.time()))   # System information's "Running for" (tools_phone.py)
 window.setProperty('KodiIOS.ServiceStart',str(time.time()))   # library plays in the first seconds wait for the Drive proxy (ios_library.live_proxy_port)
 # Settings › AI Upscale's row: "On · 4K" or "Off" (the page updates it after each change).
 try:
  import picture,upscale_page,upscale_queue
  window.setProperty('KodiIOS.UpscaleSummary',upscale_page.summary(picture.load(profile),upscale_queue.load(profile).get('engine')))
 except Exception as _e:__import__('quiet').note('upscale summary',_e)
 def diagnostic_settings():
  addon=xbmcaddon.Addon()
  return {key:addon.getSettingBool(key) for key in ('background_transfers','drive_upload','prepare_downloads','airplay_button')}
 def diagnostics_step():
  try:diagnostics.event(lambda message:xbmc.log(message,xbmc.LOGINFO),'runtime','snapshot',queues=diagnostics.snapshot(profile),settings=diagnostic_settings())
  except Exception as error:diagnostics.exception(lambda message:xbmc.log(message,xbmc.LOGINFO),'diagnostics',error)
  return 60
 housekeeping.add('diagnostics snapshot',60,diagnostics_step,first=0)
 threading.Thread(target=housekeeping.run,name='housekeeping',daemon=True).start()
 threading.Thread(target=housekeeping.watch,name='housekeeping watch',daemon=True).start()   # started with the first task so it runs during first-open set-up; later tasks are added while it runs
 # A hint whether a VPN carries the phone's traffic (vpn_hint.py), logged whenever it changes, for the torrent popup and for comparing logs: names only, no addresses.
 last_told=[None]
 def vpn_look_step(last=[None]):   # a step of the shared housekeeping thread (one thread fewer)
  import cache_tune,vpn_hint
  try:
   found=vpn_hint.current(cache_tune.local_address,cache_tune.interfaces)
   key=(found['state'],found['route'],tuple(found['tunnels']))
   if key!=last[0]:
    last[0]=key;xbmc.log('Kodi iOS '+vpn_hint.line(found),xbmc.LOGINFO)
   window.setProperty('KodiIOS.VPNLook',found['state'])
   import vpn_change
   began=window.getProperty('KodiIOS.EngineVPN')
   if began:last_told[0]=vpn_change.step(began,found['state'],last_told[0],lambda title,text:notices.note("info",title,text),lambda m:xbmc.log('Kodi iOS '+m,xbmc.LOGINFO))
  except Exception as error:xbmc.log('Kodi iOS vpn check: %s'%type(error).__name__,xbmc.LOGWARNING)
  return 3
 housekeeping.add('vpn look',3,vpn_look_step,first=3)
 ready_screen=None   # the first-open Getting ready screen, set below
 def uncover():
  # Takes the first-launch cover (portrait.startup_xml / getting_ready.cover) off Startup and Home; Startup.xml sets the skin setting on a fresh install only.
  try:
   xbmc.executebuiltin('Skin.Reset(Portrait.FirstCover)')
   xbmc.executebuiltin('ClearProperty(Portrait.Tab,home)') if window.getProperty('Portrait.Tab')=='cover' else None   # the native tab bar was held back by this value (see getting_ready.COVER_TAB)
  except Exception as _e:__import__('quiet').note('first cover clear',_e)
 def home_ready():return xbmc.getSkinDir()==FUSE and xbmc.getCondVisibility('Window.IsActive(home)')
 def screen_ready():
  """The Getting ready screen may open over whatever window is showing (build 971, iPhone 7: someone who had opened Settings kept it from opening for 14 s), but never over a playing video."""
  return xbmc.getSkinDir()==FUSE and bool(xbmc.getInfoLabel('System.CurrentWindow')) and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)')
 def stage(value):
  state['stage']=value;stage_times.append((value,time.monotonic()-begun))
  xbmc.log('Kodi iOS startup: %s +%.3fs'%(value,time.monotonic()-begun),xbmc.LOGINFO)
  if ready_screen:ready_screen.set_stage(value)
 def api(method,params):return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
 def invoke(command):xbmc.executebuiltin(command,True)
 # r11: portrait rows follow the owner's widgets, Continue Watching follows playback, the glass tab bar. Started now:
 # the tab bar and the rest no longer wait for setup (build-132: ~4 s of setup, then the ~3 s refresh, before the tab
 # bar showed); only the portrait refresh waits for setup_done, set once setup and its reload are over.
 setup_done=threading.Event()
 # Owner, 2026-12-03 (logs b36e1e9e, 983388ce): a game opened seconds after launch took 29-36 s to find sources because every background job started together.
 # Those jobs start through defer(): after set-up, once the screen is quiet, and never while a Sports page was opened in the last 90 s (startup_gate.py).
 import startup_gate
 INSTALL_TRIES_LATE=3
 sports_focus,calm,defer=startup_gate.build(xbmc,monitor,window,lambda:setup_done.is_set() and not window.getProperty(LOCK) and not xbmc.Player().isPlaying(),time.time)
 # Owner, 2026-12-03: "pause work when someone is pressing the sports page". The loops below wait through `calm`: while any Sports page is open their next step waits.
 # Not for the gear menu's Recover (recover.py runs this with --recover next to the running service).
 if not (len(sys.argv)>1 and sys.argv[1]=='--recover'):
  import episode_watch_runtime
  threading.Thread(target=defer(30,episode_watch_runtime.run),args=(calm,profile,setup_done.is_set),daemon=True).start()
  # Team crests and league logos are saved on the phone in the background (first open: set-up below already waits for the Home hero and first row; owner 2026-12-06).
  threading.Thread(target=defer(8,lambda:xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tabs_sync)')),daemon=True).start()   # Live in the tab bar and in Settings > Tabs follows the free channels from the first start
  import tmdb_probe   # one line naming why TMDb Helper rows fail on a phone where the website opens (owner logs 13e6cf75, 3fcddd6f)
  threading.Thread(target=defer(12,tmdb_probe.run),args=(lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),),daemon=True).start()
  # Owner, 2026-12-09 (logs 54138604, 582b66e6): the first Live opening after a launch took 12-13 s, later ones 0.1-0.7 s. Like Sports, Live is ready ahead: its modules are loaded and its last
  # answer saved a few seconds after launch (live_snapshot.py), so the first opening draws at once.
  def live_ahead():
   try:
    import live_view,live_tv,live_snapshot
    tvp=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    if not live_tv.sources(tvp):return
    began=time.time();data=live_view.build(tvp,now=time.time(),tz_offset=(-time.timezone if not time.localtime().tm_isdst else -time.altzone),details=live_tv.tmdb_details(tvp),network=False)   # the same answer the page itself would build
    if live_snapshot.save(tvp,live_tv.load(tvp),data):xbmc.log('Kodi iOS live: saved answer ready in %.1f s'%(time.time()-began),xbmc.LOGINFO)
   except Exception as error:xbmc.log('Kodi iOS live: saved answer not made (%s)'%type(error).__name__,xbmc.LOGWARNING)
  threading.Thread(target=defer(10,live_ahead),daemon=True).start()
  import sports_crest_warm
  threading.Thread(target=defer(15,sports_crest_warm.run),args=(calm,profile,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)),daemon=True).start()
  # Owner, 2026-12-06: sources are looked for while a movie or episode page is open, so Play only has to rank and resolve (own_prefetch.py). It stops when the page closes.
  def title_watch():
   import own_prefetch,own_pipeline,own_play,independent_sites,debrid_pick,debrid_token,importlib.util,xbmcaddon
   while not setup_done.is_set():
    if monitor.waitForAbort(2):return
   log=lambda text:xbmc.log(text,xbmc.LOGINFO)
   warmed=set()
   def job(values,stop):
    store=own_prefetch.Store(str(profile))
    cancel=lambda:stop.is_set() or monitor.abortRequested() or xbmc.getCondVisibility('Player.HasVideo')
    def copy_job():
     try:
      lib=Path(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path')))/'resources/lib/ios_downloaded.py'
      spec=importlib.util.spec_from_file_location('ios_downloaded',lib);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
      own_prefetch.warm_copy(values,store,lambda *a:module.completed_copy(*a,cloud='cached'),cancel,log)
     except Exception as error:log('Kodi iOS own: prefetch: copy check not run (%s)'%type(error).__name__)
    threading.Thread(target=copy_job,daemon=True).start()
    # Build 1081 log 5c6fd790: the episode page scrolled at 16-24 fps while its sources were being searched. The search waits for a finger-free moment (1.5 s since the last touch, at most 10 s).
    try:      # TMDb Helper's details for this very title, fetched now so its player step at Play answers from its cache (owner log e2978f57: 0.7 s of "Retrieving item details" after the tap)
     import details_warm
     if values.get('tmdb') and values.get('type') in ('movie','episode') and not cancel() and (str(values.get('tmdb'))+':'+str(values.get('season') or '')+':'+str(values.get('episode') or '')) not in warmed:
      warmed.add(values.get('tmdb')+':'+str(values.get('season') or '')+':'+str(values.get('episode') or ''))
      target={'tmdb_type':'tv' if values.get('type')=='episode' else 'movie','tmdb_id':str(values.get('tmdb'))}
      if values.get('type')=='episode':target.update(season=str(values.get('season') or ''),episode=str(values.get('episode') or ''))
      xbmc.executebuiltin('RunPlugin(%s)'%details_warm.url(target))
    except Exception as error:log('Kodi iOS own: prefetch: details not warmed (%s)'%type(error).__name__)
    waited=0.0
    began=time.time()
    def play_tapped():       # Play was pressed (ios_watch_dialog.fast_copy stamps it): the page is not scrolling any more, so the search starts now (owner log e2978f57: it waited for a finger-free moment and ran during the Stream card, 2 s late)
     try:return 0<=time.time()-float(window.getProperty('KodiIOS.OpenWanted') or 0)<10      # the tap came just before this job started (the title hint is set at the tap), or after it
     except ValueError:return False
    while not values.get('_hint') and not cancel() and not play_tapped() and xbmc.getGlobalIdleTime()<1.5 and waited<10:
     if monitor.waitForAbort(0.25):return
     waited+=0.25
    if cancel():return
    pool=debrid_pick.services(alldebrid_token=debrid_token.get())
    title_of=lambda v:own_prefetch.tmdb_title(v,__import__('source_match').tmdb_key(),lambda url:__import__('web_name').urlopen(url,timeout=6).read())
    if not pool:      # no service signed in: the free hosted sites are asked while the page is open. Sir's yes, 2026-12-31, Wi-Fi only, never on mobile data (hosted_page_phone.py)
     try:
      import hosted_page_phone
      if hosted_page_phone.look(values,window,cancel,log,still=xbmc.getGlobalIdleTime()>=1.5,film_page=bool(xbmc.getCondVisibility('Window.IsActive(movieinformation)')),
                                idle=xbmc.getGlobalIdleTime,title=title_of):return
     except Exception as error:log('Kodi iOS own: prefetch: hosted files not looked for (%s)'%type(error).__name__)      # Play searches by itself
    def unlock(request,rows,key,values,store,cancel,pool):
     if not pool:return
     import integrated_stream,resume_cache,remote_media,cache_tune
     def keep(link):
      kind=cache_tune.link_kind()
      if kind not in ('wifi','cellular'):return None
      # Wi-Fi keeps the whole opening plan; mobile data keeps only the 12 MiB the cache needs to hand Kodi the link at once (ee23c441: 25 s first open on cellular, nothing kept).
      return resume_cache.capture(link,None,lambda l:remote_media.Foreground(l),log=lambda text:log('Kodi iOS '+text),stop=lambda:cancel() or bool(xbmcgui.Window(10000).getProperty('KodiIOS.Open')),idle=lambda:xbmc.getGlobalIdleTime()>=resume_cache.IDLE_SECONDS,light=kind=='cellular')
     own_prefetch.unlock_best(store,key,request,rows,debrid_token.get(),integrated_stream.resolve,keep,cancel,log=lambda text:log(text),episode=values.get('type')=='episode')
    try:
     import free_http
     if free_http.eligible(str(profile),has_debrid=bool(pool)):      # the free HTTP route (no service signed in, P2P off) never searches torrents, also not ahead of a tap
      log('Kodi iOS own: prefetch: not run (free HTTP route, no torrent search)');return
    except Exception:pass
    import torrent_gate,p2p_ask
    if p2p_ask.holds():      # board p2p-ask-01: no torrent site is asked before the person says yes
     log('Kodi iOS own: prefetch: not run (it is asked before P2P)');return
    if not torrent_gate.may_search():      # in silence; an older saved list stays as it is
     log('Kodi iOS own: prefetch: not run (P2P off or VPN not confirmed)');return
    own_prefetch.prefetch(values,store,lambda v:own_pipeline.request_from_params(v,enrich=own_play.tv_details if v.get('type')=='episode' else None,offset=own_play.season_offset),
                          lambda request,cancel=None,timeout=0:independent_sites.search_all(request,cancel=cancel,timeout=timeout),pool,cancel,log=lambda text:log(text),
                          lookup=title_of,
                          after=lambda request,rows,key:unlock(request,rows,key,values,store,cancel,pool))
   own_prefetch.run(monitor.waitForAbort,lambda:bool(xbmc.getCondVisibility('Window.IsActive(videos) | Window.IsActive(movieinformation)')) and not window.getProperty(LOCK),
                    xbmc.getInfoLabel,job,lambda:bool(xbmc.getCondVisibility('Player.HasVideo')),
                    hint=lambda:own_prefetch.hint_values(lambda:window.getProperty('KodiIOS.TitleHint')))
  threading.Thread(target=title_watch,daemon=True).start()
  # One Pace (onepace_show.py): new episodes, arcs and English dubs are looked for hourly while the app is in front, one notice each.
  import onepace_show,app_state
  threading.Thread(target=defer(60,onepace_show.run),args=(calm,profile,setup_done.is_set,app_state.foreground,
                   lambda title,text:notices.add(profile,'drive',title,text),lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)),daemon=True).start()
  # The show page's bell (anticipated.py): shows only for a show with an episode still to come.
  import anticipated,source_match
  threading.Thread(target=defer(45,anticipated.bell_service),args=(calm,profile,xbmcgui.Window(10000),xbmc.getInfoLabel,source_match.tmdb_key),daemon=True).start()
  portrait_thread=threading.Thread(target=portrait.run_service,args=(xbmc,xbmcvfs,monitor,profile,invoke),kwargs={'ready':setup_done,'native_ui_started':_EARLY_UI_STARTED},daemon=True);portrait_thread.start()
 # Owner build-136 log: the tab bar answered ~8 s after launch, 2 s of it this fixed wait. Only setup waits now.
 if monitor.waitForAbort(2):return
 # First open only: the approved "Getting Kodi ready" screen covers the one-time set-up (it shows progress; set-up below is unchanged), then the approved checklist page follows.
 # Every independent loop above has started first: build 925 showed a page here, inside this thread, so on a fresh install nothing below it ever ran until it was dismissed.
 import onboarding_state,getting_ready,setup_profile
 welcome_folder=profile/'addon_data/service.kodi.ios.bootstrap'
 # Recorded as pending before set-up, because pending() answers False once set-up has finished.
 first_open='--recover' not in sys.argv and onboarding_state.pending(welcome_folder)
 # Owner log 65351c47 (iPhone 7, fresh install, build 1074): Download said "Elementum not installed" and Stream fell to Umbrella then peer-to-peer. Commit dbb3e58 (Umbrella removal)
 # had dropped both install_players calls with the Umbrella steps, so a new profile had no ios.own.json or ios.elementum.json for TMDb Helper (its log lists the missing
 # addon_data/.../players/ folder; an old profile kept the files an earlier build copied). Files are copied once, never over a file that is there; every start.
 try:
  for name in install_players(root,profile,lambda addon:xbmc.getCondVisibility('System.HasAddon('+addon+')')):xbmc.log('Kodi iOS startup: TMDb Helper player '+name+' added',xbmc.LOGINFO)
 except Exception as error:diagnostics.log_exception(xbmc,'players',error)
 if first_open:
  window.setProperty('KodiIOS.FirstRun','1')   # portrait.listing_cache makes the Home hero and first row copies at once while this is set
  if xbmc.getCondVisibility('Skin.HasSetting(Portrait.FirstCover)'):xbmc.executebuiltin('SetProperty(Portrait.Tab,cover,home)')   # a relaunch mid set-up: the cover is still up, keep the native tab bar away
  try:
   try:resumed=json.loads((welcome_folder/'status.json').read_text()).get('status')=='IN PROGRESS'
   except (ValueError,OSError):resumed=False
   def open_ready(name):
    import tool_windows
    class Ready(xbmcgui.WindowXMLDialog):
     def onAction(self,action):pass   # no back/close while set-up runs
    shown=tool_windows.build(Ready,name);shown.show();return shown
   ready_screen=getting_ready.Screen(xbmc,xbmcgui,open_ready,screen_ready,lambda text:xbmc.log('Kodi iOS startup: '+text,xbmc.LOGINFO))
   ready_screen.start(resumed)
   xbmc.log('Kodi iOS startup: first open, Getting ready screen%s'%(' (resuming an interrupted set-up)' if resumed else ''),xbmc.LOGINFO)
  except Exception as error:ready_screen=None;uncover();diagnostics.log_exception(xbmc,'getting_ready',error)
 else:uncover()   # not a first open (a recovery, or set-up already done): never leave the cover up
 def prepare_generated(sync=True):
  nonlocal generated
  stage('skin_preferences')
  if sync:setup_profile.run('skin_preferences',lambda:sync_skin_preferences(root/'seed',api,invoke,lambda id,is_bool:xbmc.getCondVisibility('Skin.HasSetting('+id+')') if is_bool else xbmc.getInfoLabel('Skin.String('+id+')')),lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),first_open)
  # Before generation, so the rebuilt menus include Drive/recovery in the gear menu.
  stage('phone_menus');update_nodes(profile);phone_defaults(lambda id:xbmc.getInfoLabel('Skin.String('+id+')'),invoke)
  skin=Path(xbmcvfs.translatePath('special://skin/')).resolve()
  if skin.name!=FUSE or home not in (skin,)+tuple(skin.parents):raise RuntimeError('Writable Fuse path not selected')
  try:   # a phone with no Trakt sign-in gets Home without the Trakt rows from the start, not a second skin reload later (build 971: 401 errors and empty rows)
   import trakt_rows,setup_state
   trakt_rows.sync(profile,setup_state.trakt_state(xbmc,xbmcaddon)[0])
  except Exception as error:diagnostics.log_exception(xbmc,'trakt_rows_early',error)
  generate(skin,xbmc.getSkinDir,invoke,monitor.waitForAbort,xbmc.getInfoLabel('Skin.String(SkinVariables.SkinUser)'),stage,rebuild_stamp=xbmc.getInfoLabel('Skin.String(Shortcuts.RebuildDateTime)'))
  generated=True
  # Build 987 log 9022b4bf (iPhone 7, fresh install): the portrait service rebuilt about 300 pages 66 s later (5 files differed: Home, Font, Includes ...) and reloaded the skin while the
  # first-run checklist was open, so Home's rows started again from nothing (grey). Done here, under the Getting ready screen, before the one reload below; its inputs are recorded, so
  # the service finds nothing to do.
  try:
   stage('portrait_files');portrait.refresh_if_needed(skin,profile)  # never profiled: cProfile on this pure-Python page build left the iPhone 7 at 92 % for minutes (owner log ae373716)
   # A tablet's page size differs from the package's (the phone's): told to Kodi here too, or its first pages are drawn wide on the phone's canvas and the right half is cut off
   # until the portrait service's own reload. A phone's size is already in the file, so nothing is written and nothing is asked.
   if portrait.add_resolutions(skin/'addon.xml'):invoke('UpdateLocalAddons');portrait.note_inputs(skin,profile)
  except Exception as error:diagnostics.log_exception(xbmc,'portrait_files',error)
 try:
  if len(sys.argv)>1 and sys.argv[1]=='--recover':
   if xbmcgui.Dialog().yesno(t('Recover Kodi setup'),t('Restore pre-setup files and return to Estuary?')):restore(profile,api)
   return
  # The patched Home onloads honor this lock before Settings changes the skin.
  window.setProperty(LOCK,'true')
  def verify_skin():
   stage('await_skin_confirmation')
   import provider_question
   if not provider_question.skin_loaded(xbmc,xbmcaddon,monitor,FUSE):return False
   prepare_generated();return True
  def refresh(paths):
   xbmc.log('Kodi iOS startup: writable skin copied and verified +%.3fs'%(time.monotonic()-begun),xbmc.LOGINFO);rescan_begun=time.monotonic()   # separates the copy from the rescan and reload that follow it
   invoke('UpdateLocalAddons')
   for expected in paths:
    actual=Path(xbmcvfs.translatePath(xbmcaddon.Addon(expected.name).getAddonInfo('path'))).resolve()
    if actual!=expected.resolve():raise RuntimeError('Kodi did not select the writable skin copy')
   # A fresh start may already be displaying the packaged default skin. The rescan registers
   # its writable copy but does not change the active skin object until Kodi reloads it.
   if xbmc.getSkinDir()==FUSE:
    expected=next((p.resolve() for p in paths if p.name==FUSE),None)
    if expected and Path(xbmcvfs.translatePath('special://skin/')).resolve()!=expected:
     invoke('ReloadSkin()')
     for _ in range(40):
      if Path(xbmcvfs.translatePath('special://skin/')).resolve()==expected:break
      if monitor.waitForAbort(0.25):raise RuntimeError('Startup interrupted during skin reload')
     else:raise RuntimeError('Writable skin did not load after rescan')
   xbmc.log('Kodi iOS startup: skin rescan and reload took %.3fs'%(time.monotonic()-rescan_begun),xbmc.LOGINFO)
  home=Path(xbmcvfs.translatePath('special://home/')).resolve()
  if home not in (profile,)+tuple(profile.parents):raise RuntimeError('Profile is outside the app home')
  # Completed installations bypass initialization, so update their writable descriptor independently.
  try:
   if brand_writable_skin(home):invoke('UpdateLocalAddons')
  except Exception as error:xbmc.log('Kodi iOS skin name update skipped: '+type(error).__name__,xbmc.LOGWARNING)
  stage('navigation');navigation=upgrade(home,profile)
  keys['changed']|=bool(navigation.get('keymap_changed'))
  # Load the guarded XML before a legacy completed profile runs its helpers again.
  if navigation.get('changed_files') and xbmc.getSkinDir()==FUSE:
   xbmc.log('Kodi iOS startup: navigation changed %d skin files (%s), skin reloaded'%(navigation['changed_files'],', '.join(f['path'].rsplit('/',1)[-1] for f in navigation.get('files',[])[:6])),xbmc.LOGINFO)
   invoke('ReloadSkin()')
  stage('initialize')
  result=None;auto_retried=False
  while not monitor.abortRequested():
   try:
    result=initialize(root/'seed',profile,api,verify_skin=verify_skin,home=home,refresh=refresh)
    if result!='COMPLETE':raise RuntimeError('Initialization needs recovery')
    break
   except Exception as error:
    import choice_sheet
    from bootstrap import retry_initialization
    diagnostics.log_exception(xbmc,'startup',error,stage=state['stage'])
    # A set-up the last launch only started (the app was closed or suspended part-way, e.g. while signing in in Safari) is put back and run again once, without asking (iPhone 7 fresh install, build 933).
    if not auto_retried and result=='IN PROGRESS':
     auto_retried=True;xbmc.log('Kodi iOS startup: the last set-up was interrupted; retrying it once',xbmc.LOGINFO);retry_initialization(profile,api);continue
    answer=choice_sheet.choose({'heading':t('Kodi iOS Reimagined'),'sub':t('Setup could not finish. Your accounts and library are kept.'),
     'rows':[{'label':t('Retry setup'),'detail':t('Try initialization again')},{'label':t('Export diagnostic log'),'detail':t('Save a redacted report')}],'button':t('Close')})
    if answer==1:
     invoke('RunScript(service.kodi.ios.bootstrap,export_logs)')
     continue
    if answer!=0:raise
    retry_initialization(profile,api)

  keys['changed']|=bool(upgrade(home,profile).get('keymap_changed'))
  stage('enable_addons')
  for addon in ensure_enabled(root/'seed',profile,api):xbmc.log('Kodi iOS setup enabled bundled add-on '+addon,xbmc.LOGINFO)
  if xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.elementum)'):
   try:
    engine=xbmcaddon.Addon('plugin.video.elementum')
    folder=elementum_defaults(updates.updates_folder(home).with_name('Elementum Downloads'),engine.getSetting,engine.setSetting)
    if folder:xbmc.log('Kodi iOS setup set Elementum downloads to '+folder,xbmc.LOGINFO)
    from bootstrap import elementum_ports
    moved=elementum_ports(engine.getSetting,engine.setSetting)
    if moved:xbmc.log('Kodi iOS setup moved the Elementum engine ports below the range iOS uses for outgoing connections (%s)'%', '.join(moved),xbmc.LOGINFO)
    if elementum_upload_cap(engine.getSetting,engine.setSetting):xbmc.log('Kodi iOS setup capped Elementum torrent upload at 1 MB/s',xbmc.LOGINFO)
    if elementum_stream_buffer(engine.getSetting,engine.setSetting):xbmc.log('Kodi iOS setup set Elementum start buffer to 12 MB (was 20)',xbmc.LOGINFO)
   except Exception as error:xbmc.log('Kodi iOS Elementum defaults skipped: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
  try:
   if xbmc.getCondVisibility('System.HasAddon(script.elementum.burst)'):
    import bootstrap
    burst=xbmcaddon.Addon('script.elementum.burst')
    off=bootstrap.burst_providers(profile/'addon_data/service.kodi.ios.bootstrap/burst-providers-r1',burst.getSetting,burst.setSetting)
    if off:xbmc.log('Kodi iOS setup turned off search providers that never answer: '+', '.join(off),xbmc.LOGINFO)
  except Exception as error:xbmc.log('Kodi iOS Burst providers skipped: '+type(error).__name__,xbmc.LOGWARNING)
  # Board 07: the long-press menu without TMDb Helper's extra entries (owner, 2026-11-12).
  try:
   if xbmc.getCondVisibility('System.HasAddon(plugin.video.themoviedb.helper)'):
    import bootstrap
    helper=xbmcaddon.Addon('plugin.video.themoviedb.helper')
    off=bootstrap.tmdbhelper_context(profile/'addon_data/service.kodi.ios.bootstrap/tmdb-context-r1',helper.getSetting,helper.setSetting)
    if off:xbmc.log('Kodi iOS setup removed TMDb Helper long-press entries: '+', '.join(off),xbmc.LOGINFO)
    if bootstrap.tmdbhelper_trakt(profile/'addon_data/service.kodi.ios.bootstrap/tmdb-trakt-r1',helper.getSetting,helper.setSetting):xbmc.log('Kodi iOS setup kept Trakt as TMDb Helper\'s service',xbmc.LOGINFO)
    xbmcgui.Window(10000).setProperty(bootstrap.TRAKT_LATER,'True')
  except Exception as error:xbmc.log('Kodi iOS TMDb Helper menu skipped: '+type(error).__name__,xbmc.LOGWARNING)
  # Once per phone: folders the Deck config expects, phone-useless network discovery off (ISSUE-070).
  try:
   engine=xbmcaddon.Addon('plugin.video.elementum') if xbmc.getCondVisibility('System.HasAddon(plugin.video.elementum)') else None
   done=phone_housekeeping(profile,(engine.getSetting,engine.setSetting) if engine else None,api)
   if done:xbmc.log('Kodi iOS setup housekeeping: '+', '.join(done),xbmc.LOGINFO)
  except Exception as error:xbmc.log('Kodi iOS housekeeping skipped: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
  # Elementum videos you choose to keep land in Files › On My iPhone › Kodi › Kodi Downloads › Movies / TV Shows.
  # Umbrella only streams.
  try:
   folders=media_folders(updates.updates_folder(home).with_name('Kodi Downloads'))
   if xbmc.getCondVisibility('System.HasAddon(plugin.video.elementum)'):
    engine=xbmcaddon.Addon('plugin.video.elementum')
    if elementum_library(folders,engine.getSetting,engine.setSetting):xbmc.log('Kodi iOS setup filed Elementum downloads into Movies and TV Shows',xbmc.LOGINFO)
    try:
     import debrid_pick
     if elementum_prompts(debrid_pick.signed_in(),engine.getSetting,engine.setSetting):xbmc.log('Kodi iOS setup set the Elementum play-stop questions',xbmc.LOGINFO)
    except Exception as error:xbmc.log('Kodi iOS Elementum questions skipped: '+type(error).__name__,xbmc.LOGWARNING)
  except Exception as error:xbmc.log('Kodi iOS download folders skipped: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
  if result=='IN PROGRESS':
   restore(profile,api);xbmcgui.Dialog().ok(t('Setup interrupted'),t('Original files restored. Estuary remains available. Record this failure before retrying.'))
  elif not generated and xbmc.getSkinDir()==FUSE:
   # One repair per revision on old COMPLETE profiles; preserve owner preferences.
   ready=profile/'addon_data/service.kodi.ios.bootstrap/startup-ready.json'
   previous=json.loads(ready.read_text()) if ready.exists() else {}
   identity_ready=profile/'addon_data/service.kodi.ios.bootstrap/reimagined-skin-ready'
   if previous.get('revision')!=REVISION or navigation.get('changed_files') or not identity_ready.exists():
    prepare_generated(sync=False)
  if generated:
   ready=profile/'addon_data/service.kodi.ios.bootstrap/startup-ready.json'
   ready.parent.mkdir(parents=True,exist_ok=True);ready.write_text(json.dumps({'revision':REVISION,'host_contract_only':True,'device_verified':False})+'\n')
   # A finished first start leaves this mark too: without it the second start took the profile for an old one and did the whole set-up again (15 s and a skin reload, iPhone builds 1382 and 1384).
   if result!='IN PROGRESS':(ready.parent/'reimagined-skin-ready').write_text('1\n')
  if first_open and xbmc.getSkinDir()==FUSE:
   stage('sources')
  stage('complete')
 except Exception as error:
  diagnostics.log_exception(xbmc,'startup',error,stage=state['stage'])
  receipt=failure(error,state['stage']);dest=profile/'addon_data/service.kodi.ios.bootstrap/startup-error.json'
  dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(receipt,indent=2)+'\n')
  xbmc.log('Kodi iOS setup failed: '+json.dumps(receipt),xbmc.LOGERROR)
  xbmcgui.Dialog().ok(t('Kodi iOS Reimagined'),t('Automatic setup failed at ')+state['stage']+'. Settings and Recovery remain available. Report startup-error.json; do not share credentials.')
 finally:
  # On a first open that finished, the lock stays until the approved checklist page below has been shown and closed (never reload the skin under a person signing in).
  welcome_next=bool(first_open and state['stage']=='complete')
  try:
   import startup_timeline
   xbmc.log(startup_timeline.line(stage_times,time.monotonic()-begun,_IMPORT_SECONDS,bool(first_open),state['stage'] if state['stage']!='complete' else ''),xbmc.LOGINFO)
  except Exception as _e:__import__('quiet').note('startup timeline',_e)
  if not welcome_next:window.clearProperty(LOCK)
  if keys['changed'] or generated or '--recover' in sys.argv:invoke('Action(reloadkeymaps)')
  else:xbmc.log('Kodi iOS startup: keymaps unchanged, not reloaded',xbmc.LOGINFO)
  # Owner log 62675475 (iPhone 7, build 1074): the moment the lock above cleared (the checklist closed), the patched Fuse Home ran its own first-run work: script.skinvariables
  # update_xml 10.5 s, then a second skin reload, so Home showed no hero or rows for 10 to 15 s. Our set-up has already built the views and shortcuts and verified them,
  # so the flag Fuse looks for is set here and Fuse leaves them alone.
  if state['stage']=='complete' and xbmc.getSkinDir()==FUSE and not xbmc.getCondVisibility('Skin.HasSetting(Home.FirstRun)'):
   invoke('Skin.SetBool(Home.FirstRun)')
   xbmc.log('Kodi iOS startup: Fuse first-run flag set (views and shortcuts were built by set-up)',xbmc.LOGINFO)
  # Exactly one reload after verified generation, never during Keep Skin confirmation.
  if generated and state['stage']=='complete' and xbmc.getSkinDir()==FUSE:invoke('ReloadSkin()')
  # The Getting ready screen covers that reload too: it is closed once Home is showing again (or after 15 s), then the checklist page opens on its own thread.
  if ready_screen:
   for _ in range(60):
    if home_ready() or monitor.waitForAbort(0.25):break
   # Owner, 2026-12-06: Home must open with its hero and first row already made. Wait (at most 45 s) while the screen still covers it.
   rows_wait=time.monotonic()
   while first_open and not window.getProperty('KodiIOS.RowsReady') and time.monotonic()-rows_wait<45:
    if monitor.waitForAbort(0.5):break
   xbmc.log('Kodi iOS startup: Home rows %s after %.1f s'%('ready' if window.getProperty('KodiIOS.RowsReady') else 'not ready',time.monotonic()-rows_wait),xbmc.LOGINFO)
   if not welcome_next:ready_screen.finish()   # with the Welcome page next, the cover stays up until that page is on screen (owner 2026-12-22: Home flashed between the two)
  window.clearProperty('KodiIOS.FirstRun')
  if not welcome_next:uncover()
  if welcome_next:
   def welcome():
    window.clearProperty('KodiIOS.WelcomeShown')
    try:
     for _ in range(120):
      if home_ready():
       if onboarding_state.pending(welcome_folder):
        xbmc.log('Kodi iOS startup: first-run checklist page',xbmc.LOGINFO)
        threading.Timer(1.5,uncover).start()   # the checklist page has its own backdrop by then
        if ready_screen:
         def close_cover():   # the Welcome page draws its own black backdrop: take the cover down once it is up (at most 8 s)
          for _ in range(32):
           if window.getProperty('KodiIOS.WelcomeShown') or monitor.waitForAbort(0.25):break
          ready_screen.finish()
         threading.Thread(target=close_cover,daemon=True).start()
        import onboarding;onboarding.run()
       break
      if monitor.waitForAbort(0.25):return
    except Exception as error:diagnostics.log_exception(xbmc,'welcome',error)
    finally:
     uncover();window.clearProperty(LOCK)
     if ready_screen:ready_screen.finish()   # a no-op when the Welcome page already closed it below
   threading.Thread(target=welcome,daemon=True).start()
  setup_done.set()
  # After any reload has settled: the one-time calibration reset, then a quiet check for a newer build. In the
  # background (performance pass): the tab bar, Continue Watching and the rest below used to wait for these ten
  # seconds too (the glass bar appeared ~19 s after launch in the owner's log).
  def later():
   if xbmc.getSkinDir()!=FUSE or monitor.waitForAbort(10):return
   try:calibration.reset_once(profile,lambda command:xbmc.executebuiltin(command),xbmc.getCondVisibility,monitor.waitForAbort)
   except Exception as error:xbmc.log('Kodi iOS calibration reset skipped: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
   try:
    if xbmcaddon.Addon().getSettingBool('check_on_start'):updates.run(check_only=True)
   except Exception as error:xbmc.log('Kodi iOS update check skipped: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
  threading.Thread(target=later,daemon=True).start()
 # Trakt rows ("Recommended ... For You") stay hidden until Trakt is signed in (trakt_rows); checked once set-up is over, then every 30 s.
 def trakt_rows_loop():
  import trakt_rows,setup_state
  while not setup_done.is_set():
   if monitor.waitForAbort(2):return
  while not monitor.abortRequested():
   try:
    if window.getProperty(LOCK):   # build 971: this reloaded the skin 2 s after the first-run checklist opened and closed it; wait until set-up and the checklist are over
     if monitor.waitForAbort(3):return
     continue
    signed,present=setup_state.trakt_state(xbmc,xbmcaddon)
    if trakt_rows.sync(profile,signed):portrait.refresh_rows(xbmc,invoke,xbmcvfs.translatePath('special://skin/'),profile)
   except Exception as error:diagnostics.log_exception(xbmc,'trakt_rows',error)
   if monitor.waitForAbort(30):return
 threading.Thread(target=trakt_rows_loop,daemon=True).start()
 try:
  def _skip_intro():
   # The phones' Skip intro button (player/skip_intro_phone.py draws it): asleep until that file is there.
   try:import skip_intro_phone
   except ImportError:return None
   import skip_intro
   rpc=lambda method,params:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
   return skip_intro.in_kodi(xbmc,xbmcgui,xbmcvfs,rpc,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),lambda:airplay.playback_active(playback_lib,xbmcgui.Window(10000),time.time()))
  def _card_loop():
   mon=xbmc.Monitor();intro=_skip_intro()
   while True:
    began=time.monotonic()
    if mon.waitForAbort(1):break
    try:binger.tick(xbmc.getCondVisibility('Window.IsActive(videoosd)'))
    except Exception as _e:__import__('quiet').note('binge tick',_e)
    if intro:intro.tick()
    if time.monotonic()-began<0.5:time.sleep(0.5)      # a Monitor that answers at once (a test double) must not turn this into a busy loop
  threading.Thread(target=_card_loop,daemon=True).start()
 except Exception as error:xbmc.log('Kodi iOS binge: card loop not started (%s)'%type(error).__name__,xbmc.LOGWARNING)
 import slowdown
 playback_lib=airplay.cached_load(airplay.library_path(xbmcvfs.translatePath('special://xbmc/')))
 slowdown.configure(lambda:slowdown.play_reason(airplay.playback_active(playback_lib,xbmcgui.Window(10000),time.time()),xbmc.getCondVisibility('Player.Caching'),xbmc.getCondVisibility('Player.HasVideo'),xbmcgui.Window(10000).getProperty('KodiIOS.Open'),forced=slowdown.forced_until(xbmcgui.Window(10000).getProperty(slowdown.FORCE_PROPERTY)),sports=startup_gate.sports_now(sports_focus,xbmcgui.Window(10000),time.time)))   # ISSUE-309: an opening holds downloads too; Resume now (ISSUE-483) releases a mark that never became a video
 # Build 207: one thread asks Kodi; the downloads only read its answer (slowdown.reason).
 threading.Thread(target=slowdown.watch,args=(monitor.waitForAbort,),kwargs={'log':lambda m:xbmc.log(m,xbmc.LOGINFO)},daemon=True).start()
 # The bell in the hub headers: unread messages and whether a download or Drive upload runs. Each message also gets
 # its part of kodi.log, shown when it is tapped.
 threading.Thread(target=notices.publish,args=(window,profile,monitor.waitForAbort,lambda:xbmc.Player().isPlayingVideo()),
  kwargs={'log_path':os.path.join(xbmcvfs.translatePath('special://logpath/'),'kodi.log')},daemon=True).start()
 # The Transfers page's speed history (transfer_history): what each running job does, every 2 s, for its graph.
 def transfer_rates():
  import transfer_history,debrid_drive,prepare_downloads
  try:torrents=notices.torrent_list()
  except Exception:torrents=[]
  d=debrid_drive.load(profile)
  return transfer_history.activity(torrents,d.get('current'),prepare_downloads.load(profile).get('current'),d.get('lanes'))
 import transfer_history
 threading.Thread(target=defer(40,transfer_history.watch),args=(profile,transfer_rates,calm.waitForAbort),daemon=True).start()
 # Roadmap 1A.1: the app's own Drive streaming proxy (Library playback of Drive copies), started once Drive is signed in.
 def drive_proxy_loop():
  import drive_proxy,drivelibrary
  home_window=xbmcgui.Window(10000)
  while not monitor.abortRequested():
   try:
    drive,_=drivelibrary.client()
    if drive:
     def publish(port):
      if port:home_window.setProperty(drive_proxy.PROPERTY,str(port))
      else:home_window.clearProperty(drive_proxy.PROPERTY)
     # Playback cache (owner, 2026-11-20): Drive video blocks on the phone's temporary folder while it plays, filled in the background on Wi-Fi only,
     # wiped the moment playback stops (and at every start, so a crash leaves nothing).
     link=[0.0,'other',0.0]
     def wifi_ok():
      # owner log 6bc33738: the default route flipped to cellular for a moment (21:28:10) and every Drive fill stopped with the TV still on Wi-Fi.
      # A short flip is ridden out: cellular counts only after 30 s without having seen anything else.
      now=time.time()
      if now-link[0]>15:
       try:
        import cache_tune
        kind=cache_tune.link_kind()
       except Exception:kind='other'
       link[:]=[now,kind,now if kind!='cellular' else link[2]]
      return link[1]!='cellular' or now-link[2]<30
     # owner log f93a3233 (build 657): Play on TV stops Kodi's player, and this wiped the cache and the filler exactly when the converter began reading the
     # same Drive file. cast_cache.Keep keeps them while a TV is being fed and clears them once when it is over.
     import cast_cache
     def casting():
      now=time.time();return airplay.starting(home_window,now) or airplay.busy(home_window,now) or airplay.serve_busy(home_window,now)
     def clear_playback_cache():
      try:drive_proxy.clear_cache()
      except Exception as error:xbmc.log('Kodi iOS Drive cache: clear failed (%s)'%type(error).__name__,xbmc.LOGWARNING)
     keep=cast_cache.Keep(casting,lambda:xbmc.Player().isPlaying(),clear_playback_cache,lambda text:xbmc.log(text,xbmc.LOGINFO))
     class CacheCleaner(xbmc.Monitor):
      def onNotification(self,sender,method,data):
       if method=='Player.OnStop':keep.stopped()
     cleaner=CacheCleaner()   # kept referenced for the life of the service
     def cast_cache_loop():
      while not monitor.waitForAbort(cast_cache.RECHECK):keep.tick()
     threading.Thread(target=cast_cache_loop,daemon=True).start()
     cast_cache.DIAG.log=lambda text:xbmc.log(text,xbmc.LOGINFO);cast_cache.DIAG.state=drive_proxy.filler_state
     stall_seen=[None]
     def stall_who():
      # what else is reading the source while a segment is late: the phone's own player and the source cache (counters only)
      parts=[]
      try:
       player=xbmc.Player()
       parts.append('phone player %s'%('not playing' if not player.isPlaying() else 'paused at %.0f s'%player.getTime() if xbmc.getCondVisibility('Player.Paused') else t('PLAYING at %.0f s')%player.getTime()))
      except Exception:pass
      try:
       import remote_media
       stats=remote_media.stats(home_window)
       parts.append(cast_cache.source_note(stats,time.time(),stall_seen[0]));stall_seen[0]=dict(stats) if stats else None   # ISSUE-764
      except Exception:pass
      return '; '.join(parts)
     cast_cache.DIAG.who=stall_who   # one line every 30 s while a TV is fed
     pacing=cast_cache.Pacing(casting,lambda:int(home_window.getProperty(cast_cache.CUSHION_PROPERTY) or 0),lambda text:xbmc.log(text,xbmc.LOGINFO))
     drive_proxy.supervise(lambda port:drive_proxy.start(drive.token,port=port,hold=lambda:airplay.starting(home_window),   # roadmap 1G.3
                                   state_dir=profile/'addon_data/service.kodi.ios.bootstrap',log=lambda text:xbmc.log(text,xbmc.LOGINFO),   # 1A.3
                                   cache_dir=str(Path(xbmcvfs.translatePath('special://temp/'))/'drive-playback-cache'),wifi_ok=wifi_ok,pace=pacing),
                           monitor.waitForAbort,publish,lambda text:xbmc.log(text,xbmc.LOGINFO),
                           nudge=lambda port:home_window.getProperty(drive_proxy.DEAD)==str(port) and (home_window.clearProperty(drive_proxy.DEAD) or True))
     return
   except Exception as error:xbmc.log('Kodi iOS Drive proxy: not started (%s)'%type(error).__name__,xbmc.LOGWARNING)
   if monitor.waitForAbort(60):return
 threading.Thread(target=drive_proxy_loop,daemon=True).start()
 # Sports reminders (board C of the game page): a notification when a source appears for a game the owner asked about, and 15 minutes before it starts.
 def sports_reminder_loop():
  import sports_provider,sports_reminders
  def notify(title,text,action):
   notices.add(profile,'general',title,text,action=action)
   try:xbmcgui.Dialog().notification(title,text,xbmcgui.NOTIFICATION_INFO,6000)
   except Exception:pass
   if text==t('A source is ready. Tap to play.'):   # a real iPhone notification too (the "15 minutes before" one is scheduled with iOS when the reminder is set, so it is not repeated here)
    try:
     import native_notify
     native_notify.send(title,text,0,native_notify.ident_for('sport-source',title))
    except Exception:pass
  sports_reminders.watch(xbmcvfs.translatePath('special://profile/'),sports_provider.get,notify,monitor.waitForAbort,
                         log=lambda text:xbmc.log('Kodi iOS Sports '+text,xbmc.LOGINFO))
 threading.Thread(target=sports_reminder_loop,daemon=True).start()
 # Owner, 2026-12-06: what TVs and speakers can the phone see on the Wi-Fi? Logged once after launch and once ten minutes later (never while a video plays), for building AirPlay to the Samsung TV.
 def network_scan_loop():
  import network_scan
  log_line=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)
  for wait in (60,540):
   if monitor.waitForAbort(wait):return
   try:
    if xbmc.Player().isPlayingVideo():continue
    try:   # a VPN is the default route: the phone's "own address" is the tunnel's, and sweeping its /24 finds no TV (build 1086 log bcaeff06: 10.2.0.2)
     import vpn_hint,cache_tune
     if vpn_hint.current(cache_tune.local_address,cache_tune.interfaces)['state']=='tunnel':log_line('network scan: skipped, a VPN is the default route');continue
    except Exception:pass
    network_scan.scan(log_line,sweep=lambda hosts:network_scan.tcp_sweep(hosts,should_stop=lambda:monitor.abortRequested() or xbmc.Player().isPlayingVideo()))
   except Exception as error:log_line('network scan: failed (%s)'%type(error).__name__)
 threading.Thread(target=network_scan_loop,daemon=True).start()
 # Sources for live games are looked for ahead of time (owner, 2026-11-20), one search at a time, never while a video plays or a game page searches.
 def sports_prefetch_loop():
  import sports_provider,sports_sources_prefetch
  home=xbmcgui.Window(10000)
  launched=time.time()
  def busy():
   # Not while a video plays or a game page searches, and not until the owner has opened Sports this session (build 616: the search began 30 s after
   # launch, on the Home screen, and Crew's busy dialog covered it). Then for 3 hours.
   if xbmc.Player().isPlayingVideo() or home.getProperty('KodiIOS.SportsCrewOnlyLeague'):return True
   import sports_presence
   if not sports_presence.is_open(home):return True   # owner, build 1037 log dad8d2b8: searching goes on only while a Sports page is open, and starts again when one opens
   # Before Sports has been opened: from 30 s after launch, on Wi-Fi, so the first game's sources are ready when the owner gets there (sports_sources_prefetch.idle_for_search).
   try:
    import cache_tune
    wifi=cache_tune.link_kind()=='wifi'
   except Exception:wifi=False
   if xbmc.getCondVisibility('System.HasModalDialog'):return True   # a dialog (Crew's, a chooser) is up: not now
   if not xbmc.getCondVisibility('System.IdleTime(5)'):return True   # a finger touched the screen in the last 5 s: the pages draw first (owner, 2026-11-22, log 71e31b26: Sports pages took 2-5 s while the search ran back to back)
   try:moving=float(xbmc.getInfoLabel('System.FPS') or 0)>=15   # the screen is animating or being scrolled: the look waits for it to settle
   except ValueError:moving=False
   return moving or sports_sources_prefetch.idle_for_search(home.getProperty('KodiIOS.SportsSeen'),launched,time.time(),wifi)
  def poke():
   if home.getProperty('KodiIOS.SportsPoke'):
    try:opened=time.time()-float(home.getProperty('KodiIOS.SportsSeen') or 0)
    except ValueError:opened=99
    if opened<3:return False   # a Sports page is opening: it draws first (build 634 log: the hub's first frame took 1.6-1.9 s while the source search started with it)
    home.clearProperty('KodiIOS.SportsPoke');return True
   return False
  sports_sources_prefetch.watch(sports_provider.get,busy,monitor.waitForAbort,log=lambda text:xbmc.log('Kodi iOS Sports: '+text,xbmc.LOGINFO),poke=poke,paused=lambda:not __import__('sports_presence').is_open(home),first=sports_sources_prefetch.WARM_AFTER)
 threading.Thread(target=sports_prefetch_loop,daemon=True).start()
 # Safety net: a modal busy dialog nobody lowers is closed after 4 s unless a video is opening or playing (busy_watchdog.py).
 def busy_watchdog_loop():
  import busy_watchdog
  busy_watchdog.watch(lambda name:xbmc.getCondVisibility('Window.IsVisible(%s)'%name),
                      lambda:xbmc.getCondVisibility('Player.HasMedia') or xbmc.getCondVisibility('Player.Caching') or bool(xbmcgui.Window(10000).getProperty('KodiIOS.ContinueOpening')) or __import__('busy_hold').held(xbmcgui.Window(10000)),
                      lambda name:__import__('busy_hold').close_circle(xbmc,xbmcgui.Window(10000),name),monitor.waitForAbort,
                      log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),
                      loading=lambda:xbmc.getCondVisibility('Window.IsActive(videos) + String.StartsWith(Container.FolderPath,plugin://) + !Container.Content(seasons) + !Container.Content(episodes) + !Container.Content(movies) + !Container.Content(tvshows)'))
 threading.Thread(target=busy_watchdog_loop,daemon=True).start()
 # Settings > Notifications shows what iOS answered (notify_test.py); looked at every 30 s, written only when it changes.
 # The Settings setup card (docs/design/setup-items-in-settings-mockups.html): what the phone still needs, kept as Home window properties (setup_state.loop).
 def setup_card_loop():
  import setup_state;setup_state.loop(xbmc,xbmcgui,xbmcaddon,xbmcvfs,monitor)
 threading.Thread(target=setup_card_loop,daemon=True).start()
 # Settings > Notifications shows what iOS answered (notify_test.py); looked at every 30 s, written only when it changes
 def notify_status_step(shown=[None]):
  import native_notify,notify_test
  try:
   text=notify_test.status_text(native_notify.status())
   if text!=shown[0]:xbmcgui.Window(10000).setProperty(notify_test.PROP,text);shown[0]=text
  except Exception as _e:__import__('quiet').note('notify status',_e)
  return 30
 housekeeping.add('notify status',30,notify_status_step,first=0)
 # Elementum's "Buffering ..." box drawn as the app's own card (owner, 2026-12-03; torrent_card.py): the box stays open, the skin reads these properties.
 def torrent_card_loop():
   import time,torrent_card
   home=xbmcgui.Window(10000)
   watcher=torrent_card.Watcher(lambda:xbmc.getCondVisibility('Window.IsVisible(progressdialog)'),lambda:xbmc.getInfoLabel('Control.GetLabel(1)'),
                                lambda:xbmc.getInfoLabel('Control.GetLabel(9)'),home.setProperty,home.clearProperty,time.monotonic,log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),owned=lambda:bool(home.getProperty('IOSTorrent.Owner')))
   torrent_card.watch(watcher,monitor.waitForAbort)
 threading.Thread(target=torrent_card_loop,daemon=True).start()
 # Trakt's sign-in dialog as the app's sign-in page (trakt_patch.py): script.trakt arrives after install, so check now and every 10 minutes.
 def trakt_page_step():
  import trakt_patch
  def folder():
   return xbmcvfs.translatePath(xbmcaddon.Addon('script.trakt').getAddonInfo('path')) if xbmc.getCondVisibility('System.HasAddon(script.trakt)') else ''
  trakt_patch.ensure(folder,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
  return 600
 housekeeping.add('trakt page',600,trakt_page_step,first=0)
 # Version 1.1: Trakt is paused (its own scrobble / sync switches off, originals saved in watch-history-paused.json) while Simkl is the Watch history service in use, and put back when Trakt is
 # turned back on or Simkl signs out (watch_history_pause.py). Checked at start (a file left behind by a crash is put back) and every 15 s (the person switching Trakt's scrobbling back on by hand).
 def watch_history_pause_step():
  import watch_history_pause
  watch_history_pause.apply(str(profile/'addon_data/service.kodi.ios.bootstrap'),log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
  return 15
 housekeeping.add('watch history pause',15,watch_history_pause_step,first=0)
 # Roadmap 1C.1: "open timing" log line per video (tap to picture).
 import open_timing
 import cache_tune   # roadmap 1B.3: Kodi's cache read factor follows Wi-Fi / cellular, set as a video is about to open
 threading.Thread(target=open_timing.watch,args=(xbmcgui.Window(10000),lambda:xbmc.getCondVisibility('Player.HasVideo + Player.Playing'),
                  lambda text:xbmc.log(text,xbmc.LOGINFO),monitor.waitForAbort),
                  kwargs={'moving':lambda:xbmc.getCondVisibility('Player.Playing + !Player.Caching') and xbmc.Player().getTime()>0.4,'alive':lambda:xbmc.getCondVisibility('Player.HasVideo'),'on_open':lambda:cache_tune.apply(xbmc,str(profile),lambda text:xbmc.log(text,xbmc.LOGINFO),line=lambda:__import__('connection_speed').open_speeds().estimate(__import__('connection_speed').current_key())),
                          'probe':lambda:{'media':xbmc.getCondVisibility('Player.HasMedia'),'video':xbmc.getCondVisibility('Player.HasVideo')}},daemon=True).start()
 # DEC-039 V2: each video starts with its own Saturation (Picture menu: this video, its show, or the default).
 import picture as _picture,picture_page
 _sync=_picture.SaturationSync()
 def saturation_step():
  try:
   playing=xbmc.getCondVisibility('Player.HasVideo')
   command=_sync.step(playing,picture_page.playing_media(xbmc,xbmcgui.Window(10000)) if playing else {},_picture.load(str(profile)) if playing else {})
   if command:xbmc.executebuiltin(command)
  except Exception as error:xbmc.log('Kodi iOS picture: saturation not set (%s)'%type(error).__name__,xbmc.LOGWARNING)
  return 2
 housekeeping.add('saturation',2,saturation_step,first=2)
 # Check subtitle identity when each video starts, without opening the Subtitles menu.
 import subtitle_match
 threading.Thread(target=subtitle_match.run,args=(xbmc,xbmcgui,monitor),daemon=True).start()
 # Roadmap 3.5: one performance line a minute (list runs, opens, Drive proxy requests and seeks), only when something happened.
 import perf_summary,drive_proxy
 housekeeping.add('perf summary',60,perf_summary.stepper(xbmcgui.Window(10000),open_timing.take,
                  lambda:drive_proxy.CURRENT[0].stats.take() if drive_proxy.CURRENT else {},
                  lambda text:xbmc.log(text,xbmc.LOGINFO)))
 # Owner, 2026-11-20 (Sports Upcoming and Favourites flick choppily): the frame rate while a finger is on the screen, per window, one line a minute.
 import scroll_probe
 _probe=scroll_probe.Probe(lambda:xbmc.getInfoLabel('System.FPS'),lambda:not xbmc.getCondVisibility('System.IdleTime(1)'),
                           lambda:scroll_probe.page(xbmcgui.getCurrentWindowId(),xbmcgui.getCurrentWindowDialogId(),xbmc.getInfoLabel),lambda text:xbmc.log(text,xbmc.LOGINFO),
                           lambda:xbmc.getCondVisibility('Player.HasVideo'))
 threading.Thread(target=scroll_probe.watch,args=(_probe,monitor.waitForAbort),daemon=True).start()
 # page_cover: a covering page that died leaves its token behind; with no modal dialog open nothing covers, so the list is cleared (every 2 s).
 def cover_tidy():
  import page_cover
  home=xbmcgui.Window(10000)
  try:page_cover.tidy(home,xbmc.getCondVisibility('System.HasActiveModalDialog'))
  except Exception:pass
  return 2
 housekeeping.add('page cover tidy',2,cover_tidy)
 # Build 193: one status model for every page and the bell (work_state.py), every 2 s, with the reason stored.
 import work_state,slowdown
 # ISSUE-228 (owner: "cancel all upscaling isn't working"): the page's cancel / cancel all / order requests were applied only
 # when the worker next reached an AI Upscale pass, which waits behind every preparation. They are applied within seconds
 # here, except while a copy is being made (that copy sees the request itself and stops).
 def upscale_control():
  import upscale_queue
  while not monitor.waitForAbort(2):
   try:
    if not upscale_queue.RUNNING[0] and upscale_queue.has_pending(profile):
     data=upscale_queue.load(profile)
     if upscale_queue.apply_control(profile,data):upscale_queue.save(profile,data)
   except Exception as error:diagnostics.log_exception(xbmc,'upscale_control',error)
 threading.Thread(target=upscale_control,daemon=True).start()
 def work_inputs():
  import debrid_drive,prepare_downloads,preparation_runtime
  import transfer_speed
  phone=transfer_speed.phone_uploads(profile)
  prep=prepare_downloads.load(profile);flags=work_state.flags(profile)
  import problem_ignore
  need=prepare_downloads.problem_need(prep,problem_ignore.hidden_prep_ids(profile,prep))   # board E3, minus Don't Show Again
  if need:flags=dict(flags,needs=list(flags['needs'])+[need])
  return {'prep':prep,'runtime':preparation_runtime.read(profile),'debrid':debrid_drive.load(profile),
          'phone':phone,'torrents':notices.downloads(),
          'paused':{k:transfer_control.paused(profile,k) for k in transfer_control.KINDS},'slow':slowdown.reason(),
          **flags}
 threading.Thread(target=work_state.publish,args=(profile,work_inputs,monitor.waitForAbort),
                  kwargs={'every':1,'set_property':window.setProperty,'log':lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGWARNING)},daemon=True).start()
 # A torrent whose real name turns out to be another film (owner, build 156: Fall 2022 → Fall.2.Deadpoint.2026) is
 # stopped once Elementum knows its name, and explained in Notifications.
 import source_guard
 threading.Thread(target=source_guard.run,args=(window,notices.torrent_list,driveupload.remove_torrent,
  lambda title,text:notices.add(profile,'problem',title,text),monitor.waitForAbort),daemon=True).start()
 if os.name!='nt':      # Saved links to Google Drive on a phone (board v1.5/mobile-19); on Windows runtime.py starts it. drive_uploads gives it the account.
  try:
   import catalogue_service
   saving=globals()['CATALOGUE_SERVICE']=catalogue_service.Service(str(profile),monitor.abortRequested)
   threading.Thread(target=saving.run_saving,args=(monitor.waitForAbort,lambda text:xbmc.log('Kodi iOS '+str(text),xbmc.LOGINFO)),name='saved links',daemon=True).start()
  except Exception as error:diagnostics.log_exception(xbmc,'saved links',error)
 import library_watch
 threading.Thread(target=defer(20,library_watch.run),args=(xbmc,xbmcaddon,xbmcvfs,calm,profile),daemon=True).start()
 # ISSUE-287: no activity pill. Elementum Burst's error lines in Kodi's (invisible) background box still reach Notifications.
 import background_box
 housekeeping.add('burst errors',2,background_box.stepper(lambda:background_box.read_box(xbmc,xbmcgui),
  lambda text:notices.add(profile,'problem',t('Elementum Burst'),text)))
 # Add-on install progress for the add-on page (install_progress.py): Kodi's background box copied into Window(Home) properties.
 import install_progress
 housekeeping.add('install progress',3,install_progress.stepper(lambda:install_progress.read(xbmc,xbmcgui),window.setProperty,window.clearProperty))
 def thread_line():   # the before/after for ISSUE-696: logged a minute after start and every 5 minutes, same words as the search-start line
  import own_sources
  import last_run as _lr;xbmc.log('Kodi iOS threads: %d alive in the service%s; peak memory %d MB'%(threading.active_count(),own_sources.thread_names(threading,top=40),_lr.peak_mb()),xbmc.LOGINFO);return 300
 housekeeping.add('thread count',300,thread_line,first=60)
 import last_run   # a run cut off by iOS or a crash leaves no log line: this says so at the next start (iPhone 7 log 69da5afd)
 run_folder=str(profile/'addon_data/service.kodi.ios.bootstrap')
 told=last_run.report(last_run.read(run_folder))
 if told:xbmc.log('Kodi iOS '+told,xbmc.LOGINFO)
 run_build=diagnostics.build_info(root).get('build','')
 def run_beat():
  doing='playing' if xbmc.Player().isPlayingVideo() else ''
  if window.getProperty('IOSTorrent.Active'):doing='peer card: '+(window.getProperty('IOSTorrent.Title') or 'open')+' / '+(window.getProperty('IOSTorrent.Kicker') or '')[:30]
  last_run.beat(run_folder,build=run_build,screen=xbmc.getInfoLabel('System.CurrentWindow'),doing=doing,threads=threading.active_count());return 10
 housekeeping.add('run breadcrumb',10,run_beat,first=5)
 # Owner, 2026-12-07 ("add everything ... every ms"): what the screen shows and whether it answers (ui_probe.py). Kodi's debug log is the owner's own switch (System > Logging).
 import ui_probe
 _ui=ui_probe.Probe(xbmc.getInfoLabel,xbmc.getCondVisibility,lambda:(xbmcgui.getCurrentWindowId(),xbmcgui.getCurrentWindowDialogId()),xbmc.executebuiltin,xbmcgui.Window(10000),lambda text:xbmc.log(text,xbmc.LOGINFO))
 housekeeping.add('ui probe',2,_ui.step,first=4)
 import show_timing   # owner, build 1336: how long Starring, Crew, More Like This and Videos take under the episodes
 _show_times=show_timing.ShowTimes(xbmc.getInfoLabel,xbmc.getCondVisibility,lambda text:xbmc.log(text,xbmc.LOGINFO))
 # Its own thread, not the housekeeping one: while a video opens the screen thread can hold its answers back, and a housekeeping step stuck there blocked every other step (owner log 42a46ac1: "step show page timing has not returned for 19 s").
 def _show_times_loop():
  while not monitor.waitForAbort(1):
   try:_show_times.step()
   except Exception as _e:__import__('quiet').note('show page timing',_e)
 threading.Thread(target=_show_times_loop,name='show page timing',daemon=True).start()
 def _ui_guard():   # its own thread: the housekeeping thread can be the one that is stuck (ui_probe.guard)
  while not monitor.waitForAbort(3):
   try:_ui.guard()
   except Exception as _e:__import__('quiet').note('ui guard',_e)
 threading.Thread(target=_ui_guard,name='ui guard',daemon=True).start()
 # ISSUE-267, ISSUE-499: the add-ons the app patches stay its own copies. A repository update (at start, or one the owner runs from Add-on Updates
 # while the app is open) had hidden them; no copy ran. Checked at start, on every add-on notification, and every 5 minutes.
 def put_back():
  try:
   import pinned_addons
   write=lambda text:xbmc.log(text,xbmc.LOGINFO)
   pinned_addons.block_updates(pinned_addons.addons_database(xbmcvfs.translatePath('special://database/')),log=write)
   moved=pinned_addons.restore(xbmcvfs.translatePath('special://home/addons/'),xbmcvfs.translatePath('special://xbmc/addons/'),
                               xbmcvfs.translatePath('special://temp/shadowed-addons/'),log=write,keep=updates_of_ours.ours() if updates_of_ours else ())
   if moved:
    xbmc.executebuiltin('UpdateLocalAddons');monitor.waitForAbort(3)
    notices.add(profile,'general',t('Add-ons put back'),"%s had been updated from a repository without the app's fixes; the app's own copies are back. Restart Kodi iOS to finish."%
                ' and '.join({'plugin.googledrive':'Google Drive','script.module.clouddrive.common':'its library',
                              'plugin.video.elementum':'Elementum','script.elementum.burst':'Burst'}.get(a,a) for a,_,_ in moved))
  except Exception as error:diagnostics.log_exception(xbmc,'pinned_addons',error)
 put_back()
 import pinned_addons
 pinned_requests=pinned_addons.RefreshRequests()
 class AddonWatch(xbmc.Monitor):
  def onNotification(self,sender,method,data):
   if str(method).startswith('Addon.'):pinned_requests.request()
 addon_watch=AddonWatch()   # kept referenced for the life of the service
 def pinned_loop():
  import addon_outdated
  waiting=addon_outdated.Watch(xbmc,xbmcgui.Window(10000),xbmcvfs);failed=False
  while not monitor.waitForAbort(1):
   again=pinned_requests.due()
   if again:put_back()
   try:
    if os.name!='nt':waiting.step(again)      # the badges of add-on updates; a PC has its own count (windows_updates.py)
   except Exception as error:
    if not failed:diagnostics.log_exception(xbmc,'addon updates',error)
    failed=True
 threading.Thread(target=pinned_loop,daemon=True).start()
 # Kept Elementum videos go to Google Drive in the background, never during playback.
 try:
  if xbmcaddon.Addon().getSettingBool('drive_upload') or xbmcaddon.Addon().getSettingBool('prepare_downloads'):
   threading.Thread(target=keep_copying,args=(monitor,home,profile),daemon=True).start()
 except Exception as error:xbmc.log('Kodi iOS Drive upload unavailable: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
 # r6: the AirPlay stream's requests, CODECS and Apple's player events into kodi.log (owner build-133: sound only).
 try:
  path=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'))
  lib=airplay.cached_load(path)
  if lib is not None and hasattr(lib,'kodi_airplay_log'):
   import library_tools,airplay_diagnostics
   def slow_note(lines):
    # E18: a stream too slow for AirPlay says so once, instead of a long silent wait.
    if airplay.slow_source(lines,xbmcgui.Window(10000),time.time()):
     notices.note('problem',t('AirPlay: this stream is too slow'),t(airplay.SLOW_TEXT))
     xbmcgui.Dialog().notification('AirPlay',t(airplay.SLOW_TEXT),xbmcgui.NOTIFICATION_WARNING,10000)
   import airplay_recover
   def cast_stuck(position):
    airplay.let_go(lib,xbmcgui.Window(10000))
    notices.note('problem',t('AirPlay: the TV is not receiving'),t(airplay_recover.TEXT))
    xbmcgui.Dialog().notification('AirPlay',t(airplay_recover.TEXT),xbmcgui.NOTIFICATION_WARNING,10000)
   def cast_dropped(position):
    airplay.settle(xbmcgui.Window(10000))
    notices.note('problem',t('AirPlay: the TV connection dropped'),t(airplay_recover.RECONNECT_FAILED))
    xbmcgui.Dialog().notification('AirPlay',t(airplay_recover.RECONNECT_FAILED),xbmcgui.NOTIFICATION_WARNING,10000)
   def cast_reconnecting(position,number):
    xbmcgui.Dialog().notification('AirPlay',t(airplay_recover.RECONNECT_TEXT),xbmcgui.NOTIFICATION_INFO,6000)
   slow_watch=airplay_recover.SlowSource()
   def cast_slow(player,source):
    if slow_watch.observe(player,source):
     notices.note('problem',t('AirPlay: this stream is too slow'),t(airplay.SLOW_TEXT))
     xbmcgui.Dialog().notification('AirPlay',t(airplay.SLOW_TEXT),xbmcgui.NOTIFICATION_WARNING,10000)
   import airplay_next
   next_on_tv=airplay_next.Watch(lambda:threading.Thread(target=airplay_next.finished,args=(xbmcgui.Window(10000),xbmc.Player(),lambda:airplay.let_go(lib,xbmcgui.Window(10000)),monitor.waitForAbort),daemon=True).start())
   recover=airplay_recover.Recover(lambda position:airplay.restart(lib,xbmcgui.Window(10000),position,log=lambda m:xbmc.log('Kodi iOS '+m,xbmc.LOGINFO)),cast_stuck,lambda m:(xbmc.log('Kodi iOS '+m,xbmc.LOGINFO),__import__('airplay_timeline').event(m)),reconnecting=cast_reconnecting,dropped=cast_dropped,cast=lambda:airplay.press(xbmcgui.Window(10000)))
   threading.Thread(target=airplay_diagnostics.watch,args=(lib,profile,xbmcgui.Window(10000),lambda m:xbmc.log(m,xbmc.LOGINFO),monitor.waitForAbort),kwargs={'recover':recover,'address':xbmc.getIPAddress,'slow':cast_slow,'ended':next_on_tv.seen},daemon=True).start()
   # One line a second from pressing TV to the end of an AirPlay, in one section of the log (airplay_timeline.py; owner 2026-12-13).
   import airplay_timeline,remote_media
   def _tv_starting(home,now):
    try:return 0<=now-float((home.getProperty('KodiIOS.TV.Starting') or '').split('|',1)[0] or 0)<180
    except ValueError:return False
   def _timeline_facts():
    home=xbmcgui.Window(10000);now=time.time()
    try:pressed=now-float(home.getProperty('KodiIOS.AirPlay.Pressed') or 0)
    except ValueError:pressed=None
    if pressed is not None and not 0<=pressed<86400:pressed=None
    player=airplay_diagnostics.selected(airplay.health(lib),airplay_diagnostics.PLAYER)
    net=airplay_diagnostics.selected(airplay.network(lib,home) or {},airplay_diagnostics.NETWORK)
    live=bool(player.get('active')) or airplay.starting(home) or airplay.busy(home,now) or _tv_starting(home,now) or (pressed is not None and pressed<60)
    try:source=airplay_diagnostics.selected(remote_media.stats(home),airplay_diagnostics.SOURCE) if live else {}
    except Exception:source={}
    import transfer_control
    paused={'up':transfer_control.paused(profile,'up'),'conv':transfer_control.paused(profile,'conv')} if live else {}
    return {'active':live,'pressed':pressed,'stage':home.getProperty('KodiIOS.AirPlay.Stage'),'card':home.getProperty('KodiIOS.AirPlay.Card'),'player':player,'network':net,'source':source,'paused':paused}
   _timeline=airplay_timeline.Timeline(_timeline_facts,lambda text:xbmc.log(text,xbmc.LOGINFO),ended=lambda:(xbmcgui.Window(10000).clearProperty('KodiIOS.AirPlay.Pressed'),xbmcgui.Window(10000).clearProperty('KodiIOS.AirPlay.Card')))
   def _timeline_loop():
    while not monitor.waitForAbort(1):
     try:_timeline.step()
     except Exception as _e:__import__('quiet').note('airplay timeline',_e)
   threading.Thread(target=_timeline_loop,name='airplay timeline',daemon=True).start()
   threading.Thread(target=airplay.relay,args=(lib,lambda m:xbmc.log(m,xbmc.LOGINFO),monitor.waitForAbort),
                    kwargs={'keep':lambda lines:(recover.made(lines),airplay_timeline.native(lines),library_tools.note_airplay(profile,lines),airplay.activity(lines,xbmcgui.Window(10000),time.time()),
                                                  slow_note(lines))},daemon=True).start()
 except Exception as error:xbmc.log('Kodi iOS AirPlay log unavailable: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
 # Stays running for the rest of the session: Apple's AirPlay button in the top-right corner during playback.
 try:
  path=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'))
  if path and xbmcaddon.Addon().getSettingBool('airplay_button'):
   airplay.watch(airplay.cached_load(path),lambda:xbmc.getCondVisibility(airplay.PLAYING),monitor.waitForAbort)
 except Exception as error:xbmc.log('Kodi iOS AirPlay button unavailable: '+type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
 while not monitor.waitForAbort(60):pass
 last_run.stop(run_folder)   # Kodi is quitting: the next start reads this as a clean stop

def keep_copying(monitor,home,profile,run=None,wait=None):
 """ISSUE-269 (owner log b98d5fc2, build 421: the copy thread died at start and every download sat at "new" with no word):
 drive_uploads runs under this watchdog. If it stops with an error, one notice says so in plain words ("Downloads
 stopped") and it starts again after a pause (30 s, then up to 10 min), so a crash is never a silent freeze."""
 import xbmc
 try:
  import netwatch;netwatch.start()   # ISSUE-271: Wi-Fi <-> cellular is seen within seconds, not at the next copy run
 except Exception as _e:__import__('quiet').note('netwatch start',_e)
 run=run or drive_uploads;wait=wait or monitor.waitForAbort
 failures=0
 while True:
  try:
   run(monitor,home,profile);return            # it returns only when Kodi closes (or Drive is not set up)
  except Exception as error:
   failures+=1
   diagnostics.log_exception(xbmc,'drive_uploads',error)
   why=diagnostics.redact(error)[:140] if hasattr(diagnostics,'redact') else type(error).__name__
   notices.add(profile,'problem',t('Downloads stopped'),t("The download and upload service stopped (%s). It starts again by itself; if this keeps "
               "coming back, share the log.")%why,group='downloads-stopped')
   delay=min(600,30*2**min(failures-1,5))
   # ISSUE-282 (log 6cf2a4c5: "downloads stopped (NameError)" on every start, with no hint which name): the message too.
   xbmc.log('Kodi iOS Drive: downloads stopped (%s: %s); starting again in %d s (try %d)'%(type(error).__name__,diagnostics.redact(str(error))[:200],delay,failures),xbmc.LOGWARNING)
   if wait(delay):return


def drive_uploads(monitor,home,profile):
 """Download → upload → one-file preparation (build 193: slower, never stopped, while a video or AirPlay plays). Startup scan and new uploads share one queue/lock."""
 import urllib.parse,urllib.request,xbmc,xbmcaddon,xbmcgui,xbmcvfs
 import startup_gate   # the copier, the Drive lists and the preparation queue start late and wait while a Sports page is open (ISSUE-595)
 gate_window=xbmcgui.Window(10000)   # `home` here is the Kodi home folder (a Path), not the window: build 987 passed it and every deferred job died on `.getProperty`
 sports_focus,calm,defer=startup_gate.build(xbmc,monitor,gate_window,lambda:not gate_window.getProperty(LOCK) and not xbmc.Player().isPlaying(),time.time)
 # (slowdown.configure is also called in run(); this keeps the same rule here.)
 # Build 186 held the AllDebrid copies, the uploads and the conversion while AirPlay played. Build 193 (owner: "stuff
 # should ALWAYS be moving even if an AirPlay movie is playing, just slower"): nothing waits for playback any more; every
 # worker slows to a share of the line and the CPU (slowdown.py). Only the owner's Pause still holds.
 playback_lib=airplay.cached_load(airplay.library_path(xbmcvfs.translatePath('special://xbmc/')))
 airplay_busy=lambda:airplay.playback_active(playback_lib,xbmcgui.Window(10000),time.time())
 import slowdown
 slowdown.configure(lambda:slowdown.play_reason(airplay_busy(),xbmc.getCondVisibility('Player.Caching'),xbmc.getCondVisibility('Player.HasVideo'),xbmcgui.Window(10000).getProperty('KodiIOS.Open'),forced=slowdown.forced_until(xbmcgui.Window(10000).getProperty(slowdown.FORCE_PROPERTY)),sports=startup_gate.sports_now(sports_focus,xbmcgui.Window(10000),time.time)))   # ISSUE-309
 # What has nothing to do with Google Drive starts before the look for its add-on (31 December 2026: without that add-on no download to the phone or the PC ever began), once until Kodi
 # closes: the watchdog runs this function again after an error, and two workers would write one file. On a PC each attempt has a monitor of its own (runtime.py, WorkerMonitor) that ends with
 # the attempt; these jobs go by the one behind it, or a broken Drive add-on would end them every few minutes, a download under way with them.
 life=getattr(monitor,'kodi',monitor)
 def device_jobs():
  calm,defer=startup_gate.build(xbmc,life,gate_window,lambda:not gate_window.getProperty(LOCK) and not xbmc.Player().isPlaying(),time.time)[1:]
  log=lambda message:xbmc.log('Kodi iOS '+diagnostics.redact(message),xbmc.LOGINFO)
  # Version 1.1 (the phone too since 1.5): downloads sent to This PC / This iPhone are fetched here, one at a time, into Videos\Kodi Downloads (pc_downloads.py); the Library lists them when they are done.
  def pc_downloads_loop():
   import pc_downloads_worker
   pc_downloads_worker.run(str(profile/'addon_data/service.kodi.ios.bootstrap'),calm.waitForAbort,log,lambda error:diagnostics.log_exception(xbmc,'pc_downloads',error),life.abortRequested)
  threading.Thread(target=defer(40,pc_downloads_loop),daemon=True).start()
  # An iPad turns as it is held once the package has pages for that (tablet_turn.py); an iPhone leaves at its first lines, Windows and Android never begin it.
  def tablet_turn_loop():
   import tablet_turn
   try:tablet_turn.run(xbmc,xbmcvfs.translatePath('special://skin/'),life.waitForAbort,lambda:not gate_window.getProperty(LOCK),log)
   except Exception as error:diagnostics.log_exception(xbmc,'tablet_turn',error)
  if xbmc.getCondVisibility('System.Platform.IOS'):threading.Thread(target=tablet_turn_loop,daemon=True).start()
  # Version 1.1: signed in to Premiumize, the cloud's videos are in the Library like Drive's: the saved list is made now and scanned again when it is older than premiumize_library.TTL
  def premiumize_lists():
   import premiumize_library
   state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
   failed=0
   while not calm.waitForAbort(10 if not failed else min(300,60*failed)):
    try:
     done=premiumize_library.refresh_stale(state_dir)
     if premiumize_library.signed(state_dir):__import__('premiumize_account').refresh(state_dir)      # the Accounts row's used space and premium date
     failed=0
     if done:
      log('Library list refreshed from Premiumize cloud')
      xbmcgui.Window(10000).setProperty('KodiIOS.LibRefreshedAt',repr(time.time()))
    except Exception as error:
     failed+=1
     diagnostics.log_exception(xbmc,'premiumize_lists',error)
  threading.Thread(target=defer(30,premiumize_lists),daemon=True).start()
  # Version 1.1: downloads sent to Premiumize cloud: ask how far Premiumize is while one is open (premiumize_transfers.py); the pages read the saved rows. When one finishes the cloud's list is made again
  # at once, so the title is in the Library without waiting for the next scan.
  def premiumize_transfers_loop():
   import premiumize_transfers,premiumize_library,more_stream,notices,download_notice
   state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
   while not calm.waitForAbort(4):
    try:
     running=premiumize_transfers.open_jobs(premiumize_transfers.load(state_dir))
     download_notice.settle('premiumize',lambda:[download_notice.season_of(job) for job in running])
     if not running:continue
     api=more_stream.Premiumize(state_dir)
     import premiumize_cloud,download_fallback
     ended=premiumize_transfers.poll(state_dir,api.call,send=lambda digest,kind,title:premiumize_cloud.send(state_dir,digest,kind,title))      # a stuck or failed transfer is deleted and the next source is sent (download_fallback)
     for job,how in ended:
      name=premiumize_transfers.label(job)
      if how=='done':said=(t('In Premiumize cloud'),'%s \u00b7 in Library'%name)
      elif how=='switched':said=(download_fallback.trying(job),name)
      elif job.get('error')==download_fallback.FAILED_TEXT:said=(t(download_fallback.FAILED_HEAD),t('%s: Choose another source.')%name)
      else:said=(t("Premiumize couldn't finish it"),name)
      notices.note('download',*said)
      if how!='switched':
       download_notice.ended('premiumize',said[0],said[1],download_notice.season_of(job),failed=(how!='done'))
     if any(how=='done' for _,how in ended):
      premiumize_library.refresh(state_dir)
      __import__('premiumize_account').refresh(state_dir,force=True)      # the Accounts row's "used" space moved; its ten-minute copy would show the old size
      xbmcgui.Window(10000).setProperty('KodiIOS.LibRefreshedAt',repr(time.time()))
      log('Library list refreshed from Premiumize cloud (a transfer finished)')
    except Exception as error:
     diagnostics.log_exception(xbmc,'premiumize_transfers',error)
  threading.Thread(target=defer(35,premiumize_transfers_loop),daemon=True).start()
  # Version 1.1, "Simkl alongside Trakt": the worker is shared with the PC (simkl_worker.py). It does nothing until Simkl is signed in.
  def simkl_loops():
   import simkl_worker,notices,xbmcaddon
   simkl_worker.run(xbmc,xbmcvfs,xbmcaddon,calm,str(profile/'addon_data/service.kodi.ios.bootstrap'),log,lambda head,text:notices.note('info',head,text),lambda error:diagnostics.log_exception(xbmc,'simkl',error))
  if os.name!='nt':threading.Thread(target=defer(45,simkl_loops),daemon=True).start()      # a PC's runtime.py starts its own: here it would run twice (each film marked twice)
  # A chosen language's audio track, as on the PC (audio_language.py). English changes nothing; subtitles stay with the phone's own memory (portrait.py, `started`).
  def audio_language_loop():
   import audio_language
   try:audio_language.watch(xbmc,xbmcgui,xbmcvfs,life.waitForAbort,str(profile/'addon_data/service.kodi.ios.bootstrap'),log,subtitles=False)
   except Exception as error:diagnostics.log_exception(xbmc,'audio_language',error)
  if os.name!='nt':threading.Thread(target=defer(20,audio_language_loop),daemon=True).start()      # a PC's runtime.py starts its own: here it would run twice
  # Trakt's full sync every 12 hours, as on the PC (trakt_twice.py). It asks nothing until Trakt is signed in and in use.
  def trakt_sync_loop():
   import trakt_twice
   try:trakt_twice.run(xbmc,calm,str(profile/'addon_data/service.kodi.ios.bootstrap'),log)
   except Exception as error:diagnostics.log_exception(xbmc,'trakt_twice',error)
  if os.name!='nt':threading.Thread(target=defer(60,trakt_sync_loop),daemon=True).start()      # a PC's runtime.py starts its own: here it would run twice
 if getattr(drive_uploads,'jobs_of',None) is not life:drive_uploads.jobs_of=life;device_jobs()
 if not xbmc.getCondVisibility('System.HasAddon(plugin.googledrive)'):      # not `return`: a PC would take that for a fault and run it again and again. The add-on may still come
  while not xbmc.getCondVisibility('System.HasAddon(plugin.googledrive)'):
   if monitor.waitForAbort(60):return
 # ISSUE-267 / ISSUE-270: the app's patched copy first, whatever Kodi resolved, and nothing left from a moved copy.
 import pinned_addons;pinned_addons.use_clouddrive(xbmcaddon,xbmcvfs)
 from clouddrive.common.account import AccountManager
 try:from clouddrive.common.remote.request import tls_context
 except ImportError:
  # An unpatched clouddrive (a repository update): copies must still run, not stop for good (ISSUE-267).
  xbmc.log('Kodi iOS Drive: clouddrive has no tls_context (not the app\'s patched copy); using a plain one',xbmc.LOGWARNING)
  def tls_context(mode=None):
   import ssl
   try:
    import certifi;return ssl.create_default_context(cafile=certifi.where())
   except Exception:return ssl.create_default_context()
 import remote_media
 drive_addon=xbmcaddon.Addon('plugin.googledrive')
 accounts=AccountManager(xbmcvfs.translatePath(drive_addon.getAddonInfo('profile')))
 import drive_target;accounts.get_accounts=drive_target.ordered(accounts.get_accounts)   # the downloads account first: uploads, copies, the library and the proxy all take "the first account"
 native=None;native_reader=None;native_copier=None
 try:
  import native_http   # airplay is the module imported at the top; importing it here made it local (build-232 crash)
  path=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'))
  native_lib=airplay.load(path) if path else None
  native=native_http.sender(native_lib);native_reader=native_http.opener(native_lib)
  native_copier=native_http.copier(native_lib)
 except Exception as error:xbmc.log('Kodi iOS Drive: system networking unavailable (%s)'%type(error).__name__,xbmc.LOGWARNING)
 xbmc.log('Kodi iOS Drive: uploads use %s'%('system networking' if native else 'Python networking'),xbmc.LOGINFO)
 xbmc.log('Kodi iOS Drive: media reads use %s'%('system networking' if native_reader else 'Python networking'),xbmc.LOGINFO)
 # ISSUE-281: the broker keeps a source Kodi still has open (paused too), so Resume never meets a closed address.
 try:remote_media.start(monitor,xbmcgui.Window(10000),context=tls_context(),open_url=native_reader,
                        playing=lambda:xbmc.Player().getPlayingFile() if xbmc.getCondVisibility('Player.HasVideo') else '')
 except Exception as error:diagnostics.log_exception(xbmc,'media_source_bridge',error)
 # ISSUE-259: read the start and the index of a video playing in Kodi (Wi-Fi only) so a later Play on TV starts sooner.
 if airplay.converts(playback_lib):
  def playing_file():
   try:return xbmc.Player().getPlayingFile() if xbmc.getCondVisibility('Player.HasVideo') else ''
   except Exception:return ''
  import cache_tune
  threading.Thread(target=remote_media.watch,args=(xbmcgui.Window(10000),playing_file,
                   lambda:xbmc.getCondVisibility('Player.Playing + !Player.Caching'),lambda:cache_tune.link_kind()=='wifi',
                   monitor.waitForAbort),kwargs={'log':lambda text:xbmc.log(text,xbmc.LOGINFO)},daemon=True).start()
 send=driveupload.sender(tls_context(),log=lambda message:xbmc.log(message,xbmc.LOGINFO),native=native)
 def refresh(refresh_token):
  from urllib.error import HTTPError as direct_error
  try:
   from clouddrive.common.remote import google_direct as direct_signin
   if not direct_signin.owns(refresh_token):
    status,answer=401,'{}'
   else:
    try:status,answer=200,json.dumps(direct_signin.refresh(refresh_token))
    except direct_error as error:status,answer=error.code,'{}'
  except ImportError:status,answer=401,'{}'
  home_window=xbmcgui.Window(10000)
  if status==200:home_window.clearProperty('KodiIOS.DriveSignedOut')
  elif status in (400,401):home_window.setProperty('KodiIOS.DriveSignedOut',__import__('accounts').token_mark(refresh_token))   # `accounts` here is Drive's account store: the app's own accounts module by name   # a failed open says why (ios_watch_dialog.drive_note); signing in again saves a new token and the next refresh clears it
  if status!=200:
   try:code=str((json.loads(answer) or {}).get('error') or '')[:60]
   except Exception:code=''
   xbmc.log('Kodi iOS Drive: sign-in refresh answered HTTP %s%s'%(status,' (%s)'%code if code else ''),xbmc.LOGINFO)   # HTTP status only; never tokens or provider response text
   raise driveupload.refresh_error(status)
  return json.loads(answer)
 drive=driveupload.Drive(driveupload.token_source(accounts.get_accounts,accounts.save_account,refresh),send)
 drive.copy_piece=native_copier
 drive.scope=drive_target.saved
 try:
  import catalogue_sync_worker
  catalogue_owner=globals().get('CATALOGUE_SERVICE')
  if catalogue_owner is not None:catalogue_owner.attach_drive(
   lambda account:catalogue_sync_worker.account_client(account,accounts.get_accounts,accounts.save_account,refresh,send),
   lambda:drive_target.target_id(accounts.get_accounts()))
 except Exception as error:xbmc.log('Kodi saved sources: sync unavailable (%s)'%type(error).__name__,xbmc.LOGWARNING)
 root=str(updates.updates_folder(home).with_name('Kodi Downloads'))
 state=str(profile/'addon_data/service.kodi.ios.bootstrap/drive-uploads.json')
 # Downloads through AllDebrid go straight to Drive (debrid_drive): its own loop, so a long copy never holds up the
 # phone-to-Drive uploads or preparation below, and it runs during playback too (network only, no phone storage).
 link_seen=[0.0,'other']
 def wifi_only_hold():
  """E15: True while 'Copy downloads to Google Drive only on Wi-Fi' is on and the phone is on cellular (checked at most
  every 15 s; an unknown link never holds)."""
  try:
   if not xbmcaddon.Addon().getSettingBool('copy_wifi_only'):return False
   import cache_tune
   if time.time()-link_seen[0]>15:link_seen[:]=[time.time(),cache_tune.link_kind()]
   return link_seen[1]=='cellular'
  except Exception:return False
 cell_state={}
 def slow_cell_hold():
  """ISSUE-484: on cellular the copy crawled (0.03-0.2 MB/s) and used mobile data for nothing: it waits for Wi-Fi."""
  try:
   import cache_tune,debrid_drive
   rate=sum(float(l.get('rate_own') or l.get('rate') or 0) for l in debrid_drive.uploads(profile))
   return debrid_drive.slow_cellular(cell_state,cache_tune.link_kind(),rate,time.time())
  except Exception:return False
 def debrid_loop():
  import alldebrid,debrid_account,debrid_drive,prepare_downloads,transfer_control
  delay=10
  def remember_shows(jobs):
   try:
    import drivelibrary
    state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
    return debrid_drive.remember_shows(profile,jobs,lambda names,tmdb:drivelibrary.remember_show(state_dir,names,tmdb))
   except Exception as error:diagnostics.log_exception(xbmc,'remember_show',error)
  # Roadmap 2.2: copies finished by earlier builds get their show's TMDb id once too.
  if remember_shows(debrid_drive.load(profile).get('jobs') or []):
   driveupload.invalidate_library(str(profile/'addon_data/service.kodi.ios.bootstrap'))
  # Build 224: pauses carried over from earlier builds are lifted once; AirPlay's pause ends with AirPlay.
  try:
   lifted=transfer_control.reset_once(profile)
   if lifted:
    xbmc.log('Kodi iOS transfers: build 224 resumed paused %s'%', '.join(lifted),xbmc.LOGINFO)
    notices.note('info',t('Downloads resumed'),t('Uploads to Google Drive were paused from an earlier build; they are running again.'))
  except Exception as error:xbmc.log('Kodi iOS transfers: pause reset skipped: %s'%diagnostics.error_text(error),xbmc.LOGWARNING)
  quiet=[None]
  elementum_down=[0]
  def nap(seconds):
   # ISSUE-208: a Cancel or Cancel All wakes the copier within a second instead of after its wait (20-300 s).
   end=time.time()+seconds
   while time.time()<end:
    if calm.waitForAbort(min(1,max(0.1,end-time.time()))):return True
    try:
     if transfer_control.cancelled_copies(profile):return False
    except Exception as _e:__import__('quiet').note('cancelled copies check',_e)
   return False
  while not nap(delay):
   delay=20
   try:
    # ISSUE-770: the native lib is not active until the TV plays, so the pause set at the start was lifted 9 s in (log 7dbb806d); a start in progress counts as busy
    _w=xbmcgui.Window(10000);lifted=transfer_control.release_airplay(profile,airplay_busy() or airplay.starting(_w) or airplay.busy(_w,time.time()),quiet_since=quiet)
    if lifted:
     xbmc.log('Kodi iOS transfers: AirPlay is over, resumed %s'%', '.join(lifted),xbmc.LOGINFO)
     notices.note('info',t('Uploads running again'),t('AirPlay is over, so downloads and uploads to Google Drive continue.'))
   except Exception as error:xbmc.log('Kodi iOS transfers: AirPlay pause check failed: %s'%diagnostics.error_text(error),xbmc.LOGWARNING)
   try:
    import debrid_pick;token=debrid_pick.signed_in()   # AllDebrid or TorBox signed in (the name `token` stays; it is only a yes/no here)
   except Exception:token=''
   # A version played from the source page keeps downloading onto the phone after playback (Elementum's keep
   # downloading): once nothing plays, AllDebrid takes it to Drive and Elementum drops it (owner, build 160).
   import work_state
   work_state.need('alldebrid_key',not token and debrid_drive.active(profile))
   work_state.need('uploads_paused',transfer_control.paused(profile,'up') and debrid_drive.active(profile),profile)
   if token and accounts.get_accounts():
    try:
     import p2p_streams      # a stream's own torrent is no download, and while a P2P start runs nothing is taken from the engine
     _others=p2p_streams.split(notices.torrent_list(),str(profile/'addon_data/service.kodi.ios.bootstrap'))[1]
     for tid in debrid_drive.adopt(profile,_others,xbmc.Player().isPlayingVideo() or p2p_streams.starting(xbmcgui.Window(10000))):
      driveupload.remove_torrent(tid);xbmc.log('Kodi iOS AllDebrid to Drive: took %s from Elementum'%tid,xbmc.LOGINFO)
     elementum_down[0]=0
    except Exception as error:
     # Build 615 log: Elementum's list was asked for every 20 s and failed every time. Ask less and less often while it does not answer
     # (20 s, 40, 80 ... at most 5 minutes) and log the failure once, then every tenth time.
     elementum_down[0]+=1
     delay=min(300,20*2**min(elementum_down[0],4))
     if elementum_down[0]==1 or elementum_down[0]%10==0:
      xbmc.log('Kodi iOS AllDebrid to Drive: Elementum list unavailable (%s), asking again in %d s'%(type(error).__name__,delay),xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
   try:
    def ready_to_watch(item_id):return prepare_downloads.playback_ready(profile,prepare_downloads.metadata(drive,item_id))
    item_id=debrid_drive.next_watch(profile,ready_to_watch,xbmc.Player().isPlayingVideo())
    if item_id:
     import drivelibrary
     found=accounts.get_accounts();account=next(iter(found.values()))
     drives=account.get('drives') or [];driveid=(drives[0].get('id') if drives else None) or account.get('id')
     xbmc.executebuiltin('PlayMedia(%s)'%drivelibrary.play_url(driveid,item_id))
   except Exception as error:xbmc.log('Kodi iOS watch after preparation: %s'%type(error).__name__,xbmc.LOGWARNING);diagnostics.log_exception(xbmc,'service',error)
   import download_notice
   download_notice.settle('drive',lambda:[str(job.get('batch') or '') for job in debrid_drive.load(profile).get('jobs') or [] if job.get('status') in ('new','fetching','copying')])
   if not debrid_drive.active(profile) or not accounts.get_accounts():continue
   # E15: Copy only on Wi-Fi (Transfer settings): on cellular the copies wait, the card says so.
   if wifi_only_hold():
    debrid_drive.hold(profile,'wifi');delay=60;continue
   if slow_cell_hold():
    debrid_drive.hold(profile,'slow_cell');delay=30;continue
   debrid_drive.hold(profile,'')
   try:
    def drive_said(kind,title,text,group=''):
     notices.add(profile,kind,title,text,group=group)
     if kind in ('drive','problem'):   # it ended: the phone or the PC says it too, a season once
      import download_notice
      download_notice.ended('drive',title,text,group,failed=(kind=='problem'))
    def done(job):
     remember_shows([job])
     try:   # DEC-047 board D: a Better Version saved; the old file goes to Drive's Trash
      import better_version,drivelibrary
      better_version.finished(profile,job,lambda i:drivelibrary.trash(drive,i),lambda ids:prepare_downloads.forget(profile,ids),
                              log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
     except Exception as error:xbmc.log('Kodi iOS better version: %s'%type(error).__name__,xbmc.LOGWARNING)
     driveupload.invalidate_library(str(profile/'addon_data/service.kodi.ios.bootstrap'))
     prepare_downloads.request_check(profile)   # preparation for Kodi and AirPlay picks it up from Drive
    def ready_copy(with_link,name,size,parent,going,progress,key,quality=''):
     # F1 (PR #24): made ready while it copies, with the preparation queue's converter and Drive stream. None: plain copy.
     try:q=preparation
     except NameError:return None
     if q is None:return None
     addon=xbmcaddon.Addon()
     import debrid_ready,slowdown
     if not addon.getSettingBool('prepare_downloads') or not addon.getSettingBool('prepare_while_copying'):
      debrid_ready.check_quality(q,with_link,key,going,quality)   # ISSUE-236: a plain copy is checked too
      return None
     return debrid_ready.copy(q,profile,with_link,name,size,parent,going,progress,key,
                              log=lambda text:xbmc.log('Kodi iOS AllDebrid: '+diagnostics.redact(text),xbmc.LOGINFO),hold=slowdown.holding,
                              quality=quality)
    delay=debrid_drive.step(profile,debrid_pick.drive_api(profile/'addon_data'/'service.kodi.ios.bootstrap',lambda text:xbmc.log('Kodi iOS debrid: '+text,xbmc.LOGWARNING)),drive,drive_said,ready_copy=ready_copy,
                            keep_going=lambda:not monitor.abortRequested() and not transfer_control.paused(profile,'up') and not wifi_only_hold() and not slow_cell_hold(),on_done=done,
                            cancelled=lambda:transfer_control.cancelled_copies(profile),
                            forget=lambda h:transfer_control.clear_cancelled(profile,h),
                            log=lambda text:xbmc.log('Kodi iOS AllDebrid: '+text,xbmc.LOGWARNING)) or 20
   except alldebrid.Problem as problem:
    diagnostics.log_exception(xbmc,'alldebrid_to_drive',problem)
    notices.add(profile,'problem',t("Couldn't download to Google Drive"),str(problem));delay=300
   except Exception as error:
    diagnostics.log_exception(xbmc,'alldebrid_to_drive',error);delay=60
 threading.Thread(target=defer(30,debrid_loop),daemon=True).start()
 # Roadmap 1A.1 (ISSUE-167): measure how long Python threads wait for the interpreter, only while a copy runs.
 def interpreter_wait():
  import interpreter_probe,debrid_drive
  while not monitor.waitForAbort(30):
   try:
    if not debrid_drive.active(profile):continue
    interpreter_probe.run(lambda:monitor.abortRequested() or not debrid_drive.active(profile),
                          lambda median,p95,n:xbmc.log('Kodi iOS interpreter wait: median %.1f ms, p95 %.1f ms (%d samples)'%(median,p95,n),xbmc.LOGINFO))
   except Exception as error:diagnostics.log_exception(xbmc,'interpreter_probe',error)
 threading.Thread(target=interpreter_wait,daemon=True).start()
 # Build 192 (owner: Library › Movies "takes a few seconds"): the page shows the saved Drive lists at once; they are
 # listed again here when older than 5 minutes or marked stale after an upload or a conversion.
 drive_health={'ok':True,'checked':0,'error':''}   # DEC-052 item 4: the health line every Library page shows
 def library_lists():
  import drivelibrary
  state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
  while not calm.waitForAbort(10):
   try:
    if not accounts.get_accounts():continue
    done=drivelibrary.refresh_stale(state_dir)
    if done:log('Library lists refreshed from Google Drive: %s'%', '.join(done))
    if done:xbmcgui.Window(10000).setProperty('KodiIOS.LibRefreshedAt',repr(time.time()))   # page_watch names a folder change that follows a refresh
    if any(slot.startswith('tv:') for slot in done):   # ISSUE-329: Drive problems reach Notifications
     try:
      import library_delete
      library_delete.notify_drive_problems(drivelibrary.load_json(os.path.join(state_dir,'drive-library.json'),{}),
                                           os.path.join(state_dir,'drive-problems-seen.json'),
                                           lambda title,text,action:notices.add(profile,'problem',title,text,action))
     except Exception as error:diagnostics.log_exception(xbmc,'drive_problems',error)
    drive_health.update(ok=True,checked=time.time(),error='')
   except (driveupload.SignedOut,driveupload.RefreshBusy):monitor.waitForAbort(60)   # the uploads loop tells the owner
   except Exception as error:
    # ISSUE-276 (log 8d661d6e: this failed 207 times and every page kept old numbers in silence): the index says so.
    drive_health.update(ok=False,error=t("Can't reach Google Drive"))
    diagnostics.log_exception(xbmc,'library_lists',error)
 threading.Thread(target=defer(25,library_lists),daemon=True).start()
 # PC #119 hot fix 5 (Windows only): posters of new Drive titles were grey until the Library page had been open 15 s or more (the page asks TMDb 6 titles per 15 s, and only while
 # it is open). This fetches them in the background as soon as a title is in the saved Drive lists, so the page opens with its posters. Not while a video plays. The iPhone is unchanged.
 def library_art_prefetch():
  import drivelibrary,urllib.request
  import web_name
  state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
  art_path=os.path.join(state_dir,'drive-library-art.json')
  def get(url):
   with web_name.urlopen(url,timeout=5) as response:return response.read(1024*1024)
  while not calm.waitForAbort(12):
   try:
    if not accounts.get_accounts() or xbmc.Player().isPlayingVideo():continue
    lib=drivelibrary.load_json(os.path.join(state_dir,'drive-library.json'),{})
    cache=drivelibrary.load_json(art_path,{});before=dict(cache);began=time.time();asked=0
    key=drivelibrary.tmdb_key(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')))
    if not key:continue
    for slot,kind in (('movie:','movie'),('tv:','tv')):
     for entry in (lib.get(slot) or {}).get('entries') or []:
      title=entry.get('title') or '';year=(entry.get('year') or '') if kind=='movie' else ''
      if not title or '%s:%s:%s'%(kind,title.lower(),year) in cache:continue
      if time.time()-began>30 or xbmc.Player().isPlayingVideo() or calm.waitForAbort(0):break
      asked+=1;drivelibrary.artwork(kind,title,year,key,cache,get)
    updates={k:v for k,v in cache.items() if k not in before or before[k]!=v}
    if updates:
     latest=drivelibrary.load_json(art_path,{});latest.update(updates);drivelibrary.save_json(art_path,latest)
     xbmc.log('Kodi iOS Library posters fetched ahead: %d asked, %d stored, %.1f s'%(asked,len(updates),time.time()-began),xbmc.LOGINFO)
   except Exception as error:diagnostics.log_exception(xbmc,'library_art_prefetch',error)
 if os.name=='nt':threading.Thread(target=defer(40,library_art_prefetch),daemon=True).start()
 # Owner (2026-11-25): tapping outside the Resume / Play from beginning menu took them out of the show. One line whenever the page's folder changes, with what was going on (page_watch.py).
 def page_watch_loop():
  import page_watch
  state={};home=xbmcgui.Window(10000)
  while not monitor.waitForAbort(0.5):
   try:
    if not xbmc.getCondVisibility('Window.IsActive(videos)'):
     state['path']=None;continue   # the first reading after coming back is only remembered
    try:refreshed=float(home.getProperty('KodiIOS.LibRefreshedAt') or 0)
    except ValueError:refreshed=0.0
    line=page_watch.step(state,time.time(),xbmc.getInfoLabel('Container.FolderPath'),xbmc.getCondVisibility('Window.IsVisible(contextmenu)'),
                         xbmc.getInfoLabel('Container.Content'),refreshed)
    if line:xbmc.log(line,xbmc.LOGINFO)
   except Exception as error:diagnostics.log_exception(xbmc,'page_watch',error)
 threading.Thread(target=page_watch_loop,daemon=True).start()
 def thread_census():
  # Owner log 65351c47 (iPhone 7): the phone refused new threads at about 38 alive. Once, a minute after start, say which loops hold the service's threads.
  if monitor.waitForAbort(60):return
  try:
   import own_sources
   xbmc.log('Kodi iOS threads: %d alive in the service%s'%(threading.active_count(),own_sources.thread_names(threading,top=40)),xbmc.LOGINFO)
  except Exception as _e:__import__('quiet').note('thread count line',_e)
 threading.Thread(target=thread_census,daemon=True).start()
 # DEC-052 (PR #27): one Library index every screen reads, rebuilt when its inputs change; the counter property makes
 # open pages redraw at once.
 import library_index
 threading.Thread(target=library_index.publish,args=(profile,monitor.waitForAbort),
                  kwargs={'set_property':xbmcgui.Window(10000).setProperty,'drive_health':lambda:dict(drive_health),   # ISSUE-282: not `window` (NameError)
                          'log':lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGWARNING),
                          'note':lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)},daemon=True).start()
 # Build 193: "idle" only means Kodi is not closing (build-192 log: one busy look made the queue wait 120 s).
 idle=lambda:not monitor.abortRequested() and not sports_focus()   # a new preparation or scan does not start while a Sports page is open
 log=lambda message:xbmc.log('Kodi iOS '+diagnostics.redact(message),xbmc.LOGINFO)
 import library_scan,prepare_downloads,work_state
 preparation=None
 def preparation_queue():
  if os.name=='nt':
   # PC #119: Windows has no native iPhone converter; ffmpeg (packed by scripts/windows_ffmpeg.py) writes a plain MP4 with the index first, which Kodi opens in one read.
   import windows_convert
   native=windows_convert.load(xbmcvfs.translatePath,os.path.join(str(profile),'addon_data','service.kodi.ios.bootstrap','prepare-tmp'),listing=True)
  else:
   path=airplay.library_path(xbmcvfs.translatePath('special://xbmc/'))
   if not path:raise RuntimeError('AirPlay preparation framework is missing')
   native=prepare_downloads.Native(airplay.load(path))
  # r25 (owner, build 178): "keep our audio only and original if different": Kodi's audio language (or Kodi's own).
  def setting(name):
   try:return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Settings.GetSettingValue','params':{'setting':name}}))).get('result',{}).get('value','')
   except Exception:return ''
  languages=prepare_downloads.audio_languages(setting('locale.audiolanguage'),setting('locale.language'))
  native.set_audio_languages(languages)
  # Owner (build 180): "only keep english subtitles": the same language for subtitles (and untagged ones).
  native.set_subtitle_languages(languages)
  xbmc.log('Kodi iOS preparation: audio kept: the original track%s; subtitles kept: %s'%(' and '+languages if languages else ' and every other one',languages or 'all'),xbmc.LOGINFO)
  diagnostics.event(log,'preparation','capabilities',streams=native.streams,hdr=native.hdr,outputs=native.outputs,image_subtitles=native.keeps_image_subs,
                    dvd_subtitles=getattr(native,'keeps_dvd_subs',False))
  prepare_downloads.save_capabilities(profile,dvd_subs=getattr(native,'keeps_dvd_subs',False))   # the Library pages read it (P6)
  # KodiAirPlay r14 reads the Drive file through this loopback stream: no downloaded copy on the phone.
  stream=None
  if native.streams:
   import drive_stream
   stream=drive_stream.DriveStream(drive.token,context=tls_context(),open_url=native_reader,refresh_token=drive.token)
   xbmc.log('Kodi iOS preparation: streaming from Google Drive (no downloaded copy)',xbmc.LOGINFO)
  return prepare_downloads.Queue(profile,drive,native,
    download_file=lambda *args:prepare_downloads.download(*args,context=tls_context()),
    notify=lambda kind,title,text:notices.add(profile,kind,title,text),stream=stream,log=log)
 # Start automatically after 5 s; discover new idle work within 20 s without opening Library status.
 delay=5;last_schedule=None;upload_note=[''];windows_listed=[0.0]
 import scan_calm   # a new scan waits for a calm phone (owner log 3d2571b0: it delayed a stream's opening to 17 s and the Sports hub's first frame to 4 s)
 scan_gate=scan_calm.Calm(lambda:xbmc.getCondVisibility('Player.HasMedia'),xbmc.getGlobalIdleTime,time.time)
 def scan_gate_poll():
  while not monitor.waitForAbort(1):scan_gate.poll()
 threading.Thread(target=scan_gate_poll,daemon=True).start()
 # PC #130: after sign-in this loop never logged again and never scanned, so something in a tick blocks. A watchdog names the line it is stuck on (no data, only file, function and line).
 tick=[time.time(),threading.get_ident()]
 def loop_watchdog():
  import sys,traceback
  said=0
  while not monitor.waitForAbort(30):
   if time.time()-tick[0]<90 or time.time()-said<300:continue
   frame=sys._current_frames().get(tick[1])
   if frame is None:continue
   said=time.time()
   where=' <- '.join('%s:%s %s'%(os.path.basename(x.filename),x.lineno,x.name) for x in reversed(traceback.extract_stack(frame)[-5:]))
   log('background loop: no pass for %d s, stuck at %s'%(time.time()-tick[0],where))
 threading.Thread(target=loop_watchdog,name='kodi-loop-watchdog',daemon=True).start()
 while not monitor.waitForAbort(delay):
  delay=20;tick[0]=time.time()
  if not idle() or not scan_gate.ok():
   waiting_why='busy' if not idle() else 'not calm'   # PC #127: a scan that never started said nothing; now the reason is logged when it changes
   if waiting_why!=getattr(preparation_queue,'why',None):preparation_queue.why=waiting_why;diagnostics.event(log,'preparation','scheduler',reason='waiting_'+waiting_why.replace(' ','_'))
   continue
  if getattr(preparation_queue,'why',None):preparation_queue.why=None;diagnostics.event(log,'preparation','scheduler',reason='calm_now')
  if not accounts.get_accounts():
   schedule={'reason':'drive_account_missing'}
   if schedule!=last_schedule:
    diagnostics.event(log,'preparation','scheduler',**schedule);last_schedule=schedule
   continue
  # Finished torrents still seeding in Elementum's folder go to Drive too (owner: nothing should stay on the phone).
  seeding=[]
  try:
   torrents=[] if __import__('engine_want').off() else json.loads(urllib.request.urlopen('http://127.0.0.1:%d/torrents/list'%__import__('elementum_engine').PORT,timeout=5).read())
   download=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.elementum').getSetting('download_path') or '')
   import p2p_streams,p2p_engine_rest,p2p_files
   engine0=xbmcaddon.Addon('plugin.video.elementum');folders0=p2p_streams.engine_folders(engine0.getSetting,xbmcvfs.translatePath)
   state_dir0=str(profile/'addon_data/service.kodi.ios.bootstrap')
   streamed,torrents=p2p_streams.split(torrents,state_dir0)
   for row in streamed:   # left by a peer-to-peer stream (the app was closed before the picture ended): removed, never uploaded as a download. Never one that is starting or plays
    if p2p_streams.left_over(row.get('id'),xbmcgui.Window(10000),xbmc.getCondVisibility('Player.HasMedia')) and p2p_files.drop(state_dir0,folders0,row.get('id'),lambda h:p2p_engine_rest.forget(h,log=log)):log('Removed a streamed torrent that was left on the phone (it was a stream, not a download)')
   if download:seeding=driveupload.seeding_pending(download,torrents)
  except Exception:seeding=[]
  waiting=driveupload.pending(root)
  if waiting or seeding:log('Drive: %d phone video%s and %d finished torrent file%s to check'%(len(waiting),'' if len(waiting)==1 else 's',len(seeding),'' if len(seeding)==1 else 's'))
  try:
   state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
   with driveupload.transfer_lock(state_dir):
    count=0
    if (waiting or seeding) and xbmcaddon.Addon().getSettingBool('drive_upload'):
     import upload_policy,cache_tune,slowdown as _sd
     win=xbmcgui.Window(10000);link=[0.0,'other']
     def upload_wait():
      """'' when an upload may go on; the link kind is looked up at most every 5 s."""
      now=time.time()
      if now-link[0]>5:link[0]=now;link[1]=cache_tune.link_kind()
      return upload_policy.wait_reason(link[1],_sd.reason(),win.getProperty('KodiIOS.Open'),win.getProperty('KodiIOS.TitleHint'),_sd.forced_until(win.getProperty(_sd.FORCE_PROPERTY)),now)
     held=upload_wait();win.setProperty('KodiIOS.UploadsHeld',held or '')   # read by the open summary (open_trace)
     if held!=upload_note[0]:
      upload_note[0]=held
      if held:log(upload_policy.WORDS[held])
      else:log('Drive uploads go on')
     if held:waiting=seeding=[]
     uploading=lambda:idle() and not transfer_control.paused(profile,'up') and not upload_wait()   # long press › Pause uploads; and never on cellular or while a stream opens or plays (ee23c441)
     if (waiting or seeding):count=driveupload.run_once(root,drive,state,log,uploading,xbmcaddon.Addon().getSettingBool('drive_upload_delete'),
                              lambda:driveupload.invalidate_library(state_dir),seeding,driveupload.remove_torrent,
                              remote=lambda:library_scan.remote_files(drive,idle),pace=1,
                              notify=lambda title,text:notices.add(profile,'drive',title,text))
    # Without ffmpeg.exe (a build without it, or antivirus took it) Drive is still listed for the Library; nothing is converted.
    converter=True
    if os.name=='nt':
     import windows_convert
     converter=bool(windows_convert.find(xbmcvfs.translatePath))
     if converter and getattr(getattr(preparation,'native',None),'missing',False):preparation=None
    if os.name=='nt' and (not converter or not xbmcaddon.Addon().getSettingBool('prepare_downloads')) and (time.time()-windows_listed[0]>=300 or prepare_downloads.check_requested(profile)):
     # PC #127/#130/#132 (found in the code): the PC's own settings file says prepare_downloads=false, and the Drive listing that fills the Library lives inside that gate, so after sign-in nothing was
     # ever listed (index 'checked 0.0', no scan line, the loop alive and silent). Converting stays off on the PC (it would rewrite files on Drive); only the listing runs, every 5 minutes and when Check now asks.
     windows_listed[0]=time.time()
     if preparation is None:preparation=preparation_queue()
     try:
      preparation.scan(idle,force=True,listing_only=True)
      log('library scan result: listing only (%s)'%('converting is off on this PC' if converter else 'no converter in this install'))
     except driveupload.Stop:pass
     except Exception as error:diagnostics.log_exception(xbmc,'library_listing',error)
    if not converter and xbmcaddon.Addon().getSettingBool('prepare_downloads') and prepare_downloads.waiting_work(profile) and not getattr(drive_uploads,'told_no_converter',False):
     drive_uploads.told_no_converter=True
     notices.add(profile,'problem',t('Google Drive upload paused'),'The converter (ffmpeg) is missing from this install')
    if converter and xbmcaddon.Addon().getSettingBool('prepare_downloads'):
     if preparation is None:
      preparation=preparation_queue()
      import watch_next
      prepare_downloads.WATCH_NEXT[0]=watch_next.cached(profile)   # F4: next-to-watch episodes are prepared first
      # Build 191 (owner: "If i press refresh in the library status it doesnt do anything"): a check asked for while a
      # movie converts (hours) runs beside it instead of waiting for the movie to finish.
      def check_beside(q):
       seen={'at':time.time(),'bytes':None}
       while not monitor.waitForAbort(5):
        # Build 192 (owner: Fall 2 "stuck on starting / 67%"; the log could not show whether Drive was being read): once a
        # minute while a movie converts, how much was read from Drive, how long since the last read, and the last error.
        try:
         # Build 193 (build-192 log: "103 MB in 187 s" spanned a held and an idle queue): the window starts with each run.
         if not q.busy:seen.update(at=time.time(),bytes=None)
         elif q.stream and time.time()-seen['at']>=60:
          stats=q.stream.stats();got=int(stats.get('read_bytes') or 0);now=time.time()
          if seen['bytes'] is not None:
           since=now-float(stats.get('last_read') or 0) if stats.get('last_read') else -1
           log('preparation: Drive reads: %.1f MB in %.0f s (%.2f MB/s), last read %s ago%s'%((got-seen['bytes'])/1048576.0,now-seen['at'],
               (got-seen['bytes'])/1048576.0/max(1,now-seen['at']),'%.0f s'%since if since>=0 else 'never',
               '; problem: '+str(stats.get('read_error')) if stats.get('read_error') else ''))
          seen.update(at=now,bytes=got)
        except Exception as error:diagnostics.log_exception(xbmc,'library_check',error)
        try:
         if q.busy and prepare_downloads.check_requested(profile) and not getattr(q,'inspection_pending',False):
          q.scan(lambda:not monitor.abortRequested(),force=True,beside=True)
        except driveupload.Stop:pass
        except Exception as error:diagnostics.log_exception(xbmc,'library_check',error)
      threading.Thread(target=check_beside,args=(preparation,),daemon=True).start()
      # F2 (PR #24 roadmap; build-356 log: 27 jobs waited behind one re-package reading Drive at 3-7 MB/s): known
      # re-packages run in up to REPACK_LANES extra lanes while the main lane works. They only move bytes (the picture
      # is copied), so the line, not the phone, is their limit. Never while a video or AirPlay plays (the main lane goes
      # on slowed), never while the owner paused converting, never beside an AI Upscale copy.
      def repack_lane(q,lane):
       while not monitor.waitForAbort(5):
        try:
         if not (q.busy and xbmcaddon.Addon().getSettingBool('prepare_downloads') and not transfer_control.paused(profile,'conv')
                 and not prepare_downloads.interrupts(profile) and not slowdown.reason() and not getattr(q,'upscaling',False)):continue
         go=lambda:(not monitor.abortRequested() and not transfer_control.paused(profile,'conv') and not slowdown.reason()
                    and not prepare_downloads.interrupts(profile))
         while go() and q.process_lane(lane,go):pass
        except driveupload.Stop:pass
        except Exception as error:diagnostics.log_exception(xbmc,'preparation_lane',error)
      for lane in range(2,2+prepare_downloads.REPACK_LANES):
       threading.Thread(target=repack_lane,args=(preparation,str(lane)),daemon=True).start()
     can_prepare=lambda:idle() and xbmcaddon.Addon().getSettingBool('prepare_downloads')
     import preparation_runtime
     # Consume explicit starts before the saved-pause gate, including requests written by older builds.
     preparation.apply_requests()
     schedule=preparation_runtime.schedule(preparation.state,transfer_control.paused(profile,'conv'))
     if schedule!=last_schedule:
      diagnostics.event(log,'preparation','scheduler',**schedule);last_schedule=schedule
     with preparation_runtime.Lease(profile,stats=preparation.stream.stats if preparation.stream else lambda:{}) as runtime:
      preparation.runtime=runtime
      # Build-356 log 7249de4d: three videos already on Drive waited 12.5 min after the app opened for the first check.
      # Owner log (build 368): Refresh's inspection of every video held the converter while jobs waited. Waiting jobs go
      # first; the explicit inspection (its request stays) runs once none is ready to start.
      if not preparation.inspection_deferred():
       preparation.scan(can_prepare,force=bool(count) or not getattr(preparation,'checked_at_start',False))
      elif preparation.marker_time()!=getattr(preparation,'listed_for',None):
       # ISSUE-234: a Refresh lists Drive at once (once per request); its inspection waits for the queue.
       preparation.listed_for=preparation.marker_time()
       preparation.scan(can_prepare,force=True,listing_only=True)
      preparation.checked_at_start=True
      # Build 169 made preparation wait for AllDebrid copies; with copies at 6-8 MB/s (build-169 log) both run at once
      # again, so conversion never sits paused behind an hour-long download.
      # A check no longer stops it (build-170 log: each stop restarted Inception from 0%); it runs when this one ends.
      # Build 193: the owner's Pause makes converting() false too, so the converter reaches its hold loop and says
      # "Paused by you" (it used to stop silently at a full upload queue, with old words on every page).
      converting=lambda:can_prepare() and not prepare_downloads.interrupts(profile) and not transfer_control.paused(profile,'conv')
      # Long press › Pause converting (build 186) holds the conversion where it is, for as long as the owner wants.
      # Closing Kodi, Start converting now / Keep as it is and turning preparation off still stop it.
      # Build 193: only the owner's Pause holds it; a video or AirPlay playing slows it (slowdown.py), never pauses it.
      preparation.paused=lambda:(not monitor.abortRequested() and transfer_control.paused(profile,'conv') and
                                 xbmcaddon.Addon().getSettingBool('prepare_downloads') and not prepare_downloads.interrupts(profile))
      # The upload pieces and the Drive read-ahead wait too while paused by the owner.
      if preparation.stream:preparation.stream.hold=lambda:preparation.paused() or slowdown.preparation_holding()   # build 208 held while Kodi played; now only while it buffers
      # DEC-039 measurement build: an AI Upscale test asked for in Settings runs here, between conversions, with the
      # queue's own converter and Drive stream (one AI engine at a time). Counted only, nothing uploaded.
      import upscale_measure
      measure=upscale_measure.pending(profile)
      if measure:
       upscale_measure.clear(profile)   # once, even if it fails: a crash must not repeat it on every pass
       preparation.busy=True
       try:upscale_measure.run(preparation,measure,log,notify=lambda kind,title,text:notices.add(profile,kind,title,text),keep_going=can_prepare)
       except Exception as error:
        diagnostics.log_exception(xbmc,'upscale_measure',error)
        notices.add(profile,'problem',t('AI Upscale test stopped'),diagnostics.redact(error)[:160])
       finally:preparation.busy=False
      if transfer_control.paused(profile,'conv') and not (prepare_downloads.load(profile).get('current') or {}).get('running'):delay=30
      else:
       preparation.busy=True
       try:
        delay=2 if preparation.process_one(converting) else 20
        # DEC-039/040/042: AI Upscale copies are made only when nothing waits to be converted (one engine at a time).
        # Owner log 20d8a992 (build 360): a failed preparation also returns False, and AI Upscale then ran for 15 min
        # while 23 videos waited. Upscaling starts only when no video waits to be prepared.
        import upscale_cloud
        if delay==20 and not transfer_control.paused(profile,'conv') and (getattr(preparation,'running_slots',None) or upscale_cloud._prep_waiting(preparation)):
         upscale_cloud.hold(profile,t('Waits while a video is made ready for Kodi'))   # ISSUE-265: the real reason
        if delay==20 and not transfer_control.paused(profile,'conv') and not getattr(preparation,'running_slots',None) and not upscale_cloud._prep_waiting(preparation):
         import upscale_cloud,upscale_queue,drivelibrary
         if not getattr(preparation,'upscale_recovered',False):
          data=upscale_queue.load(profile);upscale_queue.save(profile,upscale_queue.recover(data));preparation.upscale_recovered=True
         try:
          preparation.upscaling=True   # F2: no re-package lane starts beside an AI Upscale copy (it changes converter settings)
          import upscale_queue;upscale_queue.RUNNING[0]=True
          try:
           # ISSUE-227: an owner's Repair / Try Again stops it (its copy starts again later) so the repair is applied at once.
           if upscale_cloud.process_one(preparation,lambda:converting() and not prepare_downloads.wakes_work(profile),media_for=upscale_cloud.media_lookup(profile,drivelibrary.parse)):delay=2
          finally:preparation.upscaling=False;upscale_queue.RUNNING[0]=False
         except Exception as error:
          diagnostics.log_exception(xbmc,'upscale',error)
       finally:preparation.busy=False
     preparation.runtime=None
   if count:notices.add(profile,'drive',t('Uploaded to Google Drive'),(t('%d video in Kodi Downloads') if count==1 else t('%d videos in Kodi Downloads'))%count)
  except driveupload.Stop as error:
   schedule={'reason':'transfer_lock_busy' if str(error)=='A Drive transfer is already running' else 'stop_requested',
             'conversion_paused':transfer_control.paused(profile,'conv'),'uploads_paused':transfer_control.paused(profile,'up')}
   if schedule!=last_schedule:
    diagnostics.event(log,'preparation','scheduler',**schedule);last_schedule=schedule
  except driveupload.SignedOut as error:
   # Once per refused sign-in, then quiet until the owner signs in again (no new refresh is tried meanwhile).
   if not getattr(drive_uploads,'told_signed_out',False):
    diagnostics.log_exception(xbmc,'drive_upload',error)
    notices.add(profile,'problem',t('Sign in to Google Drive again'),str(error));drive_uploads.told_signed_out=True
   work_state.need('drive_signin')   # build 193: the orange card with Sign in on Library status and Notifications
   delay=max(delay,60)
  except driveupload.RefreshBusy as error:
   xbmc.log('Kodi iOS Drive: %s'%diagnostics.error_text(error),xbmc.LOGINFO);delay=max(delay,60)
   work_state.network('drive',driveupload.HOLD.get('until') or time.time()+60,t('Google Drive is busy'))
  except Exception as error:
   diagnostics.log_exception(xbmc,'drive_upload',error)
   notices.add(profile,'problem',t('Google Drive upload paused'),diagnostics.redact(error)[:160])
  else:
   drive_uploads.told_signed_out=False
   work_state.need('drive_signin',False);work_state.network('drive')
  # A check or a Library status choice (prepare next, try again, keep) is picked up within seconds.
  if prepare_downloads.check_requested(profile) or prepare_downloads.pending_requests(profile):delay=5
if __name__=='__main__':run()
