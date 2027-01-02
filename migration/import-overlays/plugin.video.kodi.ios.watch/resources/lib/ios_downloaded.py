"""Downloaded copies on the phone. Elementum moves a finished download to Kodi Downloads/Movies or /TV Shows and
forgets the torrent, so playing the title again from Home made it fetch the torrent again (owner, build-132); Library
browses the folder and played the file. The watch menu asks here first and plays the file when there is one."""
import os,re,unicodedata
VIDEO=('.mkv','.mp4','.m4v','.mov','.avi','.ts','.m2ts','.mts','.webm','.wmv','.mpg','.mpeg')
PARTIAL=re.compile(r'(?:^|[._ -])(?:sample|partial|incomplete|downloading)(?:[._ -]|$)|\.(?:part|tmp|download)(?:\.|$)',re.I)

def words(text):
 text=unicodedata.normalize('NFKD',str(text or '')).encode('ascii','ignore').decode().lower().replace('&',' and ')
 return [w for w in re.split(r'[^a-z0-9]+',text) if w]

ARTICLES={'the','a','an'}

def has_title(name,title):
 """A title at the beginning of a release, followed only by a release marker (not a different sequel/title)."""
 name=re.sub(r'\[[^\]]*\]','',str(name))
 got=[w for w in words(os.path.splitext(name)[0] if name.lower().endswith(VIDEO) else name) if w not in ARTICLES]
 want=[w for w in words(title) if w not in ARTICLES]
 if not want:return False
 if got[:len(want)]!=want:
  # Release names misspell titles ("Naruto Shippuuden" for TMDb's "Naruto Shippuden"): a long title still matches when it is the same word for word after repeated letters are
  # collapsed (owner log e0dd119a: Continue Watching found no copy of Naruto Shippuden). Short titles stay exact, so "Fall" never matches "Fal".
  if len(''.join(want))<8:return False
  squash=lambda word:re.sub(r'(.)\1+',r'\1',word)
  if [squash(w) for w in got[:len(want)]]!=[squash(w) for w in want]:return False
 if len(got)==len(want):return True
 return bool(re.fullmatch(r'(?:19\d{2}|20\d{2}|\d{3,4}p|[1248]k|s\d{1,2}(?:e\d{1,3})?|\d{1,2}x\d{1,3}|season|complete|bluray|blu|web|webrip|hdtv|dvd|dvdrip|remux|hevc|x26[45]|h26[45]|extended|unrated|remastered|proper|repack)',got[len(want)]))

def has_year(name,year):return str(year) in words(name)

def has_episode(name,season,episode):
 try:s,e=int(season),int(episode)
 except (TypeError,ValueError):return False
 return bool(re.search(r'(?:^|[^a-z0-9])(?:s0*%d[ ._-]?e0*%d|0*%dx0*%d)(?:[^0-9]|$)'%(s,e,s,e),str(name).lower()))

def matches(name,kind,title,year='',season='',episode=''):
 """A movie: its title and (when known) its year. An episode: the show's title and SxxEyy / 1x02."""
 if not has_title(name,title):return False
 if kind=='movie':return has_year(name,year) if year else True
 return has_episode(name,season,episode)

def find(folders,kind,title,year='',season='',episode='',walk=None,accept=lambda path:True):
 """The largest matching video file under the folders, or None. Inside a folder named after the title (a movie
 folder, a season pack) the file only needs the episode number."""
 best=None
 def onerror(error):
  if not isinstance(error,FileNotFoundError):raise error
 for folder in folders:
  if not folder:continue
  for root,dirs,files in (walk(folder) if walk else os.walk(folder,onerror=onerror)):
   parts=[p for p in os.path.relpath(root,folder).split(os.sep) if p not in ('.','')]
   if kind=='movie':inside=any(has_title(p,title) and (not year or has_year(p,year)) for p in parts)
   else:inside=any(has_title(p,title) for p in parts)
   for f in files:
    if not f.lower().endswith(VIDEO) or 'sample' in f.lower():continue
    ok=matches(f,kind,title,year,season,episode) or (inside and (kind=='movie' or has_episode(f,season,episode)))
    if not ok:continue
    path=os.path.join(root,f)
    try:size=os.path.getsize(path)
    except FileNotFoundError:continue
    if size<=0 or not accept(path):continue
    if not best or size>best[0]:best=(size,path)
 return best[1] if best else None

def engine_record():
 """A phone that had the download engine (Version 1.5 removed it): its folders and the files it had finished (engine_leftovers.py). None while the engine is there, or never was."""
 try:
  import json,xbmcaddon,xbmcvfs
  try:
   xbmcaddon.Addon('plugin.video.elementum');return None
  except Exception:pass
  with open(os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'),'engine_folders.json'),encoding='utf-8') as handle:data=json.load(handle)
  # iOS can move the app's folder on a reinstall: a saved path inside Documents follows it.
  home=xbmcvfs.translatePath('special://home/').replace('\\','/')
  def follow(path):
   path=str(path or '')
   if path and '/Documents/' in home and '/Documents/' in path and not os.path.isdir(path):return home.split('/Documents/')[0]+'/Documents/'+path.split('/Documents/',1)[1]
   return path
  return {'folders':[follow(p) for p in data['folders']][:3],'finished':set(data['finished'])}
 except Exception:return None

ENGINE=('127.0.0.1',18220)   # elementum_engine.PORT; Elementum's own old port was asked here until 2026-12-31, so a finished film that was still seeding never showed up
def ask_engine(url):
 """The engine's answer. Is anybody there at all is asked first, for a moment: Windows needs 2 s to say that a port of this device is closed, and each Library page waited for it."""
 import socket,urllib.request
 socket.create_connection(ENGINE,.3).close()
 return urllib.request.urlopen(url,timeout=3).read()

def finished_names(get=None,strict=False):
 """Names of the torrents Elementum reports 100% done (a finished torrent stays in its download folder while it
 seeds, before Elementum moves it to Kodi Downloads)."""
 import json
 record=engine_record() if get is None else None
 if record is not None:return record['finished']      # there is no engine to ask: what it had finished was written down before it went
 get=get or ask_engine
 try:return {t.get('name','') for t in json.loads(get('http://%s:%d/torrents/list'%ENGINE)) if float(t.get('progress') or 0)>=100 and t.get('name')}
 except Exception:
  if strict:raise LookupError('Could not verify completion of an existing torrent')
  return set()

def finished_only(path,root,names):
 """True when a file under Elementum's download folder belongs to a finished torrent (file or top folder name)."""
 rel=os.path.relpath(path,root).split(os.sep)
 return bool(names) and (rel[0] in names or os.path.splitext(rel[-1])[0] in names or rel[-1] in names or '/'.join(rel) in names)

def folders():
 """Elementum's completed-download folders (the phone's Kodi Downloads), then its download folder."""
 try:
  import xbmcaddon,xbmcvfs
  e=xbmcaddon.Addon('plugin.video.elementum')
  # Retain empty slots: removing one reclassified the active download folder as a completed folder.
  return [xbmcvfs.translatePath(e.getSetting(k)) if e.getSetting(k) else '' for k in ('completed_movies_path','completed_shows_path','download_path')]
 except Exception:
  record=engine_record()
  return record['folders'] if record else []

def pc_roots(kind):
 """Windows: the Movies / TV Shows folders of Videos\\Kodi Downloads where downloads sent to This PC are saved (pc_downloads.py). Elementum's download folder is the same
 Videos\\Kodi Downloads, so without this its "still downloading" rule hid them; ours are written as .part files and renamed when whole, so a file here is complete."""
 if os.name!='nt':return []
 try:
  import sys
  import xbmcaddon
  boot=os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'),'resources','lib')
  if boot not in sys.path:sys.path.append(boot)
  import pc_downloads
  return [os.path.join(place,'Movies' if kind=='movie' else 'TV Shows') for place in pc_downloads.roots()]
 except Exception:return []

def default_completed_folder(kind):
 """The app's current Kodi Downloads location, also when Elementum is disabled or its saved absolute container
 path belongs to an earlier installation. Same Documents/home rule as bootstrap's updates.updates_folder."""
 try:
  import xbmcvfs
  from pathlib import Path
  home=Path(xbmcvfs.translatePath('special://home/'))
  if not home.is_absolute():return []
  parent=next((p for p in (home,*home.parents) if p.name=='Documents'),home.parent)
  found=[str(parent/'Kodi Downloads'/('Movies' if kind=='movie' else 'TV Shows'))]
  if os.name=='nt':   # Windows: downloads sent to This PC are saved in Videos\\Kodi Downloads (pc_downloads.py), which the Library lists too
   try:
    import sys
    import xbmcaddon
    boot=os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'),'resources','lib')
    if boot not in sys.path:sys.path.append(boot)
    import pc_downloads
    found.extend(os.path.join(place,'Movies' if kind=='movie' else 'TV Shows') for place in pc_downloads.roots())
   except Exception:pass
  return found
 except (ImportError,AttributeError,TypeError,ValueError):return []

def kept_folders(kind):
 """The folders downloads are listed from: Remove empties them, it never takes one of them away."""
 return [p for p in folders()+default_completed_folder(kind)+pc_roots(kind) if p]

def completed_files(kind,folder_list=None,names=None):
 """List completed phone videos, including verified finished torrents that are still seeding.
 A preallocated/partly downloaded file in the active folder is never a library download.
 """
 defaults=default_completed_folder(kind) if folder_list is None else []
 configured=folders() if folder_list is None else folder_list
 done=(configured[:1] if kind=='movie' else configured[1:2])+defaults
 active=[os.path.realpath(p) for p in configured[2:] if p]
 found=set();pending=set()
 def scan(roots):
  for base in roots:
   if not base or os.path.islink(base):continue
   for root,dirs,files in os.walk(base):
    dirs[:]=[d for d in dirs if not d.startswith('.') and not os.path.islink(os.path.join(root,d))]
    for name in files:
     if name.startswith('.') or not name.lower().endswith(VIDEO) or PARTIAL.search(name):continue
     path=os.path.abspath(os.path.join(root,name))
     if os.path.islink(path):continue
     try:
      if os.path.getsize(path)>0:yield path
     except FileNotFoundError:continue  # upload/move completed while scanning
 for path in scan(done):
  if not any(os.path.commonpath([os.path.realpath(path),base])==base for base in active):found.add(path)
 found.update(scan(pc_roots(kind)) if folder_list is None else [])      # saved by this app to This PC: complete even though Elementum's download folder is the same
 pending.update(path for path in scan(active) if path not in found)      # what is known to be whole needs no question to the engine
 if pending:
  names=finished_names() if names is None else names
  found.update(p for p in pending if any(finished_only(p,base,names) for base in active))
 return sorted(found)

def find_downloaded(kind,title,year='',season='',episode='',folder_list=None,names=None,walk=None,strict=False):
 """find() over the completed folders, and over Elementum's download folder for finished torrents only (owner
 build-138: a finished movie still seeding in Elementum Downloads was offered for download again)."""
 defaults=default_completed_folder(kind) if folder_list is None else []
 folder_list=folders() if folder_list is None else folder_list
 # A movie must not match a same-named TV episode, and active/partial files must not become "completed" merely
 # because a user's completed-folder setting overlaps the active folder.
 done=(folder_list[:1] if kind=='movie' else folder_list[1:2])+defaults
 seeding=folder_list[2:]
 def active(path):
  if any(os.path.commonpath([os.path.abspath(path),os.path.abspath(r)])==os.path.abspath(r) for r in pc_roots(kind)):return False
  return any(root and os.path.commonpath([os.path.abspath(path),os.path.abspath(root)])==os.path.abspath(root) for root in seeding)
 path=find(done,kind,title,year,season,episode,walk=walk,accept=lambda path:not active(path))
 if path or not seeding:return path
 # No matching file on disk means there is no torrent completion to check (and no reason to wake the engine).
 if not find(seeding,kind,title,year,season,episode,walk=walk):return None
 names=finished_names(strict=strict) if names is None else names
 if not names:return None
 return find(seeding,kind,title,year,season,episode,walk=walk,
             accept=lambda path:any(finished_only(path,root,names) for root in seeding if root))

def completed_copy(kind,title,year='',season='',episode='',cloud=False):
 """Completed phone copy first, then the app's Drive downloads. cloud=True (Continue Watching): Drive is checked
 strictly, fresh when the saved listing misses. cloud='cached' (every other way in, roadmap 2.8: Next Episode and
 spotlight Play offered a new download of an episode already on Drive): the saved Drive listing only, and a failed
 Drive check counts as no copy. A failed strict check is not a confirmed absence: never silently turn it into a new
 Elementum download."""
 failure=None
 strict=cloud is True
 try:
  path=find_downloaded(kind,title,year,season,episode,strict=strict)
  if path:return {'path':path,'source':'local'}
 except Exception as error:failure=error
 if cloud=='cached':
  try:
   path=_drive_copy(kind,title,year,season,episode,cached_only=True)
   if path:return {'path':path,'source':'drive'}
  except Exception:pass
 elif cloud:
  path=_drive_copy(kind,title,year,season,episode)
  if path:return {'path':path,'source':'drive'}
 if failure:raise LookupError('Could not check completed phone downloads') from failure
 return None

def _drive_copy(kind,title,year,season,episode,cached_only=False):
 import sys,xbmc,xbmcvfs
 if not xbmc.getCondVisibility('System.AddonIsEnabled(plugin.googledrive)'):return None
 boot=xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
 if boot not in sys.path:sys.path.insert(0,boot)
 import drivelibrary
 state=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 return drivelibrary.completed_copy(kind,title,year,season,episode,state,cached_only=cached_only)
