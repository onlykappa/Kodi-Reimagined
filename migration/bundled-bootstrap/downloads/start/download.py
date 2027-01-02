"""Long press › Download (context menu), and Download on a show's seasons page (RunScript with key=value args)."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))
import elementum_download as dl,elementum_engine,notices
from reimagined_words import t
import device_words

def owned_copy(kind,title,year='',season='',episode='',cloud=True):
 """The completed phone or Drive copy of this movie/episode (ios_downloaded.completed_copy, as Continue Watching
 uses), or None. A failed check never blocks a download."""
 if not title:return None
 try:
  import xbmc,xbmcaddon,xbmcvfs
  lib=os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path')),'resources','lib')
  if lib not in sys.path:sys.path.append(lib)
  import ios_downloaded
  return ios_downloaded.completed_copy(kind,title,year,season,episode,cloud=cloud)
 except Exception as error:
  try:xbmc.log('Kodi iOS download: duplicate check skipped (%s)'%type(error).__name__,xbmc.LOGWARNING)
  except Exception:pass
  return None

def film_of_page(info,values,look=None):
 """The TMDb number of the film whose page is open, when the button handed none over (HOME PC, 2026-12-31: a page opened from a Search result): from the item itself, then from the addresses it has (a Search
 row's number stands only there), then by its IMDb number or its exact title and year. Fills a missing title and year in `values` too. None when nothing names it. look: source_match.enrich."""
 title,page=str(values.get('title') or '').strip(),str(info('ListItem.Title') or '').strip()
 mine=bool(page) and (not title or page.lower()==title.lower())      # another item has the focus: its number is another film's
 if mine:
  values['title']=title or page
  if not values.get('year'):values['year']=info('ListItem.Year')
  if info('ListItem.Property(tmdb_type)')!='tv':
   for label in ('ListItem.Property(tmdb_id)','ListItem.UniqueID(tmdb)'):
    if str(info(label) or '').isdigit():return str(info(label))
  for label in ('ListItem.FileNameAndPath','ListItem.FolderPath'):
   found=dl.ids('movie',info(label))[0]
   if found:return found
 imdb=str(info('ListItem.IMDBNumber') or '') if mine else ''
 imdb=imdb if imdb.startswith('tt') else None
 if not imdb and not (values.get('title') and values.get('year')):return None      # a title alone may be another film
 import source_match
 return (look or source_match.enrich)(source_match.expected('movie',[values.get('title') or ''],year=values.get('year'),imdb=imdb)).get('tmdb')

def name_film(info,values,tmdb,look=None):
 """Title and year of a film that came with its number alone (Android 11, 2026-12-31: the app's own download has nothing to search for without a title). Taken from the open page unless that page is another film's."""
 page={'year':values.get('year') or ''}
 try:number=film_of_page(info,page,look)
 except Exception:number=None      # no line: the page's own words are still right
 if page.get('title') and (not number or str(number)==str(tmdb)):values.update(page)

def run():
 import xbmc,xbmcgui
 args=dict(a.split('=',1) for a in sys.argv[1:] if '=' in a)
 item=getattr(sys,'listitem',None)
 values=dict(args);path=args.get('path','')
 if item is not None:
  tag=item.getVideoInfoTag();kind=tag.getMediaType() or args.get('kind','')
  path=path or item.getPath()
  values.update({'tmdb':item.getUniqueID('tmdb'),'tvshow.tmdb_id':item.getProperty('tvshow.tmdb_id'),
                 'season':str(tag.getSeason()) if tag.getSeason()>0 else '','episode':str(tag.getEpisode()) if tag.getEpisode()>0 else ''})
  values.setdefault('title',(tag.getTVShowTitle() if kind in ('episode','season','tvshow') else '') or tag.getTitle())
  values.setdefault('year',str(tag.getYear() or ''))
 else:kind=args.get('kind','')
 import win_dialogs
 dialog=win_dialogs.wrap(xbmcgui.Dialog())      # Windows: the approved confirm and notice card for yesno() and ok() (board download-4)
 import busy_hold
 def waiting(on):
  """The loading circle stays until the episode list (or the engine) is ready: the watchdog that closes a circle nobody lowers (busy_watchdog.py) leaves it alone while this holds it (owner, 2026-11-30)."""
  home=xbmcgui.Window(10000)
  if on:busy_hold.hold(home);xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
  else:busy_hold.release(home);xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
 if not path:   # the PC's Download button handed over an empty path (07:45 test, 'no TMDb id' on a show that has one): read it from the page instead
  path=xbmc.getInfoLabel('Container(50).ListItem.FolderPath') or xbmc.getInfoLabel('Container.FolderPath')
 if not values.get('title'):values['title']=xbmc.getInfoLabel('Container(50).ListItem.TVShowTitle') or xbmc.getInfoLabel('ListItem.TVShowTitle') or ''   # the heading names the show
 tmdb,season,episode=dl.ids(kind,path,values)
 if not tmdb and kind=='movie':tmdb=film_of_page(xbmc.getInfoLabel,values)
 elif kind=='movie' and not values.get('title'):name_film(xbmc.getInfoLabel,values,tmdb)
 if not tmdb:xbmc.log('Kodi iOS download: no TMDb id (kind %s, listitem %s, path %r, arguments %s)'%(kind,item is not None,path[:120],sorted(args)),xbmc.LOGWARNING)
 if not tmdb:dialog.ok(t('Download'),t('This item has no TMDb id, so it cannot be looked up.'));return
 if kind=='tvshow':
  import win_download_flow
  poster=win_download_flow.poster_for(xbmc,tmdb,values.get('title',''))
  def owned_count(number,total):
   if not total or total>60:return 0
   return sum(1 for n in range(1,total+1) if owned_copy('episode',values.get('title',''),'',str(number),n,cloud='cached'))
  if os.name=='nt':waiting(True)
  try:chosen_season=win_download_flow.pick_season(xbmc,values.get('title') or t('Download'),tmdb,poster,owned_count)     # Windows, board download-1
  finally:
   if os.name=='nt':waiting(False)
  if chosen_season==win_download_flow.CANCEL:return
  if chosen_season:season=chosen_season
  elif os.name=='nt':
   dialog.ok(t('Download'),t('The seasons could not be loaded. Check your internet and try again.'));return     # never the stock input box on Windows: the board-4 notice card
  else:
   # ISSUE-162: the iPhone keyboard, not the skin's number pad (and the fallback when the season card cannot be used).
   season=(dialog.input(t('Download which season?'),season or '1',type=xbmcgui.INPUT_ALPHANUM) or '').strip()
  if not season or not season.isdigit():return
  kind='season'
 if kind in ('season','episode') and not season:dialog.ok(t('Download'),t('Could not tell which season this is.'));return
 title,year=values.get('title',''),values.get('year','')
 if kind=='season':
  # Owner-approved season picker (mockup round 3): the show and season as the heading, each choice with a line under it.
  # Owner (2026-11-14, mockup board G): two choices. Following new episodes moved to the bell on the show page.
  rows=[('[B]'+t('Full season')+'[/B]',t('Every aired episode, in one quality')),('[B]'+t('Choose episodes\u2026')+'[/B]',t('Pick the ones you want'))]
  heading=t('%s \u00b7 Season %s')%(values.get('title') or t('Download'),season)
  try:
   import choice_sheet
   pick=choice_sheet.choose({'heading':values.get('title') or t('Download'),'sub':t('Season %s')%season,'rows':[{'label':n.replace('[B]','').replace('[/B]',''),'detail':d} for n,d in rows]},xbmcgui=xbmcgui)
  except Exception as error:
   xbmc.log('Kodi iOS download: season sheet unavailable (%s)'%type(error).__name__,xbmc.LOGWARNING)
   if os.name=='nt':dialog.ok(t('Download'),t('This could not be shown. Try again in a moment.'));return
   pick=dialog.select(heading,[xbmcgui.ListItem(label=n,label2=d) for n,d in rows])
  if pick<0:return
 # The engine is no longer started here, before anything was asked (Sir, 2026-12-23: what others will see is checked BEFORE anything is sent): elementum_download.follow starts it
 # after the torrent question has passed, and not at all when AllDebrid takes the download. If it cannot start, primary() below says why.
 wait=lambda:xbmc.Monitor().waitForAbort(1)
 def check(k,s='',e=''):
  # Library status › "Find a version without converting" (replace=1): the copy we have is the one being replaced.
  if args.get('replace')=='1':return None
  xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
  try:return owned_copy(k,title,year if k=='movie' else '',s,e)
  finally:xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
 def again(name,copy):
  # A copy on Google Drive does not stop a download to This PC (the approved sheet): when the saved place is This PC the button says so.
  try:
   import download_route
   to_pc=download_route.read()=='pc' and (copy or {}).get('source')!='local'
  except Exception:to_pc=False
  return dialog.yesno(t('Already downloaded'),t('%s is already downloaded %s. %s')%(name,dl.where(copy),t(device_words.here('Download it to This PC as well?')) if to_pc else t('Download it again?')),nolabel=t('Cancel'),yeslabel=t(device_words.here('Download to This PC')) if to_pc else t('Download again'))
 if kind=='movie':
  copy=check('movie')
  if copy and not again('%s%s'%(title,' (%s)'%year if year else ''),copy):return
 if kind=='episode':
  copy=check('episode',season,episode)
  if copy and not again('%s · S%s E%s'%(title,season,episode),copy):return
 def own_route(k,e=None):
  """DEC-103: with Settings > Streaming > "Download with the app itself" on, the app's own search and quality card queue it (own_download). True when it was handled; False carries on
  with Elementum's route below, exactly as before (no service signed in, nothing found, any error)."""
  try:
   import peer_download
   if peer_download.wanted():      # ISSUE-742: nothing signed in: peers, with the app's own rows in Library status (the old Elementum /play route showed nothing and ended silently)
    values={'type':'movie' if k=='movie' else 'episode','title':title,'year':year,'tmdb':tmdb,'season':season if k!='movie' else '','episode':str(e) if e else ''}
    if peer_download.start_one(values):return True
  except Exception as error:
   xbmc.log('Kodi iOS download: peer route not used (%s)'%type(error).__name__,xbmc.LOGWARNING)
  try:
   import own_download
   if not own_download.enabled():return False
   return own_download.start_one({'type':'movie' if k=='movie' else 'episode','title':title,'year':year,'tmdb':tmdb,'season':season if k!='movie' else '','episode':str(e) if e else ''})
  except Exception as error:
   xbmc.log('Kodi iOS download: own route not used (%s)'%type(error).__name__,xbmc.LOGWARNING);return False
 def several(numbers,owned,names):
  """Several episodes, the whole season or the ticked ones: one quality card for all of them, each episode its own file (season-pack-mockups boards B, C, D: never a ready-made pack).
  The app's own route first, else the season search with its own card."""
  import season_sources,xbmcvfs
  home=xbmcgui.Window(10000)
  home.setProperty('IOSSeason.Poster',__import__('win_download_flow').poster_for(xbmc,tmdb,title) if os.name=='nt' else (xbmc.getInfoLabel('ListItem.Art(tvshow.poster)') or xbmc.getInfoLabel('ListItem.Art(poster)')))
  try:
   import own_download
   if own_season() and own_download.start_season({'type':'episode','title':title,'year':year,'tmdb':tmdb,'season':season},numbers,owned):return
  except Exception as error:xbmc.log('Kodi iOS download: own season route not used (%s)'%type(error).__name__,xbmc.LOGWARNING)
  season_sources.build(xbmc,xbmcgui,dialog,home,xbmcvfs.translatePath('special://profile/'),tmdb,title,season,numbers,owned,names)
 def own_season():
  """True when the app's own route takes a season: it is switched on, or nobody is signed in (own_route's rule for one episode)."""
  import own_download,peer_download
  return own_download.enabled() or peer_download.wanted()
 def start(k,e=None):
  if own_route(k,e):return
  # Every entry point shares the post-selection cloud prompt. Do not wait for a local torrent:
  # the /play or /download URI is intercepted before Elementum can add one.
  url=dl.plugin_url(k,tmdb,season,e)
  # The searching card names what is searched in the app's own words (Burst may only know the original-language
  # title, e.g. Japanese, which the app's font cannot draw): KODI-IOS-SEARCH-CARD reads these for two minutes.
  try:
   import time as _t
   home=xbmcgui.Window(10000)
   home.setProperty('IOSSearch.Name',str(title));home.setProperty('IOSSearch.NameAt',str(_t.time()))
   home.setProperty('IOSSearch.Context',t('Season %s · Episode %s')%(season,e) if k=='episode' else ('%s'%year if year else ''))
  except Exception:pass
  try:
   import download_for
   if k=='episode':download_for.say(xbmcgui.Window(10000),title,tmdb,season,e)   # the cloud route names the copy and files it under TV Shows (ISSUE-557)
   else:download_for.clear(xbmcgui.Window(10000))
  except Exception:pass
  if k=='episode':
   import episode_watch
   episode_watch.canceled(xbmcgui.Window(10000),{'tmdb':tmdb,'season':season,'episode':e},clear=True)
  import provider_fallback_hooks,source_match
  exp=source_match.expected('movie' if k=='movie' else 'episode',[title],year=year if k=='movie' else None,
                           tmdb=tmdb,season=season if k!='movie' else None,episode=e if k=='episode' else None)
  def primary(url):
   import p2p_switch
   if not p2p_switch.windows():return None      # a phone has no engine to search with: straight to the app's own source picker
   try:return dl.follow(url)
   except OSError:
    if elementum_engine.DIED[0]:dialog.ok(t('Download'),t('The download engine could not start because its network port is busy. Close Kodi completely and open it again, then try the download again.'))
    raise
  provider_fallback_hooks.download_follow(url,exp,primary,cancel=xbmc.Monitor().abortRequested)
 if kind=='season':
  if pick==1:
   import json
   waiting(True)
   try:
    answer=json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Files.GetDirectory','params':{
     'directory':dl.season_path(tmdb,season),'media':'video','properties':['episode','title']}})))
   finally:waiting(False)
   choices=dl.episode_choices(answer.get('result',{}).get('files'))
   if not choices:dialog.ok(t('Download'),t('Could not list the episodes of season %s.')%season);return
   # Owner (build-132): ticking in Fuse's multi-select did not register, so OK came back empty and the page just
   # closed. One tap now picks one episode; "Several episodes..." keeps the tick list and says when none was ticked.
   # Owner (2026-11-30, build 856: "download, select episode ... was super slow"): this asked for a strict copy check of every episode (52 for One Piece), one after another, each with
   # its own busy ring and, on a miss, a live Google Drive lookup. The marks on the list now come from the phone's files and the saved Drive listing only (no network, no ring); the
   # strict check runs below for the episodes actually picked.
   quick=lambda n:False if args.get('replace')=='1' else bool(owned_copy('episode',title,'',season,n,cloud='cached'))
   import win_download_flow
   card,owned=win_download_flow.pick_episodes_loading(xbmc,values.get('title') or t('Download'),season,choices,quick,win_download_flow.poster_for(xbmc,tmdb,values.get('title') or title))   # Windows, board download-3: one page for one or many
   if card==win_download_flow.CANCEL:return
   if owned is None:owned=[quick(n) for n,label in choices]
   labels=dl.mark_owned([label for n,label in choices],owned)
   if card is not None:
    chosen=card;xbmc.log('Kodi iOS download: ticked %s'%chosen,xbmc.LOGINFO)
   elif os.name=='nt':
    dialog.ok(t('Download'),t('The episodes could not be loaded. Check your internet and try again.'));return
   else:
    pick=dialog.select(t('Season %s: which episode?')%season,labels+[t('Several episodes...')])
    xbmc.log('Kodi iOS download: season %s episode list, picked %s'%(season,pick),xbmc.LOGINFO)
    if pick<0:return
    if pick<len(choices):chosen=[pick]
    else:
     chosen=dialog.multiselect(t('Season %s: tick the episodes')%season,labels) or []
     xbmc.log('Kodi iOS download: ticked %s'%chosen,xbmc.LOGINFO)
     if not chosen:dialog.ok(t('Download'),t('No episode was ticked. Tap an episode to tick it, then OK.'));return
   for i in chosen:
    if not owned[i] and check('episode',season,choices[i][0]):owned[i]=True   # the strict check, for the picked episodes only
   again_chosen=[i for i in chosen if owned[i]]
   if again_chosen and not dialog.yesno(t('Already downloaded'),t('%d of the chosen episodes is already downloaded. Download it again?' if len(again_chosen)==1 else '%d of the chosen episodes are already downloaded. Download them again?')%len(again_chosen),nolabel=t('Skip them'),yeslabel=t('Download again')):
    chosen=[i for i in chosen if not owned[i]]
    if not chosen:return
   episodes=[choices[i][0] for i in chosen]
   if len(episodes)>1 and own_season():      # PC, 2026-12-31: of five ticked only the first was queued, the pick the others follow is one the app's own route never leaves
    several(episodes,set(),{choices[i][0]:choices[i][1].split('. ',1)[-1] for i in chosen});return
   # Build 206: the first is picked by hand; the others follow that pick (rest_of_season), one question.
   home=xbmcgui.Window(10000);home.clearProperty(SEASON_PICK)
   start('episode',episodes[0])
   if len(episodes)>1:
    try:pick=json.loads(home.getProperty(SEASON_PICK) or 'null')
    except ValueError:pick=None
    if pick:home.setProperty(SEASON_PICK,json.dumps(dict(pick,coverage=t('Episode %d only')%episodes[0])))
    rest_of_season(xbmc,xbmcgui,dialog,home,title,season,episodes,set(),lambda n:start('episode',n))
   return
  # Whole season: verify real packs first, otherwise scan aired episodes before offering quality.
  numbers=[];names={}
  import json,season_sources
  for attempt in (1,2):   # TMDb Helper can time out on its first listing of a long season; once more
   try:
    answer=json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Files.GetDirectory','params':{
     'directory':dl.season_path(tmdb,season),'media':'video','properties':['episode','title','firstaired','premiered']}})))
    files=answer.get('result',{}).get('files') or []
    numbers=season_sources.aired(files)
    names={int(f['episode']):f.get('title') or '' for f in files if f.get('episode')}
    xbmc.log('Kodi iOS download: season %s listing: %d rows, %d aired%s'%(season,len(files),len(numbers),
             (' (error %s)'%answer['error'].get('message','')) if answer.get('error') else ''),xbmc.LOGINFO)
   except Exception as error:
    xbmc.log('Kodi iOS download: season %s listing failed: %s'%(season,type(error).__name__),xbmc.LOGWARNING)
   if numbers:break
  owned={n for n in numbers if check('episode',season,n)}
  question=dl.season_question(season,len(owned),len(numbers)) if numbers else None
  if question and own_season() and len(owned)<len(numbers):question=None      # the app's own route skips the episodes already here and downloads the rest: no "Elementum downloads the whole season" question
  if question and not dialog.yesno(question[0],question[1],nolabel=t('Cancel'),yeslabel=t('Download')):return
  again=bool(question)      # build 1082 log 9554172b: "Download the season again?" was answered yes, then "already downloaded or queued" ended it with no picker
  import season_sources,xbmcvfs
  profile=xbmcvfs.translatePath('special://profile/')
  if again:owned=set()
  if numbers and set(numbers)<=owned|season_sources.pending_episodes(profile,tmdb,season,numbers):
   dialog.ok(t('Download season'),t('Every aired episode is already downloaded or queued.'));return
  home=xbmcgui.Window(10000);home.clearProperty(SEASON_PICK)
  if not numbers:
   dialog.ok(t('Download season'),t('No aired episodes could be verified for this season. Try refreshing the show.'));return
  several(numbers,owned,names)      # Owner (2026-11-12): always built from single episodes at the quality picked
  return
 start(kind,episode)

QUALITY_NAMES={'4k':'4K','1440p':'1440p','1080p':'1080p','720p':'720p','480p':'480p','sd':'SD'}
def quality_name(q):return QUALITY_NAMES.get(str(q or '').lower(),str(q or 'SD').upper())
SEASON_PICK='KodiIOS.SeasonPick';AUTO_PICK='KodiIOS.AutoPick';AUTO_RESULT='KodiIOS.AutoPick.Result'
AUTO_SECONDS=300   # one episode's search and queueing; renewed for each

def covered(coverage):
 """The episodes an "Episode 3 only" / "Episodes 1-4 only" version holds (deck_picker / source_match.coverage)."""
 import re
 m=re.match(r'Episodes? (\d+)(?:-(\d+))? only',coverage or '')
 return set(range(int(m.group(1)),int(m.group(2) or m.group(1))+1)) if m else set()

def missing_episodes(numbers,owned,pick):
 """The season's episodes still to get after the version picked: none when it was a full season (coverage '') or
 unknown; otherwise every listed episode that is neither in that version nor already downloaded."""
 if not pick or pick.get('coverage') in (None,''):return []
 have=covered(pick['coverage'])|set(owned)
 return [n for n in numbers if n not in have]

def summary(title,season,results,quality):
 """'Lanterns season 1: 8 episodes queued in 4K' and what came at another quality or was not found."""
 got=[n for n,r in results if r.get('found')]
 other=[t('E%02d in %s')%(n,quality_name(r['quality'])) for n,r in results if r.get('found') and r.get('quality')!=quality]
 lost=['E%02d'%n for n,r in results if not r.get('found')]
 text=(t('%d episode queued in %s') if len(got)==1 else t('%d episodes queued in %s'))%(len(got),quality_name(quality))
 if other:text+=' · '+', '.join(other)
 if lost:text+=' · '+t('not found yet: ')+', '.join(lost)
 return t('%s season %s')%(title,season),text

def rest_of_season(xbmc,xbmcgui,dialog,home,title,season,numbers,owned,start_episode,now=None):
 """Owner (build 205): "cant it automatically pick sources based off my first quality pick?". When the version
 picked for a season held some episodes only, the others are found and queued one by one in the same quality
 (deck_picker.auto_choose picks; elementum_cloud queues without asking again)."""
 import json,time
 try:pick=json.loads(home.getProperty(SEASON_PICK) or 'null')
 except ValueError:pick=None
 home.clearProperty(SEASON_PICK)
 rest=missing_episodes(numbers,owned,pick)
 if not rest:return []
 label='%s%s'%(quality_name(pick['quality']),' · '+pick['hdr'] if pick.get('hdr') else '')
 if not dialog.yesno(t('Rest of season %s')%season,t('That version held %s. Get the other %d episode automatically in the same quality (%s)?' if len(rest)==1 else 'That version held %s. Get the other %d episodes automatically in the same quality (%s)?')%(
   pick['coverage'][0].lower()+pick['coverage'][1:],len(rest),label),nolabel=t('Not now'),yeslabel=t('Get them')):return []
 try:mode=int(home.getProperty('KodiIOS.LastSaveMode') or 0)
 except ValueError:mode=0
 import loading;progress=loading.progress(xbmcgui);progress.create(t('Rest of season %s')%season,t('Finding versions…'))   # Windows: our card (board popups-03)
 results=[]
 try:
  for k,n in enumerate(rest):
   if progress.iscanceled() or xbmc.Monitor().abortRequested():break
   progress.update(int(100*k/len(rest)),t('Finding %s · S%02dE%02d (%d of %d)')%(title,int(season),n,k+1,len(rest)))
   home.clearProperty(AUTO_RESULT)
   home.setProperty(AUTO_PICK,json.dumps({'profile':pick,'mode':mode,'until':(now or time.time())+AUTO_SECONDS}))
   try:start_episode(n)
   except Exception as error:import diagnostics;xbmc.log('Kodi iOS download: S%sE%s automatic: %s'%(season,n,diagnostics.error_text(error)),xbmc.LOGWARNING)
   try:result=json.loads(home.getProperty(AUTO_RESULT) or '{}')
   except ValueError:result={}
   results.append((n,result))
   xbmc.log('Kodi iOS download: S%sE%s automatic: %s'%(season,n,result.get('name') or 'nothing found'),xbmc.LOGINFO)
 finally:
  home.clearProperty(AUTO_PICK);progress.close()
 if results:
  heading,text=summary(title,season,results,pick['quality'])
  notices.note('download',heading,text)
  dialog.notification(heading,text,xbmcgui.NOTIFICATION_INFO,6000)
 return results

def main():
 # Owner (build-127): after picking episodes nothing happened. Every step is logged and a failure is shown, never
 # a silent stop.
 import traceback,xbmc,xbmcgui,win_dialogs
 for attempt in (1,2):
  try:run();return
  except dl.Canceled as error:import diagnostics;xbmc.log('Kodi iOS download: not started (%s)'%diagnostics.error_text(error),xbmc.LOGINFO);return      # the person's own answer, or a card that said why: nothing went wrong
  except Exception as error:
   xbmc.log('Kodi iOS download failed: %s\n%s'%(error,traceback.format_exc()),xbmc.LOGERROR)
   dialog=win_dialogs.wrap(xbmcgui.Dialog())
   if hasattr(dialog,'retry'):      # Windows (board download-4, screen 3): Try again is offered once
    if attempt==1 and dialog.retry(t('Download'),t('Download could not start. Check your internet and try again.')):continue
    return
   dialog.ok(t('Download'),t('Download could not start: %s')%error);return

if __name__=='__main__':main()
