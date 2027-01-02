"""Uploads the Elementum videos the owner chose to keep (Documents/Kodi Downloads/Movies and TV Shows) to Google
Drive › Kodi Downloads › Movies / TV Shows, resuming interrupted uploads, then removes the phone copy once Drive
reports the same size and checksum. Uses the Google Drive add-on's sign-in, which needs the drive.file permission from
direct Google consent; drive.file only reaches files this app created."""
import contextlib,hashlib,json,os,re,threading,time,urllib.error,urllib.parse,urllib.request
import web_name
import copy_errors
from file_lock import replace as atomic_replace
from reimagined_words import t
API='https://www.googleapis.com/drive/v3/files'
UPLOAD='https://www.googleapis.com/upload/drive/v3/files'
FOLDER='application/vnd.google-apps.folder'
VIDEO=('.mkv','.mp4','.m4v','.avi','.mov','.webm','.ts','.m2ts','.mts','.wmv','.mpg','.mpeg','.srt')
PARTIAL=re.compile(r'(?:^|[._ -])(?:sample|partial|incomplete|downloading)(?:[._ -]|$)|\.(?:part|tmp|download)(?:\.|$)',re.I)
CHUNK=32*1024*1024  # a multiple of 256 KiB, as Drive requires (build 181: 32 MB, less time lost between pieces)
TOP='Kodi Downloads'
STREAM_MAX=16*1024*1024  # largest piece of a streamed upload (was 8): at 50 MB/s an 8 MiB piece is 0.16 s and the wait for Drive's answer between pieces cost a third

class StreamChunks:
 """Aligned pieces bounded at 1–8 MiB. Growth requires three fast pieces.
 ISSUE-164 (build-224 log: 1 MiB pieces at ~0.3 MB/s, each waiting for Drive's answer before the next): pieces now
 aim at about ten seconds, not three, so the wait between pieces costs a few percent instead of 10-15%. A piece is
 cut only past fifteen seconds, and a stalled piece is still retried by the per-piece timeout."""
 TARGET=10;SLOW=15;FAST=6
 def __init__(self,limit=None,cap=None):
  self.limit=min(CHUNK if limit is None else limit,cap or STREAM_MAX)
  self.minimum=min(self.limit,1024*1024);self.current=min(self.limit,8*1024*1024)   # start at 8 MiB; three fast pieces double it up to STREAM_MAX
  self.fast=0
 def observe(self,size,read_seconds,put_seconds):
  cost=max(read_seconds,put_seconds,.001)
  if cost>self.SLOW:
   target=int(size*self.TARGET/cost)//(256*1024)*(256*1024)
   self.current=max(self.minimum,min(self.current,target));self.fast=0
  elif cost<self.FAST:
   self.fast+=1
   if self.fast>=3:self.current=min(self.limit,self.current*2);self.fast=0
  else:self.fast=0

def _measured(progress, advanced, elapsed, piece_bytes):
 """Optional telemetry callback; existing two-argument progress callers remain compatible."""
 callback=getattr(progress,'piece',None)
 if callback:callback(max(0,advanced),max(.001,elapsed),piece_bytes)


class Stop(Exception):pass

@contextlib.contextmanager
def transfer_lock(state_dir):
 """The automatic uploader and manual scan must not upload/delete the same phone file concurrently."""
 os.makedirs(state_dir,exist_ok=True)
 from file_lock import exclusive
 with contextlib.ExitStack() as stack:
  try:stack.enter_context(exclusive(os.path.join(state_dir,'drive-transfer.lock'),blocking=False))
  except BlockingIOError:raise Stop('A Drive transfer is already running')
  yield

def fingerprint(path):
 stat=os.stat(path,follow_symlinks=False)
 return (stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)

def checksum(path,keep_going=lambda:True,pace=0,clock=time.monotonic,sleep=time.sleep):
 """MD5 of a file. pace>0 rests pace x the time each megabyte took (pace 1: half of one core at most). The
 background uploader paces: iOS ended Kodi for 91% CPU over 53 s in the background (owner report, build 142), and
 a 9.5 GB 2160p file takes many seconds to read."""
 digest=hashlib.md5()
 with open(path,'rb') as source:
  while True:
   if not keep_going():raise Stop('Scan stopped; phone files kept')
   started=clock()
   chunk=source.read(1024*1024)
   if not chunk:break
   digest.update(chunk)
   if pace:sleep(max(0.0,clock()-started)*pace)
 return digest.hexdigest()

def confirmed(drive,item_id,size,digest):
 if not item_id:return False
 status,_,body=drive.call('GET',API+'/'+urllib.parse.quote(str(item_id),safe='')+'?fields=id,size,md5Checksum,trashed')
 if status!=200:raise copy_errors.http_error('Drive verification',status,body)
 meta=json.loads(body)
 return not meta.get('trashed',False) and int(meta.get('size',-1))==size and meta.get('md5Checksum','').lower()==digest.lower()

def invalidate_library(state_dir):
 # Build 192: the saved Library lists are marked stale (kept for the page to show at once) and the service lists Drive
 # again within seconds (drivelibrary.refresh_stale); they used to be deleted, so the next open waited for Drive.
 path=os.path.join(state_dir,'drive-library.json')
 try:
  with open(path,encoding='utf-8') as f:cache=json.load(f)
  for hit in cache.values():
   if isinstance(hit,dict):hit['time']=0
  tmp=path+'.tmp'
  with open(tmp,'w',encoding='utf-8') as f:json.dump(cache,f)
  atomic_replace(tmp,path)
 except (OSError,ValueError,AttributeError):pass
 # Both automatic and manual uploads ask the idle preparation worker for a fresh scan.
 os.makedirs(state_dir,exist_ok=True)
 with open(os.path.join(state_dir,'airplay-preparation-rescan'),'a'):pass

def pending(root,settle=120,now=None):
 """(path, folders on Drive) for finished videos: untouched for `settle` seconds (Elementum moves them whole)."""
 now=now or time.time();found=[]
 for section in ('Movies','TV Shows'):
  base=os.path.join(root,section)
  if os.path.islink(base):continue
  for folder,dirs,files in os.walk(base):
   dirs[:]=[d for d in dirs if not d.startswith('.') and not os.path.islink(os.path.join(folder,d))]
   for name in sorted(files):
    path=os.path.join(folder,name)
    if not name.lower().endswith(VIDEO) or name.startswith('.') or PARTIAL.search(name) or os.path.islink(path):continue
    try:info=os.stat(path)
    except OSError:continue
    if info.st_size and now-info.st_mtime>=settle:
     relative=os.path.relpath(folder,base)
     found.append((path,[TOP,section]+([] if relative=='.' else relative.split(os.sep))))
 return found

def drive_folders(path,root):
 """Drive › Kodi Downloads › Movies, or › TV Shows › <show> for an episode (SxxEyy / 1x02 in the name)."""
 name=os.path.basename(path)
 m=re.search(r'(?i)\bS(\d{1,2})[ ._-]?E(\d{1,3})\b',name) or re.search(r'\b(\d{1,2})x(\d{2,3})\b',name)
 if not m:return [TOP,'Movies']
 show=re.split(r'(?i)[ ._-]+(?:S\d{1,2}[ ._-]?E\d|\d{1,2}x\d{2}|season[ ._-]*\d)',name)[0]
 if not show.strip(' ._-'):  # "S01E02.mkv" inside a show folder
  parts=os.path.relpath(os.path.dirname(path),root).split(os.sep)
  show=parts[0] if parts and parts[0]!='.' else ''
  show=re.split(r'(?i)[ ._-]+(?:S\d{1,2}|season)',show)[0]
 show=re.sub(r'[._]+',' ',show).strip() or 'Episodes'
 return [TOP,'TV Shows',show]

def seeding_pending(root,torrents):
 """[(path, Drive folders, torrent id)] for videos of torrents Elementum reports 100% done that are still in its
 download folder. Owner (PR 8): Elementum moves a download to Kodi Downloads only after it stops seeding (up to a day
 or a 200% ratio), so season packs and many movies stayed on the phone and never reached Drive."""
 found=[]
 for torrent in torrents or []:
  try:done=float(torrent.get('progress') or 0)>=99.9
  except (TypeError,ValueError):done=False
  name=str(torrent.get('name') or '');tid=str(torrent.get('id') or '')
  if not done or not name or not tid or '/' in name or name in ('.','..'):continue
  base=os.path.join(root,name)
  if os.path.islink(base):continue
  if os.path.isfile(base):candidates=[base]
  else:
   candidates=[]
   for folder,dirs,files in os.walk(base):
    dirs[:]=[d for d in dirs if not d.startswith('.') and not os.path.islink(os.path.join(folder,d))]
    candidates+=[os.path.join(folder,f) for f in sorted(files)]
  for path in candidates:
   name_only=os.path.basename(path)
   if not name_only.lower().endswith(VIDEO) or name_only.startswith('.') or PARTIAL.search(name_only) or os.path.islink(path):continue
   try:
    if os.path.getsize(path)<=0:continue
   except OSError:continue
   parts=drive_folders(path,root)
   pack=re.match(r'(?i)(.+?)[ ._-]+(?:S\d{1,2}(?![ ._-]?E\d)|season[ ._-]*\d|complete)\b',name)
   if parts[1]=='Movies' and pack:  # season pack whose files have no SxxEyy ("01 - Pilot.mkv")
    parts=[TOP,'TV Shows',re.sub(r'[._]+',' ',pack.group(1)).strip()]
   found.append((path,parts,tid))
 return found

def remove_torrent(tid,get=None,engine=None):
 """Elementum drops the torrent and its files (it stops seeding a copy Drive now has). No `confirmation` flag: with it Elementum put its "Delete torrent '...'?" Yes/No box on the
 screen and waited for a tap (owner, 2026-12-07, iPhone 16 log 9a2ef94f: the box sat over Home, the request timed out after 15 s and the delete ran 23 s later). Drive has already verified the copy
 by the time this is called, so nobody is asked."""
 engine=engine or 'http://127.0.0.1:%d'%__import__('elementum_engine').PORT
 get=get or (lambda url:web_name.urlopen(url,timeout=15).read())
 get('%s/torrents/delete/%s?torrent=true&files=true'%(engine,urllib.parse.quote(tid,safe='')))

class Drive(object):
 def __init__(self,token,send):
  self.token=token;self.send=send;self.folders={}
  self.scope=lambda:''   # which account the folder ids belong to (drive_target.saved): another downloads account must not reuse them
 def call(self,method,url,body=None,headers=None):
  headers=dict(headers or {});access=self.token();headers['Authorization']='Bearer '+access
  result=self.send(method,url,body,headers)
  if result[0]==401:
   # An expired access token can be renewed once; only a second refusal needs the owner.
   headers['Authorization']='Bearer '+self.token(access)
   result=self.send(method,url,body,headers)
  return result
 def folder(self,parts):
  parent='root'
  for depth in range(len(parts)):
   key=self.scope()+'|'+'/'.join(parts[:depth+1])
   if key not in self.folders:
    name=parts[depth].replace('\\','\\\\').replace("'","\\'")
    q="name='%s' and mimeType='%s' and '%s' in parents and trashed=false"%(name,FOLDER,parent)
    status,_,body=self.call('GET',API+'?'+urllib.parse.urlencode({'q':q,'fields':'files(id)','spaces':'drive'}))
    if status!=200:raise copy_errors.http_error('Drive folder lookup',status,body)
    found=json.loads(body).get('files',[])
    if found:self.folders[key]=found[0]['id']
    else:
     status,_,body=self.call('POST',API+'?fields=id',json.dumps({'name':parts[depth],'mimeType':FOLDER,'parents':[parent]}).encode(),{'Content-Type':'application/json'})
     if status not in (200,201):raise copy_errors.http_error('Drive folder creation',status,body)
     self.folders[key]=json.loads(body)['id']
   parent=self.folders[key]
  return parent
 def upload(self,path,parent,sessions,save,keep_going=lambda:True,progress=lambda done,total:None,name=None):
  """Resumable upload; sessions[path] survives a restart. Returns the Drive file's metadata. name: the Drive file's
  name when it is not the local file's."""
  size=os.path.getsize(path);session=sessions.get(path)
  if session and session.get('size')!=size:session=None
  offset=0
  if session:
   status,headers,_=self.call('PUT',session['url'],b'',{'Content-Range':'bytes */%d'%size})
   if status in (200,201):return self._done(path,sessions,save,self.call('GET',session['url'])[2])
   if status==308:offset=_next_offset(headers,size)
   else:session=None
  if not session:
   status,headers,body=self.call('POST',UPLOAD+'?uploadType=resumable&fields=id,size',
                              json.dumps({'name':name or os.path.basename(path),'parents':[parent]}).encode(),
                              {'Content-Type':'application/json; charset=UTF-8','X-Upload-Content-Length':str(size)})
   location=headers.get('Location') or headers.get('location')
   if status!=200 or not location:raise copy_errors.http_error('Drive upload start',status,body)
   session={'url':location,'size':size};sessions[path]=session;save();offset=0
  import slowdown;gate=slowdown.Gate(keep_going=keep_going)
  with open(path,'rb') as f:
   while offset<size:
    if not keep_going():raise Stop()
    f.seek(offset);chunk=f.read(CHUNK);end=offset+len(chunk)-1
    began=time.monotonic()
    status,headers,body=self.call('PUT',session['url'],chunk,{'Content-Range':'bytes %d-%d/%d'%(offset,end,size)})
    if status in (200,201):
     _receipt(body,size)
     _measured(progress,size-offset,time.monotonic()-began,len(chunk));progress(size,size)
     return self._done(path,sessions,save,body)
    if status!=308:raise copy_errors.http_error('Drive upload',status,body)
    confirmed=_next_offset(headers,size)
    _measured(progress,confirmed-offset,time.monotonic()-began,len(chunk))
    offset=confirmed;progress(offset,size)
    gate.after(time.monotonic()-began,len(chunk),download=True)
  raise RuntimeError('Drive did not confirm the upload')
 def upload_stream(self,open_at,size,name,parent,session,save,keep_going=lambda:True,progress=lambda done,total:None,activity=lambda phase,done,total:None):
  """Resumable upload of a web file straight into Drive, CHUNK at a time: nothing is written to the phone (owner,
  build 160: AllDebrid straight to Drive). open_at(offset) -> a readable response from that byte on. `session` is a
  dict kept by the caller ({'url','size'}) so a restart carries on where Drive got to. Returns the Drive file."""
  offset=0
  if session.get('url') and session.get('size')==size:
   status,headers,body=self.call('PUT',session['url'],b'',{'Content-Range':'bytes */%d'%size})
   if status in (200,201):return _receipt(body,size)
   if status==308:offset=_next_offset(headers,size)
   else:session.clear()
  if not session.get('url'):
   status,headers,body=self.call('POST',UPLOAD+'?uploadType=resumable&fields=id,size,md5Checksum',
                              json.dumps({'name':name,'parents':[parent]}).encode(),
                              {'Content-Type':'application/json; charset=UTF-8','X-Upload-Content-Length':str(size)})
   location=headers.get('Location') or headers.get('location')
   if status!=200 or not location:raise copy_errors.http_error('Drive upload start',status,body)
   session.clear();session.update(url=location,size=size);save();offset=0
  if callable(getattr(open_at,'copy_to',None)):
   return self._native_stream(open_at.copy_to,size,session,offset,save,keep_going,progress,activity)
  import concurrent.futures
  source=[open_at(offset)]
  import slowdown as _slow;reader_gate=_slow.Gate(keep_going=keep_going)
  # Bound feedback latency and RAM while retaining one-piece read-ahead. Local-file uploads keep CHUNK.
  chunks=StreamChunks()
  def read(at,limit):
   chunk=bytearray();began=time.monotonic()
   while len(chunk)<limit and at+len(chunk)<size:
    if not keep_going():raise Stop()
    piece=time.monotonic()
    data=source[0].read(min(limit-len(chunk),size-at-len(chunk),1024*1024))
    if not data:break
    chunk.extend(data)
    # Build 206: a download under the playing video's cap (and none while Kodi buffers), 1 MB at a time.
    reader_gate.after(time.monotonic()-piece,len(data),download=True)
   return bytes(chunk),time.monotonic()-began
  # Build 181 (owner: "whatever that will make uploading and downloading quicker"): the next piece downloads from
  # the source while this one goes up to Drive (they used to take turns).
  ahead=concurrent.futures.ThreadPoolExecutor(max_workers=1);coming=None
  import slowdown;gate=slowdown.Gate(keep_going=keep_going)   # build 193: slower while a video or AirPlay plays
  try:
   while offset<size:
    if not keep_going():raise Stop()
    if coming is not None:
     if not coming.done():activity('reading',offset,size)
     chunk,read_s=coming.result();coming=None
    else:
     activity('reading',offset,size);chunk,read_s=read(offset,chunks.current)
    if not chunk:raise RuntimeError('The download stopped before the end; it will carry on')
    end=offset+len(chunk)-1;began=time.monotonic()
    if end+1<size:coming=ahead.submit(read,end+1,chunks.current)
    activity('uploading',offset,size)
    status,headers,body=self.call('PUT',session['url'],chunk,{'Content-Range':'bytes %d-%d/%d'%(offset,end,size)})
    # Owner (build 168): 0.2 MB/s. Which side is slow, the source (AllDebrid) or Google Drive, for the next log.
    put_s=time.monotonic()-began;mb=len(chunk)/1048576.0
    chunks.observe(len(chunk),read_s,put_s)
    _note(t('Drive copy: %.1f MB read in %.1f s (%.2f MB/s from the source), sent in %.1f s (%.2f MB/s to Google Drive), %.1f%% done')%(
     mb,read_s,mb/max(read_s,.001),put_s,mb/max(put_s,.001),100.0*(end+1)/size))
    if status in (200,201):
     receipt=_receipt(body,size)
     _measured(progress,size-offset,max(read_s,put_s),len(chunk));progress(size,size)
     return receipt
    if status!=308:raise copy_errors.http_error('Drive upload',status,body)
    confirmed=_next_offset(headers,size)
    if confirmed!=end+1:   # Drive kept less than sent: drop what was read ahead and read again from where it got to
     if coming is not None:
      try:coming.result()
      except Exception:pass
      coming=None
     try:source[0].close()
     except Exception:pass
     source[0]=open_at(confirmed)
    _measured(progress,confirmed-offset,max(read_s,put_s),len(chunk))
    offset=confirmed;save();progress(offset,size)
    if _slow.reason() in _slow.HOLD:activity('paused_playback',offset,size)
    gate.after(put_s,len(chunk),download=True)
  finally:
   if coming is not None:
    try:coming.result()
    except Exception:pass
   ahead.shutdown(wait=False)
   try:source[0].close()
   except Exception:pass
  raise RuntimeError('Drive did not confirm the upload')
 def _native_stream(self,copy_to,size,session,offset,save,keep_going,progress,activity):
  """Only offsets and receipts cross Python; each native piece validates the source range before its PUT."""
  import slowdown
  # r50: pieces grow to what the native copier takes (32 MB; 8 MB on older frameworks).
  gate=slowdown.Gate(keep_going=keep_going);chunks=StreamChunks(getattr(copy_to,'max',None),cap=getattr(copy_to,'max',None))
  # Owner log 4beafff6 (build 314): from 1 MB the pieces took the first minute to reach 16 MB; they start at 8 MB (the
  # size every framework takes) and still halve on a timeout.
  # r53 (ISSUE-201): a streamed piece holds no memory and pays its round trips once, so it starts at 32 MB.
  chunks.current=min(chunks.limit,(32 if getattr(copy_to,'streams',False) else 8)*1024*1024)
  failures=0;pace=Pace()
  # ISSUE-271: what worked on this link last time (a fresh copy after a Wi-Fi <-> cellular switch starts there).
  link=_current_link()
  chunks.current,pace.rate=LinkMemory.start(link,chunks.limit,chunks.current)
  while offset<size:
   if not keep_going():raise Stop()
   count=min(size-offset,chunks.minimum if slowdown.reason() else chunks.current)
   activity('copying',offset,size);started=time.monotonic();access=self.token()
   deadline=pace.deadline(count)
   try:
    status,headers,body=_copy(copy_to,session['url'],{'Authorization':'Bearer '+access},offset,count,size,deadline)
    if status==401:
     self.token(access)
     status,headers,body=_copy(copy_to,session['url'],{'Authorization':'Bearer '+self.token()},offset,count,size,deadline)
   except (ConnectionError,TimeoutError,OSError):
    # A timed-out PUT may have been accepted: query Drive before sending anything again.
    status,headers,body=self.call('PUT',session['url'],b'',{'Content-Range':'bytes */%d'%size})
    chunks.current=max(chunks.minimum,chunks.current//2)
   elapsed=time.monotonic()-started
   if status in (200,201):
    receipt=_receipt(body,size)
    _measured(progress,size-offset,elapsed,count)
    progress(size,size);save();return receipt
   if status!=308:raise copy_errors.http_error('Drive upload',status,body)
   confirmed=_next_offset(headers,size)
   # Owner log 3b94b426 (build 319): after a timed-out piece, Drive went on to keep that piece's bytes, so the next answer
   # confirmed more than the piece just sent and the copy failed with "Invalid Drive confirmed position". Those bytes are
   # the same file at the same place: Drive's position is the truth, anywhere up to the file's size.
   if confirmed>offset+count:_note(t('Drive copy native: Drive kept %.1f MB more from an earlier piece')%((confirmed-offset-count)/1048576))
   if confirmed<=offset:
    failures+=1
    if failures>3:raise ConnectionError('Drive did not advance; upload session retained')
   else:failures=0
   chunks.observe(count,elapsed,0)
   pace.observe(max(0,confirmed-offset),elapsed)
   if confirmed>offset:LinkMemory.remember(link,chunks.current,pace.rate)
   _note(t('Drive copy native: %.1f MB piece in %.1f s (deadline %.0f s); confirmed %.1f%%')%(count/1048576,elapsed,deadline,100.0*confirmed/size))
   _measured(progress,min(count,max(0,confirmed-offset)),elapsed,count)
   offset=confirmed;save();progress(offset,size);gate.after(elapsed,count,download=True)
  raise RuntimeError('Drive did not confirm the upload')
 def _done(self,path,sessions,save,body):
  receipt=_receipt(body,int(sessions[path]['size']))
  sessions.pop(path,None);save()
  return receipt

class LinkMemory:
 """ISSUE-271 (owner logs 4e5fb2dd / 18a4f9c7: after Wi-Fi to cellular the first pieces started at 32 MB with a 20 s
 deadline and timed out; back on Wi-Fi they grew again from the cellular size): the piece size and the confirmed speed
 that last worked on each link ('wifi', 'cellular'). A copy starts at them; a link never seen starts small on mobile data
 (CELLULAR_START) and at the framework's size on Wi-Fi."""
 CELLULAR_START=4*1024*1024
 _seen={}
 _lock=threading.Lock()
 @classmethod
 def remember(cls,link,size,rate):
  if link in ('wifi','cellular') and size>0:
   with cls._lock:cls._seen[link]=(int(size),float(rate or 0))
 @classmethod
 def start(cls,link,limit,default):
  """(piece size, speed in bytes/s or 0) to start with on this link."""
  with cls._lock:size,rate=cls._seen.get(link,(0,0.0))
  if size:return max(256*1024,min(limit,size)),rate
  if link=='cellular':return min(limit,cls.CELLULAR_START),0.0
  return default,0.0
 @classmethod
 def clear(cls):
  with cls._lock:cls._seen.clear()


def _current_link():
 try:
  import netwatch
  return netwatch.link()
 except Exception:
  return ''


class Pace:
 """Owner log ec3b0956 (build 325): on a slow link (~0.1 MB/s a lane) 40 % of the pieces ran into the fixed 20 s
 deadline (the native copier assumed 1 MB/s); Drive kept part of each and the rest was sent again: each lane sent about
 150 MB to confirm 80. The deadline now follows the speed Drive actually confirmed (three times the expected time, 20 s
 to 180 s, the framework's own cap)."""
 FLOOR,CAP,MARGIN=20.0,180.0,3.0
 def __init__(self):self.rate=0.0
 def observe(self,advanced,elapsed):
  if advanced<=0 or elapsed<=0:return
  now=advanced/elapsed
  self.rate=now if not self.rate else 0.6*self.rate+0.4*now
 def deadline(self,count):
  if not self.rate:return self.FLOOR
  return max(self.FLOOR,min(self.CAP,self.MARGIN*count/self.rate))

def _copy(copy_to,url,headers,offset,count,size,deadline):
 """copy_to with the paced deadline (copiers made before it take the default)."""
 try:return copy_to(url,headers,offset,count,size,timeout=deadline)
 except TypeError as error:
  if 'timeout' not in str(error):raise
  return copy_to(url,headers,offset,count,size)

def _note(message):
 try:
  import xbmc;xbmc.log('Kodi iOS '+message,xbmc.LOGINFO)
 except Exception:pass

def _receipt(body,size):
 receipt=None
 try:
  receipt=json.loads(body or b'{}')
  valid=bool(receipt.get('id')) and int(receipt.get('size',-1))==size
 except (ValueError,TypeError,AttributeError):valid=False
 if not valid:
  raise copy_errors.PermanentCopyError('Invalid completed upload receipt. Drive did not save the expected file; choose another source.',
                                       invalid_drive_id=receipt.get('id') if isinstance(receipt,dict) else '')
 return receipt

def _next_offset(headers,size=None):
 value=headers.get('Range') or headers.get('range') or ''
 if not value:return 0
 match=re.fullmatch(r'bytes=0-(\d+)',str(value).strip(),flags=re.I)
 confirmed=int(match[1])+1 if match else -1
 if confirmed<0 or size is not None and confirmed>size:
  raise copy_errors.PermanentCopyError('Invalid Drive confirmed position. The saved upload does not fit this file; choose another source.')
 return confirmed

def run_once(root,drive,state_path,log,keep_going=lambda:True,delete_after=True,on_uploaded=lambda:None,seeding=(),drop=None,
             remote=None,pace=0,notify=lambda title,text:None):
 """Uploads every finished video once; returns the number uploaded. `seeding` adds finished torrents still in
 Elementum's folder ((path, folders, torrent id)); once all of a torrent's videos are on Drive and verified, `drop`
 removes the torrent and its files through Elementum.

 `remote()` lists the videos already in Drive › Kodi Downloads (library_scan.remote_files). A phone video whose exact
 bytes (size + MD5, confirmed with fresh Drive metadata) are already there is not uploaded again; its phone copy is
 removed under the same rules as an upload (owner, build 145: phone duplicates of Drive videos stayed on the phone)."""
 import drivelibrary   # here, not at the top: tests load this module on its own
 index=[None]
 def listing():
  if remote is None:return []
  if index[0] is None:
   try:index[0]=list(remote())
   except Exception as error:
    log('Drive listing for duplicates failed (%s); uploading as usual'%type(error).__name__);index[0]=[]
  return index[0]
 def already_on_drive(size,digest):
  if remote is None:return None
  for item in listing():
   if int(item.get('size') or 0)!=size:continue
   listed=(item.get('md5Checksum') or '').lower()
   if listed and listed!=digest:continue
   if not keep_going():raise Stop()
   if confirmed(drive,item.get('id'),size,digest):return item
  return None
 try:
  with open(state_path,encoding='utf-8') as source:state=json.load(source)
 except Exception:state={}
 sessions=state.setdefault('sessions',{})
 def save():
  temp=state_path+'.tmp'
  with open(temp,'w') as f:json.dump(state,f)
  atomic_replace(temp,state_path)
 count=0;torrent_files={};torrent_ok={}
 for path,parts,tid in seeding:torrent_files.setdefault(tid,set()).add(path)
 work=[(p,parts,None) for p,parts in pending(root)]+list(seeding)
 done_before=state.setdefault('verified',{})
 import phone_failures
 profile=phone_failures.profile_for(state_path)
 failures=state.setdefault('failures',{})
 for failed_path,problem in list(failures.items()):
  retry=phone_failures.take_retry(profile,failed_path)
  try:changed=list(fingerprint(failed_path))!=problem.get('fp')
  except FileNotFoundError:changed=True
  if retry or changed:
   failures.pop(failed_path,None);sessions.pop(failed_path,None)
   phone_failures.clear_problem(profile,failed_path);save()
 for path,parts,tid in work:
  if not keep_going():break
  before=fingerprint(path)
  if failures.get(path,{}).get('fp')==list(before):continue
  try:
   known=done_before.get(path)
   if tid is None and known and known.get('fp')==list(before):continue  # on Drive already; phone copy kept by setting
   if tid is not None and known and known.get('fp')==list(before):
    # Already on Drive and verified (its torrent could not be dropped yet, or a sibling failed): never upload twice.
    torrent_ok.setdefault(tid,set()).add(path)
    if torrent_ok[tid]>=torrent_files.get(tid,set()) and drop:
     try:drop(tid);log('Removed the finished torrent from the phone (Google Drive has it)')
     except Exception as error:log('Elementum could not remove the finished torrent: %s'%type(error).__name__)
    continue
   digest=None;duplicate=None
   # Another release of the same episode or movie already on Drive, at least as good (owner, build 152: two
   # 'Lanterns' folders each held S1 E1). Checked before any upload; this copy stays where it is.
   better=drivelibrary.better_on_drive(path,listing()) if remote is not None else None
   noted=state.setdefault('same_media',{})
   if better is not None and noted.get(path)==list(before):continue   # already reported; nothing to re-check
   if remote is not None:
    digest=checksum(path,keep_going,pace)
    if fingerprint(path)!=before:continue  # still changing: next pass
    duplicate=already_on_drive(before[2],digest)
   if duplicate is None and better is not None:
    where=better.get('folderName') or 'Kodi Downloads';title=drivelibrary.display_title(os.path.basename(path))
    # The owner's rule: the extra copy is deleted. Only with the remove-phone-copies setting on, and only once the
    # Drive copy is confirmed to still be there with its listed size and checksum.
    if delete_after and better.get('md5Checksum') and confirmed(drive,better.get('id'),int(better.get('size') or 0),better['md5Checksum'].lower()):
     if fingerprint(path)!=before:continue
     log('%s: Google Drive already has it in “%s” (%s); removing this copy'%(os.path.basename(path),where,better.get('name','')))
     if tid is not None:
      # A seeding torrent's files belong to Elementum: count this file as on Drive and drop the torrent once all are.
      done_before[path]={'fp':list(before),'id':better.get('id')};save()
      torrent_ok.setdefault(tid,set()).add(path)
      if torrent_ok[tid]>=torrent_files.get(tid,set()) and drop:
       try:drop(tid);log('Removed the finished torrent from the phone (Google Drive has it)')
       except Exception as error:log('Elementum could not remove the finished torrent: %s'%type(error).__name__)
     else:
      os.remove(path);folder=os.path.dirname(path)
      while os.path.basename(folder) not in ('Movies','TV Shows') and not os.listdir(folder):os.rmdir(folder);folder=os.path.dirname(folder)
     notify(t('Duplicate removed from the phone'),'%s is already in “%s” on Google Drive, so this copy was removed.'%(title,where))
     continue
    noted[path]=list(before);save()
    log('%s: Google Drive already has it in “%s” (%s); not uploaded'%(os.path.basename(path),where,better.get('name','')))
    notify(t('Already on Google Drive'),'%s is already in “%s”, so this copy was not uploaded. It stays on the phone.'%(title,where))
    continue
   if duplicate is not None:
    meta=dict(duplicate,size=before[2])
    log('%s is already on Google Drive (same size and checksum); not uploaded again'%os.path.basename(path))
   else:
    if remote is not None:parts=drivelibrary.show_folder(drive,parts)   # the show's existing folder, never a second one
    # What is uploading now, for the notification center's Uploading card (notices.uploads).
    import transfer_speed
    pieces=transfer_speed.Pieces()
    def progress(done,total,name=os.path.basename(path),folder=' › '.join([t('Drive')]+list(parts))):
     state['current']={'name':name,'folder':folder,'sent':done,'total':total,
                       'updated':time.time(),**pieces.fields(time.time())};save()
    progress.piece=lambda advanced,elapsed,count:pieces.observe(advanced,elapsed,time.time(),count)
    try:meta=drive.upload(path,drive.folder(parts),sessions,save,keep_going,progress)
    finally:
     if state.pop('current',None) is not None:save()
    if int(meta.get('size',-1))!=os.path.getsize(path):
     raise copy_errors.PermanentCopyError('Google Drive has a different size for this video. The phone copy is kept; choose another source.',
                                          invalid_drive_id=meta.get('id') or '')
    count+=1;log('Uploaded %s to Google Drive › %s'%(os.path.basename(path),' › '.join(parts)))
    if remote is not None and digest and confirmed(drive,meta.get('id'),before[2],digest):
     # This copy is better than what Drive had for the same episode/movie: the old one goes to Drive's Trash.
     gone=drivelibrary.trash_worse(drive,os.path.basename(path),os.path.basename(os.path.dirname(path)),listing(),meta.get('id'))
     if gone:notify(t('Duplicate removed from Google Drive'),'%s: uploaded a better copy; moved the older one in %s to Drive’s Trash.'%(
      drivelibrary.display_title(os.path.basename(path)),', '.join('“%s”'%g for g in gone)))
    if index[0] is not None and digest:index[0].append(dict(meta,size=before[2],md5Checksum=digest))
    on_uploaded()  # each file, even when a later transfer fails or is interrupted
   if not delete_after:
    if tid is None:done_before[path]={'fp':list(before),'id':meta.get('id')};save()
    continue
   if delete_after:
    if digest is None or fingerprint(path)!=before:digest=checksum(path,keep_going,pace)
    if fingerprint(path)!=before:continue
    if not confirmed(drive,meta.get('id'),before[2],digest):
     raise copy_errors.PermanentCopyError('Google Drive checksum does not match this video. The phone copy is kept; choose another source.',
                                          invalid_drive_id=meta.get('id') or '')
    if tid is not None:
     # A seeding torrent's files belong to Elementum: drop the whole torrent once every video of it is verified.
     done_before[path]={'fp':list(before),'id':meta.get('id')};save()
     torrent_ok.setdefault(tid,set()).add(path)
     if torrent_ok[tid]>=torrent_files.get(tid,set()) and drop:
      try:drop(tid);log('Removed the finished torrent from the phone (Google Drive has it)')
      except Exception as error:log('Elementum could not remove the finished torrent: %s'%type(error).__name__)
     continue
    if not keep_going():raise Stop()
    if fingerprint(path)!=before:continue
    os.remove(path);folder=os.path.dirname(path)
    log('Removed the phone copy of %s (Google Drive has it)'%os.path.basename(path))
    if duplicate is not None:on_uploaded()  # the Library lists it from Drive now
    while os.path.basename(folder) not in ('Movies','TV Shows') and not os.listdir(folder):os.rmdir(folder);folder=os.path.dirname(folder)
  except Exception as error:
   # ISSUE-298: a phone file's sign-in/access refusal is still its own problem row (one file never holds the others).
   if not (copy_errors.is_terminal(error) or copy_errors.needs_owner(error)):raise
   import diagnostics
   reason=diagnostics.redact(str(error),160)
   failures[path]={'fp':list(before),'reason':reason,'time':time.time()}
   invalid_drive_id=getattr(error,'invalid_drive_id','')
   if invalid_drive_id:failures[path]['invalid_drive_id']=invalid_drive_id
   phone_failures.record(profile,path,before,reason,invalid_drive_id=invalid_drive_id)
   save()
   log('%s: upload stopped: %s'%(os.path.basename(path),reason))
   notify(t('Upload stopped'), '%s: %s'%(os.path.basename(path),reason))

 return count

# Build-184 log: a 32 MB piece hung with no progress for 120 s ("The write operation timed out") and only then was
# retried. The socket timeout is per send/receive, so 45 s means 45 s with nothing moving; the piece is then retried
# on a new connection (the resumable session asks Drive what it kept first).
STALL=45
# Build 189 (owner, build-187 log: Fall 2 at ~0.1 MB/s, 399 of 649 big pieces "timed out"): Python's socket timeout is
# the limit for the whole upload request, not for a pause in it, so a 32 MB piece had to finish in 45 s (0.73 MB/s)
# and on the owner's ~0.43 MB/s line nearly every one was cut off and sent again. The limit now grows with the piece:
# 45 s plus one second per SLOW_RATE bytes.
SLOW_RATE=128*1024
def request_timeout(timeout,body):
 return timeout+(len(body)/SLOW_RATE if body else 0)
def sender(context,timeout=STALL,log=lambda message:None,native=None):
 """HTTP for Drive with the given TLS context; returns (status, headers, body) without following redirects.
 native: native_http.sender(lib) or None. Upload pieces go through it (ISSUE-167); everything else stays here."""
 import diagnostics
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args,**kwargs):return None
 opener=urllib.request.build_opener(NoRedirect,urllib.request.HTTPSHandler(context=context))
 def send(method,url,body,headers):
  if native is not None and method=='PUT' and body and len(body)>=256*1024:
   return native_put(url,body,headers)
  request=urllib.request.Request(url,data=body,headers=dict(headers,**{'User-Agent':'Kodi iOS Drive upload'}),method=method)
  safe=method in ('GET','HEAD','DELETE')
  for attempt in range(3 if safe else 1):
   begun=time.monotonic()
   fields=dict(method=method,host=urllib.parse.urlsplit(url).hostname,attempt=attempt+1,request_bytes=len(body) if body else 0)
   try:
    with opener.open(request,timeout=min(timeout,30) if safe else request_timeout(timeout,body)) as r:
     answer=r.read();elapsed=round(time.monotonic()-begun,3)
     if elapsed>=10 or (body and len(body)>=256*1024):diagnostics.event(log,'drive_http','response',status=r.status,elapsed_s=elapsed,response_bytes=len(answer),**fields)
     return r.status,dict(r.headers),answer
   except urllib.error.HTTPError as e:
    elapsed=round(time.monotonic()-begun,3)
    if e.code==308 and method=='PUT':
     # Build 197 (owner's build-196 log): 308 is Drive's normal "piece kept, send the next" for a resumable upload,
     # not an error. Say so, with the piece's speed, so a slow line reads as slow and not as failing.
     rate=(len(body)/1048576/elapsed) if body and elapsed>0 else 0
     if body and len(body)>=256*1024:
      log('Drive upload: %.1f MB piece in %.0f s (%.2f MB/s)'%(len(body)/1048576,elapsed,rate))
      diagnostics.event(log,'drive_http','piece',status=308,elapsed_s=elapsed,mb_s=round(rate,2),**fields)
    else:
     diagnostics.event(log,'drive_http','http_error',status=e.code,elapsed_s=elapsed,retry=safe and e.code in (429,500,502,503,504) and attempt<2,**fields)
    if not safe or e.code not in (429,500,502,503,504) or attempt==2:return e.code,dict(e.headers or {}),e.read()
    e.close()
   except (urllib.error.URLError,TimeoutError) as e:
    diagnostics.exception(log,'drive_http',e,elapsed_s=round(time.monotonic()-begun,3),retry=safe and attempt<2 and 'CERTIFICATE_VERIFY_FAILED' not in str(e),**fields)
    if not safe or attempt==2 or 'CERTIFICATE_VERIFY_FAILED' in str(e):raise
   time.sleep(.5*2**attempt)
 def native_put(url,body,headers):
  begun=time.monotonic()
  fields=dict(method='PUT',host=urllib.parse.urlsplit(url).hostname,attempt=1,request_bytes=len(body),native=True)
  try:status,answer_headers,answer=native('PUT',url,body,dict(headers,**{'User-Agent':t('Kodi iOS Drive upload')}),request_timeout(timeout,body))
  except ConnectionError as e:
   diagnostics.exception(log,'drive_http',e,elapsed_s=round(time.monotonic()-begun,3),retry=False,**fields);raise
  elapsed=round(time.monotonic()-begun,3);rate=(len(body)/1048576/elapsed) if elapsed>0 else 0
  if status==308:
   log('Drive upload: %.1f MB piece in %.0f s (%.2f MB/s, system networking)'%(len(body)/1048576,elapsed,rate))
   diagnostics.event(log,'drive_http','piece',status=308,elapsed_s=elapsed,mb_s=round(rate,2),**fields)
  else:diagnostics.event(log,'drive_http','response',status=status,elapsed_s=elapsed,response_bytes=len(answer),**fields)
  return status,answer_headers,answer
 import upload_pace
 return upload_pace.paced(send)   # bursts and rests, so the router's queue stays empty (upload_pace.py)

class SignedOut(copy_errors.PermanentCopyError):
 """Google no longer accepts the saved Drive sign-in (the Google token endpoint's refresh answered 400/401: invalid_grant,
 e.g. a refresh token of an OAuth app in Testing status, which Google ends after 7 days). Only signing in again helps."""
class RefreshBusy(copy_errors.RetryableCopyError):
 """The Google token endpoint could not refresh right now (429, 5xx): wait before asking again."""
REFUSED={}          # refresh token -> when Google refused it: not sent again until the account has a new one
HOLD={'until':0.0}  # no refresh before this time (after a 429 / 5xx)
HOLD_S=120
TOKEN_LOCK=threading.RLock()
def refresh_error(status):
 """The error for a refresh that did not answer 200 (owner, build 192: a refused sign-in was asked again every 5 s
 by two threads until the Google token endpoint answered 429)."""
 if status in (400,401):return SignedOut(t('Google no longer accepts the saved Drive sign-in. Sign in to Google Drive again (Settings › Accounts).'))
 return RefreshBusy(t('Drive sign-in refresh: HTTP %s, trying again in a few minutes')%status)

def token_source(accounts,save_account,refresh,now=time.time):
 """Access token from the Google Drive add-on's first signed-in account, refreshed through the Google token endpoint.
 A refused refresh token is never sent again (signing in again saves a new one); after a busy answer every thread
 waits HOLD_S before the next refresh."""
 def token(force=False):
  # A 401 can reject a token before its recorded expiry. A rejected-token string avoids a second refresh when
  # another reader has already replaced it; existing callers still use token() and the expiry check.
  with TOKEN_LOCK:return access(force)
 def access(force):
  account=next(iter(accounts().values()),None)
  if not account:raise SignedOut('Sign in to Google Drive in Kodi first (Settings › Accounts).')
  tokens=account['access_tokens']
  rejected=force is True or (isinstance(force,str) and force==tokens.get('access_token'))
  if rejected or now()>tokens.get('date',0)+tokens.get('expires_in',0)-600:
   old=tokens.get('refresh_token','')
   if old in REFUSED:raise refresh_error(400)
   if now()<HOLD['until']:raise RefreshBusy('Drive sign-in refresh: waiting %d s after the Google token endpoint was busy'%(HOLD['until']-now()))
   try:fresh=refresh(old)
   except SignedOut:REFUSED[old]=now();raise
   except RefreshBusy:HOLD['until']=now()+HOLD_S;raise
   fresh['date']=now()
   tokens.update(fresh);account['access_tokens']=tokens;save_account(account)
  return tokens['access_token']
 return token
