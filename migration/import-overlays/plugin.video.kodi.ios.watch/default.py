"""Kodi renders this real directory UI; no mock screen or engine is generated."""
import os,sys
from urllib.parse import parse_qs
if sys.platform.startswith('win'):   # Windows timing (PC build 95): when the plugin's interpreter starts, to compare with "listing cache: asked for"
 try:
  import xbmc as _x;_x.log('Kodi iOS watch plugin: started',_x.LOGINFO)
 except Exception:pass
# reuselanguageinvoker: this file runs again in the same interpreter for every listing; the path goes in once.
LIB=os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib')
if LIB not in sys.path:sys.path.insert(0,LIB)
try:from ios_words import t as _w
except ImportError:_w=lambda english:english   # loaded by itself (a test): English
from ios_watch_routes import choices

def run(argv):
 try:   # roadmap 3.5: one more list run for the one-minute performance line (Home window property counter)
  import xbmcgui
  window=xbmcgui.Window(10000);name='KodiIOS.Count.'+('cached' if argv[2].startswith('?action=cached&key=') else 'watch')
  window.setProperty(name,str(int(window.getProperty(name) or 0)+1))
 except Exception:pass
 if argv[2].startswith('?action=cached&key='):
  # Hub rows and heroes from their last TMDb Helper result (ios_cache.py): read a file and list it, nothing else.
  import xbmc,xbmcgui,xbmcplugin,xbmcvfs
  key=argv[2].split('&key=',1)[1]
  try:
   import ios_cache
   ios_cache.serve(int(argv[1]),key,xbmc,xbmcgui,xbmcplugin,ios_cache.Store(xbmcvfs.translatePath(ios_cache.FOLDER)).read)
  except Exception:
   # Whatever failed, the row must not stay empty: its flag goes off and Kodi loads the TMDb Helper path.
   if key.replace('.','').isalnum():xbmc.executebuiltin('Skin.Reset(PortraitCache.%s)'%key)
   xbmcplugin.endOfDirectory(int(argv[1]),succeeded=False)
  return
 import xbmc,xbmcaddon,xbmcgui,xbmcplugin
 handle=int(argv[1]);params={k:v[0] for k,v in parse_qs(argv[2].lstrip('?')).items()}
 if params.get('action')=='own_play':   # our own movie pipeline (bootstrap resources/lib/own_play.py); not a pluginsource of the bootstrap add-on, which would take over RunScript(service.kodi.ios.bootstrap,...)
  import time as _t;_t0=_t.time();xbmc.log('Kodi iOS own_play: plugin entered',xbmc.LOGINFO)
  try:xbmcgui.Window(10000).setProperty('KodiIOS.OpenWanted',str(_t0))   # a title is asked for: the service's background reading of other links (resume_cache, thumbnails) lets go of the debrid server now (owner log 3e2d4309: it kept reading for 16 s after the tap, because this entrance never said so; ios_watch_dialog.fast_copy does)
  except Exception:pass   # ISSUE-649: shows whether the start-up delay is before this line (Kodi / TMDb Helper) or after it
  import xbmcvfs
  boot=xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'))+'/resources/lib'
  if boot not in sys.path:sys.path.append(boot)
  try:
   import tv_busy
   if tv_busy.blocks(params.get('title')):   # Windows: a film is on the TV; its card says so and nothing starts here
    xbmcplugin.setResolvedUrl(handle,False,xbmcgui.ListItem());return
  except Exception:pass
  # DEC-098: a title streamed through our own sources in the last 72 h (and not finished) reopens from the link it was playing, without searching again.
  try:
   if params.get('ios_choose')!='1':
    import ios_watch_dialog
    episode=params.get('type')=='episode'
    mapped={'tmdb_type':'tv' if episode else 'movie','tmdb_id':params.get('tmdb') or '','season':params.get('season') or '','episode':params.get('episode') or ''}
    if ios_watch_dialog.fast_stream(handle,mapped):return
  except Exception:pass
  xbmc.log('Kodi iOS own_play: remembered-link check done in %.2f s'%(_t.time()-_t0),xbmc.LOGINFO)
  import own_play;own_play.main(argv);return
 if params.get('action')=='library_refresh':
  from ios_library import refresh_current,current_params,BOOT,STATE
  if params.get('all')=='1':
   import xbmcvfs
   boot=xbmcvfs.translatePath(BOOT)
   if boot not in sys.path:sys.path.append(boot)
   import driveupload
   driveupload.invalidate_library(xbmcvfs.translatePath(STATE))
   try:
    import premiumize_library;premiumize_library.invalidate(xbmcvfs.translatePath(STATE))
   except Exception:pass
   if current_params(xbmc.getInfoLabel('Container.FolderPath')) is None:
    xbmcgui.Dialog().notification(_w('Library'),_w('Library will be refreshed when opened'),xbmcgui.NOTIFICATION_INFO,3000)
  refresh_current(xbmc.getInfoLabel,xbmc.executebuiltin);return
 if not params or set(params)=={'content_type'}:
  # Kodi's parent (..) item leads here. It is navigation, not a movie to resolve.
  from ios_library import root_directory
  if os.name=='nt':
   # PC 2026-12-12: Back from the Movies list landed on this plain "Library: Movies, TV Shows" page, which the Windows Library hub makes pointless. The list is left empty (not failed: a failed list would keep the old one and repeat Back) and Back is
   # pressed once more: this page has no parent, so Kodi returns to the window that opened the list (the Library hub, opened with `return`).
   try:xbmc.executebuiltin('Action(Back)')
   except Exception:pass
   xbmcplugin.endOfDirectory(handle,cacheToDisc=False);return
  root_directory(handle);return
 if params.get('action')=='search':   # board 12: the Search page's All results in MOVIES / TV SHOWS sections
  from ios_search import directory;directory(handle,params.get('query',''),params.get('kind',''));return
 if params.get('action')=='library':
  from ios_library import directory;directory(handle,params);return
 if params.get('action')=='onepace':   # One Pace as a show: arcs are the seasons (ios_onepace.py)
  from ios_onepace import directory;directory(handle,params);return
 if params.get('action')=='onepace_play':
  from ios_onepace import play;play(handle,params);return
 if params.get('action')=='onepace_download':
  from ios_onepace import download;download(params);return
 if params.get('action')=='library_remove':
  from ios_remove import run;run(params);return
 if params.get('action')=='pm_browse':   # Premiumize cloud page > Browse My Files
  from ios_library import pm_browse;pm_browse(handle,params.get('id',''));return
 if params.get('action')=='library_play':
  from ios_library import play_downloaded;play_downloaded(handle,params);return
 if params.get('action')=='continue':
  from ios_continue import directory;directory(handle,params.get('type','all'));return
 if params.get('action')=='continue_hide':
  # Long press › Remove from Continue Watching: off the row until it is played again; the position is kept.
  import xbmc,xbmcvfs
  from ios_continue import hide
  def read(path):
   f=xbmcvfs.File(path)
   try:return f.read()
   finally:f.close()
  def write(path,text):
   f=xbmcvfs.File(path,'w')
   try:f.write(text)
   finally:f.close()
  hide(read,write,params.get('key',''))
  # ISSUE-284 (owner, build 442: "Remove From Continue Watching does nothing"): Container.Refresh reloads only the page's
  # own list, never a Home row. The rows' path carries this stamp, so every Continue Watching row loads again; Kodi's own
  # resume point of a library item is cleared too.
  import json,time,xbmcgui
  from ios_continue import STAMP,clear_library_resume
  clear_library_resume(params.get('key',''),lambda method,args:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':args}))).get('result') or {})
  xbmcgui.Window(10000).setProperty(STAMP,str(int(time.time()*1000)))
  xbmc.executebuiltin('Container.Refresh');return
 if params.get('action')=='choose_source':
  # Long press › Choose source on Continue Watching: forget last time's pick, then ask for the source of THIS title.
  import xbmcvfs
  from ios_continue import forget_choice
  def read(path):
   f=xbmcvfs.File(path)
   try:return f.read()
   finally:f.close()
  def write(path,text):
   f=xbmcvfs.File(path,'w')
   try:f.write(text)
   finally:f.close()
  from ios_continue import entry_for,choose_url
  key=params.get('key','');entry=entry_for(read,key)
  # Long press > Choose source on a TV show page or a movie (bundled choose_source.py): a title given by its TMDb ids; if it is in Continue Watching its place to resume is offered.
  if not entry and params.get('tmdb_id','').isdigit() and params.get('tmdb_type') in ('movie','tv'):
   from ios_continue import key as continue_key
   kind='movie' if params['tmdb_type']=='movie' else 'episode'
   ids={'kind':kind,'tmdb_id':params['tmdb_id'],'season':params.get('season',''),'episode':params.get('episode','')}
   key=continue_key(ids);entry=entry_for(read,key) or dict(ids,title='',art={},position=0)
  forget_choice(read,write,key)
  if not entry:xbmcgui.Dialog().notification(_w('Choose source'),_w('This title is no longer in Continue Watching'));return
  # Owner bug: a simulated tap on the focused control hit whatever had focus after the menu closed and Kodi's resume
  # question led back to the saved pick. Now: our own resume question, then the source menu for THIS title.
  position=int(entry.get('position') or 0);start=0
  if position>=30:
   labels=[_w('Resume from %d:%02d:%02d')%(position//3600,position%3600//60,position%60),_w('Play from beginning')]
   try:
    import xbmcvfs
    boot=xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'))+'/resources/lib'
    if boot not in sys.path:sys.path.append(boot)
    import pick_list   # Windows: our card (board popups-02); the phone: Kodi's box as before
   except Exception:pick_list=None
   pick=pick_list.select(_w('Choose source'),labels,fallback=lambda:xbmcgui.Dialog().select(_w('Choose source'),labels)) if pick_list else xbmcgui.Dialog().select(_w('Choose source'),labels)
   if pick<0:return
   start=position if pick==0 else 0
  try:__import__('p2p_leave').first(xbmc)   # boot is on the path from above
  except Exception:pass
  xbmc.executebuiltin('PlayMedia(%s)'%choose_url(entry))
  if start:
   player=xbmc.Player();monitor=xbmc.Monitor()
   for _ in range(240):  # up to 2 minutes for the source page and buffering
    if monitor.waitForAbort(0.5):return
    if player.isPlayingVideo() and player.getTotalTime()>0:
     player.seekTime(start);break
  return
 if params.get('action')=='engine_status':
  __import__('card_dialog').get().ok(_w('Elementum not available'),_w('Elementum is not installed or is switched off in this build. Check Add-ons > Video add-ons > Elementum.'))
  xbmcplugin.endOfDirectory(handle,succeeded=False);return
 try:
  enabled=xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.elementum)')
  ready=enabled and xbmcaddon.Addon().getSettingBool('offer_elementum')
  entries=choices(params,ready)
 except (ValueError,RuntimeError):
  __import__('card_dialog').get().ok(_w('Watch options'),_w('The media route is incomplete; use normal item information/episode navigation and record this failure.'))
  xbmcplugin.endOfDirectory(handle,succeeded=False);return
 for entry in entries:
  li=xbmcgui.ListItem(label=entry['label']);li.setArt({k:params[k] for k in ['poster','fanart','thumb'] if params.get(k)})
  tag=li.getVideoInfoTag();tag.setTitle(params.get('title',''))   # roadmap 3.6: ListItem.setInfo is deprecated in Kodi 21 (a log warning per item)
  if params.get('kind'):tag.setMediaType(params.get('kind'))
  if not entry['folder']:li.setProperty('IsPlayable','true')
  xbmcplugin.addDirectoryItem(handle,entry['url'],li,isFolder=entry['folder'])
 xbmcplugin.setPluginCategory(handle,_w('Watch options'));xbmcplugin.endOfDirectory(handle)
if __name__=='__main__':run(sys.argv)
