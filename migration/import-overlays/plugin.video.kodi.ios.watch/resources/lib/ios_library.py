"""Library › Movies / TV Shows for the iPhone: Kodi's own library together with the videos kept in Google Drive ›
Kodi Downloads (service.kodi.ios.bootstrap/resources/lib/drivelibrary.py reads Drive).

plugin://plugin.video.kodi.ios.watch/?action=library&type=movie        movies
plugin://plugin.video.kodi.ios.watch/?action=library&type=tv           shows (a Drive show opens its episodes)
plugin://plugin.video.kodi.ios.watch/?action=library&type=tv&folder=ID episodes of one show folder in Drive
plugin://plugin.video.kodi.ios.watch/?action=library&type=tv&show=T&merge=1[&folder=ID] one show from the phone and Drive
"""
try:from ios_words import t as _w
except ImportError:_w=lambda english:english   # loaded by itself (a test): English
import json,math,os,re,sys,time,urllib.parse
BOOT='special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib'
STATE='special://profile/addon_data/service.kodi.ios.bootstrap/'
ME='plugin://plugin.video.kodi.ios.watch/'
REFRESH='RunPlugin('+ME+'?action=library_refresh)'

def page_url(params):return ME+'?'+urllib.parse.urlencode(dict(action='library',**params))

def current_params(path):
 """Only our Library can be refreshed; rebuild the URL instead of executing an arbitrary folder path."""
 url=urllib.parse.urlsplit(path);query=urllib.parse.parse_qs(url.query)
 if url.scheme!='plugin' or url.netloc!='plugin.video.kodi.ios.watch' or query.get('action')!=['library']:return None
 return {k:v[0] for k,v in query.items() if k in ('type','folder','show','year','local','loose','merge','season')}

def refresh_current(info,invoke):
 params=current_params(info('Container.FolderPath'))
 if params is not None:invoke('Container.Refresh(%s)'%page_url(dict(params,fresh='1')))

def root_directory(handle):
 """A real destination for Kodi's parent-folder entry and the add-on's root."""
 import xbmcgui,xbmcplugin
 for title,kind in ((_w('Movies'),'movie'),(_w('TV Shows'),'tv')):
  li=xbmcgui.ListItem(label=title,offscreen=True)
  xbmcplugin.addDirectoryItem(handle,page_url({'type':kind}),li,isFolder=True)
 xbmcplugin.setPluginCategory(handle,_w('Library'));xbmcplugin.setContent(handle,'files')
 xbmcplugin.endOfDirectory(handle,cacheToDisc=False)

def local_entries(kind,lib):
 """Local completion is independent of a Kodi scan or a future Drive upload."""
 from ios_downloaded import completed_files
 out=[]
 for path in completed_files(kind):
  info=lib.parse(os.path.basename(path))
  # Season packs often use just S01E02.mkv or Episode S01E02.mkv inside a named show folder.
  if info['title'].casefold() in ('movie','video','feature','episode') or re.match(r'^(?:s\d+[ ._-]*e\d+|\d+x\d+)',info['title'],re.I):
   for parent in list(reversed(os.path.dirname(path).split(os.sep))):
    if not parent or parent in ('Movies','TV Shows','Kodi Downloads','Elementum Downloads'):break
    candidate=lib.parse(parent)
    if re.match(r'^(?:season\b|s\d+\b)',parent,re.I):continue
    info['title']=candidate['title'];info['year']=info['year'] or candidate['year'];break
  if (kind=='movie' and info['season']) or (kind=='tv' and not info['season']):continue
  out.append(dict(info,path=path))
 return out

def mark_open(via):
 """Roadmap 1C.1: the service logs how long this open takes to a playing picture (open_timing.py)."""
 try:
  import json,time,xbmcgui
  xbmcgui.Window(10000).setProperty('KodiIOS.Open',json.dumps({'t':time.time(),'via':via}))
 except Exception:pass

def mark_resolved():
 """Roadmap 1C.1: the address has been handed to Kodi (the 'resolve' stage of the open timing line ends here)."""
 try:
  import time,xbmcgui
  xbmcgui.Window(10000).setProperty('KodiIOS.OpenResolved',repr(time.time()))
 except Exception:pass

def drive_file_id(path):
 """The Drive file id of a Google Drive add-on play link, or ''."""
 url=urllib.parse.urlsplit(str(path or ''));query=urllib.parse.parse_qs(url.query)
 if url.scheme=='plugin' and url.netloc=='plugin.googledrive' and query.get('action')==['play']:return (query.get('item_id') or [''])[0]
 return ''

def warm_copy(path,xbmcvfs=None,ask=None):
 """Roadmap 1A.4: a title's page opened, so the app's Drive proxy reads the start and the end (the index) of the
 file Play will open, before Play is tapped. One title per page, never per row focus. Quiet when it cannot."""
 try:
  file_id=drive_file_id(path)
  if not file_id:return False
  import xbmcgui
  port=xbmcgui.Window(10000).getProperty('KodiIOS.DriveProxy')
  if not port.isdigit():return False
  if ask is None:
   boot_path(xbmcvfs);import drive_proxy;ask=drive_proxy.ask_warm
  return bool(ask(int(port),file_id))
 except Exception:return False

def prefetch_copy(path,xbmcvfs=None,ask=None,at=None):
 """A copy that may play next (the next episode, the movie most likely to be resumed, a Continue Watching item): the app's Drive proxy keeps its first
 24 MB and last 4 MB on the phone until it plays (Wi-Fi only, kept past the current video's stop), so it opens and autoplays without a Drive wait.
 Asked on a thread: a page never waits for it. Quiet when it cannot."""
 try:
  file_id=drive_file_id(path)
  if not file_id:return False
  import xbmcgui,threading
  port=xbmcgui.Window(10000).getProperty('KodiIOS.DriveProxy')
  if not port.isdigit():return False
  if ask is None:
   boot_path(xbmcvfs);import drive_proxy;ask=drive_proxy.ask_prefetch
  args=(int(port),file_id);kwargs={'at':at} if at else {}
  listing=LISTING[0]
  if os.name=='nt' and listing is not None:
   # PC only (2026-12-18): the first open of a downloaded show's season took 3.39 s while the proxy's prefetch reads ran in the same Python
   # (one shared lock for every add-on): asked while a Library page is being listed, the reads start once that listing is handed to Kodi,
   # plus PC_PREFETCH_AFTER. Asked from anywhere else, or on the phone, they start at once as before.
   target,after,most=ask,PC_PREFETCH_AFTER,PC_PREFETCH_WAIT
   def ask(*a,**k):
    listing.wait(most);time.sleep(after);return target(*a,**k)
  threading.Thread(target=ask,args=args,kwargs=kwargs,daemon=True).start()
  return True
 except Exception:return False

PC_PREFETCH_AFTER=1.0     # seconds after the listing before a PC prefetch starts
PC_PREFETCH_WAIT=10.0     # at most this long waiting for the listing
LISTING=[None]            # the Event of the Library listing being built now (_directory), else None

def live_proxy_port(xbmc,xbmcgui,xbmcvfs):
 """The app's Drive proxy port as a string, or '' when it does not answer (ISSUE-355)."""
 window=xbmcgui.Window(10000)
 try:   # build 634 log 4c4cf619: a Continue 6 s after launch found no proxy yet (it was up at 8 s) and played through the Drive add-on's own server, which could not be cut when Next Episode stopped it for 26 s: in the first 40 s after the service started, wait up to 5 s for it
  import time
  began=float(window.getProperty('KodiIOS.ServiceStart') or 0)
  if not window.getProperty('KodiIOS.DriveProxy') and began and time.time()-began<40:
   for _ in range(25):
    if window.getProperty('KodiIOS.DriveProxy'):break
    xbmc.sleep(200)
 except Exception:pass
 try:
  boot_path(xbmcvfs);import drive_proxy
  port=drive_proxy.live_port(lambda:window.getProperty('KodiIOS.DriveProxy'),lambda p:window.setProperty(drive_proxy.DEAD,str(p)),lambda s:xbmc.sleep(int(s*1000)))
  if port is None and window.getProperty('KodiIOS.DriveProxy'):xbmc.log('Kodi iOS Library: the app proxy did not answer; using the Drive add-on stream',xbmc.LOGWARNING)
  return str(port) if port else ''
 except Exception:return window.getProperty('KodiIOS.DriveProxy')   # the check itself failed: use the published port as before

def movie_warm_target(rows):
 """The Drive movie most likely to be played next from the Movies list: the first one with a resume point."""
 for route,_,_,info,folder in rows:
  if folder or info.get('mediatype')!='movie' or info.get('source')!='drive' or not (info.get('resume') or {}).get('position'):continue
  found=(urllib.parse.parse_qs(urllib.parse.urlsplit(route).query).get('path') or [''])[0]
  if drive_file_id(found):return found
 return ''

def let_go(xbmc):
 """Before Kodi is given another video: a P2P film still on lets its waiting reads go, or the switch hangs (p2p_leave). Windows: a film still on is closed first, as own_play does.
 Kodi waited 14 s for a silent host, and the end of that film took the new one with it: Home (laptop, 2026-12-31)."""
 try:
  import xbmcvfs
  boot_path(xbmcvfs);leave=__import__('p2p_leave')
  if not (os.name=='nt' and leave.first(xbmc,own=True)):leave.leaving(xbmc)
 except Exception:pass


def boot_path(xbmcvfs):
 """The bootstrap add-on's lib on sys.path (drivelibrary), once per reused interpreter."""
 boot=xbmcvfs.translatePath(BOOT)
 if boot not in sys.path:sys.path.insert(0,boot)  # reused interpreter: once
 return boot

def source_line(source):
 """Where a downloaded title is kept (the row's second label): 'On this iPhone' on the phone, 'On this PC' on Windows. boot_path() first."""
 import device_words
 return {'local':_w('On this PC') if os.name=='nt' else 'On '+device_words.this_device(),'drive':'Google Drive','premiumize':_w('Premiumize cloud'),'multi':_w('In several places')}.get(
     source,_w('This PC and Google Drive') if os.name=='nt' else 'iPhone and Google Drive')

def show_key(title):return re.sub(r'[^0-9a-z]+','',str(title).casefold())

def local_rows(kind,show,year,entries,lib,art_cache,key,get,cached_only=False,any_year=False):
 rows=[];seen=set()
 for entry in entries:
  identity=(entry['title'].casefold(),entry['year'])
  if show and (show_key(entry['title'])!=show_key(show) if any_year else identity!=(show.casefold(),year)):continue
  if kind=='tv' and not show:
   if identity in seen:continue
   seen.add(identity);path=page_url({'type':'tv','local':'1','show':entry['title'],'year':entry['year']})
   label=entry['title'];info={'mediatype':'tvshow','year':entry['year'],'source':'local'};folder=True
  else:
   path=entry['path'];folder=False;label=entry['title'];info={'year':entry['year'],'source':'local','mediatype':'movie'}
   if kind=='tv':
    label='S%02dE%02d'%(int(entry['season']),int(entry['episode']))
    info.update(mediatype='episode',season=entry['season'],episode=entry['episode'],tvshowtitle=entry['title'])
  art=lib.artwork(kind,entry['title'],entry['year'],key,art_cache,get,cached_only=cached_only)
  rows.append((path,label,art,info,folder))
 return sorted(rows,key=lambda r:(int(r[3].get('season') or 0),int(r[3].get('episode') or 0),r[1].casefold()))

def library_rows(kind,rpc):
 """Kodi's own library: [(path, label, art, info, is_folder)]."""
 rows=[]
 if kind=='movie':
  for m in rpc('VideoLibrary.GetMovies',{'properties':['title','year','art','file','plot','resume']}).get('movies',[]):
   rows.append((m['file'],m['title'],m.get('art',{}),{'year':m.get('year'),'plot':m.get('plot',''),'mediatype':'movie',
                'resume':m.get('resume') or {}},False))
 else:
  for s in rpc('VideoLibrary.GetTVShows',{'properties':['title','year','art','plot']}).get('tvshows',[]):
   rows.append(('videodb://tvshows/titles/%d/'%s['tvshowid'],s['title'],s.get('art',{}),{'year':s.get('year'),'plot':s.get('plot',''),
                'mediatype':'tvshow'},True))
 return rows

def drive_rows(kind,folder,show,lib,state_dir,art_cache,key,get,fresh=False,loose=False,year='',cached_only=False):
 """Google Drive › Kodi Downloads: [(path, label, art, info, is_folder)]."""
 entries,driveid=lib.listing(kind,state_dir,folder,strict=True,fresh=fresh,stale_ok=True)
 rows=[]
 for e in entries:
  if folder and loose and (e['title'].casefold()!=show.casefold() or e['year']!=year):continue
  if folder:
   art=lib.artwork('tv',show or e['title'],'',key,art_cache,get,cached_only=cached_only)
   label=('S%02dE%02d  '%(int(e['season']),int(e['episode'])) if e['season'] else '')+(e['title'] if not show else '')
   rows.append((lib.play_url(driveid,e['id']),label.strip() or e['name'],{'poster':art.get('poster',''),'fanart':art.get('fanart',''),'thumb':art.get('fanart','')},
                {'mediatype':'episode','season':e['season'],'episode':e['episode'],'tvshowtitle':show,'source':'drive'},False))
  elif kind=='movie':
   art=lib.artwork('movie',e['title'],e['year'],key,art_cache,get,cached_only=cached_only)
   rows.append((lib.play_url(driveid,e['id']),e['title'],{'poster':art.get('poster',''),'fanart':art.get('fanart','')},
                {'year':e['year'],'plot':art.get('plot',''),'mediatype':'movie','source':'drive'},False))
  else:
   art=lib.artwork('tv',e['title'],e['year'],key,art_cache,get,cached_only=cached_only)
   params={'type':'tv','folder':e['id'],'show':e['title']}
   if e.get('loose'):params.update(loose='1',year=e['year'])
   path=page_url(params)
   rows.append((path,e['title'],{'poster':art.get('poster',''),'fanart':art.get('fanart','')},
                {'year':e['year'],'plot':art.get('plot',''),'mediatype':'tvshow','source':'drive'},True))
 return rows

def pm_rows(kind,lib,state_dir,art_cache,key,get,fresh=False,cached_only=False):
 """Premiumize cloud (My Files): [(path, label, art, info, is_folder)] for the movies or the shows list, like drive_rows; a show opens its merged page by name (cloud_entries finds its episodes)."""
 import premiumize_library as pm
 entries,_=pm.listing(kind,state_dir,fresh=fresh,stale_ok=True)
 rows=[]
 for e in entries:
  art=lib.artwork(kind,e['title'],e['year'],key,art_cache,get,cached_only=cached_only)
  base={'poster':art.get('poster',''),'fanart':art.get('fanart','')}
  if kind=='movie':
   rows.append((pm.play_url(e['id']),e['title'],base,{'year':e['year'],'plot':art.get('plot',''),'mediatype':'movie','source':'premiumize'},False))
  else:
   rows.append((page_url({'type':'tv','show':e['title'],'year':e['year'],'merge':'1'}),e['title'],base,
                {'year':e['year'],'plot':art.get('plot',''),'mediatype':'tvshow','source':'premiumize'},True))
 return rows

# Owner (build 146): one show was listed three times (phone episode, a season pack still seeding with "(2026)" in its
# folder name, and the Drive folder), and the same movie can be both on the phone and on Drive.
def merge_shows(rows):
 """One card per downloaded show (same name ignoring case, punctuation and year), opening one page with the
 phone's and Drive's episodes. Kodi's own library rows are left alone."""
 order=[];groups={}
 for row in rows:
  info=row[3]
  if info.get('mediatype')!='tvshow' or info.get('source') not in ('local','drive','premiumize'):order.append(row);continue
  k=show_key(row[1])
  if k not in groups:groups[k]=[];order.append(k)
  groups[k].append(row)
 out=[]
 for item in order:
  if not isinstance(item,str):out.append(item);continue
  group=groups[item]
  if len(group)==1:out.append(group[0]);continue
  params={'type':'tv','show':group[0][1],'merge':'1'}
  for path,label,art,info,folder in group:
   found=current_params(path) or {}
   if info['source']=='drive' and found.get('folder') and 'folder' not in params:
    params['folder']=found['folder']
    if found.get('loose'):params.update(loose='1',year=found.get('year',''))
  art=next((r[2] for r in group if r[2].get('poster')),group[0][2])
  sources={r[3]['source'] for r in group}
  info=dict(group[0][3],source=(('both' if sources<={'local','drive'} else 'multi') if len(sources)>1 else sources.pop()))
  out.append((page_url(params),group[0][1],art,info,True))
 return out

def merge_movies(rows):
 """A movie both on the phone and on Drive shows once (the phone copy, listed first, plays without streaming)."""
 out=[];seen=set()
 for row in rows:
  info=row[3]
  if info.get('mediatype')=='movie' and info.get('source') in ('local','drive','premiumize'):
   k=(show_key(row[1]),str(info.get('year') or ''))
   if k in seen:continue
   seen.add(k)
  out.append(row)
 return out

def episode_rows(rows,show,lib,art_cache,key,get,cached_only=True):
 """The show's episodes once each (phone copy first), in order, with TMDb names, plots, stills and the show's art
 for the page header (the same window TMDb Helper's show pages use)."""
 showart=lib.artwork('tv',show,'',key,art_cache,get,cached_only=cached_only) if show else {}
 showart=dict(showart,**lib.show_details(showart.get('tmdb_id'),key,art_cache,get,cached_only=cached_only))
 tmdb=showart.get('tmdb_id');out=[];seen=set()
 for path,label,art,info,folder in rows:
  if info.get('mediatype')!='episode':out.append((path,label,art,info,folder));continue
  number=(int(info.get('season') or 0),int(info.get('episode') or 0))
  if number!=(0,0):
   if number in seen:continue
   seen.add(number)
  ep=(lib.season(tmdb,number[0],key,art_cache,get,cached_only=cached_only).get(str(number[1]),{}) if tmdb else {})
  fan=showart.get('fanart') or art.get('fanart','');poster=showart.get('poster') or art.get('poster','')
  art=dict(art,**{k:v for k,v in {'fanart':fan,'poster':poster,'tvshow.fanart':fan,'tvshow.poster':poster,
                                  'tvshow.clearlogo':showart.get('clearlogo'),'thumb':ep.get('thumb') or art.get('thumb') or fan}.items() if v})
  info=dict(info,tvshowtitle=info.get('tvshowtitle') or show)
  if ep.get('plot'):info['plot']=ep['plot']
  if ep.get('runtime'):info['duration']=int(ep['runtime'])*60
  if ep.get('aired'):info['premiered']=ep['aired']
  if showart.get('rating'):info['rating']=showart['rating']
  if showart.get('genres'):info['genres']=showart['genres']
  if showart.get('year'):info['year']=showart['year']
  info['tmdb_id']=tmdb or ''
  # Roadmap 2.2: a file named only by its show ('phony.s01e01…') is listed as 'Episode 1', not as the show.
  if not ep.get('title') and number[1] and (not label or show_key(label)==show_key(show) or show_key(label)==show_key(info.get('tvshowtitle'))):
   label=_w('Episode %d')%number[1]
  out.append((path,ep.get('title') or label,art,info,folder))
 return sorted(out,key=lambda r:(int(r[3].get('season') or 0),int(r[3].get('episode') or 0)) if r[3].get('mediatype')=='episode' else (-1,0))

def cloud_entries(params,lib,state_dir,fresh=False):
 """Every matching downloaded-show folder, not just the first phone/Drive duplicate selected on the grid."""
 show=params.get('show','');folders,driveid=lib.listing('tv',state_dir,strict=True,fresh=fresh,stale_ok=True)
 matches=[entry for entry in folders if show_key(entry.get('title'))==show_key(show)]
 if params.get('folder') and not any(entry.get('id')==params['folder'] for entry in matches):
  matches.append({'id':params['folder'],'loose':params.get('loose')=='1','year':params.get('year','')})
 out=[];seen=set()
 for folder in matches:
  entries,driveid=lib.listing('tv',state_dir,folder['id'],strict=True,fresh=fresh,stale_ok=True)
  for entry in entries:
   if folder.get('loose') and (show_key(entry.get('title'))!=show_key(show) or entry.get('year','')!=folder.get('year','')):continue
   if entry['id'] in seen:continue
   seen.add(entry['id']);out.append(dict(entry,_driveid=driveid))
 try:   # Premiumize cloud: the same show by name (its episodes are not in a Drive folder)
  import premiumize_library as pm
  shows,_=pm.listing('tv',state_dir,stale_ok=True)
  for found in shows:
   if show_key(found.get('title'))!=show_key(show):continue
   episodes,_=pm.listing('tv',state_dir,found['id'],stale_ok=True)
   for entry in episodes:
    if entry['id'] not in seen:seen.add(entry['id']);out.append(dict(entry,_driveid=pm.ID,_pm=True))
 except Exception as error:
  try:
   import xbmc;xbmc.log('Kodi iOS Library: Premiumize cloud listing failed: '+type(error).__name__,xbmc.LOGWARNING)
  except Exception:pass
 return out

def downloaded_rows(params,lib,state_dir,local,art_cache,key,cloud=()):
 """The show's real completed copies only, with phone copies preferred over matching Drive episodes."""
 show=params.get('show','')
 rows=local_rows('tv',show,params.get('year',''),local,lib,art_cache,key,None,cached_only=True,any_year=True)
 for entry in cloud:
  pm=bool(entry.get('_pm'))
  if pm:import premiumize_library as _pm
  rows.append(((_pm.play_url(entry['id']) if pm else lib.play_url(entry['_driveid'],entry['id'])),entry.get('title') or entry['name'],{},
               {'mediatype':'episode','season':entry.get('season') or '0','episode':entry.get('episode') or '0',
                'tvshowtitle':show,'source':'premiumize' if pm else 'drive'},False))
 return episode_rows(rows,show,lib,art_cache,key,None)

def resume_rows(rows,show,rpc,history):
 """Read Kodi bookmarks plus the app's latest episode progress, matching show and coordinates, never 'Pilot'."""
 saved={}
 for entry in history.get('items',{}).values():
  if entry.get('kind')!='episode' or show_key(entry.get('tvshowtitle'))!=show_key(show):continue
  try:number=(int(entry.get('season') or 0),int(entry.get('episode') or 0))
  except (ValueError,TypeError):continue
  if number not in saved or entry.get('played',0)>saved[number].get('played',0):saved[number]=entry
 # Files.GetFileDetails rescans a parent directory and can invoke a plugin directory for a plugin URL.
 # Batch local parents once; Drive/provider URLs are never passed to filesystem RPCs.
 bookmarks={}
 parents={os.path.dirname(row[0]) for row in rows if os.path.isabs(row[0])}
 for parent in sorted(parents):
  try:files=rpc('Files.GetDirectory',{'directory':parent,'media':'video','properties':['resume','playcount','lastplayed']}).get('files') or []
  except (ValueError,RuntimeError):files=[]
  for entry in files:
   if entry.get('file'):bookmarks[entry['file']]=entry
 if any(not os.path.isabs(row[0]) for row in rows):
  try:
   entries=rpc('VideoLibrary.GetEpisodes',{'filter':{'field':'tvshow','operator':'is','value':show},
                  'properties':['file','resume','playcount','lastplayed']}).get('episodes') or []
  except (ValueError,RuntimeError):entries=[]
  for entry in entries:
   if entry.get('file'):bookmarks[entry['file']]=entry
 out=[]
 for path,label,art,info,folder in rows:
  info=dict(info);number=(int(info.get('season') or 0),int(info.get('episode') or 0))
  details=bookmarks.get(path) or {}
  resume=details.get('resume') or {};position=seconds(resume.get('position'));total=seconds(resume.get('total'))
  latest=saved.get(number) or {};played=seconds(latest.get('played'));bookmark_played=0
  try:bookmark_played=time.mktime(time.strptime(details.get('lastplayed') or '','%Y-%m-%d %H:%M:%S'))
  except (ValueError,TypeError,OverflowError):pass
  watched=bool(details.get('playcount'))
  if latest and played>=bookmark_played:
   position=seconds(latest.get('position'));total=seconds(latest.get('total'));watched=False
  info.update(resume={'position':position,'total':total},watched=watched or bool(total and position>=0.92*total),played=max(played,bookmark_played))
  out.append((path,label,art,info,folder))
 return out

def movie_resume_rows(rows,rpc,history):
 """Downloaded movies use the same history across Drive/local copies, with Kodi file bookmarks as fallback."""
 bookmarks={}
 for parent in sorted({os.path.dirname(r[0]) for r in rows if os.path.isabs(r[0])}):
  try:entries=rpc('Files.GetDirectory',{'directory':parent,'media':'video','properties':['resume','playcount','lastplayed']}).get('files') or []
  except (ValueError,RuntimeError):entries=[]
  bookmarks.update({e['file']:e for e in entries if e.get('file')})
 try:entries=rpc('VideoLibrary.GetMovies',{'properties':['file','title','year','resume','lastplayed','playcount']}).get('movies') or []
 except (ValueError,RuntimeError):entries=[]
 bookmarks.update({e['file']:e for e in entries if e.get('file')})
 out=[]
 for path,label,art,info,folder in rows:
  if folder or info.get('mediatype')!='movie' or info.get('source') not in ('local','drive','premiumize'):
   out.append((path,label,art,info,folder));continue
  info=dict(info);details=bookmarks.get(path) or {};point=details.get('resume') or {}
  position,total=seconds(point.get('position')),seconds(point.get('total'));stamp=0
  try:stamp=time.mktime(time.strptime(details.get('lastplayed') or '','%Y-%m-%d %H:%M:%S'))
  except (ValueError,TypeError,OverflowError):pass
  candidates=[e for e in history.get('items',{}).values() if e.get('kind')=='movie' and
   show_key(e.get('title'))==show_key(label) and str(e.get('year') or '')==str(info.get('year') or '')]
  if candidates:
   latest=max(candidates,key=lambda e:e.get('played',0))
   if latest.get('played',0)>=stamp:position,total=seconds(latest.get('position')),seconds(latest.get('total'))
   if str(latest.get('tmdb_id','')).isdigit():info['tmdb_id']=latest['tmdb_id']
  if total and position>=.92*total:position=0
  info.update(resume={'position':position,'total':total},resume_prompt=True)
  row=(path,label,art,info,folder);out.append((play_route(row),label,art,info,folder))
 return out

def seconds(value):
 try:value=float(value or 0)
 except (ValueError,TypeError):return 0
 return value if math.isfinite(value) and value>0 else 0

def play_target(rows):
 """Resume the latest unfinished available episode; otherwise choose the first available unwatched episode."""
 if not rows:return None
 unfinished=[row for row in rows if row[3].get('resume',{}).get('position',0)>0 and not row[3].get('watched')]
 if unfinished:return max(unfinished,key=lambda row:row[3].get('played',0))
 return next((row for row in rows if not row[3].get('watched')),rows[0])

def play_route(row):
 path,label,art,info,folder=row
 values={'action':'library_play','path':path,'title':label,'show':info.get('tvshowtitle',''),
         'kind':info.get('mediatype','episode'),'year':str(info.get('year') or ''),'ask':'1' if info.get('mediatype')=='movie' else '0',
         'season':info.get('season','0'),'episode':info.get('episode','0'),'tmdb_id':info.get('tmdb_id',''),
         'resume':info.get('resume',{}).get('position',0),'total':info.get('resume',{}).get('total',0)}
 return ME+'?'+urllib.parse.urlencode(values)

PLOT_LINE_CHARS=60   # characters of the 28-point caption that fit one line of an episode card (972 units wide), a little under what fits so a long line is never cut
def plot_lines(text):
 """1 to 4: the lines an episode's plot needs on the show page (0: no plot). A page's rows share one height (Kodi checks a layout's condition for the whole list, not per row), the longest plot's (portrait.episode_sizes)."""
 text=' '.join((text or '').split())
 return 0 if not text else min(4,-(-len(text)//PLOT_LINE_CHARS))

def play_properties(rows):
 target=play_target(rows);props={'KodiIOS.DownloadedShow':'true','KodiIOS.PlayLabel':'','KodiIOS.PlayPath':'','KodiIOS.PlayResume':'0'}
 if target:
  resume=target[3].get('resume',{}).get('position',0);number=int(target[3].get('episode') or 0)
  props.update({'KodiIOS.PlayLabel':_w('Continue Ep %d' if resume and not target[3].get('watched') else 'Play Episode %d')%number,
                'KodiIOS.PlayPath':play_route(target),'KodiIOS.PlayResume':str(resume)})
 return props

def season_rows(rows,params,lib,art_cache,key):
 show=params.get('show','');search=lib.artwork('tv',show,'',key,art_cache,None,cached_only=True)
 details=lib.show_details(search.get('tmdb_id'),key,art_cache,None,cached_only=True);metadata=dict(search,**details)
 out=[]
 for number in sorted({int(row[3].get('season') or 0) for row in rows}):
  episodes=[row for row in rows if int(row[3].get('season') or 0)==number]
  props=play_properties(episodes);art={}
  # The show page's cast, crew, similar and videos rows and its Download button read the show's TMDb id from the season row, as on a streamed show (PC 2026-12-18:
  # a downloaded show such as Lanterns had no cast or similar rows).
  if metadata.get('tmdb_id'):props['tvshow.tmdb_id']=str(metadata['tmdb_id'])
  for name in ('poster','fanart','clearlogo'):
   if metadata.get(name):art[name]=metadata[name];art['tvshow.'+name]=metadata[name]
  info={'mediatype':'season','season':str(number),'tvshowtitle':show,'year':metadata.get('year') or params.get('year',''),
        'plot':metadata.get('plot',''),'genres':metadata.get('genres',[]),'rating':metadata.get('rating',0),'properties':props}
  route={k:v for k,v in params.items() if k in ('type','folder','show','year','local','loose','merge')};route['season']=str(number)
  out.append((page_url(route),_w('Specials') if number==0 else _w('Season %d')%number,art,info,True))
 return out

def nice_title(text):
 """'the maze runner' -> 'The Maze Runner' for names taken from files; a name with capitals is left as it is."""
 text=str(text or '').strip()
 return ' '.join(w[:1].upper()+w[1:] for w in text.split(' ')) if text and text==text.lower() else text

def playback_details(params,lib,art_cache):
 """(title, info, art) for a downloaded copy, from the TMDb details the Library already saved (no network).
 Owner (build 232): an episode played from Library showed its file name ('phony.s01e01.1080p…mp4') as the title,
 Info had nothing to show and the subtitle search looked for the file name (roadmap B.3-B.5)."""
 movie=params.get('kind')=='movie';title=params.get('title','');show=params.get('show','')
 def number(key):
  try:return int(params.get(key) or 0)
  except (TypeError,ValueError):return 0
 season,episode=number('season'),number('episode')
 info={'mediatype':'movie' if movie else 'episode'};art={}
 if movie:
  found=lib.artwork('movie',title,params.get('year',''),'',art_cache,None,cached_only=True) or {}
  title=found.get('name') or nice_title(title)
  info.update(title=title,year=params.get('year',''),plot=found.get('plot',''),tmdb_id=found.get('tmdb_id',''))
  art.update({k:found[k] for k in ('poster','fanart') if found.get(k)})
  return title,info,art
 show=show or title
 found=lib.artwork('tv',show,'',None,art_cache,None,cached_only=True) or {}
 tmdb=params.get('tmdb_id') or found.get('tmdb_id')
 details=lib.show_details(tmdb,'',art_cache,None,cached_only=True) if tmdb else {}
 ep=(lib.season(tmdb,season,'',art_cache,None,cached_only=True) or {}).get(str(episode),{}) if tmdb and season else {}
 looks_like_file=bool(re.search(r'(?i)\bs\d{1,2}[ ._-]?e\d{1,3}\b|\.(mkv|mp4|m4v|avi)$',title)) or show_key(title)==show_key(show)
 name=ep.get('title') or (title if title and not looks_like_file else (_w('Episode %d')%episode if episode else show))
 show_name=details.get('name') or found.get('name') or nice_title(show)
 if not ep.get('title') and name==show:name=show_name
 info.update(title=name,tvshowtitle=show_name,season=season,episode=episode,plot=ep.get('plot') or details.get('plot',''),tmdb_id=tmdb or '')
 if ep.get('runtime'):info['duration']=int(ep['runtime'])*60
 if ep.get('aired'):info['premiered']=ep['aired']
 fan=details.get('fanart') or found.get('fanart','');poster=details.get('poster') or found.get('poster','')
 art.update({k:v for k,v in {'thumb':ep.get('thumb') or fan,'fanart':fan,'poster':poster,'tvshow.poster':poster,
                             'tvshow.fanart':fan,'tvshow.clearlogo':details.get('clearlogo','')}.items() if v})
 return name,info,art

def apply_details(li,info,art):
 tag=li.getVideoInfoTag();tag.setMediaType(info['mediatype']);tag.setTitle(info.get('title',''))
 if info.get('plot'):tag.setPlot(info['plot'])
 if info['mediatype']=='episode':
  tag.setTvShowTitle(info.get('tvshowtitle',''))
  if info.get('season'):tag.setSeason(int(info['season']))
  if info.get('episode'):tag.setEpisode(int(info['episode']))
  if info.get('premiered'):tag.setPremiered(info['premiered'])
 elif str(info.get('year') or '').isdigit():tag.setYear(int(info['year']))
 if info.get('duration'):tag.setDuration(int(info['duration']))
 if art:li.setArt(art)

def empty_show_row(details):
 """Roadmap 2.17 (old ISSUE-155): a show folder with no finished episode opened as a blank page. One row says why."""
 art={k:details[k] for k in ('poster','fanart') if details.get(k)}
 return (ME+'?'+urllib.parse.urlencode({'action':'library','type':'tv'}),_w('No finished episodes yet'),art,
         {'mediatype':'video','plot':_w('Episodes appear here when their copy to Google Drive finishes. Progress is in Notifications.'),
          'properties':{'KodiIOS.EmptyShow':'true'}},True)

def upscaled_path(path,params,profile,xbmc=None):
 """The Drive play path of the AI Upscale copy when this show's (or video's) picture asks for one and it is ready,
 else the path as it is. Drive is not asked whether the copy still exists (that would delay every start); a copy
 deleted by hand fails to open, and the upscale step marks it 'gone' on its next pass."""
 try:
  import picture,upscale_queue
  url=urllib.parse.urlsplit(path);query=urllib.parse.parse_qs(url.query);original=(query.get('item_id') or [''])[0]
  if not original:return path
  media={'tmdb':params.get('tmdb_id',''),'type':'movie' if params.get('kind')=='movie' else 'tv',
         'show':params.get('show') or params.get('title',''),'drive_id':original}
  # V1: the Picture menu over this video reads which download plays (picture_menu.MEDIA_PROPERTY).
  try:
   import xbmcgui,json as _json
   xbmcgui.Window(10000).setProperty('KodiIOS.PictureMedia',_json.dumps(dict(media,title=params.get('title',''))))
  except Exception:pass
  wanted=picture.resolve(picture.load(profile),media)[1]['upscale']
  data=upscale_queue.load(profile)
  copy,label=upscale_queue.choose(data,original,wanted,lambda item_id:True)
  if not label:return path
  query['item_id']=[copy]
  if xbmc is not None:xbmc.log('Kodi iOS Library: AI Upscale copy (%s) plays'%label,xbmc.LOGINFO)
  return urllib.parse.urlunsplit(url._replace(query=urllib.parse.urlencode({k:v[0] for k,v in query.items()})))
 except Exception as error:
  if xbmc is not None:xbmc.log('Kodi iOS Library: AI Upscale copy not used (%s)'%type(error).__name__,xbmc.LOGWARNING)
  return path

def play_stream(handle,entry,url,position,total):
 """Resolve a remembered Umbrella link for Continue (ios_watch_dialog.fast_stream): the title, show, season, episode and art come from the Continue record."""
 import xbmc,xbmcgui,xbmcplugin
 kind=entry.get('kind') or 'episode'
 li=xbmcgui.ListItem(label=entry.get('title') or entry.get('tvshowtitle') or '',path=url);li.setProperty('IsPlayable','true')
 tag=li.getVideoInfoTag();tag.setMediaType('movie' if kind=='movie' else 'episode');tag.setTitle(entry.get('title') or entry.get('tvshowtitle') or '')
 if kind=='episode':
  tag.setTvShowTitle(entry.get('tvshowtitle') or '')
  if str(entry.get('season') or '').isdigit():tag.setSeason(int(entry['season']))
  if str(entry.get('episode') or '').isdigit():tag.setEpisode(int(entry['episode']))
 elif str(entry.get('year') or '').isdigit():tag.setYear(int(entry['year']))
 if entry.get('art'):li.setArt(entry['art'])
 if entry.get('plot'):tag.setPlot(entry['plot'])   # the Info card's description (ios_continue.record keeps it)
 tag.setResumePoint(position,total);li.setProperty('StartOffset',str(position))
 mark_open('own' if entry.get('player')=='own' else 'umbrella')   # the open record names what played (build 1122 log: a Continue of our own source said "via umbrella")
 let_go(xbmc)
 mark_resolved()
 xbmcplugin.setResolvedUrl(handle,True,li)

def pm_browse(handle,folder_id=''):
 """Browse My Files: one Premiumize folder as a list (folders open, videos play through library_play like the Library's own rows)."""
 import xbmc,xbmcgui,xbmcplugin,xbmcvfs
 try:
  boot_path(xbmcvfs)
  import premiumize_library as pm
  api=pm.client(xbmcvfs.translatePath(STATE))
  items=pm.folder_items(api,folder_id)
 except Exception as error:
  xbmc.log('Kodi iOS Premiumize browse failed: '+type(error).__name__,xbmc.LOGWARNING)
  xbmcgui.Dialog().notification(_w('Premiumize cloud'),_w('Could not open this folder. Try again.'),xbmcgui.NOTIFICATION_WARNING,4000)
  xbmcplugin.endOfDirectory(handle,succeeded=False);return
 for item in items:
  li=xbmcgui.ListItem(label=item['name'],offscreen=True)
  if item['kind']=='folder':
   xbmcplugin.addDirectoryItem(handle,ME+'?'+urllib.parse.urlencode({'action':'pm_browse','id':item['id']}),li,isFolder=True);continue
  li.setProperty('IsPlayable','true');li.setLabel2('%.1f GB'%(item['size']/1e9) if item['size']>=1e9 else '%d MB'%round(item['size']/1e6))
  li.getVideoInfoTag().setTitle(item['name'])
  try:li.setInfo('video',{'size':int(item['size'])})      # the files browser page reads the size from Files.GetDirectory, which ignores label2
  except Exception:pass
  route=ME+'?'+urllib.parse.urlencode({'action':'library_play','path':pm.play_url(item['id']),'title':item['name'],'kind':'movie','ask':'0','show':'','year':'','season':'0','episode':'0','tmdb_id':'','resume':0,'total':0})
  xbmcplugin.addDirectoryItem(handle,route,li,isFolder=False)
 xbmcplugin.setContent(handle,'files');xbmcplugin.endOfDirectory(handle,cacheToDisc=False)

def refused_download(xbmc,xbmcgui):
 """Continue Watching still lists a download whose file is gone (deleted in the Files app): it says so, and the loading circle ends at once. It used to turn for a minute and say
 nothing (desktop rig, 2026-12-28)."""
 try:
  xbmcgui.Window(10000).clearProperty('KodiIOS.ContinueOpening')      # continue_guard.OPENING: the service keeps the circle up while it is set
  for name in ('busydialognocancel','busydialog'):xbmc.executebuiltin('Dialog.Close(%s,true)'%name)
  xbmcgui.Dialog().notification(_w('Library'),_w('Could not open this file. Try again.'),xbmcgui.NOTIFICATION_WARNING,4000)
 except Exception:pass

def play_downloaded(handle,params):
 """Resolve a completed copy directly and retain progress in the same history used by Continue Watching."""
 import xbmc,xbmcgui,xbmcplugin,xbmcvfs
 from types import SimpleNamespace
 path=params.get('path','');url=urllib.parse.urlsplit(path);query=urllib.parse.parse_qs(url.query)
 local=os.path.isabs(path) and os.path.isfile(path) and os.path.getsize(path)>0
 drive=url.scheme=='plugin' and url.netloc=='plugin.googledrive' and query.get('action')==['play'] and bool(query.get('item_id'))
 cloud=url.scheme=='plugin' and url.netloc=='plugin.video.kodi.ios.watch' and query.get('action')==['pm_play'] and bool(query.get('id'))   # Premiumize cloud: the link is asked for below
 if local:
  from ios_downloaded import completed_files
  local=os.path.realpath(path) in {os.path.realpath(copy) for copy in completed_files('movie' if params.get('kind')=='movie' else 'tv')}
 if not (local or drive or cloud):
  refused_download(xbmc,xbmcgui);xbmcplugin.setResolvedUrl(handle,False,xbmcgui.ListItem());return
 position=seconds(params.get('resume'));total=seconds(params.get('total'))
 if total and position>=0.92*total:position=0
 if drive and os.name=='nt':   # PC 2026-12-15: the proxy reads the file's start and end, and the fragment the video starts at, now, while the rest of this resolves and Kodi opens it (threaded, never waited for)
  prefetch_copy(path,xbmcvfs,at=position/total if position and total and params.get('ask')!='1' and 0<position<total else 0.0001)
 if position and params.get('kind')=='movie' and params.get('ask')=='1':
  stamp='%d:%02d:%02d'%(int(position)//3600,int(position)//60%60,int(position)%60)
  # Roadmap 2.11/U.1: the approved sheet, not Kodi's select box (its taps could come back as "nothing picked").
  choice=None
  try:
   import choice_sheet_loader
   sheet=choice_sheet_loader.load()
   if sheet is not None:
    choice=sheet.choose({'heading':params.get('title') or _w('Movie'),'rows':[{'label':_w('Continue from %s')%stamp,'detail':_w('Where you stopped')},
                         {'label':_w('Start from beginning'),'detail':''}]},path=getattr(sheet,'HOME',None))
  except Exception:choice=None
  if choice is None:choice=xbmcgui.Dialog().select(params.get('title') or _w('Movie'),[_w('Continue from %s')%stamp,_w('Start from beginning')])
  if choice<0:xbmcplugin.setResolvedUrl(handle,False,xbmcgui.ListItem());return
  if choice==1:position=0
 li=xbmcgui.ListItem(label=params.get('title',''),path=path);li.setProperty('IsPlayable','true')
 mark_open('library')
 if cloud:
  try:
   boot_path(xbmcvfs)
   import premiumize_library
   link=premiumize_library.resolve(query['id'][0],xbmcvfs.translatePath(STATE))
  except Exception as error:
   xbmc.log('Kodi iOS Library: Premiumize cloud link failed: '+type(error).__name__,xbmc.LOGWARNING);link=''
  if not link:
   xbmcgui.Dialog().notification(_w('Premiumize cloud'),_w('Could not open this file. Try again.'),xbmcgui.NOTIFICATION_WARNING,4000)
   xbmcplugin.setResolvedUrl(handle,False,xbmcgui.ListItem());return
  li.setPath(link)
 try:
  boot_path(xbmcvfs)
  import drivelibrary as lib
  name,info,art=playback_details(params,lib,lib.load_json(os.path.join(xbmcvfs.translatePath(STATE),'drive-library-art.json'),{}))
  li.setLabel(name);apply_details(li,info,art)
  if drive:
   import xbmcaddon
   state=xbmcvfs.translatePath(STATE)
   # DEC-039/040: AI Upscale on for this show (or video) and its copy ready: the copy plays, here and on AirPlay.
   path=upscaled_path(path,params,xbmcvfs.translatePath('special://profile/'),xbmc)
   li.setPath(path)
   # roadmap 1A.1: the app's own Drive proxy. ISSUE-355: checked first; a dead one (iOS closes sockets in the background) is restarted by the
   # service and its new port read, else the Drive add-on's stream below plays the copy.
   ours=live_proxy_port(xbmc,xbmcgui,xbmcvfs)
   # Step 3 (owner, build 619 log bb2b3e35: the jump to where a Drive copy was left took 3.5 s, its reads cold): the proxy fetches the fragment
   # where it resumes (found in the copy's own index) while Kodi opens the file.
   if ours and position and total and 0<position<total:prefetch_copy(path,xbmcvfs,at=position/total)
   fast=lib.direct_url(path,state,ours,ours=True) if ours else None
   via='app proxy' if fast else 'Drive add-on stream'
   fast=fast or lib.direct_url(path,state,xbmcaddon.Addon('plugin.googledrive').getSetting('download.service.port'))
   if fast:li.setPath(fast);xbmc.log('Kodi iOS Library: Drive copy opened through the %s'%via,xbmc.LOGINFO)
 except Exception as error:xbmc.log('Kodi iOS Library: playback details unavailable (%s)'%type(error).__name__,xbmc.LOGWARNING)
 li.getVideoInfoTag().setResumePoint(position,total)
 if position:li.setProperty('StartOffset',str(position))
 try:   # what this add-on knows about the video, for the subtitle search: Kodi's own item can lack the show, season and episode (owner log 067121ef: "unable to find any")
  import json,time
  try:known=dict(info)
  except NameError:known={}
  xbmcgui.Window(10000).setProperty('KodiIOS.Playing',json.dumps({'t':time.time(),'kind':params.get('kind') or 'episode','title':known.get('title') or params.get('title',''),
   'show':known.get('tvshowtitle') or params.get('show',''),'season':known.get('season') or params.get('season',''),'episode':known.get('episode') or params.get('episode',''),
   'year':known.get('year') or params.get('year',''),'tmdb':params.get('tmdb_id') or known.get('tmdb_id',''),
   # Next Episode on a downloaded copy (owner 2026-11-21: it did nothing): the Library path of this copy and what Kodi plays, so the next downloaded
   # episode of the show can be found in the Library's own order (next_episode.downloaded_plan).
   'path':params.get('path',''),'file':li.getPath(),'downloaded':True}))
 except Exception:pass
 import ios_continue
 read,write=ios_continue.files(xbmcvfs)
 try:
  # Owner (build 252 screenshot): Continue Watching showed "the maze runner" and "phony" with no picture: the
  # record kept the file's name and no art. It takes the Library's saved TMDb name, id and art now.
  try:rec_info,rec_art=info,art
  except NameError:rec_info,rec_art={},{}
  if params.get('kind')=='movie':
   ios_continue.record_downloaded_movie(dict(params,title=rec_info.get('title') or params.get('title',''),
                                             tmdb_id=params.get('tmdb_id') or rec_info.get('tmdb_id','')),path,position,total,read,write,art=rec_art)
  elif str(params.get('tmdb_id') or rec_info.get('tmdb_id') or '').isdecimal():
   player=SimpleNamespace(tmdb_type='tv',tmdb_id=params.get('tmdb_id') or rec_info.get('tmdb_id'),season=params.get('season','0'),episode=params.get('episode','0'),
                          details=SimpleNamespace(infolabels={'title':rec_info.get('title') or params.get('title',''),
                                                              'tvshowtitle':rec_info.get('tvshowtitle') or params.get('show','')},art=rec_art))
   ios_continue.record(player,read,write,choice='local',preserve_player=True,where=path)
  else:
   ios_continue.follow(read,write,None)
 except (OSError,ValueError,RuntimeError):xbmc.log('Kodi iOS Library: playback history could not be updated',xbmc.LOGWARNING)
 let_go(xbmc)
 mark_resolved()
 xbmcplugin.setResolvedUrl(handle,True,li)

def parts(steps,started):
 """' (start 0.4, files 0.2)': the parts of a page, [(name, when it was done)], that took a tenth of a second or more."""
 out=[]
 for name,at in steps:
  if at-started>=.1:out.append('%s %.1f'%(name,at-started))
  started=at
 return ' (%s)'%', '.join(out) if out else ''

def directory(handle,params):
 # Build 192 (owner: "pressing movies under library takes a few seconds"): how long a Library page took, in kodi.log.
 import time as _time
 started=_time.monotonic();steps=[]
 import threading
 listing=LISTING[0]=threading.Event()
 try:return _directory(handle,params,lambda name:steps.append((name,_time.monotonic())))
 finally:
  listing.set();LISTING[0]=None    # the PC's prefetches asked during the listing (prefetch_copy) start now
  try:
   import xbmc
   xbmc.log('Kodi iOS Library: %s page in %.2f s'%(params.get('type','?'),_time.monotonic()-started)+parts(steps,started),xbmc.LOGINFO)
  except Exception:pass

def _directory(handle,params,step=lambda name:None):
 import xbmc,xbmcaddon,xbmcgui,xbmcplugin,xbmcvfs
 kind='tv' if params.get('type')=='tv' else 'movie';folder=params.get('folder');show=params.get('show','')
 local=params.get('local')=='1';merge=params.get('merge')=='1';episodes=bool(folder or local or merge);year=params.get('year','')
 show_page=kind=='tv' and episodes and bool(show)
 boot_path(xbmcvfs)
 import drivelibrary as lib
 state_dir=xbmcvfs.translatePath(STATE);step('start')
 def rpc(method,args):
  try:return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':args}))).get('result',{})
  except ValueError:return {}
 rows=[] if episodes else library_rows(kind,rpc);step("Kodi's library")
 try:
  helper=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path'))
  key=lib.tmdb_key(helper)
 except Exception:key=''
 art_path=os.path.join(state_dir,'drive-library-art.json');art_cache=lib.load_json(art_path,{})
 # Posters must never hold up a directory: the visible-page worker fills missing art later.
 get=None;step('helper')
 if show_page:
  phone=[];cloud=[]
  try:phone=local_entries('tv',lib)
  except OSError:
   xbmcgui.Dialog().notification(_w('Library'),_w('Phone downloads could not be checked'),xbmcgui.NOTIFICATION_WARNING,4000)
  try:
   if xbmc.getCondVisibility('System.AddonIsEnabled(plugin.googledrive)'):
    cloud=cloud_entries(params,lib,state_dir,params.get('fresh')=='1')
  except Exception as error:
   xbmc.log('Kodi iOS Library: Google Drive listing failed: '+type(error).__name__,xbmc.LOGWARNING)
   xbmcgui.Dialog().notification(_w('Library'),_w('Google Drive could not be listed'),xbmcgui.NOTIFICATION_WARNING,4000)
  rows=downloaded_rows(params,lib,state_dir,phone,art_cache,key,cloud)
  try:
   import ios_continue
   history_file=xbmcvfs.File(ios_continue.STORE)
   try:history=json.loads(history_file.read() or '{}')
   finally:history_file.close()
  except (OSError,ValueError,AttributeError):history={}
  rows=resume_rows(rows,show,rpc,history)
  if params.get('season') is not None:
   rows=[row for row in rows if str(row[3].get('season') or '0')==params['season']]
  props=play_properties(rows)
  target=play_target(rows)
  if target:
   warm_copy(target[0],xbmcvfs)   # roadmap 1A.4
   prefetch_copy(target[0],xbmcvfs)
   place=rows.index(target) if target in rows else -1   # and the episode after it, so autoplay is instant
   if 0<=place<len(rows)-1 and rows[place+1][3].get('mediatype')=='episode':prefetch_copy(rows[place+1][0],xbmcvfs)
  search=lib.artwork('tv',show,'',key,art_cache,None,cached_only=True)
  details=dict(search,**lib.show_details(search.get('tmdb_id'),key,art_cache,None,cached_only=True))
  props.update({'KodiIOS.ShowPlot':details.get('plot',''),'KodiIOS.ShowYear':str(details.get('year') or year),
                'KodiIOS.ShowRating':str(details.get('rating') or ''),'KodiIOS.ShowGenres':' / '.join(details.get('genres') or []),
                'KodiIOS.ShowTmdb':str(details.get('tmdb_id') or '')})   # the bell on a downloaded show needs the show's TMDb id (owner, 2026-11-29)
  if params.get('season') is None:rows=season_rows(rows,params,lib,art_cache,key)
  else:
   # A season's episodes carry where the show's season list is, so the page can draw the season row above them (owner 2026-11-20:
   # "scroll up I can't select a different season without backing out"; the row was only there for TMDb Helper shows).
   seasons=page_url({k:v for k,v in params.items() if k in ('type','folder','show','year','local','loose','merge')})
   rows=[(play_route(row),row[1],row[2],dict(row[3],properties=dict(play_properties([row]),**{'KodiIOS.SeasonsPath':seasons})),row[4]) for row in rows]
  if not rows:rows=[empty_show_row(details)]
 else:
  props={key:'' for key in ('KodiIOS.DownloadedShow','KodiIOS.PlayLabel','KodiIOS.PlayPath','KodiIOS.PlayResume',
                           'KodiIOS.ShowPlot','KodiIOS.ShowYear','KodiIOS.ShowRating','KodiIOS.ShowGenres','KodiIOS.ShowTmdb')}
 if not show_page and (not folder or merge):
  try:rows+=local_rows(kind,show if (local or merge) else '',year,local_entries(kind,lib),lib,art_cache,key,get,cached_only=True,any_year=merge)
  except OSError as error:
   xbmc.log('Kodi iOS Library: phone download listing failed: '+type(error).__name__,xbmc.LOGWARNING)
   xbmcgui.Dialog().notification(_w('Library'),_w('Phone downloads could not be checked'),xbmcgui.NOTIFICATION_WARNING,4000)
 step('downloads')
 try:
  if not show_page and not local and (folder or not merge) and xbmc.getCondVisibility('System.AddonIsEnabled(plugin.googledrive)'):
   rows+=drive_rows(kind,folder,show,lib,state_dir,art_cache,key,get,params.get('fresh')=='1',params.get('loose')=='1',year,cached_only=True)
 except Exception as error:
  xbmc.log('Kodi iOS Library: Google Drive listing failed: '+type(error).__name__,xbmc.LOGWARNING)
  xbmcgui.Dialog().notification(_w('Library'),_w('Google Drive could not be listed'),xbmcgui.NOTIFICATION_WARNING,4000)
 step('Drive')
 try:   # Premiumize cloud: signed in, its videos are in the Library by themselves (a person with Drive and Premiumize has both)
  if not show_page and not local and not folder and not merge:
   import premiumize_library as _pml
   if _pml.signed(state_dir):rows+=pm_rows(kind,lib,state_dir,art_cache,key,get,params.get('fresh')=='1',cached_only=True)
 except Exception as error:
  xbmc.log('Kodi iOS Library: Premiumize cloud listing failed: '+type(error).__name__,xbmc.LOGWARNING)
  xbmcgui.Dialog().notification(_w('Library'),_w('Premiumize cloud could not be listed'),xbmcgui.NOTIFICATION_WARNING,4000)
 step('Premiumize')
 if kind=='tv' and episodes and not show_page:rows=episode_rows(rows,show,lib,art_cache,key,get)
 elif kind=='tv':rows=merge_shows(rows)
 else:
  rows=merge_movies(rows)
  try:
   import ios_continue
   history_file=xbmcvfs.File(ios_continue.STORE)
   try:history=json.loads(history_file.read() or '{}')
   finally:history_file.close()
  except (OSError,ValueError,AttributeError):history={}
  rows=movie_resume_rows(rows,rpc,history)
  warm_copy(movie_warm_target(rows),xbmcvfs)   # roadmap 1A.4: the movie most likely to be resumed
  prefetch_copy(movie_warm_target(rows),xbmcvfs)
 step('places');seen=set()
 seasons={str(row[3].get('season')) for row in rows if row[3].get('mediatype')=='season'}
 if seasons:props['KodiIOS.ShowSeasons']='%d Season%s'%(len(seasons),'' if len(seasons)==1 else 's')
 plots=[plot_lines(row[3].get('plot','')) for row in rows if row[3].get('mediatype')=='episode']
 if plots:props['KodiIOS.PlotLines']=str(max(plots))   # the page's rows are as tall as this season's longest plot (portrait.episode_sizes)
 for name,value in props.items():xbmcplugin.setProperty(handle,name,value)
 for path,label,art,info,is_folder in rows:
  if path in seen:continue
  seen.add(path)
  li=xbmcgui.ListItem(label=label,offscreen=True);li.setArt({k:v for k,v in art.items() if v})
  # Owner (2026-11-12): a download can be removed from its long press (red Remove; ios_remove asks first).
  import ios_remove
  li.addContextMenuItems([(_w('Refresh Library'),REFRESH)]+[e for e in (ios_remove.menu_entry(path,label,info),) if e])
  for name,value in info.get('properties',{}).items():li.setProperty(name,value)
  if info.get('source'):li.setLabel2(source_line(info['source']))
  tag=li.getVideoInfoTag();tag.setMediaType(info.get('mediatype','video'));tag.setTitle(label)
  if info.get('year'):
   try:tag.setYear(int(info['year']))
   except (TypeError,ValueError):pass
  if info.get('plot'):tag.setPlot(info['plot'])
  if info.get('tvshowtitle'):tag.setTvShowTitle(info['tvshowtitle'])
  if info.get('season'):tag.setSeason(int(info['season']))
  if info.get('episode'):tag.setEpisode(int(info['episode']))
  if info.get('duration'):tag.setDuration(int(info['duration']))
  if info.get('premiered'):tag.setPremiered(info['premiered']);tag.setFirstAired(info['premiered'])
  if info.get('rating'):
   try:tag.setRating(float(info['rating']))
   except (TypeError,ValueError):pass
  if info.get('genres'):tag.setGenres(info['genres'])
  resume=info.get('resume') or {}
  if resume.get('position') and not info.get('resume_prompt'):tag.setResumePoint(resume['position'],resume.get('total',0))
  if not is_folder:li.setProperty('IsPlayable','true')
  xbmcplugin.addDirectoryItem(handle,path,li,isFolder=is_folder)
 # ISSUE-197 (owner, build 347): no "Refresh Library" card among the shows and movies: the page's header has a refresh
 # button and the long-press menu keeps Refresh Library.
 content='seasons' if show_page and params.get('season') is None else ('episodes' if episodes else ('movies' if kind=='movie' else 'tvshows'))
 xbmcplugin.setContent(handle,content)
 xbmcplugin.setPluginCategory(handle,show or (_w('Downloaded Movies') if kind=='movie' else _w('Downloaded TV Shows')));step('list')
 xbmcplugin.endOfDirectory(handle,cacheToDisc=False)
