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

PAGE_FILM='KodiIOS.PageFilm'   # what the open film page left (search_ahead.py, Windows)
PAGE_FRESH=5                   # seconds: it is written twice a second while the page is open
PICKED={}                      # 'label': the row picked on the sheet that opened from that note, for this run's _choose_player

OWN_DOWNLOAD='Download'      # a phone's row with no engine behind it: the app's own download

def _offers_engine(xbmc,settings):
 return xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.elementum)') and settings.getSettingBool('offer_elementum')

def page_film(params,window,now):
 """The film this Play is for, as its page showed it a moment ago, or None."""
 import json
 try:
  page=json.loads(window.getProperty(PAGE_FILM) or 'null') or {}
  return page if page.get('title') and str(page.get('tmdb'))==str(params.get('tmdb_id')) and 0<=now-float(page.get('at') or 0)<PAGE_FRESH else None
 except (AttributeError,TypeError,ValueError):return None

def early_sheet(params,warm=None):
 """Windows: the sheet Stream or Download opens from what the film's page showed, and TMDb Helper loads its details behind it (tester, 2026-12-31: 0.7 s before the sheet, once 8 s). Only
 for a plain press on a film with nothing downloaded and an empty Kodi library, where the sheet has exactly these two rows. True: it was closed, nothing is played. False: the usual way,
 which finds the pick in PICKED and does everything else as before."""
 PICKED.clear()
 try:
  import threading,time,types,xbmc,xbmcaddon,xbmcgui
  if not _pc() or params.get('tmdb_type')!='movie' or str(params.get('ignore_default') or '').lower()=='true' or choosing() or continuing() or following():return False
  home=xbmcgui.Window(10000);page=page_film(params,home,time.time())
  if not page or xbmc.getCondVisibility('Library.HasContent(movies)') or not _offers_engine(xbmc,xbmcaddon.Addon('plugin.video.kodi.ios.watch')):return False
  info={'title':page['title'],'year':page.get('year') or ''};art={'poster':page.get('poster') or ''}
  player=types.SimpleNamespace(tmdb_type='movie',tmdb_id=str(page['tmdb']),season='',episode='',details=types.SimpleNamespace(infolabels=dict(info,imdbnumber=page.get('imdb') or ''),art=art))
  if downloaded_item(player,[],cloud='cached') is not None:return False
  behind=threading.Thread(target=warm or warm_details,args=(params,),daemon=True)      # begun when the sheet can be read: beside its drawing both took turns, 0.6 to 4 s (laptop, 2026-12-31)
  def begin():
   if behind.ident is None:behind.start()      # Kodi may open the same card's window a second time
  _hint(home,player,player.details.infolabels);_steps('page')
  rows=[('Download','play',None),('Stream','play',None)]
  picked=watch_get_choice(rows,art,info,page['title'],player,shown=begin)
  if picked is None:return False      # that card is not available: the usual way asks
  if not 0<=picked<len(rows):
   home.setProperty('kr.cancelled','%.3f'%time.time())
   xbmc.log('Kodi iOS watch: nothing picked (the menu closed without a row)',xbmc.LOGINFO);return True
  PICKED['label']=rows[picked][0]
  begin();behind.join(15)      # the same details are asked for next: one question, not two
 except DownloadLookupError:return False
 except Exception as error:_quiet('ios_watch_dialog:early_sheet',error)
 return False

def _hint(home,player,info):
 """The sheet knows exactly which title is about to be played, so the service starts looking for its sources now, while the sheet is read (own_prefetch.hint)."""
 try:
  import json,time
  season,episode=str(getattr(player,'season','') or ''),str(getattr(player,'episode','') or '')
  if getattr(player,'tmdb_id',None):
   home.setProperty('KodiIOS.TitleHint',json.dumps({'type':'episode' if season and episode else 'movie','tmdb':str(player.tmdb_id),'title':str(info.get('tvshowtitle') or info.get('title') or ''),
                                                       'year':str(info.get('year') or '') if not (season and episode) else '','imdb':str(info.get('imdbnumber') or ''),'season':season,'episode':episode,'time':time.time()}))
 except Exception as error:_quiet('ios_watch_dialog:hint',error)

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

def _shown():
 _steps('drawing',end=True);_sign_off();_opened()

def _opened():
 """The sheet can be read, or nothing is opened: the rows of the page behind it go on (default.py, behind_the_opening), and nothing of this run is kept for the next one."""
 STEPS[:]=[]
 try:
  import xbmcgui;xbmcgui.Window(10000).clearProperty('KodiIOS.OpenFirst')
 except Exception:pass

def choose_player(player):
 if _sign_stopped():return None      # Back on the loading sign: nothing is chosen, nothing opens
 try:
  item=_choose_player(player)
  if item is not None and _sign_stopped():item=None
  play_over(item);return item
 finally:_sign_off();_opened()

def _choose_player(player):
 import xbmc,xbmcgui,xbmcaddon,xbmcvfs
 player.allow_playlist=False;_steps('TMDb Helper')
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
 _steps('details')
 candidates=list(player.player_items.items_play)
 _steps('players')
 def installed(addon):return xbmc.getCondVisibility('System.AddonIsEnabled('+addon+')')
 rows=[]
 engine=next((p for p in candidates if p.file=='ios.elementum.json'),None) if _pc() else None      # a phone has no P2P (Version 1.5), also with an old Elementum still there
 if engine and _offers_engine(xbmc,settings):rows.append(('Download','play',engine))
 # A phone: the tap below starts the app's own download when something can carry it, so the row says so (rig run 53091883560: the older list said "not available").
 elif not _pc() and not home.getProperty('KodiIOS.NoDownloadOne'):rows.append((OWN_DOWNLOAD,'elementum',None))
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
 try:
  import ios_continue
  read,write=ios_continue.files(xbmcvfs)
 except Exception as error:   # what plays is never stopped by what is remembered of it
  _quiet('ios_watch_dialog:files',error);read=write=None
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
 if selected is None and PICKED:      # the sheet was there already (early_sheet)
  selected=next((n for n,(label,_,_) in enumerate(rows) if label==PICKED['label']),None);PICKED.clear()
 if selected is None:
  items=[]
  for label,action,item in rows:
   detail='Downloads to {here}' if label==OWN_DOWNLOAD and item is None else ROW_DETAIL.get(action,{}).get(item is None,'')
   li=xbmcgui.ListItem(label=_w(label),label2=words(_w(detail) if detail else ''),offscreen=True);li.setArt(art)
   # Download and Stream get coloured tiles (the picker's approved look); other rows stay plain.
   tile=ROW_TILE.get(kind_of(item) if item is not None else action)
   if tile:li.setProperty('tint',tile[0]);li.setProperty('glyph',ICON_DIR+tile[1])
   items.append(li)
  name=str(info.get('title') or info.get('tvshowtitle') or '')
  _hint(home,player,info)      # build 1082 log 9554172b: no page-entry search ever ran (a touch list has no focused row)
  if _sign_stopped():return None
  _steps('copies')
  selected=watch_get_choice(rows,art,info,name,player)
  if selected is None:_sign_off()
  if selected is None:selected=sheet_choice(rows,kind_of,art,info,name)
  if selected is None:selected=xbmcgui.Dialog().select((_w('How would you like to watch %s?')%name if name else _w('How would you like to watch?')),items)
 # Owner logs (build-124): TMDb Helper reported "lib.player - Failure!" right after a row was tapped, i.e. this
 # returned nothing. Say what was offered and what came back, so the next log shows which way it went.
 log=lambda text:xbmc.log('Kodi iOS watch: '+text,xbmc.LOGINFO)
 log('offered %s; picked %s'%([label for label,_,_ in rows],selected))
 if selected<0 or selected>=len(rows):
  import time
  home.setProperty('kr.cancelled','%.3f'%time.time())   # the person ended it: held_back.py closes Kodi's "Playback failed" box, which can follow
  log('nothing picked (the menu closed without a row)');return None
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
 if action=='elementum' and not _pc():
  # Debrid or free hosted files can carry it (p2p_switch.PROPERTY_ONE, kept by the service): the page's own Download, with its quality card.
  if not home.getProperty('KodiIOS.NoDownloadOne'):
   log('download: the app\'s own route');xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download,%s)'%download_arguments(player,info));return None
  # a phone has no Elementum (Version 1.5): its Download row (a plain Download button on the get-it card) opens the page that says P2P comes later, never "Elementum not available"
  log('download is not on this phone yet');xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,coming_soon,p2p)');return None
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
def download_arguments(player,info):
 """What download.py needs to know of this film or episode, as RunScript arguments (a comma in a title would end one)."""
 tv=getattr(player,'tmdb_type','')=='tv';clean=lambda value:str(value or '').replace(',',' ').replace('"',' ').replace('(',' ').replace(')',' ').strip()
 tmdb=clean(getattr(player,'tmdb_id',''))
 if tv:return 'kind=episode,tvshow.tmdb_id=%s,season=%s,episode=%s,title=%s'%(tmdb,clean(getattr(player,'season','')),clean(getattr(player,'episode','')),clean(info.get('tvshowtitle')))
 return 'kind=movie,tmdb=%s,title=%s,year=%s'%(tmdb,clean(info.get('title')),clean(info.get('year')))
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

def watch_get_choice(rows,art,info,name,player,shown=None):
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
  done,picked=_index_ahead(player,tv,season,episode),None
  try:
   picked=watch_get.choose({'title':title,'sub':sub,'poster':poster,'labels':labels,'status':count,'shown':(lambda:(_shown(),shown())) if shown else _shown},path=here)
   return picked
  finally:done(picked is not None and 0<=picked<len(labels) and labels[picked]=='Stream')
 except Exception as error:
  _quiet('ios_watch_dialog:watch_get',error);return None

def _index_ahead(player,tv,season,episode):
 """Sir, 2026-12-31 ("Yes, at the sheet"): while the sheet is open, the index at the end of a free film's file is fetched (film_index.py, about 3 MB, two connections). -> done(streaming).
 Only where the service has that reader (Windows), and only for a file the page's own search has checked already."""
 try:
  import xbmcgui,film_index
  home=xbmcgui.Window(10000)
  if not _pc() or not home.getProperty(film_index.PROPERTY):return lambda streaming:None
  def file_of():
   import hosted_open_page,own_prefetch
   key=own_prefetch.key_of({'type':'episode' if tv and season and episode else 'movie','tmdb':str(getattr(player,'tmdb_id','') or ''),'season':season,'episode':episode})
   return hosted_open_page.first_choice(home,key)
  return film_index.at_the_sheet(file_of,home)
 except Exception as error:
  _quiet('ios_watch_dialog:index ahead',error);return lambda streaming:None

def _pc():return __import__('os').name=='nt'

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
    if kind=='integrated':detail='Plays now from your AllDebrid account' if signed else 'Streams from peers · asks before connecting' if _pc() else 'Choose a source to stream'
    elif not signed:detail='Downloads to {here}'
   except ImportError:
    if kind=='integrated':detail='Choose a source to stream'
  if label==OWN_DOWNLOAD and item is None:detail='Downloads to {here}'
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
   read,_=ios_continue.files(xbmcvfs)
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

STEPS=[]

def _steps(name='',new=False,end=False):
 """Seconds of each step from Play to the Stream or Download sheet, one log line when it shows (open_trace.Steps)."""
 try:
  if new:
   import xbmcvfs,ios_library
   ios_library.boot_path(xbmcvfs);import open_trace
   STEPS[:]=[open_trace.Steps('the sheet')];return
  if not STEPS:return
  STEPS[0].at(name)
  if end:
   import xbmc;xbmc.log(STEPS.pop().line(),xbmc.LOGINFO)
 except Exception:STEPS[:]=[]

ONE=[]      # this run's note that a Play is under way (back_shield.OnePlay); a phone only
def second_play(handle,params):
 """True: the same film or episode is being opened already, and this Play has been answered with "nothing" (a second tap on it). Choose source is asked for on purpose: never refused."""
 ONE[:]=[]
 try:
  import xbmc,xbmcgui,xbmcplugin,xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs);import back_shield
  if not back_shield.TOUCH:return False
  one=back_shield.OnePlay(xbmcgui.Window(10000));what=one.what(params.get('tmdb_type'),params.get('tmdb_id'),params.get('season'),params.get('episode'))
  if params.get('ios_choose')!='1' and one.under_way(what):
   xbmc.log('Kodi iOS watch: this one is being opened already: a second Play starts nothing',xbmc.LOGINFO)
   if handle is not None:xbmcplugin.setResolvedUrl(handle,False,xbmcgui.ListItem(offscreen=True))
   return True
  one.begin(what);ONE[:]=[one]
 except Exception as error:_quiet('ios_watch_dialog:second_play',error)
 return False
def play_over(item=None):
 """The end of TMDb Helper's play run (build_import_review puts it in a finally). `item`: the player that was chosen; our own goes on in a run of its own."""
 try:
  while ONE:
   one=ONE.pop()
   if getattr(item,'file','')=='ios.own.json':one.hand_on()
   else:one.over()
 except Exception as error:_quiet('ios_watch_dialog:play_over',error)

def fast_copy(handle,params,read_art=None,find=None,play=None,resume=None):
 """A copy on the phone or Drive plays first (_fast_local); failing that, an Umbrella title being continued resumes from the link it was playing (fast_stream)."""
 if second_play(handle,params):return True
 try:   # a title is being asked for: the service's background reading of the last stream's opening (resume_cache) lets go of the debrid server
  import time,xbmcgui
  xbmcgui.Window(10000).setProperty('KodiIOS.OpenWanted',str(time.time()));xbmcgui.Window(10000).setProperty('KodiIOS.OpenFirst',str(time.time()+8))
  title_hint(params,xbmcgui.Window(10000),time.time())
 except Exception:pass
 try:   # Kodi waits for this script: Back may not cancel it at the very moment a card of ours opens (back_shield). Once per run, here, and before any card.
  import xbmc,xbmcgui,xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs);import back_shield
  back_shield.install(xbmc,xbmcgui)
 except Exception as error:_quiet('ios_watch_dialog:shield',error)
 try:   # Kodi's own question "Resume from ... / Play from beginning": the answer is noted for this title
  import sys,xbmcgui,xbmcvfs,ios_library,ios_continue
  ios_library.boot_path(xbmcvfs);import from_start
  from_start.look(xbmcgui.Window(10000),sys.argv,ios_continue.key({'kind':'movie' if params.get('tmdb_type')=='movie' else 'episode','tmdb_id':str(params.get('tmdb_id') or ''),
                                                                   'season':params.get('season') or '','episode':params.get('episode') or ''}),xbmcvfs.translatePath('special://database/'))
 except Exception:pass
 _steps(new=True)
 if _fast_local(handle,params,read_art,find,play,resume):return True
 _steps('copy')
 if fast_stream(handle,params):return True
 _steps('link')
 return early_sheet(params) or episode_tap(handle,params)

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

def _too_heavy(size,seconds):
 """Phone only: the remembered version averages more than this connection carries, by the same rule as the version list (connection_speed.allowed; IOS-3). Unknown is not too heavy."""
 try:
  if __import__('os').name=='nt' or not size or seconds<=600:return ''
  import xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs)
  import connection_speed as speed
  speeds=speed.open_speeds();key=speed.current_key();stream=speeds.estimate(speed.stream_key(key))
  if not stream:return ''   # nothing measured on this network yet
  limit=speed.allowed(stream,speeds.estimate(key));needs=size*8/seconds/1e6
  return 'it needs %.0f Mbit/s and this connection carries %.0f'%(needs,limit) if needs>limit else ''
 except Exception as error:
  _quiet('ios_watch_dialog:too_heavy',error);return ''

def _link_alive(url,timeout=6,size=None):
 """False only when the remembered link was refused or cannot be reached. A debrid server that is slow to answer (2-3 s to connect; build 639 log 9f7b4ab2:
 the check timed out while the last stream's opening was still being kept from the same server, and Continue took the 22 s way through Umbrella) is not a
 dead link: the continue guard plays the title the normal way when the link really does not open. Nothing of the address reaches the log."""
 import socket,urllib.error,urllib.request,urllib.parse
 address,_,tail=url.partition('|');headers={'Range':'bytes=0-0'}
 headers.update({k:v for k,v in urllib.parse.parse_qsl(tail)})   # the link's own name stays
 if not any(k.lower()=='user-agent' for k in headers):headers['User-Agent']='KodiReimagined'   # Kodi's own `|Header=value` suffix
 try:
  with urllib.request.urlopen(urllib.request.Request(address,headers=headers),timeout=timeout) as answer:
   total=(answer.headers.get('Content-Range') or '').rpartition('/')[2]
   if size is not None and total.isdigit():size.append(int(total))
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

def _silent(url):
 """Windows: the look before the hand-over got not one byte of this link, and it could not be unlocked again. Kodi would stand still with it: 22 s until it even closed again (tester, 2026-12-31)."""
 try:
  import remote_media
  if __import__('os').name!='nt' or url not in remote_media.SILENT:return False
 except Exception:return False
 try:   # the next press on this title does not wait for it again
  import xbmcgui,stream_recovery,stream_spare
  stream_spare.note_slow(xbmcgui.Window(10000),stream_recovery.host_of(url))
 except Exception:pass
 return True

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

def _two_pictures(url,entry):
 """A 3D version kept from before (its file name stands in the link): not taken again, the normal way finds an ordinary one (release_kind.py)."""
 try:
  from urllib.parse import unquote,urlsplit
  try:import release_kind
  except ImportError:
   import xbmcvfs,ios_library
   ios_library.boot_path(xbmcvfs);import release_kind
  return release_kind.three_d(unquote(urlsplit(url).path).rpartition('/')[2],[entry.get('title'),entry.get('tvshowtitle')])
 except Exception:return False

NAMESAKE_LATE='KodiIOS.NamesakeLate'   # when TMDb last left that question unanswered
def _other_show(url,entry,tmdb_id,season,episode):
 """The file of this kept link may be a better known show of the same name (source_match.other_show), and nobody chose it knowing that: the normal way asks."""
 try:
  import time,xbmcgui,xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs);import source_match
  home=xbmcgui.Window(10000)
  try:late=0<=time.time()-float(home.getProperty(NAMESAKE_LATE) or 0)<600
  except ValueError:late=False
  doubt=source_match.other_show(url,entry.get('tvshowtitle') or entry.get('title') or '',tmdb_id,season,episode,0.3 if late else 2.5)   # TMDb is away: that is waited for once in ten minutes, an answer kept on disk still counts
  if doubt is None and not late:home.setProperty(NAMESAKE_LATE,str(time.time()))
  if not doubt:return False
  import stream_quality
  since=stream_quality.taken_since(xbmcvfs.translatePath('special://profile/'),{'type':'episode','tmdb':tmdb_id,'season':season})
  return not (since and float((entry.get('stream') or {}).get('at') or 0)>=since)
 except Exception as error:
  _quiet('ios_watch_dialog:other_show',error)
  return False

def _held_back(url):
 """This host held a film back in the last half hour: whatever else has the title goes first (stream_spare.py)."""
 try:
  import xbmcgui,xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs);import stream_recovery,stream_spare
  return stream_recovery.host_of(url) in stream_spare.slow(xbmcgui.Window(10000))
 except Exception:return False

def _watched(entry,url,remembered):
 """The service goes on with a fresh link when this one stops half way, as it does for one our own route found (stream_recovery.py)."""
 try:
  import xbmcgui,xbmcvfs,ios_continue,ios_library
  from urllib.parse import parse_qsl,urlsplit
  ios_library.boot_path(xbmcvfs);import stream_recovery
  home=xbmcgui.Window(10000);stream_recovery.take_retry(home,{})   # an earlier film's note is not this one's
  # Which service or host it came from is not remembered: the host is left out of a third try either way, which only matters for a hosted file.
  stream_recovery.note_link(home,url,dict(parse_qsl(urlsplit(ios_continue.own_url(entry)).query)),{'source':'hosted'},'',remembered)
 except Exception as error:_quiet('ios_watch_dialog:watched',error)

def _from_start(item_key):
 try:
  import xbmcvfs,ios_library
  ios_library.boot_path(xbmcvfs);import from_start
  return from_start.kodi_wants(item_key)
 except Exception:return False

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
   read,_=ios_continue.files(xbmcvfs)
  kind='movie' if tmdb_type=='movie' else 'episode'
  data=ios_continue.load(read);item_key=ios_continue.key({'kind':kind,'tmdb_id':tmdb_id,'season':season,'episode':episode})
  entry=data['items'].get(item_key) or {}
  stream=entry.get('stream') or {};url=str(stream.get('url') or '')
  if entry.get('player') not in ('umbrella','own') or not url.startswith(('http://','https://')):
   ios_continue.no_link(item_key)
   return _declined('no remembered Umbrella link (player %s)'%(entry.get('player') or 'none'))   # 'own': our own sources (DEC-098)
  if now()-float(stream.get('at') or 0)>STREAM_FRESH:return _declined('the remembered link is older than %d h'%(STREAM_FRESH//3600))
  if _two_pictures(url,entry):return _declined('the remembered version is in 3D')
  if _held_back(url):return _declined('its host held a film back a moment ago')
  if kind=='episode' and _other_show(url,entry,tmdb_id,season,episode):return _declined('maybe a different show of the same name')
  position,total=float(entry.get('position') or 0),float(entry.get('total') or 0)
  if total and position>=0.92*total:return _declined('finished (%d of %d s)'%(position,total))   # a finished title: the normal way finds a fresh link
  # ISSUE-489 (owner, 2026-11-25, opening ten fresh titles and stopping each within seconds: "links that have been opened recently ... can also be as fast as they can"):
  # a title stopped before 5 s has no place to resume, and every re-open took the whole way again (details, a 5-13 s scrape, the version list, the pick). Its remembered
  # link is as good as one with a resume point: it starts again from the beginning, and the continue guard (service) plays the normal way if the link does not open.
  if position<5:position=0.0
  if _from_start(item_key):position=0.0      # "Play from beginning"
  marks.append(('loaded',time.time()))
  young=__import__('os').name=='nt' and now()-float(stream.get('at') or 0)<WINDOWS_YOUNG*3600   # a link seen playing in the last hours: do not hold the open for the check
  fresh=__import__('os').name=='nt' and alive is None and now()-float(stream.get('at') or 0)<WINDOWS_SKIP_CHECK
  size=[]
  if not fresh and not (alive or (_alive_capped if young else lambda link:_link_alive(link,size=size)))(url):return _declined('the remembered link was refused')
  heavy=_too_heavy(size[0] if size else 0,total)
  if heavy:return _declined('too heavy here: '+heavy)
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
  if url==remembered and _silent(url):return _declined('its server sends nothing')
  marks.append(('route',time.time()))
  if play is None:
   import ios_library
   play=ios_library.play_stream
   try:
    import xbmc;ios_library.let_go(xbmc)   # before the note below: until the film before is closed, what plays is that one
   except ImportError:pass
   _watched(entry,url,remembered)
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
   ios_continue.follow(*ios_continue.files(xbmcvfs),item_key)   # the progress tracker follows this title
  except ImportError:pass
  if __import__('os').name=='nt':_say_blocked(remembered)
  return True
 except Exception as error:
  _quiet('ios_watch_dialog:fast_stream',error)
  return False
