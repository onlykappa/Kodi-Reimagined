"""Deck-style "How would you like to watch?" chooser inside TMDb Helper's movie/episode resolver; no autoplay."""
# Owner (build 224): "Download or Stream" in place of the add-on names. The second line says what each one does.
try:from ios_words import t as _w
except ImportError:_w=lambda english:english   # loaded by itself (a test): English
ICON_DIR='special://skin/extras/icons/'
ROW_TILE={'integrated':('FF7D3CFF','circle-play.png'),'elementum':('FF1F6FEB','cloud-arrow-down.png'),'umbrella':('FF7D3CFF','circle-play.png'),'own':('FF7D3CFF','circle-play.png')}
# {here}: 'this iPhone', or 'this PC' on Windows (words() fills it in)
ROW_DETAIL={'play':{False:''},'elementum':{True:'Not available on {here} yet'},'umbrella':{True:'Coming soon'}}
NOT_READY={'elementum':('Elementum not available','Elementum is not installed or is switched off in this build. Check Add-ons > Video add-ons > Elementum.'),
           'umbrella':('Umbrella not available yet','Umbrella has not been ported to this iPhone build yet. It will appear here once it is.')}

def words(text):
 """A row's text with the device it runs on: device_words from the bootstrap add-on's shared lib."""
 if '{here}' not in text:return text
 try:
  try:import device_words
  except ImportError:
   import os,sys,xbmcaddon
   sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'),'resources','lib'))
   import device_words
  here=device_words.this_device()
 except Exception as error:_quiet('ios_watch_dialog:words',error);here='this iPhone'
 return text.replace('{here}',_w(here))

def share_details(player,window=None):
 """Leave this title's poster, background, year/runtime and plot on the Home window for Elementum's "Choose a
 version" page (deck_picker.py reads them back when the title matches and they are recent), as the Deck did."""
 import time
 try:
  details=player.details;info=getattr(details,'infolabels',None) or {};art=getattr(details,'art',None) or {}
  is_tv=getattr(player,'tmdb_type',None)=='tv'
  title=(info.get('tvshowtitle') if is_tv else None) or info.get('title') or info.get('originaltitle') or ''
  bits=[]
  if is_tv and info.get('season') not in (None,'') and info.get('episode') not in (None,''):bits.append('S%02dE%02d'%(int(info.get('season')),int(info.get('episode'))))
  if info.get('year'):bits.append(str(info.get('year')))
  try:minutes=int(float(info.get('duration') or 0))//60
  except (TypeError,ValueError):minutes=0
  if minutes>0:bits.append('%d min'%minutes)
  poster=(art.get('tvshow.poster') if is_tv else None) or art.get('poster') or ''
  fanart=art.get('fanart') or art.get('tvshow.fanart') or art.get('landscape') or ''
  if window is None:
   import xbmcgui
   window=xbmcgui.Window(10000)
  for key,value in (('Title',title),('Poster',poster),('Fanart',fanart),('Meta','  |  '.join(bits)),('Plot',info.get('plot') or ''),('Time',str(time.time()))):
   window.setProperty('Deck.Picker.'+key,str(value))
 except Exception as error:_quiet('ios_watch_dialog:26',error)

RESUME_PROPERTY='KodiIOS.Resume.Source'

class DownloadLookupError(Exception):pass

def continuing(argv=None):
 """True when TMDb Helper was started from a Continue Watching link (ios_continue.CONTINUE_FLAG)."""
 import sys
 argv=sys.argv if argv is None else argv
 return len(argv)>2 and 'ios_continue=1' in str(argv[2]).lstrip('?').split('&')

NEXT_PROPERTY='KodiIOS.Next.Source'   # ISSUE-331: deck_picker.next_wanted reads it

def following(argv=None):
 """ISSUE-331: the Continue Watching key of the episode Next Episode was pressed on (ios_next=<key>), or ''."""
 import sys
 from urllib.parse import parse_qs
 argv=sys.argv if argv is None else argv
 if len(argv)<=2:return ''
 return (parse_qs(str(argv[2]).lstrip('?')).get('ios_next') or [''])[0]

def downloaded_item(player,candidates,find=None,folders=None,cloud=False):
 """A TMDb Helper local player item for the downloaded copy of this title, or None."""
 try:
  import copy
  import ios_downloaded as d
  info=getattr(player.details,'infolabels',{}) or {}
  movie=getattr(player,'tmdb_type','')=='movie'
  title=info.get('title') if movie else (info.get('tvshowtitle') or info.get('title'))
  args=('movie' if movie else 'episode',title,info.get('year') or '',getattr(player,'season','') or '',getattr(player,'episode','') or '')
  # Looked up while the title's page was open (own_prefetch, owner 2026-12-06): the player step no longer waits for it. {} = no copy, None = not known.
  saved=None
  if not find and cloud=='cached':
   try:
    import os,sys,xbmcvfs
    boot=xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
    if boot not in sys.path:sys.path.insert(0,boot)
    import own_prefetch
    saved=own_prefetch.saved_copy(own_prefetch.Store(xbmcvfs.translatePath('special://profile/')),getattr(player,'tmdb_type',''),getattr(player,'tmdb_id',''),getattr(player,'season','') or '',getattr(player,'episode','') or '')
    if saved and saved.get('source')=='local' and not os.path.exists(saved.get('path') or ''):saved=None
   except Exception:saved=None
  copy_info=({'path':find((folders or d.folders)(),*args),'source':'local'} if find else (saved or None) if saved is not None else d.completed_copy(*args,cloud=cloud))
  path=(copy_info or {}).get('path')
  try:
   import xbmc;xbmc.log('Kodi iOS watch: completed-copy check (%s): %s'%(args[0],copy_info['source'] if path else 'none'),xbmc.LOGINFO)
  except ImportError:pass
  if not path:return None
  local=next((p for p in candidates if getattr(p,'is_local',False)),None)
  if local is not None:item=copy.copy(local)
  else:
   from tmdbhelper.lib.player.dialog.item.kodi import PlayerItemLocalMovie,PlayerItemLocalEpisode
   # PlayerResolver reads item.details: a bare {'tmdb': ...} dict cannot produce its playback ListItem.
   item=(PlayerItemLocalMovie if movie else PlayerItemLocalEpisode)(item=player.dictionary)
  # TMDb Helper's cached properties live in the instance, so these replace its library lookup.
  item.__dict__.update(kodi_file=path,kodi_file_contents=None,actions=path,is_valid=True,make_playlist=False,
                       ios_download_source=copy_info['source'])
  return item
 except Exception as error:
  try:
   import xbmc;xbmc.log('Kodi iOS watch: completed-copy check failed: '+type(error).__name__,xbmc.LOGWARNING)
  except Exception as error:_quiet('ios_watch_dialog:66',error)
  raise DownloadLookupError('Could not verify a completed copy') from error

def choosing(player=None,argv=None):
 """True when the owner asked to pick the source (long press › Choose source / Choose player): no saved player,
 no automatic completed copy, always the menu. Owner bug: those entries fell back to the resume question and the
 saved pick, so "choosing" never offered a choice."""
 import sys
 argv=sys.argv if argv is None else argv
 flag=len(argv)>2 and 'ios_choose=1' in str(argv[2]).lstrip('?').split('&')
 return flag or bool(getattr(player,'ignore_default',False))

def drive_note():
 """Said under a failed open when the cause is known: Google refused the saved Drive sign-in (the service sets KodiIOS.DriveSignedOut), which fails every copy on Drive with a 502."""
 try:
  import xbmcgui
  return _w(' Google Drive needs you to sign in again (Settings > Accounts).') if xbmcgui.Window(10000).getProperty('KodiIOS.DriveSignedOut') else ''
 except Exception:return ''

def _sign():
 """episode_open, when a tap's loading sign is in use (Windows), else None."""
 import sys
 return sys.modules.get('episode_open')

def _sign_off():
 tap=_sign()
 if tap is not None:tap.off()

def _sign_stopped():
 tap=_sign()
 return tap is not None and tap.stopped()

def choose_player(player):
 if _sign_stopped():return None      # Back on the loading sign: nothing is chosen, nothing opens
 try:
  item=_choose_player(player)
  return None if item is not None and _sign_stopped() else item
 finally:_sign_off()

def _choose_player(player):
 import xbmc,xbmcgui,xbmcaddon,xbmcvfs
 player.allow_playlist=False
 home=xbmcgui.Window(10000);home.clearProperty(RESUME_PROPERTY);home.clearProperty(NEXT_PROPERTY)
 resume=continuing()
 if getattr(player,'_ios_copy_selected',False):
  _sign_off()
  __import__('card_dialog').get().ok(_w('Downloaded copy'),_w('The completed copy could not be opened.')+(drive_note() or _w(' Check the file or Drive connection.'))+_w(' No replacement download was started.'))
  return None
 if getattr(player,'_ios_resume_selected',False):
  _sign_off()
  __import__('card_dialog').get().ok(_w('Continue Watching'),_w('The saved playback could not be opened.')+(drive_note() or _w(' Try again or use Choose source.'))+_w(' No new download was started.'))
  return None
 details=player.details;art=getattr(details,'art',{}) or {};info=getattr(details,'infolabels',{}) or {}
 settings=xbmcaddon.Addon('plugin.video.kodi.ios.watch')
 candidates=list(player.player_items.items_play)
 def installed(addon):return xbmc.getCondVisibility('System.AddonIsEnabled('+addon+')')
 rows=[]
 engine=next((p for p in candidates if p.file=='ios.elementum.json'),None)
 if engine and installed('plugin.video.elementum') and settings.getSettingBool('offer_elementum'):rows.append(('Download','play',engine))
 else:rows.append(('Download — not available on iPhone yet','elementum',None))
 # Owner (build 224): the two ways are called what they do: Download (Elementum: a torrent that can save to Google Drive)
 # and Stream (Umbrella: a link from AllDebrid), not by their add-on names.
 # Any TMDb Helper player for Umbrella is offered once the add-on is installed, as on the Deck.
 # Owner, 2026-12-06: Stream is our own sources (ios.own.json, built into the app) so Umbrella can go. Umbrella is only the way back when the own player
 # file is missing for some reason.
 own=next((p for p in candidates if p.file=='ios.own.json'),None)
 umbrella=None if own else next((p for p in candidates if 'umbrella' in str(p.file).lower()),None)
 if own:rows.append(('Stream','play',own))
 elif umbrella and installed('plugin.video.umbrella'):rows.append(('Stream','play',umbrella))
 else:rows.append(('Stream','integrated',None))
 # Google Drive is not offered here: Elementum plays Drive-backed sources itself.
 for p in candidates:
  if p.is_local and p.kodi_file and xbmcvfs.exists(p.kodi_file):rows.append(('Local library file','play',p))
 def read(path):
  f=xbmcvfs.File(path)
  try:return f.read()
  finally:f.close()
 def write(path,text):
  xbmcvfs.mkdirs(path.rsplit('/',1)[0]);f=xbmcvfs.File(path,'w')
  try:f.write(text)
  finally:f.close()
 kind_of=lambda item:'elementum' if item is engine else 'own' if own is not None and item is own else 'umbrella' if item is umbrella else 'local'
 if choosing(player):
  # Asked to choose: offer the completed copy as one of the rows instead of playing it automatically.
  resume=False
  try:copy=downloaded_item(player,candidates,cloud=True)
  except DownloadLookupError:copy=None
  if copy is not None:rows.insert(0,('Downloaded copy','play',copy));kind_of=(lambda item,old=kind_of:getattr(item,'ios_download_source','local') if item is copy else old(item))
  xbmc.log('Kodi iOS watch: choose source asked; offering %d options'%len(rows),xbmc.LOGINFO)
 after='' if choosing(player) else following()
 # A finished download on the phone plays at once (owner build-132: Home fetched the torrent again).
 # Roadmap 2.8: every way in also finds a Drive copy (saved listing only, no wait), not just Continue Watching.
 try:downloaded=None if choosing(player) else downloaded_item(player,candidates,cloud=True if resume else 'cached')
 except DownloadLookupError:
  # ISSUE-299 (owner log beee3eba, build 442: Continue Watching did nothing twice, "completed-copy check failed: SignedOut"):
  # Google Drive being signed out must not stop a stream. Without a usable copy it plays from its saved player as before.
  # Elementum still stops (it would download a second time); a stream carries on.
  xbmc.log('Kodi iOS watch: completed copies could not be checked; a stream carries on without a copy',xbmc.LOGWARNING)
  downloaded=None;lookup_failed=True
 else:lookup_failed=False
 if downloaded is not None:
  player._ios_copy_selected=True
  source=getattr(downloaded,'ios_download_source','local')
  xbmc.log('Kodi iOS watch: playing a completed %s copy; provider selection skipped'%source,xbmc.LOGINFO)
  try:
   import ios_library;ios_library.mark_open(source+' copy')
  except Exception as error:_quiet('ios_watch_dialog:mark',error)
  try:
   from ios_continue import record
   record(player,read,write,choice=source,preserve_player=True)
  except Exception as error:_quiet('ios_watch_dialog:132',error)
  return downloaded
 # Continue Watching (its links carry the flag): the player and version picked last time, without asking.
 saved={}
 if resume:
  try:
   from ios_continue import player_key,saved_choice
   saved=saved_choice(read,player_key(player))
  except Exception:
   _sign_off()
   __import__('card_dialog').get().ok(_w('Continue Watching'),_w('The saved player could not be read. Try again or use Choose source.'));return None
 elif after:
  # ISSUE-331: Next Episode: the player the previous episode used, and its quality for the version page to match.
  try:
   from ios_continue import saved_choice
   saved=saved_choice(read,after)
  except Exception:saved={}
  if saved.get('player') not in ('umbrella','elementum','own'):saved={}
  version=saved.pop('version',None) or {}
  if saved and version.get('quality'):
   import json,time
   home.setProperty(NEXT_PROPERTY,json.dumps({'quality':version['quality'],'size':version.get('size') or 0,'time':time.time(),
                                              'tmdb':str(getattr(player,'tmdb_id','') or ''),'season':str(getattr(player,'season','') or ''),
                                              'episode':str(getattr(player,'episode','') or '')}))
  xbmc.log('Kodi iOS watch: next episode with %s%s'%(saved.get('player') or 'a choice',' at '+version['quality'] if saved and version.get('quality') else ''),xbmc.LOGINFO)
 if own is not None and saved.get('player')=='umbrella':saved={'player':'own'}   # an older choice of the Stream row: the same row, now our own sources
 selected=next((n for n,(_,action,item) in enumerate(rows) if action=='play' and saved.get('player')==kind_of(item)),None)
 if resume and selected is None and saved.get('player'):
  season,episode=getattr(player,'season','') or '',getattr(player,'episode','') or ''
  what='S%s E%s'%(season,episode) if season and episode else _w('This video')
  _sign_off()
  __import__('card_dialog').get().ok(_w('Continue Watching'),_w('%s is not downloaded, and the player you used before is not available. Choose source lets you pick a version. Nothing was downloaded.')%what)
  return None
 if selected is None:
  items=[]
  for label,action,item in rows:
   li=xbmcgui.ListItem(label=_w(label),label2=words(_w(ROW_DETAIL.get(action,{}).get(item is None,'')) if ROW_DETAIL.get(action,{}).get(item is None,'') else ''));li.setArt(art)
   # Download and Stream get coloured tiles (the picker's approved look); other rows stay plain.
   tile=ROW_TILE.get(kind_of(item) if item is not None else action)
   if tile:li.setProperty('tint',tile[0]);li.setProperty('glyph',ICON_DIR+tile[1])
   items.append(li)
  name=str(info.get('title') or info.get('tvshowtitle') or '')
  try:     # build 1082 log 9554172b: no page-entry search ever ran (a touch list has no focused row). The sheet knows exactly which title is about to be played, so the
   import json,time          # service starts looking for its sources now, while the sheet is read (own_prefetch.hint)
   season,episode=str(getattr(player,'season','') or ''),str(getattr(player,'episode','') or '')
   if getattr(player,'tmdb_id',None):
    home.setProperty('KodiIOS.TitleHint',json.dumps({'type':'episode' if season and episode else 'movie','tmdb':str(player.tmdb_id),'title':str(info.get('tvshowtitle') or info.get('title') or ''),
                                                        'year':str(info.get('year') or '') if not (season and episode) else '','imdb':str(info.get('imdbnumber') or ''),'season':season,'episode':episode,'time':time.time()}))
  except Exception as error:_quiet('ios_watch_dialog:hint',error)
  if _sign_stopped():return None
  selected=watch_get_choice(rows,art,info,name,player)
  if selected is None:_sign_off()
  if selected is None:selected=sheet_choice(rows,kind_of,art,info,name)
  if selected is None:selected=xbmcgui.Dialog().select((_w('How would you like to watch %s?')%name if name else _w('How would you like to watch?')),items)
 # Owner logs (build-124): TMDb Helper reported "lib.player - Failure!" right after a row was tapped, i.e. this
 # returned nothing. Say what was offered and what came back, so the next log shows which way it went.
 log=lambda text:xbmc.log('Kodi iOS watch: '+text,xbmc.LOGINFO)
 log('offered %s; picked %s'%([label for label,_,_ in rows],selected))
 if selected<0 or selected>=len(rows):log('nothing picked (the menu closed without a row)');return None
 _,action,item=rows[selected]
 if action=='integrated':
  import base64,json
  tv=getattr(player,'tmdb_type','')=='tv'
  payload={'kind':'episode' if tv else 'movie','tmdb':str(getattr(player,'tmdb_id','') or ''),
           'title':str((info.get('tvshowtitle') if tv else info.get('title')) or ''),
           'year':info.get('year'),'season':getattr(player,'season',None),'episode':getattr(player,'episode',None)}
  encoded=base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
  share_details(player)
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,source_watch,%s)'%encoded)
  return None
 if lookup_failed and kind_of(item)=='elementum':
  __import__('card_dialog').get().ok(_w('Check downloaded copy'),_w('Completed downloads could not be checked. Try again before starting another download.'))
  return None
 if action in NOT_READY:
  log('%s is not available here'%action);__import__('card_dialog').get().ok(*map(_w,NOT_READY[action]));return None
 import sys
 if item is engine and sys.platform.startswith('win'):
  # Windows (tester, package #82): Download opened Elementum's own stream list, froze Kodi for a minute and downloaded nothing. The PC has no Elementum
  # engine that hands a torrent to a service, so Download goes through the app's own search, quality card and queue (own_download), and says so when it cannot.
  return windows_download(player,info,log)
 if resume:player._ios_resume_selected=True
 if saved.get('version') and saved.get('player')==kind_of(item):
  # deck_picker.py (Elementum's and Umbrella's version page) takes this once and plays the same version.
  import json,time
  home.setProperty(RESUME_PROPERTY,json.dumps(dict(saved['version'],time=time.time())))
 try:
  # Continue Watching: remember what was started (the bootstrap service follows its progress).
  from ios_continue import record
  record(player,read,write,choice=kind_of(item))
 except Exception as error:_quiet('ios_watch_dialog:169',error)
 if item is engine:share_details(player)
 log('playing with %s (%s)'%(kind_of(item),getattr(item,'file','')))
 if kind_of(item)=='own':
  # Owner log 2f68d184 (iPhone 16): after Stream the circle was closed 0.3 s later ("busy: closed busydialog ... nothing to wait for") and the list stayed live for the 4-6 s
  # the search took, so it scrolled and took taps. The circle is held until own_play ends (it lets go in its finally); the stamp is set back so a play that never starts
  # lets go by itself after 30 s.
  try:
   import time
   home.setProperty('KodiIOS.BusyHold',str(time.time()-60))   # busy_hold.KEY, set back by (MAX 90 - 30) s
   if not xbmc.getCondVisibility('Window.IsVisible(busydialognocancel) | Window.IsVisible(busydialog)'):xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
  except Exception as error:_quiet('ios_watch_dialog:busy',error)
 try:
  import ios_library;ios_library.mark_open(kind_of(item))
 except Exception as error:_quiet('ios_watch_dialog:mark',error)
 return item

SHEET_DETAIL={'elementum':'Saved to Google Drive \u00b7 watch any time','umbrella':'Plays now from your AllDebrid account',
              'drive':'Already on your Google Drive','local':'Already on {here}'}
def windows_download(player,info,log):
 """Download on the PC: the app's own search, quality card and queue. Returns None (nothing is played). When no service can take the download, one clear message and nothing else."""
 import xbmc,xbmcgui
 try:
  import os,sys,xbmcaddon
  lib=os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'),'resources','lib')
  if lib not in sys.path:sys.path.insert(0,lib)
  import own_download
  tv=getattr(player,'tmdb_type','')=='tv'
  season,episode=str(getattr(player,'season','') or ''),str(getattr(player,'episode','') or '')
  values={'type':'episode' if tv and season and episode else 'movie','title':str((info.get('tvshowtitle') if tv else info.get('title')) or ''),
          'year':str(info.get('year') or '') if not (tv and season and episode) else '','tmdb':str(getattr(player,'tmdb_id','') or ''),
          'season':season if tv else '','episode':episode if tv else ''}
  try:      # PC 2026-12-19 (AllDebrid off, owner's P2P test): with nothing signed in this button only said "Sign in to AllDebrid or TorBox"; download.py's
   import peer_download      # peer route (ISSUE-742) was never reached from here. Nothing signed in: download from peers, as download.py does.
   if peer_download.wanted():
    log('windows download: nothing signed in, from peers')
    if peer_download.start_one(values):return None
  except Exception as error:_quiet('ios_watch_dialog:peer_download',error)
  log('windows download: own route for a %s'%values['type'])
  if own_download.start_one(values):
   try:
    import time
    xbmcgui.Window(10000).setProperty('KodiIOS.DownloadQueuedAt',str(time.time()))   # the PC's queued_box closes the "Playback failed" box TMDb Helper shows next
   except Exception as error:_quiet('ios_watch_dialog:queued_at',error)
   return None
  log('windows download: no service could take it')
 except Exception as error:
  _quiet('ios_watch_dialog:windows_download',error)
 __import__('card_dialog').get().ok(_w('Download'),_w('The download could not be started. Sign in to AllDebrid or TorBox in Settings > Accounts, then try again. Nothing was downloaded.'))
 return None

def watch_get_choice(rows,art,info,name,player):
 """The owner-approved "How would you like to get it?" page (board 1, 2026-12-08): Stream, Download and Cancel in the quality picker's own layout, with a foot line that says
 whether the sources are found yet (the search is already running: ios_watch_dialog sets KodiIOS.TitleHint just before). None when the page is not available or the rows are
 not just Stream and Download (the older sheet then opens)."""
 try:
  import os,sys,xbmcvfs,xbmcaddon
  here=xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
  lib=os.path.join(here,'resources','lib')
  if lib not in sys.path:sys.path.insert(0,lib)
  import watch_get
  labels=[label for label,_,_ in rows]
  if not watch_get.usable(labels):return None
  tv=getattr(player,'tmdb_type','')=='tv'
  season,episode=str(getattr(player,'season','') or ''),str(getattr(player,'episode','') or '')
  if tv and season and episode:
   try:sub='S%02d \u00b7 E%02d'%(int(season),int(episode))
   except ValueError:sub=str(info.get('year') or '')
  else:sub=str(info.get('year') or '')
  title=(info.get('tvshowtitle') if tv else None) or info.get('title') or name
  poster=(art.get('tvshow.poster') if tv else None) or art.get('poster') or ''
  count=lambda:None
  try:
   import own_prefetch
   key=own_prefetch.key_of({'type':'episode' if tv and season and episode else 'movie','tmdb':str(getattr(player,'tmdb_id','') or ''),'season':season,'episode':episode})
   store=own_prefetch.Store(xbmcvfs.translatePath('special://profile/'))
   count=lambda:len((store.fresh(key) or {}).get('found') or []) if key else None
  except Exception as error:_quiet('ios_watch_dialog:watch_get status',error)
  return watch_get.choose({'title':title,'sub':sub,'poster':poster,'labels':labels,'status':count,'shown':_sign_off},path=here)
 except Exception as error:
  _quiet('ios_watch_dialog:watch_get',error);return None

def sheet_choice(rows,kind_of,art,info,name):
 """Owner-approved choice sheet (mockup board 13): the title's art with its kind and name, then Download and Stream
 as rows with their tiles and what each does. None when the sheet is not available (Kodi's box is used)."""
 try:
  import choice_sheet_loader
  sheet=choice_sheet_loader.load()
 except Exception:sheet=None
 if sheet is None:return None
 tv=bool(info.get('tvshowtitle')) and info.get('mediatype')!='movie'
 badge=_w('EPISODE') if tv else _w('MOVIE')
 if tv and info.get('season') not in (None,'') and info.get('episode') not in (None,''):
  try:badge+=' \u00b7 S%d E%d'%(int(info.get('season')),int(info.get('episode')))
  except (TypeError,ValueError):pass
 elif info.get('year'):badge+=' \u00b7 %s'%info.get('year')
 spec={'art':art.get('fanart') or art.get('tvshow.fanart') or art.get('landscape') or art.get('thumb') or '',
       'badge':badge,'art_title':(info.get('tvshowtitle') if tv else name) or name,'sub':_w('How would you like to get it?'),'rows':[]}
 for label,action,item in rows:
  kind=kind_of(item) if item is not None else action
  tile=ROW_TILE.get(kind)
  detail=ROW_DETAIL.get(action,{}).get(item is None,'') or SHEET_DETAIL.get(kind,'')
  if kind in ('integrated','elementum'):
   try:
    import debrid_token
    signed=debrid_token.has()
    if kind=='integrated':detail='Plays now from your AllDebrid account' if signed else 'Streams from peers · asks before connecting'
    elif not signed:detail='Downloads to {here}'
   except ImportError:
    if kind=='integrated':detail='Choose a source to stream'
  detail=words(_w(detail) if detail else detail)
  if detail and ' \u2014 ' in label:label=label.split(' \u2014 ')[0]   # the line under it says why
  spec['rows'].append({'label':_w(label),'detail':detail,'tint':tile[0] if tile else '','glyph':ICON_DIR+tile[1] if tile else ''})
 if not spec['art']:spec['heading']=name
 try:return sheet.choose(spec,path=getattr(sheet,'HOME',None))
 except Exception as error:
  _quiet('sheet_choice',error);return None

def _quiet(where,error,_seen=set()):
 """Log an error that is deliberately not shown on screen, once per place and kind (loops run every second)."""
 key=(where,type(error).__name__)
 if key in _seen:return
 _seen.add(key)
 try:
  import re,xbmc;text=re.sub(r'(?i)\b(?:https?|plugin|ftp|smb)://\S+|magnet:\?\S+','[URL redacted]',str(error))[:200];xbmc.log('Kodi iOS %s: %s: %s'%(where,type(error).__name__,text),xbmc.LOGWARNING)
 except Exception:pass

def title_for(tmdb_type,tmdb_id,art_cache):
 """(title, year) for a TMDb id from the Library's saved art (drive-library-art.json), no network; None if unknown."""
 kind='tv' if tmdb_type=='tv' else 'movie'
 for slot,value in (art_cache or {}).items():
  if not isinstance(value,dict) or str(value.get('tmdb_id') or '')!=str(tmdb_id):continue
  parts=slot.split(':')
  if len(parts)>=3 and parts[0]==kind and parts[1]:return parts[1],parts[2]
 return None

def count_run(name):
 """Roadmap 3.5: one more list run of TMDb Helper for the one-minute performance line (perf_summary.py)."""
 try:
  import xbmcgui
  window=xbmcgui.Window(10000);key='KodiIOS.Count.'+name
  window.setProperty(key,str(int(window.getProperty(key) or 0)+1))
 except Exception:pass

def warm_details(params,details_class=None):
 """Roadmap 1C.4: TMDb Helper's route info=ios_warm. Builds the details Play will ask for, with the same arguments, so
 TMDb Helper's own cache answers when Play is tapped. Quiet on any failure; nothing is played or shown."""
 tmdb_type=params.get('tmdb_type');tmdb_id=str(params.get('tmdb_id') or '')
 if tmdb_type not in ('movie','tv') or not tmdb_id.isdigit():return False
 try:
  if details_class is None:
   from tmdbhelper.lib.player.dialog.details import PlayerDetails as details_class
  season,episode=str(params.get('season') or ''),str(params.get('episode') or '')
  details_class(tmdb_type,tmdb_id,season if season.isdigit() else None,episode if episode.isdigit() else None).details
  return True
 except Exception as error:
  _quiet('ios_watch_dialog:warm',error)
  return False

def continue_position(kind,tmdb_id,season,episode,read=None):
 """(position, total) saved for this title in Continue Watching, or (0, 0)."""
 try:
  import ios_continue
  if read is None:
   import xbmcvfs
   def read(location):
    source=xbmcvfs.File(location)
    try:return source.read()
    finally:source.close()
  entry=ios_continue.load(read)['items'].get(ios_continue.key({'kind':kind,'tmdb_id':tmdb_id,'season':season,'episode':episode})) or {}
  return float(entry.get('position') or 0),float(entry.get('total') or 0)
 except Exception:
  return 0,0

def title_hint(params,window,now):
 """The tap itself names the title (TMDb Helper's route: tmdb_type, tmdb_id, season, episode), so the service starts looking for its sources now instead of after TMDb Helper has built
 its player list (owner log 0aebe8f1: the search began 1.3 s after the tap; a touch list has no focused row to read). The title and year are left blank: the search fills them in from TMDb,
 and the fuller hint set when the get-it page opens replaces this one. Episodes only: a film's search wants its year, which only the details have."""
 import json
 kind=str(params.get('tmdb_type') or '');tmdb=str(params.get('tmdb_id') or '')
 season,episode=str(params.get('season') or ''),str(params.get('episode') or '')
 if not tmdb.isdigit():return False
 if kind=='tv' and season.isdigit() and episode.isdigit():
  window.setProperty('KodiIOS.TitleHint',json.dumps({'type':'episode','tmdb':tmdb,'title':'','year':'','imdb':'','season':season,'episode':episode,'time':now}))
  return True
 return False

def fast_copy(handle,params,read_art=None,find=None,play=None,resume=None):
 """A copy on the phone or Drive plays first (_fast_local); failing that, an Umbrella title being continued resumes from the link it was playing (fast_stream)."""
 try:   # a title is being asked for: the service's background reading of the last stream's opening (resume_cache) lets go of the debrid server
  import time,xbmcgui
  xbmcgui.Window(10000).setProperty('KodiIOS.OpenWanted',str(time.time()))
  title_hint(params,xbmcgui.Window(10000),time.time())
 except Exception:pass
 if _fast_local(handle,params,read_art,find,play,resume):return True
 return fast_stream(handle,params) or episode_tap(handle,params)

def episode_tap(handle,params):
 """Windows: an episode's open runs under the loading sign (episode_open). False: TMDb Helper's route carries on as before (a film, the phone, or the sign is not available)."""
 try:
  import episode_open
  if not episode_open.wanted(handle,params):return False
 except Exception:return False
 return episode_open.run(handle,params)

def _fast_local(handle,params,read_art=None,find=None,play=None,resume=None):
 """Roadmap 1C.2 (owner logs: 1.4-2.1 s in TMDb Helper before a downloaded copy played): Next Episode, spotlight
 Play, show pages and Continue Watching play a copy already on the phone or Drive before TMDb Helper fetches details
 and builds its players. Only from saved data (art cache, saved Drive listing). Owner log 20b1ca76 (build 284): a
 downloaded movie from Continue Watching took 8.8 s, 2 s of it in TMDb Helper and 5.8 s through the Google Drive
 add-on; it now resumes from its saved place through the app's own Drive proxy (ios_library.play_downloaded asks
 Continue or Start over). Choose source keeps the full path (its choice logic lives there). True when it played."""
 if params.get('ios_choose')=='1':return False
 tmdb_type=params.get('tmdb_type');tmdb_id=str(params.get('tmdb_id') or '')
 if tmdb_type not in ('movie','tv') or not tmdb_id.isdigit():return False
 season,episode=str(params.get('season') or ''),str(params.get('episode') or '')
 if tmdb_type=='tv' and not (season.isdigit() and episode.isdigit()):return False
 try:
  if read_art is None:
   import json,os,xbmcvfs
   path=os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'),'drive-library-art.json')
   read_art=lambda:json.load(open(path,encoding='utf-8')) if os.path.exists(path) else {}
  known=title_for(tmdb_type,tmdb_id,read_art())
  if not known:return False
  title,year=known
  kind='movie' if tmdb_type=='movie' else 'episode'
  if find is None:
   import ios_downloaded
   find=lambda *a:ios_downloaded.completed_copy(*a,cloud='cached')
  copy=find(kind,title,year,season,episode)
  path=(copy or {}).get('path')
  if not path:return False
  values={'path':path,'title':title,'show':'' if kind=='movie' else title,'kind':kind,'year':year,
          'ask':'1' if kind=='movie' else '0','season':season or '0','episode':episode or '0','tmdb_id':tmdb_id}
  if params.get('ios_continue')=='1':
   position,total=(resume or continue_position)(kind,tmdb_id,season,episode)
   values.update(resume=position,total=total)
  if play is None:
   import ios_library
   play=ios_library.play_downloaded
  play(handle if handle is not None else -1,values)
  try:
   import xbmc;xbmc.log('Kodi iOS watch: fast path played a %s copy of %s (TMDb Helper skipped)'%(copy.get('source'),kind),xbmc.LOGINFO)
  except ImportError:pass
  return True
 except Exception as error:
  _quiet('ios_watch_dialog:fast_copy',error)
  return False

STREAM_FRESH=72*3600   # seconds a remembered Umbrella link is tried again (a debrid link lives for hours; _link_alive says when it does not). Owner, build 659 (log 4a05fc8f): a show watched 4+ hours earlier went the normal way (TMDb Helper 4.7 s, Umbrella 3 s, a slow server 28 s) instead of the remembered link; 4 h was too short

def _link_alive(url,timeout=6):
 """False only when the remembered link was refused or cannot be reached. A debrid server that is slow to answer (2-3 s to connect; build 639 log 9f7b4ab2:
 the check timed out while the last stream's opening was still being kept from the same server, and Continue took the 22 s way through Umbrella) is not a
 dead link: the continue guard plays the title the normal way when the link really does not open. Nothing of the address reaches the log."""
 import socket,urllib.error,urllib.request,urllib.parse
 address,_,tail=url.partition('|');headers={'Range':'bytes=0-0'}
 headers.update({k:v for k,v in urllib.parse.parse_qsl(tail)})   # Kodi's own `|Header=value` suffix
 try:
  with urllib.request.urlopen(urllib.request.Request(address,headers=headers),timeout=timeout) as answer:
   return answer.status in (200,206)
 except urllib.error.HTTPError as error:
  # 429 and 5xx say "busy", not "gone" (build 639 log aec66fce: a second Continue tapped while the first was still reading was "refused" and took the 10 s way through Umbrella)
  return error.code==429 or error.code>=500
 except (socket.timeout,TimeoutError):return True
 except urllib.error.URLError as error:return isinstance(getattr(error,'reason',None),(socket.timeout,TimeoutError))
 except Exception:return False

WINDOWS_CHECK_CAP=1.0      # seconds the link check may hold a Windows re-entry (a link younger than WINDOWS_YOUNG hours)
WINDOWS_YOUNG=6
WINDOWS_SKIP_CHECK=WINDOWS_YOUNG*3600   # seconds: a link recorded this recently (its first play, not the last: 'at' is not refreshed) is not checked at all on Windows (build 152 rerun: the check held every re-entry for its whole 1.0 s cap; the continue guard plays the normal way if the link does not open)

def _alive_capped(url,cap=WINDOWS_CHECK_CAP):
 """Windows only (item H, PC log 2026-12-14: the check took 3.3 to 4.9 s inside Kodi's Python, 0.9 s outside it: certificate loading and the first connection): the
 answer is waited for at most `cap` seconds; no answer in time counts as alive, as a timeout already does in _link_alive. A refusal that comes back in time still says no."""
 import threading
 box=[]
 worker=threading.Thread(target=lambda:box.append(_link_alive(url)),daemon=True);worker.start();worker.join(cap)
 return box[0] if box else True

def _opening_kept(url):
 """True when the service has this link's opening on the phone."""
 try:
  import xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs)
  import resume_cache
  return resume_cache.ready(url)
 except Exception:return False

def _cache_route(url,resume=None):
 """The service's cache address for a remembered Umbrella link, or the link itself."""
 try:
  import xbmcgui,xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs)
  import remote_media
  return remote_media.for_kodi(url,xbmcgui.Window(10000),resume=resume,bare=True)   # ISSUE-652: our own sources' debrid links have no file ending
 except Exception as error:
  _quiet('ios_watch_dialog:cache_route',error)
  return url

def _say_blocked(link,blocked=None):
 """Windows: after the link was handed to Kodi, so the open never waits for it: when the debrid service answered with its "VPN not allowed" page, say that instead of a bare
 "Playback failed", and stop the second try, which would get the same page."""
 try:
  import xbmc,xbmcgui,xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs)
  import continue_guard,link_page
  if (blocked or link_page.blocked)(link)!='vpn':return False
  home=xbmcgui.Window(10000);home.clearProperty(continue_guard.MARK);home.clearProperty(continue_guard.OPENING)
  xbmc.log('Kodi iOS watch: the streaming service refuses this VPN',xbmc.LOGINFO)
  for _ in range(20):
   if xbmc.getCondVisibility('Window.IsActive(okdialog)'):xbmc.executebuiltin('Dialog.Close(okdialog,true)',True);break
   xbmc.sleep(100)
  import card_dialog
  card_dialog.get().ok(link_page.TITLE,link_page.TEXT)
  return True
 except Exception as error:
  _quiet('ios_watch_dialog:say_blocked',error)
  return False

def _declined(reason):
 """Continue went the normal way: say why in the log (build 639 log 9f7b4ab2 showed the normal way with no reason). Always False."""
 try:
  import xbmc
  xbmc.log('Kodi iOS watch: Continue did not use the remembered link: '+reason,xbmc.LOGINFO)
 except Exception:pass
 return False

def fast_stream(handle,params,read=None,alive=None,play=None,now=None,route=None):
 """Continue an Umbrella title from the link it was playing, without asking TMDb Helper or Umbrella again (owner, build 618: continuing a show still took
 15 s: details 2 s, Umbrella 3 s, resolving 2 s, the cache wait 2 s and the server's slow start). Only when Continue started it (ios_continue), the video was
 last played through Umbrella within STREAM_FRESH, there is a place to resume and the link still answers; otherwise the normal way runs, as before."""
 # Owner, 2026-11-21: "same logic ... to make umbrella streams open faster after it has been opened the first time". Not only Continue: a title streamed through Umbrella
 # in the last STREAM_FRESH seconds, with a place to resume, reopens from its remembered link from anywhere (a show page, Next Episode) - never with ios_choose
 # (the viewer wants another version) and never on the continue guard's second try (ios_fast=0: the normal way).
 if params.get('ios_choose')=='1' or params.get('ios_fast')=='0':return False
 tmdb_type=params.get('tmdb_type');tmdb_id=str(params.get('tmdb_id') or '')
 if tmdb_type not in ('movie','tv') or not tmdb_id.isdigit():return False
 season,episode=str(params.get('season') or ''),str(params.get('episode') or '')
 if tmdb_type=='tv' and not (season.isdigit() and episode.isdigit()):return False
 try:
  import time,ios_continue
  now=now or time.time
  marks=[('start',time.time())]   # Windows only: where the seconds of a re-entry go (item H)
  if read is None:
   import xbmcvfs
   def read(location):
    source=xbmcvfs.File(location)
    try:return source.read()
    finally:source.close()
  kind='movie' if tmdb_type=='movie' else 'episode'
  data=ios_continue.load(read);item_key=ios_continue.key({'kind':kind,'tmdb_id':tmdb_id,'season':season,'episode':episode})
  entry=data['items'].get(item_key) or {}
  stream=entry.get('stream') or {};url=str(stream.get('url') or '')
  if entry.get('player') not in ('umbrella','own') or not url.startswith(('http://','https://')):return _declined('no remembered Umbrella link (player %s)'%(entry.get('player') or 'none'))   # 'own': our own sources (DEC-098)
  if now()-float(stream.get('at') or 0)>STREAM_FRESH:return _declined('the remembered link is older than %d h'%(STREAM_FRESH//3600))
  position,total=float(entry.get('position') or 0),float(entry.get('total') or 0)
  if total and position>=0.92*total:return _declined('finished (%d of %d s)'%(position,total))   # a finished title: the normal way finds a fresh link
  # ISSUE-489 (owner, 2026-11-25, opening ten fresh titles and stopping each within seconds: "links that have been opened recently ... can also be as fast as they can"):
  # a title stopped before 5 s has no place to resume, and every re-open took the whole way again (details, a 5-13 s scrape, the version list, the pick). Its remembered
  # link is as good as one with a resume point: it starts again from the beginning, and the continue guard (service) plays the normal way if the link does not open.
  if position<5:position=0.0
  marks.append(('loaded',time.time()))
  young=__import__('os').name=='nt' and now()-float(stream.get('at') or 0)<WINDOWS_YOUNG*3600   # a link seen playing in the last hours: do not hold the open for the check
  fresh=__import__('os').name=='nt' and alive is None and now()-float(stream.get('at') or 0)<WINDOWS_SKIP_CHECK
  if not fresh and not (alive or (_alive_capped if young else _link_alive))(url):return _declined('the remembered link was refused')
  marks.append(('link check',time.time()))
  # Step 2 (owner, build 620 log 80ea6c76: Continue took 12.3 s to the first picture; Kodi read the debrid link itself over one connection: 2.8 s to
  # connect, 5.1 s for the file's start, 3.6 s for the resume seek). Umbrella's own path hands Kodi the service's cache (several connections, the
  # start, the end and now the resume point asked for at once: remote_media.for_kodi); Continue skipped Umbrella and with it the cache. It uses it
  # too now; when the cache does not answer in time the link itself is played, as before.
  # Build 622 (log ac85bba1) undid this by default: on that debrid link the cache had 1 of its 3 opening blocks after 2 s, handed Kodi the link with
  # 9 of its 40 reads still running, and the server then refused Kodi's own range request ("Requested range was not delivered"): the open failed.
  # Continue plays the remembered link directly again (build 620: 12.3 s, and it played). `route` stays for tests and a later, safer try.
  # Build 623 log 8c570737 (a second Continue took as long as the first, 10.7 s against 11.3 s): when the opening of this very link is already on the phone
  # (resume_cache, saved when the stream last stopped) the cache route is used: Kodi's open and its resume seek are answered from disk. Otherwise the link
  # plays directly, as in build 620 (the cache's race against a slow debrid server is what failed in build 622).
  if route is None and _opening_kept(url):route=_cache_route
  remembered=url
  if route is not None:url=route(url,position/total if total else None)
  marks.append(('route',time.time()))
  if play is None:
   import ios_library
   play=ios_library.play_stream
  play(handle if handle is not None else -1,entry,url,position,total)
  marks.append(('hand to Kodi',time.time()))
  if __import__('os').name=='nt':
   try:
    import xbmc;xbmc.log('Kodi iOS watch: re-entry stages: '+', '.join('%s %.2f s'%(name,at-before) for (_,before),(name,at) in zip(marks,marks[1:])),xbmc.LOGINFO)
   except Exception:pass
  try:   # leave a note for the continue guard (service): if this link does not open it plays the title the normal way (continue_guard.py)
   import xbmcgui,xbmcvfs,ios_library
   ios_library.boot_path(xbmcvfs);import continue_guard
   xbmcgui.Window(10000).setProperty(continue_guard.MARK,continue_guard.note(params,now,remembered,item_key));xbmcgui.Window(10000).setProperty(continue_guard.OPENING,'1')
  except Exception:pass
  try:
   import xbmc,xbmcvfs
   xbmc.log('Kodi iOS watch: continued %s from its last Umbrella link (Umbrella skipped)'%kind,xbmc.LOGINFO)
   def write(location,text):
    target=xbmcvfs.File(location,'w')
    try:target.write(text)
    finally:target.close()
   data['current']=item_key;ios_continue.save(data,write)   # the progress tracker follows this title
  except ImportError:pass
  if __import__('os').name=='nt':_say_blocked(remembered)
  return True
 except Exception as error:
  _quiet('ios_watch_dialog:fast_stream',error)
  return False
