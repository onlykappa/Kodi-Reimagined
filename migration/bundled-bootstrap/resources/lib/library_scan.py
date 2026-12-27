"""Reconcile completed phone videos with Drive; only remove an unchanged, checksum-verified phone duplicate.

The scan is explicit, restricted to selected accessible folders, and shares the uploader's process lock. No
credential, release URL or absolute source path is written into user-visible errors or logs.
"""
import json,os,re,stat,time
import driveupload,drivelibrary
from reimagined_words import t

PARTIAL=re.compile(r'(?:^|[._ -])(?:sample|partial|incomplete|downloading)(?:[._ -]|$)|\.(?:part|tmp|download)(?:\.|$)',re.I)
IGNORE={'userdata','addons','packages','temp','cache','thumbnails'}

def within(path,root):
 try:return os.path.commonpath([os.path.realpath(path),os.path.realpath(root)])==os.path.realpath(root)
 except ValueError:return False

def discover(roots,excluded=(),now=time.time,settle=120,keep_going=lambda:True):
 """Walk selected local folders, never active downloads, app data, symlinks or files still being written."""
 found=set();excluded=[os.path.abspath(p) for p in excluded if p]
 for base in roots:
  if not keep_going():raise driveupload.Stop()
  base=os.path.abspath(base)
  if os.path.islink(base) or not os.path.isdir(base) or any(within(base,p) for p in excluded):continue
  def onerror(error):raise error
  for folder,dirs,files in os.walk(base,followlinks=False,onerror=onerror):
   if not keep_going():raise driveupload.Stop()
   dirs[:]=[name for name in dirs if not name.startswith('.') and name.casefold() not in IGNORE
            and not os.path.islink(os.path.join(folder,name)) and not any(within(os.path.join(folder,name),p) for p in excluded)]
   for name in files:
    if not keep_going():raise driveupload.Stop()
    path=os.path.join(folder,name)
    if name.startswith('.') or PARTIAL.search(name) or not drivelibrary.is_video(name) or os.path.islink(path):continue
    try:info=os.stat(path,follow_symlinks=False)
    except FileNotFoundError:continue
    if stat.S_ISREG(info.st_mode) and info.st_size>0 and now()-info.st_mtime>=settle:found.add(path)
 return sorted(found)

def what_it_is(item):
 """A Drive entry as a short, name-free label for the log: folder, shortcut, a video (with 'no size' when Drive gives none), or the file type of anything else."""
 mime=str(item.get('mimeType') or '')
 if mime==drivelibrary.FOLDER:return 'folder'
 if mime.endswith('shortcut'):return 'shortcut'
 if mime.startswith('application/vnd.google-apps'):return 'google doc'
 ext=os.path.splitext(str(item.get('name') or ''))[1].lower()[:6] or 'no extension'
 if drivelibrary.is_video(item.get('name','')):return 'video' if int(item.get('size') or 0)>0 else 'video no size'
 return 'other '+ext

def remote_files(drive,keep_going=lambda:True,report=None,folder_report=None):
 """Exhaustively index app-created Kodi Downloads movies and episodes; do not assume one release-folder shape.
 report(summary), when given, is told what the walk found per section ("Movies" / "TV Shows"): how many top folders matched the name, how many folders were walked and how many
 videos were found. Optional folder_report receives a bounded fresh parent-list comparison on every explicit scan, including selected opaque folder references.
 The original report was added because (owner, build 877: Library status showed the movies but no TV and the log could not say whether the TV Shows folder was found at all)."""
 out=[];seen=set();stack=[];found={};selected={};walk={};began=time.monotonic()
 import drive_folder_probe
 for section in ('Movies','TV Shows'):
  if not keep_going():raise driveupload.Stop()
  roots=drivelibrary.find_folders(drive,[drivelibrary.TOP,section],strict=True)
  selected[section]=roots
  found[section]={'roots':len(roots),'folders':0,'videos':0,'items':{}}
  walk[section]={'root_refs':[drive_folder_probe.reference(r) for r in roots[:24]],
                  'root_refs_omitted':max(0,len(roots)-24),'empty_folders':0,'revisited_folders':0}
  stack.extend((folder,section,section) for folder in roots)
 while stack:
  if not keep_going():raise driveupload.Stop()
  folder,name,section=stack.pop()
  if folder in seen:
   walk[section]['revisited_folders']+=1;continue
  seen.add(folder);found[section]['folders']+=1
  children=drivelibrary.children(drive,folder)
  if not children:walk[section]['empty_folders']+=1
  for item in children:
   label=what_it_is(item);found[section]['items'][label]=found[section]['items'].get(label,0)+1
   if item.get('mimeType')==drivelibrary.FOLDER:stack.append((item['id'],item.get('name',''),section))
   elif drivelibrary.is_video(item.get('name','')) and int(item.get('size') or 0)>0:out.append(dict(item,folderName=name,folderId=folder));found[section]['videos']+=1
 if report:
  try:report(found)
  except Exception:pass
 if folder_report:
  probe=drive_folder_probe.inspect(drive,keep_going,selected=selected)
  probe['scan_ms']=int((time.monotonic()-began)*1000)
  probe['sections']={name:dict(found[name],**walk[name]) for name in found}
  try:folder_report(probe)
  except Exception:pass
 return out


def destination(path):
 info=drivelibrary.parse(os.path.basename(path))
 if info['season']:
  title=info['title']
  if title.casefold()=='episode' or re.match(r'^(?:s\d+[ ._-]*e\d+|\d+x\d+)',title,re.I):
   for parent in reversed(os.path.dirname(path).split(os.sep)):
    if not parent or parent in ('TV Shows','Kodi Downloads'):break
    if re.match(r'^(?:season\b|s\d+\b)',parent,re.I):continue
    title=drivelibrary.parse(parent)['title'];break
  return [drivelibrary.TOP,'TV Shows',title or 'Episodes']
 return [drivelibrary.TOP,'Movies']

def scan(paths,drive,state_dir,keep_going=lambda:True,progress=lambda stage,index,total:None,remote=None):
 """Caller holds transfer_lock. Returns counts, retaining originals on failed or cancelled work.

Duplicate means identical bytes (size + MD5), even if the filename differs. Name/size alone never permits deletion.
"""
 os.makedirs(state_dir,exist_ok=True)
 state_path=os.path.join(state_dir,'library-scan.json');state=drivelibrary.load_json(state_path,{})
 sessions=state.setdefault('sessions',{});digests=state.setdefault('digests',{})
 def save():drivelibrary.save_json(state_path,state)
 candidates=remote_files(drive,keep_going) if remote is None else list(remote)
 result={'uploaded':0,'duplicates':0,'same_media':0,'deleted':0,'kept':0,'failed':0,'cancelled':False}
 for index,path in enumerate(paths):
  if not keep_going():result['cancelled']=True;break
  try:
   progress(t('Checking'),index,len(paths))
   if os.path.islink(path) or not stat.S_ISREG(os.stat(path,follow_symlinks=False).st_mode):
    result['kept']+=1;continue
   before=driveupload.fingerprint(path)
   if before[2]<=0:result['kept']+=1;continue
   digest=driveupload.checksum(path,keep_going)
   if driveupload.fingerprint(path)!=before:result['kept']+=1;continue
   item=None
   for candidate in candidates:
    if int(candidate.get('size') or 0)!=before[2]:continue
    # Listing checksums are an optimization; authorization to delete always comes from fresh file metadata.
    listed=candidate.get('md5Checksum','').lower()
    if listed and listed!=digest:continue
    if not keep_going():raise driveupload.Stop()
    if driveupload.confirmed(drive,candidate.get('id'),before[2],digest):item=candidate;break
   if item is None:
    better=drivelibrary.better_on_drive(path,candidates)
    if better is not None:
     # Another release of the same episode/movie, at least as good, is on Drive: this copy is the extra one (owner).
     if not better.get('md5Checksum') or not driveupload.confirmed(drive,better.get('id'),int(better.get('size') or 0),better['md5Checksum'].lower()):continue
     if not keep_going():raise driveupload.Stop()
     if os.path.islink(path) or driveupload.fingerprint(path)!=before:continue
     digests.pop(path,None);sessions.pop(path,None);save()
     os.remove(path);result['deleted']+=1;result['same_media']+=1;continue
    progress(t('Uploading'),index,len(paths))
    if digests.get(path)!=digest:sessions.pop(path,None)
    digests[path]=digest;save()
    item=drive.upload(path,drive.folder(drivelibrary.show_folder(drive,destination(path))),sessions,save,keep_going,
                      lambda done,total:progress(t('Uploading'),index,len(paths)))
    result['uploaded']+=1
    if driveupload.confirmed(drive,item.get('id'),before[2],digest):
     drivelibrary.trash_worse(drive,os.path.basename(path),os.path.basename(os.path.dirname(path)),candidates,item.get('id'))
   else:result['duplicates']+=1
   # Re-read the source after any lengthy upload and compare current remote metadata before deletion.
   progress(t('Verifying'),index,len(paths))
   if not keep_going():raise driveupload.Stop()
   if os.path.islink(path) or driveupload.fingerprint(path)!=before or driveupload.checksum(path,keep_going)!=digest:
    result['kept']+=1;continue
   if not driveupload.confirmed(drive,item.get('id'),before[2],digest):result['kept']+=1;continue
   if not keep_going():raise driveupload.Stop()
   if os.path.islink(path) or driveupload.fingerprint(path)!=before:result['kept']+=1;continue
   driveupload.invalidate_library(state_dir)
   digests.pop(path,None);sessions.pop(path,None);save()
   os.remove(path);result['deleted']+=1
   candidates.append(dict(item,size=before[2],md5Checksum=digest))
  except driveupload.Stop:
   result['cancelled']=True;break
  except (OSError,RuntimeError,ValueError,KeyError):
   result['failed']+=1;result['kept']+=1
 result['kept']=len(paths)-result['deleted']
 progress(t('Finished'),len(paths),len(paths))
 return result

def run():
 import sys,xbmc,xbmcaddon,xbmcgui,xbmcvfs
 from pathlib import Path
 home=xbmcvfs.translatePath('special://home/')
 documents=next((p for p in (Path(home),*Path(home).parents) if p.name=='Documents'),Path(home).parent)
 choice=xbmcgui.Dialog().select(t('Scan iPhone files'),['Kodi Downloads',t('Choose another accessible folder')])
 if choice<0:return
 selected=str(documents/'Kodi Downloads')
 if choice==1:
  selected=xbmcgui.Dialog().browseSingle(0,t('Folder to scan for movies and shows'),'files',defaultt=str(documents))
  if not selected:return
  selected=xbmcvfs.translatePath(selected)
  if not os.path.isabs(selected) or '://' in selected:
   xbmcgui.Dialog().ok(t('Library'),t('Choose a local folder available to Kodi.'));return
 monitor=xbmc.Monitor();dialog=xbmcgui.DialogProgress()
 dialog.create(t('Library scan'),t('Checking completed videos. Verified Drive copies will be removed from this folder.'))
 keep=lambda:not monitor.abortRequested() and not dialog.iscanceled() and not xbmc.Player().isPlayingVideo()
 state_dir=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 try:
  addon=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path'))
  lib=os.path.join(addon,'resources','lib')
  if lib not in sys.path:sys.path.append(lib)
  import ios_downloaded
  configured=ios_downloaded.folders();active=[p for p in configured[2:] if p]
  # An active torrent folder can contain full-sized preallocated media; never treat its bytes as complete.
  # Saved settings may point at an older installation; also exclude this sandbox's active torrent folder.
  excluded=active+[str(documents/'Elementum Downloads')]+([home] if choice==1 else [])
  roots=[selected]
  if choice==0:
   roots=[p for p in configured[:2]+ios_downloaded.default_completed_folder('movie')+ios_downloaded.default_completed_folder('tv') if p]
  with driveupload.transfer_lock(state_dir):
   paths=discover(roots,excluded,keep_going=keep)
   if not keep():return
   drive,_=drivelibrary.client()
   if not drive:
    xbmcgui.Dialog().ok(t('Library'),t('Sign in to Google Drive from Settings › Accounts, then scan again.'));return
   result=scan(paths,drive,state_dir,keep,lambda stage,index,total:dialog.update(int(index*100/max(1,total)),stage+' videos…'))
  status=t('Scan stopped') if result['cancelled'] else t('Scan finished')
  message='%d uploaded, %d duplicates checked, %d phone copies removed, %d kept.'%(
           result['uploaded'],result['duplicates'],result['deleted'],result['kept'])
  if result['failed']:message+=' %d files could not be checked; their phone copies were kept.'%result['failed']
  if result.get('same_media'):message+=' %d %s already on Google Drive as another copy, so %s removed from the phone instead of uploaded.'%(
   result['same_media'],*(('was','it was') if result['same_media']==1 else ('were','they were')))
  dialog.close();xbmcgui.Dialog().ok(status,message)
  if result['deleted'] or result['uploaded']:xbmc.executebuiltin('Container.Refresh')
 except driveupload.Stop:
  stopped=not keep();dialog.close()
  xbmcgui.Dialog().ok(t('Library'),t('Scan stopped. Unverified phone files were kept.') if stopped else t('Another Drive transfer is running. Try the scan when it finishes.'))
 except Exception as error:
  xbmc.log('Kodi iOS Library scan failed: '+type(error).__name__,xbmc.LOGWARNING)
  dialog.close();xbmcgui.Dialog().ok(t('Library'),t('The scan could not finish. Unverified phone files were kept. Check your Drive connection and try again.'))
 finally:dialog.close()
