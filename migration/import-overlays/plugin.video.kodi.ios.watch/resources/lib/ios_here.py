"""Home's last row, Local library: the films and shows that lie on this device, together, newest first (Sir's words: Local; 2026-12-31).

plugin://plugin.video.kodi.ios.watch/?action=here

It is made of the finished downloads (ios_library.local_entries, the ones the Library pages list) and of what a person added to Kodi's own library. Nothing from Google Drive or
Premiumize is asked or shown. The row used to show Kodi's own library alone, which the app never fills, so it was empty and hidden for nearly everybody.

An add-on's row on Home is loaded again only when its address changes. So the row's address carries the stamp STAMP (portrait.HERE_STAMP), the listing notes in LISTED which files it
listed, and Follow (called by the bootstrap's library_watch while Home is on the screen) changes the stamp when other files lie there or when a poster came in.

The first look after a start took 3 to 6 s among everything else that starts then (laptop, 2026-12-31). So the first list of a run is the one kept from the last run
(KEPT), without the files that are gone. LISTED says 'kept' then, which is no signature: Follow loads the row once more, from the files, when the start is over."""
import hashlib,json,os,time,urllib.parse
import ios_library as page

STAMP='KodiIOS.HereStamp'
LISTED='KodiIOS.HereListed'
KEPT='special://profile/addon_data/plugin.video.kodi.ios.watch/listings/here.json'      # beside the other rows' copies: no setup copy takes it along
KINDS=('movie','tv')

def found(drive):
 """{'movie': [...], 'tv': [...]}: the finished downloads here, as the Library pages list them."""
 return {kind:page.local_entries(kind,drive) for kind in KINDS}

def signature(files):
 return hashlib.sha256(json.dumps(sorted(entry['path'] for kind in KINDS for entry in files[kind])).encode('utf-8','surrogatepass')).hexdigest()[:16]

def came(path):
 """When a file came here. On Windows a copied file keeps its old change time, so the time it was made counts as well."""
 try:stat=os.stat(path)
 except OSError:return 0
 return max(stat.st_mtime,stat.st_ctime) if os.name=='nt' else stat.st_mtime

def added(text):
 try:return time.mktime(time.strptime(text or '','%Y-%m-%d %H:%M:%S'))
 except (TypeError,ValueError,OverflowError):return 0

def identity(kind,title,year=''):return (kind,page.show_key(title) or title,str(year or '') if kind=='movie' else '')

def rows(files,drive,art_cache,key,rpc,history,when=came):
 """[(path, label, art, info, is_folder)], newest first. A title is one poster; a show counts as new as its newest episode."""
 out={};times={}
 for kind in KINDS:
  for entry in files[kind]:
   name=identity(kind,entry['title'],entry['year']);times[name]=max(times.get(name,0),when(entry['path']))
  listed=page.local_rows(kind,'','',files[kind],drive,art_cache,key,None,cached_only=True)
  if kind=='movie':listed=page.movie_resume_rows(listed,rpc,history)
  for row in listed:out.setdefault(identity(kind,row[1],row[3].get('year')),row)
 for kind,method,answer in (('movie','VideoLibrary.GetMovies','movies'),('tv','VideoLibrary.GetTVShows','tvshows')):
  stamps={item.get('file') if kind=='movie' else 'videodb://tvshows/titles/%s/'%item.get('tvshowid'):added(item.get('dateadded'))
          for item in rpc(method,{'properties':['file','dateadded']}).get(answer) or []}
  for row in page.library_rows(kind,rpc):
   if row[0].startswith('plugin://'):continue      # a link to something online
   name=identity(kind,row[1],row[3].get('year'));times[name]=max(times.get(name,0),stamps.get(row[0],0))
   out.setdefault(name,row)
 return [out[name] for name in sorted(out,key=lambda name:(-times.get(name,0),out[name][1].casefold()))]

def history_of(xbmcvfs):
 try:
  import ios_continue
  store=xbmcvfs.File(ios_continue.STORE)
  try:return json.loads(store.read() or '{}')
  finally:store.close()
 except (OSError,ValueError,AttributeError):return {}

def kept(path):
 """The rows of the last run whose files are still here, or None when there are none. Never an empty list: an empty row is hidden and Kodi loads a hidden row
 again for no new address, so a title that came since the last run would stay away until Home is opened again."""
 try:
  with open(path,encoding='utf-8') as handle:saved=json.load(handle)
  return [tuple(row) for row in saved['rows'] if here_still(*row)] or None
 except (OSError,ValueError,KeyError,TypeError):return None

def here_still(path,label,art,info,folder):
 import ios_remove
 own=urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get('path') if path.startswith(page.ME) else None
 path=own[0] if own else path
 return folder or not ios_remove.on_disk(path) or os.path.exists(path)

def keep(path,items,drive):
 """A list that cannot be kept is looked for again at the next start."""
 try:drive.save_json(path,{'rows':items})
 except (OSError,TypeError,ValueError):pass

def directory(handle):
 import xbmc,xbmcaddon,xbmcgui,xbmcplugin,xbmcvfs
 import ios_remove
 started=time.monotonic();listed='failed';items=[]
 home=xbmcgui.Window(10000);store=xbmcvfs.translatePath(KEPT)
 def rpc(method,args):
  try:return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':args}))).get('result') or {}
  except ValueError:return {}
 def look():
  page.boot_path(xbmcvfs)
  import drivelibrary as drive
  try:key=drive.tmdb_key(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')))
  except Exception:key=''
  files=found(drive)
  art_cache=drive.load_json(os.path.join(xbmcvfs.translatePath(page.STATE),'drive-library-art.json'),{})
  out=rows(files,drive,art_cache,key,rpc,history_of(xbmcvfs));keep(store,out,drive)
  return out,signature(files)
 try:
  last=None if home.getProperty(LISTED) else kept(store)      # only the first list of a run
  items,listed=look() if last is None else (last,'kept')
 except Exception as error:xbmc.log('Kodi iOS Library: Local library row failed: '+type(error).__name__,xbmc.LOGWARNING)
 for path,label,art,info,folder in items:
  item=xbmcgui.ListItem(label=label,offscreen=True);item.setArt({k:v for k,v in art.items() if v})
  entry=ios_remove.menu_entry(path,label,info)
  if entry:item.addContextMenuItems([entry])
  tag=item.getVideoInfoTag();tag.setMediaType(info.get('mediatype','video'));tag.setTitle(label)
  try:
   if info.get('year'):tag.setYear(int(info['year']))
  except (TypeError,ValueError):pass
  plot=info.get('plot') or art.get('plot')
  if plot:tag.setPlot(plot)
  resume=info.get('resume') or {}
  if resume.get('position') and not info.get('resume_prompt'):tag.setResumePoint(resume['position'],resume.get('total',0))      # a download asks its own question
  if not folder:item.setProperty('IsPlayable','true')
  xbmcplugin.addDirectoryItem(handle,path,item,isFolder=folder)
 xbmcplugin.setContent(handle,'videos');xbmcplugin.endOfDirectory(handle,cacheToDisc=False)
 home.setProperty(LISTED,listed)
 xbmc.log('Kodi iOS Library: Local library row, %d titles%s in %.2f s'%(len(items),' as kept from the last run' if listed=='kept' else '',time.monotonic()-started),xbmc.LOGINFO)

class Follow:
 """Called every few seconds while no Library page is open. Looks only while Home is on the screen and the row is on it."""
 def __init__(self,read,write,shown,files,fill,clock=time.monotonic,every=15,now=time.time):
  self.read,self.write,self.shown,self.files,self.fill=read,write,shown,files,fill
  self.clock,self.every,self.now=clock,every,now;self.at=None;self.asked=None
 def __call__(self):
  listed=self.read(LISTED)
  if not listed or not self.shown() or (self.at is not None and self.clock()-self.at<self.every):return False
  self.at=self.clock();files=self.files();current=signature(files)
  other=current!=listed and current!=self.asked      # asked once for each set of files, or a row that cannot be read would load for ever
  if not self.fill(files) and not other:return False
  self.asked=current;self.write(STAMP,str(int(self.now()*1000)));return True
