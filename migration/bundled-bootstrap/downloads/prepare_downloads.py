"""Step 3 of kept downloads: one indexed MP4, at source resolution, in the SAME Drive file.

The service scans app-managed Movies/TV Shows at startup and after uploads. Work is serialized with
the uploader/scanner, paused during playback, and checkpointed. Source bytes stay on Drive until a
validated result is uploaded in place. Native r16 streams both input and output; no media working files. No permanent AirPlay variant, source-ID switch or extra folder.
"""
import contextlib,ctypes,hashlib,json,os,re,shutil,threading,time,urllib.error,urllib.parse,urllib.request
import web_name
from pathlib import Path
import app_state,driveupload,drivelibrary,library_scan,phone_space,fast_open
from file_lock import replace as atomic_replace
from reimagined_words import say, t

# Build 192 (owner: a converted Interstellar "takes forever" to open): v2 = KodiAirPlay r32's layout (interleaved, ~64 MB
# fragments: Kodi opens it in seconds). v1 movies still play and AirPlay as before; they are re-packed in the background
# after everything else (repack_due), a straight copy into the new layout.
PROFILE='source-resolution-mp4-v2'
OLD_PROFILES=('source-resolution-mp4-v1',)
PROPERTY='kodiAirPlayProfile'
CHECKSUM_PROPERTY='kodiAirPlayMD5'
FILE='airplay-preparation.json'
RESERVE=256*1024*1024
REPACK_LANES=2   # F2: extra lanes for known re-packages beside the main lane (3 at once, the roadmap's 2-3)
# Owner (build 157): "we need to ensure storage is never an issue". Preparation never takes the phone below this, and
# a video starts only when its whole working set (the Drive file plus the prepared copy) fits above it.
KEEP_FREE=5*1024**3

def folder_bytes(path):
 try:return sum(f.stat().st_size for f in Path(path).rglob('*') if f.is_file())
 except OSError:return 0

def work_bytes(item,probe=None):
 """Phone space the prepared copy needs (the native step's own estimate, from its probe). Picture copied: about the
 Drive file's size plus the audio it converts (twice: a working track, then the MP4). Picture re-encoded (a codec MP4
 or AirPlay cannot take as it is): the new picture at about 7 Mbit/s per 1080p, also twice. Without a probe yet:
 about the file's size."""
 size=int(item.get('size') or 0)
 if not probe:return size+RESERVE
 audio=int(probe.get('audio_work_bytes',0))
 if probe.get('copy_video',True):return size+2*audio+16*1024*1024+RESERVE
 video=int(probe.get('duration',0)*max(1.5e6,7e6*probe.get('width',1920)*probe.get('height',1080)/(1920*1080))/8)
 return size+2*(video+audio)+RESERVE

def space_needed(item,streaming=False,probe=None):
 """Phone space one video takes while it is prepared, plus what always stays free for the owner (KEEP_FREE). Without
 streaming (KodiAirPlay before r14) the Drive file is downloaded first as well. The same figure decides whether a video
 starts and what Library status says it needs (owner, build 160: the page said 14 GB while the step itself wanted more)."""
 return (0 if streaming else int(item.get('size') or 0))+work_bytes(item,probe)+KEEP_FREE

def eta_text(seconds):
 """'about 5 min left', 'about 3 h 10 min left' ('' when unknown)."""
 if not seconds or seconds<0 or seconds>14*24*3600:return ''
 m=int(seconds//60)
 if m<1:return 'less than a minute left'
 return 'about %d min left'%m if m<60 else 'about %d h%s left'%(m//60,' %d min'%(m%60) if m%60 else '')

def video_text(probe):
 """'AV1 10-bit HDR → HEVC (re-encoded)' / 'HEVC 10-bit, copied as it is' from the native probe."""
 if not probe:return ''
 codec=str(probe.get('codec') or '').upper().replace('H264','H.264')
 depth=int(probe.get('bit_depth') or 0)
 what=' '.join(x for x in (codec,'%d-bit'%depth if depth>8 else '','HDR' if probe.get('hdr') else '') if x)
 if probe.get('copy_video',True):return (what+', copied as it is').strip(', ')
 return '%s → HEVC (re-encoded)'%what if probe.get('hdr') else '%s → H.264 (re-encoded)'%what

def speed_text(read,rate):
 """'1.2 GB read · 8.4 MB/s' ('' before anything was read)."""
 if not read:return ''
 size='%.1f GB'%(read/1024**3) if read>=1024**3 else '%d MB'%(read//1024**2)
 return '%s read · %.1f MB/s'%(size,rate/1024**2) if rate else '%s read'%size

def live_line(current):
 """' · 12% · 1.2 GB read · 8.4 MB/s · about 3 h left': the percentage only once it moved off 0, what was read, how
 fast, and the time left once it can be told."""
 parts=[]
 if not current.get('indeterminate') and current.get('progress',0)>=1:parts.append('%d%%'%current.get('progress',0))
 if current.get('detail'):parts.append(current['detail'])
 if current.get('eta'):parts.append(current['eta'])
 return ''.join(' · '+x for x in parts)

def space_reason(probe):
 """Why a video needs more than its own size, in everyday words, or ''."""
 if not probe or probe.get('copy_video',True):return ''
 codec=str(probe.get('codec') or '').upper().replace('HEVC','HEVC').replace('H264','H.264')
 depth=int(probe.get('bit_depth') or 0)
 what=' '.join(x for x in (codec,'%d-bit'%depth if depth>8 else '') if x)
 return 'its picture%s cannot go into MP4 as it is, so it is re-encoded'%(' (%s)'%what if what else '')

WRITE=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_char_p,ctypes.POINTER(ctypes.c_ubyte),ctypes.c_int,ctypes.c_void_p)
CALLBACK=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_double,ctypes.c_double,ctypes.c_void_p)

# ISSUE-231: the smallest picture that is really each quality (width or height, so 4:3 1440x1080 and scope 1920x800 count).
MIN_PICTURE={'720p':(1200,700),'1080p':(1700,1000),'1440p':(2300,1350),'4k':(3400,2000)}
def below_wanted(probe,quality):
 """Whether a probed picture is clearly lower than the quality the owner chose."""
 need=MIN_PICTURE.get(str(quality or '').lower())
 if not need or not isinstance(probe,dict):return False
 try:w,h=int(probe.get('width') or 0),int(probe.get('height') or 0)
 except (TypeError,ValueError):return False
 return w>0 and h>0 and w<need[0] and h<need[1]
CAPABILITIES='preparation-capabilities.json'
def save_capabilities(profile,**flags):
 """What the converter can do (the service knows; the Library pages run in another interpreter and read this file)."""
 try:drivelibrary.save_json(str(location(profile).parent/CAPABILITIES),{k:bool(v) for k,v in flags.items()})
 except OSError:pass
def capabilities(profile):
 data=drivelibrary.load_json(str(location(profile).parent/CAPABILITIES),{})
 return data if isinstance(data,dict) else {}
KEPT_TRACKS='tracks MP4 cannot preserve'
def cannot_prepare(problem,supported=None):
 """ISSUE-226 / P6: why a video can't be prepared, when trying again can't change it: a DVD picture subtitle or a second
 video track an MP4 can't keep, until the converter keeps them. '' when a retry is worth it."""
 if KEPT_TRACKS in str(problem or '') and not (supported or {}).get('dvd_subs'):
  return "it has DVD picture subtitles or a second video track an MP4 can't keep"
 return ''
def preparation_problems(state):
 """ISSUE-226 / P4: videos on Drive that could not be made ready for Kodi and AirPlay: [{'id','name','error','blocked','size'}].
 blocked: kept as they are (a track an MP4 can't keep, HDR it can't copy); not blocked: stopped, tried again by itself. A
 video the owner kept, one that is done, and one whose faster start failed (it plays; repack_failed) are not problems."""
 out=[]
 for job in ((state or {}).get('jobs') or {}).values():
  if job.get('repack_failed') or job.get('kept') or job.get('status') in ('done','superseded'):continue
  if not (job.get('blocked') or job.get('status')=='failed'):continue
  source=job.get('source') or {}
  out.append({'id':str(source.get('id') or ''),'name':str(source.get('name') or ''),'error':str(job.get('error') or ''),
              'blocked':bool(job.get('blocked')),'size':int(source.get('size') or 0)})
 return sorted(out,key=lambda p:line_key(p['name']))
def problem_need(state,hidden=()):
 """The Library status 'Needs you' entry (board E3): how many videos can't be made ready. None when there are none.
 hidden: Drive ids the owner chose not to see again (Download problems › Don't Show Again)."""
 n=sum(1 for p in preparation_problems(state) if p['blocked'] and str(p['id']) not in hidden)
 if not n:return None
 return {'key':'prep_problems','title':t('%d can\'t be made ready')%n if n>1 else t('1 can\'t be made ready'),
         'text':t('They play in Kodi; they just aren\'t made ready for AirPlay. Review them to try again, keep them as they are or find another version.'),
         'button':t('Review'),'action':'RunScript(service.kodi.ios.bootstrap,copy_problems,prepare)'}
def forget(profile,item_ids=(),folder_id=''):
 """ISSUE-233 (owner: "deleting stuff seems to bug out if it's mid conversion"): videos deleted from the Library leave the
 preparation queue at once; a conversion of one of them stops. folder_id: every queued video in that Drive folder (a
 show removed as a whole)."""
 ids={str(i) for i in item_ids if i}
 if folder_id:
  for job in (load(profile).get('jobs') or {}).values():
   source=job.get('source') or {}
   if str(folder_id) in [str(x) for x in source.get('parents') or ()] or str(folder_id)==str(source.get('folderId') or ''):
    ids.add(str(source.get('id') or ''))
 for item_id in sorted(i for i in ids if i):request(profile,'forget',item_id)
 return len(ids)
def location(profile):return Path(profile)/'addon_data/service.kodi.ios.bootstrap'/FILE
def load(profile):return drivelibrary.load_json(str(location(profile)),{'jobs':{},'sessions':{},'last_scan':0})
def save(profile,state):drivelibrary.save_json(str(location(profile)),state)
def cellular_now(queue):
    """True on mobile data (queue.link() for tests, else cache_tune.link_kind())."""
    try:
        link=getattr(queue,'link',None)
        if link is None:
            import cache_tune;link=cache_tune.link_kind
        return link()=='cellular'
    except Exception:
        return False

def ready(item):
 props=item.get('appProperties') or {}
 return bool(item.get('md5Checksum')) and props.get(PROPERTY) in (PROFILE,)+OLD_PROFILES and props.get(CHECKSUM_PROPERTY)==item['md5Checksum'].lower()
def streamable_video(probe):
 """Actual native codec inspection, never a filename guess. The TV bridge handles container/audio on demand."""
 if not isinstance(probe,dict) or probe.get('copy_video') is not True:return False
 codec=str(probe.get('codec','')).lower()
 try:return codec in ('h264','hevc') and int(probe.get('width') or 0)>0 and int(probe.get('height') or 0)>0
 except (TypeError,ValueError):return False

def playback_ready(profile,item):
 if ready(item):return True
 job=(load(profile).get('jobs') or {}).get(key(item)) or {}
 return bool(job.get('stream_only') and streamable_video(job.get('probe'))
             and job.get('source') and identity(job['source'])==identity(item))

def repack_due(item):
 """Prepared in an older layout: plays, but Kodi opens it slowly; it is re-packed when nothing else waits."""
 return ready(item) and (item.get('appProperties') or {}).get(PROPERTY)!=PROFILE
class SourceGone(RuntimeError):
 """ISSUE-233: the video was deleted (Drive's Trash) or no longer exists: its preparation is dropped, not retried."""
def metadata(drive,item_id):
 status,headers,body=drive.call('GET',driveupload.API+'/'+urllib.parse.quote(str(item_id),safe='')+'?fields=id,name,size,md5Checksum,version,mimeType,appProperties,trashed,parents')
 if status==404:raise SourceGone('Drive video was removed')
 if status!=200:raise RuntimeError('Drive file check: HTTP %d'%status)
 item=json.loads(body)
 if item.get('trashed'):raise SourceGone('Drive video was moved to the Trash')
 if not item.get('id') or not item.get('md5Checksum') or int(item.get('size') or 0)<=0:
  raise RuntimeError('Drive video is unavailable or incomplete')
 item['_etag']=headers.get('ETag') or headers.get('etag') or ''
 return item
def fetch_metadata(drive,ids,keep_going=lambda:True,workers=8):
 """{id: metadata() or the exception} for many Drive files, `workers` requests at a time (ISSUE-208)."""
 import concurrent.futures
 out={}
 if not ids:return out
 def one(item_id):
  if not keep_going():return driveupload.Stop(t('Preparation scan paused'))
  try:return metadata(drive,item_id)
  except Exception as error:return error
 with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,min(workers,len(ids)))) as pool:
  for item_id,got in zip(ids,pool.map(one,ids)):out[item_id]=got
 return out
SIDECAR=re.compile(r'^prepared\.mp4\.sub(\d+)\.([a-z]{1,8})(\.forced)?\.sup$')
def sidecar_names(video_name,files):
 """[(local file, Drive name)] for the .sup files KodiAirPlay r15 wrote beside a prepared MP4: named after the video,
 as Kodi looks for external subtitles ('Interstellar (2014).eng.sup', '.eng.forced.sup'; a second English track
 '.eng.2.sup'), in track order."""
 base=os.path.splitext(video_name)[0];out=[];seen={}
 for path in sorted(files,key=lambda f:int(SIDECAR.match(Path(f).name).group(1)) if SIDECAR.match(Path(f).name) else 0):
  m=SIDECAR.match(Path(path).name)
  if not m:continue
  tag=m.group(2)+(m.group(3) or '');seen[tag]=seen.get(tag,0)+1
  out.append((path,'%s.%s%s.sup'%(base,tag,'' if seen[tag]==1 else '.%d'%seen[tag])))
 return out

def save_sidecars(drive,item,folder,sessions,commit,keep_going):
 """Upload the .sup files beside the video on Drive (once: a file of that name and size already there is kept).
 Returns their Drive ids. Runs before the video is replaced, so a failure leaves the original untouched."""
 parents=item.get('parents') or metadata(drive,item['id']).get('parents') or []
 if not parents:raise RuntimeError('Google Drive did not say which folder the video is in')
 ids=[]
 for path,name in sidecar_names(item['name'],[str(f) for f in Path(folder).glob('prepared.mp4.sub*.sup')]):
  size=os.path.getsize(path)
  q="name='%s' and '%s' in parents and trashed=false"%(name.replace("\\","\\\\").replace("'","\\'"),parents[0])
  status,_,body=drive.call('GET',driveupload.API+'?fields=files(id,size)&q='+urllib.parse.quote(q))
  found=[f for f in (json.loads(body).get('files') or []) if int(f.get('size') or 0)==size] if status==200 else []
  if found:ids.append(found[0]['id']);continue
  ids.append(drive.upload(path,parents[0],sessions,commit,keep_going,name=name).get('id',''))
 return ids

def same_content(a,b):
 """ISSUE-248: the same video bytes (Drive id, checksum, size), whatever its name or folder (a rename changes 'version')."""
 return identity(a)[:3]==identity(b)[:3]

def identity(item):return (str(item['id']),str(item.get('md5Checksum','')).lower(),int(item.get('size') or 0),str(item.get('version') or ''))
def key(item):return hashlib.sha256(('|'.join(map(str,identity(item)[:3]))).encode()).hexdigest()[:32]

class ResumeFailed(RuntimeError):
 """r30: the saved mark does not fit this video or framework any more: start the movie again."""

class Native:
 def __init__(self,lib):
  if not hasattr(lib,'kodi_airplay_prepare') or not hasattr(lib,'kodi_airplay_probe'):
   raise RuntimeError('Install the build with download preparation support')
  self.lib=lib;self.keep_going=lambda:True
  self.hdr=hasattr(lib,'kodi_airplay_prepare_hdr') and lib.kodi_airplay_prepare_hdr()==1
  self.outputs=hasattr(lib,'kodi_airplay_prepare_to') and hasattr(lib,'kodi_airplay_verify')
  if not self.outputs:raise RuntimeError('Install the build with storage-free preparation support')
  lib.kodi_airplay_prepare_to.argtypes=[ctypes.c_char_p,WRITE,ctypes.c_void_p,CALLBACK,ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int]
  lib.kodi_airplay_prepare_to.restype=ctypes.c_int
  lib.kodi_airplay_verify.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int]
  lib.kodi_airplay_verify.restype=ctypes.c_int
  # r14: probe/prepare read an http://127.0.0.1 source, so a Drive file is streamed, never downloaded first.
  self.streams=bool(hasattr(lib,'kodi_airplay_prepare_streams') and lib.kodi_airplay_prepare_streams()==1)
  if hasattr(lib,'kodi_airplay_probe_ex'):
   lib.kodi_airplay_probe_ex.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int,CALLBACK,ctypes.c_void_p]
   lib.kodi_airplay_probe_ex.restype=ctypes.c_int
  lib.kodi_airplay_probe.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_probe.restype=ctypes.c_int
  lib.kodi_airplay_prepare.argtypes=[ctypes.c_char_p,ctypes.c_char_p,CALLBACK,ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int]
  lib.kodi_airplay_prepare.restype=ctypes.c_int
  # r15: Blu-ray picture subtitles (PGS) are kept in .sup files beside the prepared MP4 instead of the file being
  # refused (owner, build 160: Interstellar); the queue saves them next to the video on Drive before replacing it.
  # r25 (owner, build 178): only "our audio, and the original if different" goes into the prepared file.
  self.tells_background=hasattr(lib,'kodi_airplay_prepare_background')
  if self.tells_background:
   lib.kodi_airplay_prepare_background.argtypes=[ctypes.c_int];lib.kodi_airplay_prepare_background.restype=None
  self.filters_subtitles=hasattr(lib,'kodi_airplay_prepare_subtitle_languages')
  if self.filters_subtitles:
   lib.kodi_airplay_prepare_subtitle_languages.argtypes=[ctypes.c_char_p];lib.kodi_airplay_prepare_subtitle_languages.restype=None
  self.filters_audio=hasattr(lib,'kodi_airplay_prepare_audio_languages')
  if self.filters_audio:
   lib.kodi_airplay_prepare_audio_languages.argtypes=[ctypes.c_char_p];lib.kodi_airplay_prepare_audio_languages.restype=None
  # r30: marks (places a conversion can carry on from) and carrying on from one after Kodi was closed.
  self.resumes=hasattr(lib,'kodi_airplay_prepare_resume') and hasattr(lib,'kodi_airplay_prepare_marks')
  if self.resumes:
   lib.kodi_airplay_prepare_marks.argtypes=[ctypes.c_int];lib.kodi_airplay_prepare_marks.restype=None
   lib.kodi_airplay_prepare_resume.argtypes=[ctypes.c_char_p,ctypes.c_char_p,WRITE,ctypes.c_void_p,CALLBACK,ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int]
   lib.kodi_airplay_prepare_resume.restype=ctypes.c_int
   lib.kodi_airplay_prepare_marks(1)
  # r48 (DEC-039/DEC-040): AI upscaled copies, what the phone can do, and the phone's battery/thermal state.
  self.upscales=all(hasattr(lib,name) for name in ('kodi_airplay_prepare_upscale','kodi_airplay_upscale_support','kodi_airplay_upscale_model'))
  if self.upscales:
   lib.kodi_airplay_prepare_upscale.argtypes=[ctypes.c_int]*4;lib.kodi_airplay_prepare_upscale.restype=None
   lib.kodi_airplay_upscale_support.argtypes=[ctypes.c_int]*5+[ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_upscale_support.restype=ctypes.c_int
   lib.kodi_airplay_upscale_model.argtypes=[ctypes.c_int]*6;lib.kodi_airplay_upscale_model.restype=ctypes.c_int
  self.reads_device=hasattr(lib,'kodi_device_state')
  if self.reads_device:
   lib.kodi_device_state.argtypes=[ctypes.c_char_p,ctypes.c_int];lib.kodi_device_state.restype=ctypes.c_int
  self.audio_languages=self.subtitle_languages=''
  self.keeps_image_subs=hasattr(lib,'kodi_airplay_prepare_keep_image_subs')
  if self.keeps_image_subs:
   lib.kodi_airplay_prepare_keep_image_subs.argtypes=[ctypes.c_int];lib.kodi_airplay_prepare_keep_image_subs.restype=None
   lib.kodi_airplay_prepare_keep_image_subs(1)
  # ISSUE-226 / P2: a KodiAirPlay after r53 that keeps DVD picture subtitles in the MP4 exports this; until then it is False.
  self.keeps_dvd_subs=hasattr(lib,'kodi_airplay_prepare_keep_dvd_subs')
  if self.keeps_dvd_subs:
   lib.kodi_airplay_prepare_keep_dvd_subs.argtypes=[ctypes.c_int];lib.kodi_airplay_prepare_keep_dvd_subs.restype=None
   lib.kodi_airplay_prepare_keep_dvd_subs(1)
 def set_subtitle_languages(self,codes):
  """Keep subtitles in these language tags (and untagged ones); '' keeps every subtitle (owner, build 180)."""
  self.subtitle_languages=str(codes or '')
  if getattr(self,'filters_subtitles',False):self.lib.kodi_airplay_prepare_subtitle_languages(str(codes or '').encode())
 def set_audio_languages(self,codes):
  """Keep the first (original) audio track and these language tags ('' keeps every track)."""
  self.audio_languages=str(codes or '')
  if self.filters_audio:self.lib.kodi_airplay_prepare_audio_languages(str(codes or '').encode())
 def upscale_support(self,width,height,label,engine=0):
  """What this phone can do for a width x height picture in the `label` box (picture.SIZES), as a dict:
  engine 'ai-video' | 'ai-image' | 'ai-fast' | 'none', model 'ready' | 'downloading' | 'download-required' | 'none'."""
  if not getattr(self,'upscales',False):return {'engine':'none','model':'none','why':t('This build has no AI upscaler')}
  import picture
  bw,bh=picture.box(label);out=ctypes.create_string_buffer(2048)
  n=self.lib.kodi_airplay_upscale_support(int(width),int(height),bw,bh,int(engine),out,len(out))
  if n<0:raise RuntimeError('Upscale support answer did not fit')
  return json.loads(out.value.decode())
 def upscale_model(self,width,height,label,engine=0,start=False):
  """2 ready, 1 downloading, 0 download required, -1 no AI engine for this size (start=True starts the download)."""
  if not getattr(self,'upscales',False):return -1
  import picture
  bw,bh=picture.box(label)
  return int(self.lib.kodi_airplay_upscale_model(int(width),int(height),bw,bh,int(engine),int(bool(start))))
 def device_state(self):
  """{'battery': 0..1 or -1, 'charging': 1/0/-1, 'thermal': 'nominal'|'fair'|'serious'|'critical', 'low_power': 0/1}."""
  if not getattr(self,'reads_device',False):return {'battery':-1,'charging':-1,'thermal':'unknown','thermal_id':-1,'low_power':0}
  out=ctypes.create_string_buffer(256)
  if self.lib.kodi_device_state(out,len(out))<0:return {'battery':-1,'charging':-1,'thermal':'unknown','thermal_id':-1,'low_power':0}
  return json.loads(out.value.decode())
 def probe(self,path):
  out=ctypes.create_string_buffer(1024)
  if hasattr(self.lib,'kodi_airplay_probe_ex'):
   errors=[]
   def continuing(stage,n,t,ctx):
    try:return int(bool(self.keep_going()))
    except Exception as error:errors.append(error);return 0
   callback=CALLBACK(continuing)
   r=self.lib.kodi_airplay_probe_ex(os.fsencode(str(path)),out,len(out),callback,None)
   if errors:raise errors[0]
  else:r=self.lib.kodi_airplay_probe(os.fsencode(str(path)),out,len(out))
  if r==-2:raise driveupload.Stop('Inspection cancelled')
  if r==-3:raise RuntimeError('Drive video inspection timed out; will retry')
  if r<0:raise RuntimeError('Drive video could not be inspected; will retry')
  return json.loads(out.value.decode())
 def verify(self,source,output):
  error=ctypes.create_string_buffer(512)
  if self.lib.kodi_airplay_verify(os.fsencode(source),os.fsencode(output),error,len(error)):
   raise RuntimeError(error.value.decode('utf-8','replace') or 'Prepared Drive file validation failed')
 def convert_to(self,source,sink,keep_going,progress,paused=None,waiting=None,resume=None,upscale=None):
  """paused(): the conversion should wait where it is rather than stop (a video is playing); waiting() is called
  about once a second meanwhile. Owner (build 175): a storage-free conversion cannot resume, so every video played
  used to throw away hours of work."""
  error=ctypes.create_string_buffer(512);errors=[]
  def write(track,suffix,data,size,context):
   try:
    if errors:return 0
    if track==-1:   # r30: a mark
     if hasattr(sink,'mark_from'):sink.mark_from(ctypes.string_at(data,size).decode('utf-8','replace'))
     return 1
    sink.write(track,suffix.decode(),ctypes.string_at(data,size));return 1
   except Exception as ex:errors.append(ex);return 0
  pace=app_state.Pace()   # flat out on screen; under iOS's background CPU limit otherwise
  def update(stage,done,total,context):
   try:
    if errors:return 0
    if not keep_going():
     # Held here, in the converter's own thread: the units made so far and the Drive upload session stay as they are.
     while paused and paused() and not keep_going():
      if waiting:waiting()
      time.sleep(1)
     if not keep_going():return 0
    pace.tick()
    progress(stage,done,total);return 1
   except Exception as ex:errors.append(ex);return 0
  writer=WRITE(write);callback=CALLBACK(update)
  # r26 (build-178 log: a VideoToolbox unit hung when Kodi left the screen): the converter is told every 2 s whether
  # Kodi is on screen, from its own thread (the muxer's callbacks stop while it waits for a unit).
  done=threading.Event()
  def screen():
   last=None
   while not done.is_set():
    try:
     off=not app_state.foreground()
     if off!=last and self.tells_background:self.lib.kodi_airplay_prepare_background(int(off));last=off
    except Exception:pass
    done.wait(2)
  threading.Thread(target=screen,daemon=True).start()
  # r48: an upscaled copy keeps every audio and subtitle track of the prepared file it is made from (the language
  # choice already ran when that file was prepared); the converter takes the box for this one call only.
  if upscale:
   if not getattr(self,'upscales',False):done.set();raise RuntimeError('This build has no AI upscaler')
   if self.filters_audio:self.lib.kodi_airplay_prepare_audio_languages(b'')
   if getattr(self,'filters_subtitles',False):self.lib.kodi_airplay_prepare_subtitle_languages(b'')
   self.lib.kodi_airplay_prepare_upscale(*[int(v) for v in upscale])
  try:
   if resume:
    if not self.resumes:raise ResumeFailed('This framework cannot carry on a conversion')
    r=self.lib.kodi_airplay_prepare_resume(os.fsencode(source),resume.encode(),writer,None,callback,None,error,len(error))
   else:r=self.lib.kodi_airplay_prepare_to(os.fsencode(source),writer,None,callback,None,error,len(error))
  finally:
   done.set()
   if upscale:
    self.lib.kodi_airplay_prepare_upscale(0,0,0,0)   # never carried into the next ordinary preparation
    self.set_audio_languages(self.audio_languages);self.set_subtitle_languages(self.subtitle_languages)
  if errors:raise errors[0]
  if not keep_going() or r==-2:raise driveupload.Stop('Preparation paused')
  if r and resume and error.value.decode('utf-8','replace').startswith('Resume'):raise ResumeFailed(error.value.decode('utf-8','replace'))
  if r:raise RuntimeError(error.value.decode('utf-8','replace') or 'Preparation failed; original retained')
 def convert(self,source,output,keep_going,progress):
  error=ctypes.create_string_buffer(512);callback_error=[]
  # Owner (build 168): run as hard as other apps on screen; in the background stay under iOS's CPU limit (app_state).
  pace=app_state.Pace()
  def update(stage,done,total,context):
   try:
    if not keep_going():return 0
    pace.tick()
    progress(stage,done,total);return 1
   except Exception as error:callback_error.append(error);return 0
  callback=CALLBACK(update) # keep Python's callback alive until the synchronous native job exits
  r=self.lib.kodi_airplay_prepare(os.fsencode(str(source)),os.fsencode(str(output)),callback,None,error,len(error))
  if callback_error:raise callback_error[0]
  if r==-2:raise driveupload.Stop('Preparation paused')
  if r:raise RuntimeError(error.value.decode('utf-8','replace') or 'Preparation failed; existing file retained')

def download(drive,item,path,keep_going,progress,context=None,open_url=None):
 """Read once into one working file, resuming exact ranges. Never buffer a movie in RAM."""
 size=int(item['size']);offset=os.path.getsize(path) if os.path.isfile(path) else 0
 if offset>size:os.remove(path);offset=0
 if offset==size:return
 request=web_name.request(driveupload.API+'/'+urllib.parse.quote(item['id'],safe='')+'?alt=media',
  headers={'Authorization':'Bearer '+drive.token(),'Range':'bytes=%d-'%offset})
 if open_url is None:
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*args,**kwargs):return None
  opener=urllib.request.build_opener(NoRedirect,urllib.request.HTTPSHandler(context=context))
  open_url=lambda req:opener.open(req,timeout=30)
 with open_url(request) as response:
  status=response.status
  if offset and status==200:offset=0
  elif status not in (200,206):raise RuntimeError('Drive download: HTTP %d'%status)
  if status==206:
   expected='bytes %d-'%offset
   value=response.headers.get('Content-Range','')
   if not value.startswith(expected) or not value.endswith('/%d'%size):raise RuntimeError('Drive returned the wrong byte range')
  with open(path,'ab' if offset else 'wb') as output:
   while True:
    if not keep_going():raise driveupload.Stop('Preparation paused')
    chunk=response.read(1024*1024)
    if not chunk:break
    if offset+len(chunk)>size:raise RuntimeError('Drive download size changed')
    output.write(chunk);offset+=len(chunk);progress(offset,size)
 if offset!=size:raise RuntimeError('Drive download incomplete; will resume')

def replace(drive,source,path,sessions,commit,keep_going,progress):
 """Resumable files.update, never files.create. Commit to the original ID only after local validation.

Fresh version/checksum checks prevent overwriting a changed source; conditional headers are used
when Drive returns an ETag. A completed-but-unacknowledged upload is recovered by its content hash.
"""
 size=os.path.getsize(path);digest=driveupload.checksum(path,keep_going,pace=1)
 current=metadata(drive,source['id'])
 if int(current['size'])==size and current['md5Checksum'].lower()==digest:return current
 if identity(current)!=identity(source):raise RuntimeError('Drive source changed; preparation will rescan')
 slot=key(source);session=sessions.get(slot)
 if session and (session.get('size')!=size or session.get('md5')!=digest):session=None
 offset=0
 if session:
  status,headers,body=drive.call('PUT',session['url'],b'',{'Content-Range':'bytes */%d'%size})
  if status in (200,201):
   result=metadata(drive,source['id'])
   if int(result['size'])!=size or result['md5Checksum'].lower()!=digest:raise RuntimeError('Prepared Drive file checksum differs; working files kept')
   sessions.pop(slot,None);commit();return result
  if status==308:offset=driveupload._next_offset(headers)
  else:session=None
 if not session:
  name=os.path.splitext(source['name'])[0]+'.mp4'
  headers={'Content-Type':'application/json; charset=UTF-8','X-Upload-Content-Length':str(size),'X-Upload-Content-Type':'video/mp4'}
  if current.get('_etag'):headers['If-Match']=current['_etag']
  status,answer,_=drive.call('PATCH',driveupload.UPLOAD+'/'+urllib.parse.quote(source['id'],safe='')+'?uploadType=resumable&fields=id,size,md5Checksum',
   json.dumps({'name':name,'mimeType':'video/mp4'}).encode(),headers)
  url=answer.get('Location') or answer.get('location')
  if status!=200 or not url:raise RuntimeError('Prepared file upload start: HTTP %d'%status)
  session={'url':url,'size':size,'md5':digest};sessions[slot]=session;commit()
 with open(path,'rb') as stream:
  stream.seek(offset)
  while offset<size:
   if not keep_going():raise driveupload.Stop('Preparation upload paused')
   data=stream.read(min(driveupload.CHUNK,size-offset));end=offset+len(data)
   headers={'Content-Range':'bytes %d-%d/%d'%(offset,end-1,size)}
   if end==size:
    fresh=metadata(drive,source['id'])
    if identity(fresh)!=identity(source):raise RuntimeError('Drive source changed during preparation; not replaced')
    if fresh.get('_etag'):headers['If-Match']=fresh['_etag']
   status,answer,_=drive.call('PUT',session['url'],data,headers)
   if status in (200,201):
    result=metadata(drive,source['id'])
    if int(result['size'])!=size or result['md5Checksum'].lower()!=digest:raise RuntimeError('Prepared Drive file checksum differs; working files kept')
    sessions.pop(slot,None);commit();progress(size,size);return result
   if status!=308:raise RuntimeError('Prepared file upload: HTTP %d'%status)
   next_offset=driveupload._next_offset(answer)
   if next_offset<offset or next_offset>end:raise RuntimeError('Drive upload offset is invalid')
   if next_offset==offset:raise RuntimeError('Drive upload made no progress; will retry')
   offset=next_offset;stream.seek(offset);progress(offset,size)
 raise RuntimeError('Drive did not confirm the prepared upload')

def current_owner():
 try:
  import drive_target
  return drive_target.saved()
 except Exception:return ''

def mine(job):
 """A record of the downloads account now chosen. Another account's records are left as they are (owner, 2026-11-30: switching accounts and back made all 120 videos "working": the other account's scan had dropped them).
 A record carries the account whose scan listed it; an untagged (older) one belongs to the account that held the downloads before the choice first moved (drive_target.legacy), and to everyone while that is not known."""
 try:
  import drive_target
  tag=str(job.get('who') or '');now=current_owner()
  if tag:return tag==now
  old=drive_target.legacy()
  return not old or old==now
 except Exception:return True

REQUESTS='preparation-requests.json'
MOVES=('up','down')
def request(profile,action,item_id):
 """Queue an owner request for the service (next, retry, keep, prepare, up, down); applied at its next pass."""
 path=location(profile).parent/REQUESTS;path.parent.mkdir(parents=True,exist_ok=True)
 try:pending=json.loads(path.read_text())
 except (OSError,ValueError):pending=[]
 # Up / down taps in the Queue are each kept, in order (three taps on ▲ move it three places); any other choice
 # replaces the earlier choice for that video.
 if action not in MOVES:pending=[r for r in pending if r.get('id')!=str(item_id) or r.get('action') in MOVES]
 pending.append({'action':action,'id':str(item_id)})
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(pending));atomic_replace(tmp,path)
 if action=='now':resume_requested(profile,pending)

def pending_requests(profile):
 """What the owner asked for on Library status that the service has not applied yet."""
 try:pending=json.loads((location(profile).parent/REQUESTS).read_text())
 except (OSError,ValueError):return []
 return pending if isinstance(pending,list) else []

WAKES=('retry','now','next','prepare')
def wakes_work(profile):
 """ISSUE-227: an owner's Repair / Try Again / Start now / Prepare next is waiting to be applied. AI Upscale copies (optional,
 minutes long) stop for it instead of making Repair wait behind them (owner log 0b5ecceb: Repair taps applied 1-2 min late)."""
 return any(r.get('action') in WAKES for r in pending_requests(profile))

def resume_requested(profile,requests=None,state=None):
 """An explicit valid Start now resumes conversion; queued work alone never overrides the owner's Pause."""
 requests=pending_requests(profile) if requests is None else requests
 state=load(profile) if state is None else state
 eligible={str(j['source']['id']) for j in (state.get('jobs') or {}).values()
           if j.get('status') not in ('done','superseded') and not j.get('blocked')}
 if not any(r.get('action')=='now' and str(r.get('id')) in eligible for r in requests):return False
 import transfer_control
 transfer_control.set_paused(profile,'conv',False)
 return True

FORGIVEN=('blocked','kept_told','repack_failed','verify_failed','verify_told','image_subs_retried','dvd_subs_retried','hdr_retried')
def forgive(job):
 """ISSUE-226 / P1 (owner log a1729c16: Repair and Repair All did nothing for Naruto): an owner's Try Again or Start now
 clears what kept a video out of the queue ('blocked' skips every queue filter) and the one-time tries and notices, so it
 is tried again and says what happened. Whether the converter can do it now is the converter's answer, not a flag's."""
 for name in FORGIVEN:job.pop(name,None)

def apply_to(state,requests,now):
 """Apply owner requests to a queue state (the service for real; the page on a copy, so a tap shows at once).
 next: prepare it first once it can run; retry: try a paused one now; keep / prepare: keep it as it is, or put it
 back in the queue; up / down: move it one place in the line (queue_order)."""
 jobs={job['source']['id']:job for job in (state.get('jobs') or {}).values()}
 for request in requests:
  job=jobs.get(str(request.get('id')));action=request.get('action')
  if action=='account_changed':
   # Another Google account now holds the downloads (drive_target.switch): the videos listed so far belong to the old one. The list is emptied here and the next scan lists the new account.
   state['library']=dict(items=[],checked=0);state['last_scan']=0
   continue
  if not job:continue
  if action=='next':job['priority']=now
  # Owner (build 178): "start conversion now ... will override any current conversions": first in line, and
  # interrupts() stops the running one for it.
  elif action=='now':job['priority']=now+10**9;job.update(retry_after=0);job.pop('kept',None);forgive(job)
  elif action=='retry':job.update(retry_after=0,attempts=0);job.pop('error',None);job['status']='waiting';forgive(job)
  elif action=='keep':job['kept']=True
  elif action=='forget':job['status']='superseded';job['forgotten']=now;job.pop('priority',None)   # ISSUE-233: deleted
  elif action=='replace':job.update(kept=True,replacing=now)   # build 186: a version without conversion is on its way
  elif action=='prepare':job.pop('kept',None)
  elif action in MOVES:
   # Queue › ▲ ▼: swap with its neighbour in the line, then number the whole line (top = just under now, so a Prepare
   # next of the same moment still comes first) so the order stays as shown. Never a reason to stop the running
   # conversion (interrupts() ignores these).
   line=queue_order(state,now);ident=str(request.get('id'))
   if ident not in line:continue
   i=line.index(ident);j=i-1 if action=='up' else i+1
   if not 0<=j<len(line):continue
   line[i],line[j]=line[j],line[i]
   for rank,other in enumerate(line):jobs[other]['priority']=now-1-rank
 return state

SLOW=re.compile(r'(?i)(\bav1\b|\bvp9\b|\bxvid\b|\bdivx\b|\bmpeg-?2\b|\bvc-?1\b|\bwmv\d?\b|\bhi10p?\b)')
def slow(job):
 """Whether a video needs its picture re-encoded (long, e.g. AV1), from its probe or, before one, its name."""
 probe=job.get('probe') or {}
 if 'copy_video' in probe:return not probe['copy_video']
 return bool(SLOW.search(str((job.get('source') or {}).get('name',''))))

EPISODE_ONLY=re.compile(r'(?i)(?:\bepisode\s*|\bep\.?\s*|\bE|\s[-–]\s*)(\d{1,4})\b')
def line_key(name):
 """Owner (build 319, Library status: "it should start with one and then onward not 006"): within the same priority
 the line goes show by show, season by season, episode by episode (the job key is a hash, so it used to look random).
 'Naruto - Episode 006', 'Naruto E004', 'Naruto - 002' and 'Naruto.S01E06' all sort as Naruto, then by number."""
 found=drivelibrary.parse(name);title=found['title'];season=int(found['season'] or 0);episode=int(found['episode'] or 0)
 if not episode:
  base=re.sub(r'\[[^\]]*\]','',re.sub(r'[._]+',' ',str(name)))
  m=EPISODE_ONLY.search(base)
  if m:
   episode=int(m.group(1));title=base[:m.start()]
   s=re.search(r'(?i)\bS(?:eason)?\s*(\d{1,2})\b',title)
   if s:season=int(s.group(1));title=title[:s.start()]
 # An episode number with no season ('Episode 006') counts as season 1, so it sorts among S01Exx.
 return (drivelibrary.show_key(re.sub(r'[\s\-–(]+$','',title).strip()) if title else '',season or (1 if episode else 0),episode,str(name).lower())

WATCH_NEXT=[lambda name:False]   # set by the service (watch_next.cached)
def watch_next(job):
 try:return bool(WATCH_NEXT[0]((job.get('source') or {}).get('name','')))
 except Exception:return False
HEAVY=6*1024**3   # a file this big (a 4K film) is made after the others, so the ready count moves (owner, 2026-11-30)
def heavy(job):
 try:return int((job.get('source') or {}).get('size') or 0)>=HEAVY
 except (TypeError,ValueError):return False
def order_key(slot,job):
 """The order videos are prepared in: the owner's choices first (Start now, Prepare next, ▲ ▼), then videos that
 only need repacking before ones that need re-encoding (owner, build 181: "quick movies first", so one AV1 film
 never holds the others up for an hour), then the order they came in."""
 # Build 188 (owner, build-187 log: Interstellar was converted and uploaded overnight, its last check on Drive timed out,
 # and the check then waited behind the next movie's hours of conversion): a movie that only needs checking goes first.
 checked_only=bool((job.get('cloud_output') or {}).get('0'))
 # F4 (PR #24): after the owner's own choices, what they will watch next (the started episode and the next ones in
 # Continue Watching, watch_next.py) goes before everything else.
 return (-job.get('priority',0),0 if watch_next(job) else 1,1 if heavy(job) else 0,1 if job.get('repack') else 0,0 if checked_only else 1,1 if slow(job) else 0,
         line_key((job.get('source') or {}).get('name','')),slot)

def queue_order(state,now=None):
 """The ids of the videos waiting in line, in the order they will be prepared (Library status › Waiting, the Queue)."""
 clock=(lambda:now) if now is not None else time.time
 return [r['id'] for r in library_view(state,now=clock)['rows']['waiting'] if r['state']=='waiting']

def entry(item,state):
 return {'id':str(item.get('id','')),'name':item.get('name',''),'folder':item.get('folderName',''),'size':int(item.get('size') or 0),'state':state}

def quality_text(name,size=0):
 """'2160p HDR · 14.2 GB' from a release name and size."""
 q=drivelibrary.quality(name);parts=['%dp'%q if q else '']
 if re.search(r'(?i)\b(hdr10\+?|hdr|dv|dovi|dolby[ ._-]?vision)\b',str(name)):parts[0]=(parts[0]+' HDR').strip()
 if size:parts.append('%.1f GB'%(size/1024**3))
 return ' · '.join(p for p in parts if p)

AV1_NAME=re.compile(r'(?i)(?<![a-z0-9])av1(?![a-z0-9])')
def needs_reencode(job,name=''):
 """Whether this video's picture must be re-encoded on the phone (AV1 and the like: an hour or more), from its probe,
 or from its name before it was probed. Library status then offers "Find a version without converting"."""
 probe=(job or {}).get('probe') or {}
 if 'copy_video' in probe:return not probe.get('copy_video',True)
 return bool(AV1_NAME.search(str(name or '')))

def library_view(state,downloads=(),uploads=(),free=None,working=0,now=time.time,pc_ready=False):
 """Settings › Library › Library status: counts, phone space and the rows of each section, in plain words. pc_ready: the PC's own Library status page passes True, because converting is
 off on the PC and a waiting video plays as it is."""
 library=state.get('library') or {};jobs={j['source']['id']:j for j in (state.get('jobs') or {}).values()}
 slots={j['source']['id']:slot for slot,j in (state.get('jobs') or {}).items()}
 prepared={j['prepared_id']:j for j in (state.get('jobs') or {}).values() if j.get('prepared_id')}
 current=state.get('current') or {};rows={'preparing':[],'downloading':[],'waiting':[],'ready':[],'kept':[]}
 title=lambda name:drivelibrary.display_title(name)
 for d in downloads:
  rows['downloading'].append({'id':'dl:'+str(d.get('id','')),'title':d.get('title',''),'state':'downloading','pct':int(d.get('progress') or 0),
   'sent':d.get('sent',0),'total':d.get('total',0),'rate':d.get('rate',0),'eta_s':d.get('eta_s',0),
   'sub':t('Downloading · %s')%' · '.join(x for x in (str(d.get('line','')).replace('  ',' '),str(d.get('speed','')).replace('  ',' ')) if x)})
 for u in uploads:
  # Owner (build 170): "no way for me to see download or upload speed anywhere".
  rows['downloading'].append({'id':'up','title':u.get('title',''),'state':'uploading','pct':int(u.get('progress') or 0),
   'sub':t('Uploading to Google Drive · %s')%(u.get('short') or '%d%%'%int(u.get('progress') or 0)),
   'sent':u.get('sent',0),'total':u.get('total',0),'rate':u.get('rate',0),'eta':u.get('eta',''),'folder':u.get('folder',''),
   'eta_s':(float(u.get('total') or 0)-float(u.get('sent') or 0))/float(u['rate']) if u.get('rate') else 0,
   'stage':u.get('stage','')})
 order=[]
 for e in library.get('items') or []:
  job=jobs.get(e['id']);base={'id':e['id'],'title':title(e['name']),'name':e['name'],'folder':e['folder'],'size':e['size'],
                               'reencode':needs_reencode(job,e['name'])}
  if e['state']=='ready':
   # Build 181: a prepared movie is a new Drive file; its job is found by the id it was given.
   job=job or prepared.get(e['id'])
   done=job if job and (job.get('status')=='done' or job.get('repack')) else {}
   rows['ready'].append(dict(base,state='ready',sub=quality_text(e['name'],e['size']),probe=done.get('probe'),
    completed=done.get('completed'),started_at=done.get('started_at'),stream_only=bool(e.get('stream_only') or done.get('stream_only'))));continue
  if job and (job.get('blocked') or job.get('kept')):
   why=job.get('error') or 'Kept as it is'
   rows['kept'].append(dict(base,state='kept',owner=bool(job.get('kept')) and not job.get('blocked'),
    sub=(t('Being replaced · a version without conversion is downloading') if job.get('replacing') else
        t('Kept as it is · %s')%(t('you chose to keep it') if job.get('kept') and not job.get('blocked') else say(plain(why))))));continue
  if job and current.get('running') and current.get('title') in (e['name'],title(e['name'])):
   rows['preparing'].append(dict(base,state='preparing',pct=int(current.get('progress',0)),indeterminate=bool(current.get('indeterminate')),
    step=str(current.get('stage','Preparing')).replace('Step 3 of 3 · ',''),speed=current.get('detail',''),eta=current.get('eta',''),
    video=video_text((job or {}).get('probe')),sub=str(current.get('stage','Preparing')).replace('Step 3 of 3 · ','')+live_line(current),
    # Build 177 movie sheet: film done, pace, expected size, time left in seconds, the probe for "Picture".
    film_done=current.get('film_done'),film_total=current.get('film_total'),pace=current.get('pace'),out_total=current.get('out_total'),
    eta_s=current.get('eta_s'),probe=(job or {}).get('probe'),up_rate=current.get('up_rate')));continue
  if e['state']=='unreadable':rows['waiting'].append(dict(base,state='problem',warn=True,sub=t('Google Drive could not describe it; checking again next time')));continue
  if job and job.get('status')=='failed':
   wait=max(0,int((job.get('retry_after',0)-now())//60))
   rows['waiting'].append(dict(base,state='problem',warn=True,reason=plain(job.get('error')),sub=t('Will try again%s · %s')%(t(' in %d min')%wait if wait else t(' soon'),say(plain(job.get('error'))))));continue
  if job and job.get('space'):
   rows['waiting'].append(dict(base,state='space',warn=True,needs=job['space'],why=space_reason(job.get('probe')),
    sub=t('Needs %.0f GB free · %.0f GB free now')%(job['space']/1024**3,(free or 0)/1024**3)));continue
  if pc_ready:
   # Owner 2026-12-19 ("a few have been sitting on prepare, not automatically prepared"): converting is off on the PC by design (it would rewrite files on Drive), so nothing here would ever
   # be prepared. Kodi on the PC plays the file as it is: it is Ready. Failed, kept and no-space rows above still say what is wrong.
   rows['ready'].append(dict(base,state='ready',sub=quality_text(e['name'],e['size']),probe=None,completed=None,started_at=None,stream_only=False));continue
  order.append(dict(base,state='waiting',priority=(job or {}).get('priority',0),slow=slow(job or {'source':{'name':e['name']}})))
 # The order prepare_cloud picks in: highest priority first, then by job key (not the order Drive listed them).
 order.sort(key=lambda r:(-r['priority'],1 if r['slow'] else 0,line_key(r['name']),slots.get(r['id'],'')))
 for n,r in enumerate(order,1):r['sub']='%s · %s'%(t('Next') if n==1 else t('%s in line')%ordinal(n),quality_text(r['name'],r['size']))
 rows['waiting']=order+rows['waiting']
 todo=len(rows['preparing'])+len(rows['waiting']);total=len(rows['ready'])+todo+len(rows['kept'])
 checked=library.get('checked')
 minutes=int(max(0,now()-checked)//60) if checked else None
 return {'rows':rows,'ready':len(rows['ready']),'todo':todo,'downloading':len(rows['downloading']),'kept':len(rows['kept']),'total':total,
         'pct':int(round(100*len(rows['ready'])/total)) if total else 0,
         'checked':t('not checked yet') if minutes is None else (t('checked just now') if minutes<1 else t('checked %d min ago')%minutes),
         'free':free,'working':working}

REASONS=(('tracks MP4 cannot preserve','DVD picture subtitles or a second video track cannot go into MP4'),
         ('without changing HDR','its HDR picture cannot be kept'),
         ('HTTP','Google Drive did not answer'),('connection','the connection dropped'),
         ('Free phone space','not enough phone space'),('checksum','Google Drive returned a different copy'),
         ('validation','the prepared copy did not pass its checks'))
def plain(reason):
 """A known preparation problem in everyday words; anything else as it is, first clause only."""
 text=str(reason or '')
 for marker,words in REASONS:
  if marker.lower() in text.lower():return words
 return text.split(';')[0].strip() or 'a problem'

def ordinal(n):return '%d%s'%(n,'th' if 10<=n%100<=20 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th'))

# ISO 639-1 → the 639-2 tags films use (both forms are matched; B and T codes where they differ).
LANGUAGE_TAGS={'en':'eng','es':'spa','fr':'fre,fra','de':'ger,deu','it':'ita','pt':'por','nl':'dut,nld','sv':'swe','da':'dan',
 'no':'nor,nob,nno','fi':'fin','pl':'pol','cs':'cze,ces','ru':'rus','uk':'ukr','tr':'tur','el':'gre,ell','he':'heb','ar':'ara',
 'hi':'hin','ja':'jpn','ko':'kor','zh':'chi,zho','th':'tha','vi':'vie','id':'ind','ms':'may,msa','hu':'hun','ro':'rum,ron'}
LANGUAGE_NAMES={'english':'en','spanish':'es','french':'fr','german':'de','italian':'it','portuguese':'pt','dutch':'nl',
 'swedish':'sv','danish':'da','norwegian':'no','finnish':'fi','polish':'pl','czech':'cs','russian':'ru','ukrainian':'uk',
 'turkish':'tr','greek':'el','hebrew':'he','arabic':'ar','hindi':'hi','japanese':'ja','korean':'ko','chinese':'zh',
 'thai':'th','vietnamese':'vi','indonesian':'id','malay':'ms','hungarian':'hu','romanian':'ro'}

def audio_languages(audio_setting,ui_language):
 """'en,eng' for the audio the owner wants kept (Kodi's audio language, or Kodi's own language when that is
 'original' / 'default'); the native rule always keeps the original (first) track too. '' when unknown."""
 value=str(audio_setting or '').strip().lower()
 code=LANGUAGE_NAMES.get(value) or (value if value in LANGUAGE_TAGS else '')
 if not code:
  ui=str(ui_language or '').lower().replace('resource.language.','')
  code=ui.split('_')[0].split('-')[0] if ui else ''
 if code not in LANGUAGE_TAGS:return ''
 return ','.join([code]+LANGUAGE_TAGS[code].split(','))

RESCAN='airplay-preparation-rescan'
@contextlib.contextmanager
def check_request(profile):
 marker=location(profile).parent/RESCAN;marker.parent.mkdir(parents=True,exist_ok=True)
 from file_lock import exclusive
 with exclusive(str(marker)+'.lock'):
  yield marker

INSPECT_VERSION=1   # ISSUE-247: raise it when the checks change, so every video is read once more by the next Refresh

def settled(job,item):
 """ISSUE-247: this video's last check was good and still describes the same Drive file, by the current checks."""
 return bool(job.get('probe') and not job.get('inspection_error') and job.get('probe_for')==list(identity(item))
             and job.get('probe_version')==INSPECT_VERSION and not job.get('audit') and not job.get('repack')
             and not job.get('blocked') and not job.get('kept'))

def reread_reason(job,item,full=False):
 """ISSUE-301 (owner, build 466: "the scan was a little slow", 49 videos read one by one in 7 min 40 s): why Refresh opens
 this video again, for the log. Only settled videos (ISSUE-247) are skipped."""
 if full:return t('Check Every Video')
 if not job.get('probe'):return 'never checked'
 if job.get('inspection_error'):return 'last check failed'
 if job.get('probe_for')!=list(identity(item)):return 'changed on Drive'
 if job.get('probe_version')!=INSPECT_VERSION:return 'checks updated'
 for name in ('audit','repack','blocked','kept'):
  if job.get(name):return name
 return 'not ready'

def request_check(profile,inspect=False):
 """Ask the service to check Google Drive › Kodi Downloads now (Settings › Library › Check library for conversion).
 inspect=True: open the videos that are new, changed or not ready (ISSUE-247); inspect='full': every video."""
 # Automatic listing requests must not downgrade a pending explicit file inspection.
 with check_request(profile) as marker:
  if inspect:
   try:before=json.loads(marker.read_text()) if marker.exists() else {}
   except (ValueError,OSError):before={}
   full='full' if inspect=='full' or (isinstance(before,dict) and before.get('inspect')=='full') else True
   marker.write_text(json.dumps({'inspect':full,'time':time.time()}))
  elif not marker.exists():marker.write_text(str(time.time()))
def check_requested(profile):return (location(profile).parent/RESCAN).exists()

def running_id(state):
 """The Drive id of the video being converted now, or ''."""
 current=state.get('current') or {}
 if not current.get('running'):return ''
 for job in (state.get('jobs') or {}).values():
  name=(job.get('source') or {}).get('name','')
  if current.get('title') in (name,drivelibrary.display_title(name)):return str(job['source'].get('id',''))
 return ''

def interrupts(profile):
 """Whether the running conversion must stop now. Only the owner's own choice does: Start converting now on another
 video, or Keep as it is on the one running (a storage-free conversion cannot resume, so stopping it throws its work
 away). Prepare next waits for it (build 178: the owner asked for a separate "start now"). A library check (a
 finished AllDebrid copy, the refresh button) waits too (build-170 log: Inception went back to 0%)."""
 asked=pending_requests(profile)
 if not asked:return False
 running=running_id(load(profile))
 return any((r.get('action')=='now' and str(r.get('id'))!=running) or (r.get('action') in ('keep','replace') and (not running or str(r.get('id'))==running))
            for r in asked) or any(r.get('action')=='forget' and str(r.get('id'))==running for r in asked)   # ISSUE-233: deleted mid-conversion

def summary(state,now=time.time):
 """Plain-words status for Settings › Library › Check library for conversion."""
 library=state.get('library') or {};jobs=list((state.get('jobs') or {}).values())
 waiting=[j for j in jobs if j.get('status') not in ('done','superseded','failed') and not j.get('blocked')]
 paused=[j for j in jobs if j.get('status')=='failed' and not j.get('blocked')]
 blocked=[j for j in jobs if j.get('blocked')]
 lines=[]
 if library:
  lines.append(t('Google Drive › Kodi Downloads has %s.')%((t('%d video') if library.get('videos',0)==1 else t('%d videos'))%library.get('videos',0)))
  lines.append(t('%d ready for Kodi and AirPlay.')%library.get('ready',0))
 else:lines.append(t('The library has not been checked yet.'))
 current=state.get('current') or {}
 now_line=t(' Preparing now: %s, %d%%.')%(drivelibrary.display_title(current.get('title','')),current.get('progress',0)) if current.get('running') and current.get('title') else ''
 lines.append(t('%d waiting to be prepared.%s')%(len(waiting),now_line))
 if paused:
  reasons=sorted({j.get('error','Will try again') for j in paused})
  lines.append(t('%d paused, will try again: %s')%(len(paused),'; '.join(map(say,reasons))[:200]))
 spaced=[j for j in waiting if j.get('space')]
 if spaced:lines.append(t('%d of the waiting videos need more phone space (up to %.0f GB free); they start when there is room.')%(
  len(spaced),max(j['space'] for j in spaced)/1024**3))
 if blocked:lines.append(t('%d cannot be prepared without losing quality; kept as they are.')%len(blocked))
 if library.get('unreadable'):lines.append(t('%d could not be read from Drive this time.')%library['unreadable'])
 if library.get('checked'):
  minutes=int(max(0,now()-library['checked'])//60)
  lines.append(t('Last checked %s.')%(t('just now') if minutes<1 else (t('%d minute ago') if minutes==1 else t('%d minutes ago'))%minutes))
 return '\n'.join(lines)

def waiting_work(profile):
 """True when a conversion waits: a job in the queue, or a choice on Library status not applied yet."""
 try:return wakes_work(profile) or any(job.get('status')=='waiting' for job in load(profile).get('jobs',{}).values())
 except Exception:return False
class Queue:
 def __init__(self,profile,drive,native,download_file=download,notify=lambda *args:None,clock=time.time,stream=None,log=lambda message:None):
  self.log=log;self.runtime=None
  self.profile=Path(profile);self.drive=drive;self.native=native;self.download=download_file;self.notify=notify;self.clock=clock
  # drive_stream.DriveStream when the framework can read a loopback source: no downloaded copy of the Drive file.
  self.stream=stream if stream is not None and getattr(native,'streams',False) else None
  self.state=load(profile);self.state.setdefault('jobs',{});self.state.setdefault('sessions',{})
  self.work=location(profile).parent/'preparing-videos';self.work.mkdir(parents=True,exist_ok=True)
  # Build 191 (owner: "If i press refresh in the library status it doesnt do anything"): a library check asked for while
  # a movie converts runs beside it (service.py), so the state is shared between two threads: lock is held while the
  # job list changes and while it is saved; scanning holds one check at a time.
  self.lock=threading.RLock();self.scanning=threading.Lock();self.busy=False
  self.layout_probe=fast_open.inspect
 def commit(self):
  with self.lock:
   for tries in range(5):
    try:save(self.profile,self.state);return
    except RuntimeError:   # the converting thread changed a job while it was being written: write it again
     if tries==4:raise
     time.sleep(0.05)
 def inspect_source(self,item,keep_going=lambda:True):
  self.native.keep_going=keep_going
  source=self.stream.url(item['id'])
  probe=dict(self.native.probe(source))
  if streamable_video(probe):probe.update(self.layout_probe(source,int(item['size']),keep_going))
  # v1's fragment index predates interleaved, larger fragments. An index alone does
  # not upgrade that known old layout; progressive front-moov originals need no rewrite.
  if repack_due(item) and probe.get('layout_reason')=='fragment_index':
   probe.update(fast_open=False,layout_reason='older_prepared_layout')
  elif streamable_video(probe) and probe.get('fast_open') is not False and ready(item):
   # Captions with no length (build 639 log 9f7b4ab2): made again once, when the converter can give cues a length (caption_repair.py).
   try:
    import caption_repair
    if caption_repair.due(source,key(item),self.state.setdefault('captions',{})):
     probe.update(fast_open=False,layout_reason=caption_repair.REASON)
     self.log('preparation: subtitle cues with no length; the copy is made again with the converter that gives them one')
   except Exception:pass
  if not keep_going():raise driveupload.Stop('Library check paused')
  if identity(metadata(self.drive,item['id']))!=identity(item):raise RuntimeError('Drive source changed during inspection')
  return probe
 def skip_compatible(self,slot,job,item,probe):
  """Keep the original and stop only app-owned, uncommitted preparation for compatible video."""
  if not streamable_video(probe) or job.get('status')=='committing' or job.get('promoted') or job.get('kept'):return False
  if not job.get('source') or identity(job['source'])!=identity(item):return False
  # A compatible picture is playable now, but may still need an indexed MP4 container.
  # Keep checkpoints/backoff intact when the same faster-open task is already queued.
  if probe.get('fast_open') is False:
   if not job.get('repack'):self.log('preparation: compatible picture; faster opening needed (%s)'%probe.get('layout_reason','missing layout'))
   job.update(repack=True,stream_only=True)
   job.pop('audit',None)
   if job.get('status')=='done':job.update(status='waiting',retry_after=0,attempts=0)
   self.commit();return False
  self.stage_cleanup(job)
  job.update(status='done',stream_only=True,probe=dict(probe),retry_after=0,attempts=0)
  for name in ('audit','repack','space','error','blocked','started_at','completed'):job.pop(name,None)
  import resume_store
  resume_store.clear(self.profile,slot)
  library=self.state.get('library') or {}
  for entry in library.get('items') or []:
   if entry.get('id')==item['id']:entry['state']='ready';entry['stream_only']=True
  if library.get('items'):library['ready']=sum(e.get('state')=='ready' for e in library['items'])
  self.commit()
  self.log('preparation: compatible video kept unchanged; container/audio handled during playback')
  return True

 def stage_cleanup(self,job):
  """Journal unused app-owned staging files before a job is removed or kept as its original.
  The journal survives library rescans; cloud preparation retries deletion independently of that job."""
  pending=self.state.setdefault('staging_cleanup',[])
  for output in (job.pop('cloud_output',None) or {}).values():
   if not output.get('moved') and output['id'] not in pending:pending.append(output['id'])
  job.pop('cloud_replace',None)
 def inspection_deferred(self):
  """Owner log (build 368): Refresh in Library status inspects every video one after another and the converter waits for
  it (17+ checks while the Naruto jobs waited). So a check that asks for inspection waits while a video is ready to be
  prepared: the jobs go first, the inspection runs when none is waiting (the request stays). Not on mobile data (the
  check skips inspection there by itself) and not for an owner's Start now, which interrupts anyway."""
  try:
   if not json.loads((location(self.profile).parent/'airplay-preparation-rescan').read_text()).get('inspect'):return False
  except (OSError,ValueError,AttributeError):return False
  if cellular_now(self):return False
  with self.lock:
   return any(job.get('status') not in ('done','superseded') and not job.get('blocked') and not job.get('kept')
              and job.get('retry_after',0)<=self.clock() for job in self.state['jobs'].values())
 def marker_time(self):
  """When the pending check request was made (0 when none), to list once per request."""
  try:return float(json.loads((location(self.profile).parent/RESCAN).read_text()).get('time') or 0)
  except (OSError,ValueError,AttributeError,TypeError):return 0.0
 def scan(self,keep_going=lambda:True,force=False,beside=False,listing_only=False):
  """beside: a check while a movie converts (build 191). Its progress goes to state['checking'], not the converting
  card, and the movie being converted (and its source file) is never dropped or replaced."""
  if not self.scanning.acquire(blocking=not beside):return
  try:self._scan(keep_going,force,beside,listing_only)
  except BaseException:
   # Build 193 (build-192 log, 12:57-13:09): a check that failed (Drive sign-in refused) left "Checking downloaded videos"
   # running, so every page showed a check in progress while nothing could run.
   if not beside:
    with self.lock:
     if (self.state.get('current') or {}).get('title')=='Movies and shows':self.state.pop('current',None)
    self.commit()
   raise
  finally:
   self.scanning.release()
   if beside:
    with self.lock:self.state.pop('checking',None)
    self.commit()
 def _scan(self,keep_going,force,beside,listing_only=False):
  requested=location(self.profile).parent/'airplay-preparation-rescan'
  if not force and not requested.exists() and self.clock()-self.state.get('last_scan',0)<300:return
  with check_request(self.profile):
   try:requested_text=requested.read_text()
   except OSError:requested_text=''
  try:request=json.loads(requested_text);inspection=bool(request.get('inspect'));asked_at=float(request.get('time') or 0);full=request.get('inspect')=='full'
  except (ValueError,AttributeError,TypeError):inspection=False;asked_at=0.0;full=False
  self.inspection_pending=False
  if inspection and not listing_only:
   try:
    import debrid_ready
    making=debrid_ready.active()
   except Exception:making=0
   # ISSUE-246 (owner log bfde8a13, build 384: "uploads seem sluggish" while three Rick and Morty episodes were made ready
   # as they copied, a Refresh re-read all 55 videos, probing through the same converter, 47 of them in 4 minutes): the file
   # inspection waits for those copies, like it waits for queued videos (ISSUE-230); the Drive listing still runs now.
   if making:listing_only=True
  if listing_only and inspection:
   # ISSUE-234 (owner: "library status doesn't really refresh, it's awful"): while videos wait to be prepared, a Refresh's
   # inspection waits for them (ISSUE-230) and nothing at all was listed, so the page sat on "Checking…". The Drive listing
   # (new, removed and changed videos) runs at once; the inspection keeps its request and runs when the queue is idle.
   inspection=False;self.inspection_pending=True
  try:
   import caption_repair
   with self.lock:
    freed=caption_repair.release(self.state)
   if freed:self.log('preparation: %d videos no longer wait to be made again for their subtitle cues (a subtitle is downloaded when one starts)'%freed);self.commit()
  except Exception:pass
  status={'title':'Movies and shows','stage':t('Checking downloaded videos'),'progress':0,'queued':0,'running':True,'updated':self.clock()}
  converting=running_id(self.state) if beside else ''
  with self.lock:self.state['checking' if beside else 'current']=status
  self.commit()
  listed_all=library_scan.remote_files(self.drive,keep_going,report=lambda found:self.log('library scan: '+'; '.join('%s: %d top folder%s found, %d walked, %d videos (items %s)'%(name,v['roots'],'' if v['roots']==1 else 's',v['folders'],v['videos'],', '.join('%s %d'%(k,n) for k,n in sorted(v.get('items',{}).items(),key=lambda kv:-kv[1])[:8]) or 'none') for name,v in found.items())),folder_report=lambda summary:self.log('library folder probe: '+json.dumps(summary,sort_keys=True)))
  previous_ids={str(x.get('id')) for x in (self.state.get('library') or {}).get('items',[]) if x.get('id')}
  listed_ids={str(x.get('id')) for x in listed_all if x.get('id')}
  found=self.unique(listed_all)
  self.log('library reconciliation: '+json.dumps({'listed':len(listed_all),'distinct_ids':len(listed_ids),
   'repeated_ids':len(listed_all)-len(listed_ids),'retained_after_media_selection':len(found),
   'new_ids':len(listed_ids-previous_ids),'missing_previous_ids':len(previous_ids-listed_ids),
   'listing_only':bool(listing_only),'inspection':bool(inspection)},sort_keys=True))
  seen=set();counts={'videos':len(found),'ready':0,'unreadable':0};entries=[]
  # ISSUE-208 (owner: "the refresh in the library status is super slow"): each video's details were one Drive request
  # after another (hundreds of round trips); they are asked eight at a time, in the listing's order.
  details=fetch_metadata(self.drive,[listed['id'] for listed in found],keep_going)
  for number,listed in enumerate(found):
   if not keep_going():raise driveupload.Stop('Preparation scan paused')
   try:
    got=details.get(listed['id'])
    if isinstance(got,BaseException) or got is None:raise got or RuntimeError('Drive file check: no answer')
    item=dict(got,folderName=listed.get('folderName',''))
   except Exception:
    # One file Drive cannot describe right now must not stop the whole library check (owner, build 156: no
    # movies were being converted). Its existing work, if any, is kept for the next check.
    counts['unreadable']+=1;entries.append(entry(listed,'unreadable'))
    seen.update(slot for slot,job in self.state['jobs'].items() if job['source']['id']==listed['id'])
    continue
   if self.runtime and not beside:self.runtime.phase(t('Checking video %d of %d')%(number+1,len(found)),True)
   status.update(stage=t('Checking video %d of %d')%(number+1,len(found)),progress=100*(number+1)/max(1,len(found)),updated=self.clock())
   if number%3==2 or number+1==len(found):self.commit()   # ISSUE-208: not every video; ISSUE-561: every third, so Library status counts up smoothly instead of in tens
   slot=key(item);seen.add(slot)
   recovering=[old for old,job in self.state['jobs'].items() if job['source']['id']==item['id'] and job.get('status')=='committing']
   if recovering:
    if inspection:self.inspection_pending=True
    seen.update(recovering);continue
   old=self.state['jobs'].get(slot)
   if inspection and (item['id']==converting or (old or {}).get('promoted')):self.inspection_pending=True
   if ready(item) and not inspection and not (old or {}).get('repack') and not (old or {}).get('audit'):
    counts['ready']+=1;entries.append(entry(item,'ready'))
    continue
   if item['id']!=converting:
    with self.lock:
     if old is None or old.get('status')=='superseded' or identity(old['source'])!=identity(item):
      if old:self.stage_cleanup(old)
      old=self.state['jobs'][slot]={'source':item,'status':'waiting','attempts':0,'retry_after':0}
    # Refresh reads actual track metadata before deciding to queue conversion. Never probe through the same
    # native instance beside an active conversion or abandon a promotion/owner-kept original.
    if inspection and not old.get('kept') and not old.get('promoted') and self.stream:
     if beside:self.inspection_pending=True
     elif cellular_now(self):
      # ISSUE-199 (owner log a0a4e492, build 350, on mobile data): each check of a finished video timed out, was marked
      # failed and tried again a minute later, 27 times in 30 minutes, spending the little bandwidth there was. The
      # check is optional: on cellular it waits for Wi-Fi.
      self.inspection_pending=True
      if not getattr(self,'told_cellular',False):
       self.told_cellular=True;self.log('preparation: compatibility checks wait for Wi-Fi (on mobile data)')
     elif not full and old.get('status')=='done' and settled(old,item):
      # ISSUE-247 (owner: "if it's already good to go then no need to re-read it; make a smarter refresh"): a video whose
      # last check was good and whose Drive file is exactly the same (id, checksum, size, version) is not opened again.
      # New, changed, waiting, failed and kept videos are; a full check (request_check(inspect='full')) still reads all.
      pass
     elif old.get('probe') and not old.get('inspection_error') and old.get('probe_for')==list(identity(item)) and asked_at and old.get('probe_at',0)>=asked_at:
      # Owner log (build 368): a Refresh that was stopped, deferred or restarted read the same videos again, 17+ in a row,
      # while 27 videos waited. The same Drive file (id, checksum, size, version) already inspected FOR THIS request keeps
      # its probe. A new Refresh still re-reads every file (the owner's rule, test_compatibility_filter).
      pass
     else:
      try:
       self.log('preparation: checking %s (%s)'%(drivelibrary.display_title(item['name']),reread_reason(old,item,full)))
       old['audit']=True;old.pop('probe',None)
       status.update(stage=t('Checking compatibility and faster opening · ')+drivelibrary.display_title(item['name']),updated=self.clock());self.commit()
       if self.runtime:self.runtime.phase('Checking compatibility',False,item['name'])
       probe=self.inspect_source(item,keep_going)
       old['probe']=probe;old['probe_for']=list(identity(item));old['probe_at']=time.time();old['probe_version']=INSPECT_VERSION
       old.pop('inspection_error',None);self.commit()
       if not streamable_video(probe):
        old.pop('stream_only',None);old.pop('repack',None)
        if old.get('status')=='done':old.update(status='waiting',retry_after=0,attempts=0)
      except driveupload.Stop:raise
      except Exception as error:
       import preparation_runtime,debrid_drive
       old['inspection_error']=preparation_runtime.problem(error)
       if debrid_drive.network_error(error):
        # ISSUE-199: network trouble is not the video's fault: waiting (not failed), 15 s up to 5 min apart.
        old['check_net_tries']=old.get('check_net_tries',0)+1
        old.update(status='waiting',retry_after=self.clock()+debrid_drive.net_wait(old['check_net_tries']))
       else:
        old.update(status='failed',retry_after=self.clock()+60)
       self.log('preparation: compatibility check will retry (%s)'%type(error).__name__)
      finally:self.stream.forget(item['id'])
   if old and item['id']!=converting and self.skip_compatible(slot,old,item,old.get('probe')):
    counts['ready']+=1;entries.append(dict(entry(item,'ready'),stream_only=True));continue
   playable=bool(old and old.get('repack') and streamable_video(old.get('probe')) and old.get('status')!='failed'
                 and not old.get('blocked') and not old.get('kept')) or (ready(item) and not (old or {}).get('audit') and not (old or {}).get('repack'))
   entries.append(dict(entry(item,'ready' if playable else 'todo'),stream_only=bool((old or {}).get('stream_only'))))
   if playable:counts['ready']+=1
   with self.lock:
    if item['id']==converting:continue   # the movie being converted keeps its job as it is
    if slot not in self.state['jobs'] or self.state['jobs'][slot].get('status')=='superseded' or identity(self.state['jobs'][slot]['source'])!=identity(item):
     self.state['jobs'][slot]={'source':item,'status':'waiting','attempts':0,'retry_after':0}
  # A source modified/replaced by another client no longer owns its old work/session.
  with self.lock:
   who=current_owner()
   if who:
    for slot in seen:   # records are tagged with the account whose scan listed them
     job=self.state['jobs'].get(slot)
     if job is not None and not job.get('who'):job['who']=who
   for slot,job in list(self.state['jobs'].items()):
    if slot not in seen and mine(job) and job.get('status')!='committing' and job['source'].get('id')!=converting:
     self.stage_cleanup(job);self.state['jobs'].pop(slot,None);self.state['sessions'].pop(slot,None)
     shutil.rmtree(self.work/slot,ignore_errors=True)
   self.state['library']=dict(counts,checked=self.clock(),items=entries)
   self.state['last_scan']=self.clock()
   if not beside:self.state.pop('current',None)
  self.commit()
  self.log('library scan result: '+json.dumps({'videos':counts['videos'],'ready':counts['ready'],
   'unreadable_metadata':counts['unreadable'],'inspection_pending':bool(self.inspection_pending)},sort_keys=True))
  if not self.inspection_pending:
   with check_request(self.profile):
    try:
     if requested.read_text()==requested_text:requested.unlink(missing_ok=True)
    except FileNotFoundError:pass
 def unique(self,found):
  """One copy per episode or movie (owner, build 152: 'Lanterns' and 'Lanterns (2026)' each held S1 E1, and both
  were queued; the owner then asked for the extra copy to be deleted). Keeps, in order: a copy already prepared, one
  being saved or with downloaded working files, the highest resolution, the largest. The others go to Drive's Trash
  once the kept copy is confirmed on Drive. Copies whose years disagree are never treated as one."""
  with self.lock:
   started={job['source']['id']:(2 if job.get('status')=='committing' else 1) for slot,job in self.state['jobs'].items()
            if job.get('status')=='committing' or (self.work/slot).exists()}
   converting=running_id(self.state)
  if converting:started[converting]=2   # build 191: a check beside a conversion never bins the file being converted
  groups={};out=[]
  for item in found:
   k=drivelibrary.media_key(item.get('name',''),item.get('folderName',''))
   if k is None:out.append(item)
   else:groups.setdefault(k,[]).append(item)
  for k,items in groups.items():
   years={drivelibrary.media_year(i.get('name',''),i.get('folderName','')) for i in items}-{''}
   if len(items)==1 or len(years)>1:out.extend(items);continue
   # Build 185 (Library status › "Find a version without converting"): a copy that needs no re-encoding wins over an
   # AV1 one (which goes to Drive's bin), unless the AV1 one is already prepared.
   rank=lambda item:(ready(item),not needs_reencode(None,item.get('name','')),started.get(item['id'],0),
                     drivelibrary.quality(item.get('name','')),int(item.get('size') or 0))
   items.sort(key=rank,reverse=True);keep=items[0];out.append(keep)
   removed=self.remove_copies(keep,items[1:],started)
   kept_back=[i for i in items[1:] if i not in removed]
   out.extend(kept_back)   # a copy that could not be removed safely is still handled as its own video
   if removed:
    where=lambda item:'“%s”'%item['folderName'] if item.get('folderName') else t('Drive')
    self.notify('drive',t('Duplicate removed from Google Drive'),t('%s: kept the copy in %s; moved the copy in %s to Drive’s Trash.')%(
     drivelibrary.display_title(keep.get('name','')),where(keep),', '.join(where(i) for i in removed)))
  return out
 def remove_copies(self,keep,others,started):
  """Trash `others` after confirming `keep` is a complete, untrashed Drive file; never a copy being saved."""
  try:metadata(self.drive,keep['id'])
  except Exception:return []
  removed=[]
  for item in others:
   if started.get(item['id'])==2:continue
   try:
    current=metadata(self.drive,item['id'])
    if (current.get('md5Checksum','').lower(),int(current['size']))!=(str(item.get('md5Checksum','')).lower(),int(item.get('size') or 0)):continue
    drivelibrary.trash(self.drive,item['id']);removed.append(item)
   except Exception:continue
   for slot,job in list(self.state['jobs'].items()):
    if job['source']['id']==item['id']:self.stage_cleanup(job);self.state['jobs'].pop(slot,None);self.state['sessions'].pop(slot,None);shutil.rmtree(self.work/slot,ignore_errors=True)
   try:drivelibrary.trash_if_empty(self.drive,item.get('folderId'),item.get('folderName',''))
   except Exception:pass
  if removed:driveupload.invalidate_library(str(location(self.profile).parent))
  return removed
 def note_space(self,waiting,free):
  """One notification when more videos start waiting for phone space; none while the list stays the same."""
  ids=sorted(job['source']['id'] for slot,job in waiting)
  before=self.state.get('space_waiting') or []
  self.state['space_waiting']=ids
  if not ids or set(ids)<=set(before):return
  biggest=max(job['space'] for slot,job in waiting)
  gb=lambda n:'%.0f GB'%(n/1024**3)
  self.notify('info',t('Waiting for phone space'),'%d video%s will be prepared when there is room: the largest needs %s free, %s is free now. Kodi always leaves %s free for you.'%(
   len(ids),'' if len(ids)==1 else 's',gb(biggest),gb(free),gb(KEEP_FREE)))
 def apply_requests(self):
  """What the owner asked for on Settings › Library › Library status (a separate file: the page never writes the
  queue's own state); see apply_to."""
  path=location(self.profile).parent/REQUESTS
  if not path.exists():return False
  requests=pending_requests(self.profile)
  resume_requested(self.profile,requests,self.state)
  path.unlink(missing_ok=True)
  apply_to(self.state,requests,self.clock())
  for job in self.state['jobs'].values():
   if job.get('kept'):self.stage_cleanup(job)
  self.commit();return True
 def tidy(self):
  """Phone space (owner, build 159: "Kodi is eating 10 GB"): working files stay only for a video that will carry on
  where it was: waiting with a half-made copy, paused for playback, or saving to Drive. A video that failed (its next
  try starts again: a streamed preparation cannot resume), is kept as it is, done, or no longer in the library gives
  its space back now, not at its next try."""
  freed=0
  try:folders=[d for d in self.work.iterdir() if d.is_dir()]
  except OSError:return 0
  for folder in folders:
   job=self.state['jobs'].get(folder.name)
   if job and job.get('status') in ('waiting','paused','committing') and not job.get('kept') and not job.get('blocked'):continue
   freed+=folder_bytes(folder);shutil.rmtree(folder,ignore_errors=True)
  return freed
 def retry_image_subtitles(self):
  """Videos kept as they are only for their picture subtitles get one new try with a KodiAirPlay that saves them
  beside the MP4 (r15). A DVD picture subtitle or a second video track still keeps a video as it is."""
  if not getattr(self.native,'keeps_image_subs',False):return 0
  n=0
  for job in self.state['jobs'].values():
   if job.get('blocked') and 'tracks MP4 cannot preserve' in str(job.get('error','')) and not job.get('image_subs_retried'):
    job.update(blocked=False,status='waiting',attempts=0,retry_after=0,image_subs_retried=True);job.pop('error',None);n+=1
  if n:self.commit()
  return n
 def retry_dvd_subtitles(self):
  """ISSUE-226 / P5: with a KodiAirPlay that keeps DVD picture subtitles inside the MP4 (r54, kodi_airplay_prepare_keep_dvd_subs),
  videos kept as they are for tracks MP4 cannot preserve get one new try by themselves (Naruto Shippuuden S1 E9-E16), like
  retry_image_subtitles. A second video track or a subtitle it still can't keep stops them again, once."""
  if not getattr(self.native,'keeps_dvd_subs',False):return 0
  n=0
  for job in self.state['jobs'].values():
   if job.get('blocked') and 'tracks MP4 cannot preserve' in str(job.get('error','')) and not job.get('dvd_subs_retried'):
    job.update(blocked=False,status='waiting',attempts=0,retry_after=0,dvd_subs_retried=True,kept_told=False);job.pop('error',None);n+=1
  if n:self.commit()
  return n
 def read_speed(self,now):
  """(bytes read from Drive so far, bytes per second over the last ~10 s) for the job running now."""
  try:read=int((self.stream.stats() if self.stream else {}).get('read_bytes') or 0)
  except Exception:read=0
  marks=getattr(self,'_speed',None)
  if not marks or read<marks[-1][1]:marks=self._speed=[(now,read)]
  marks.append((now,read));marks[:]=[m for m in marks if now-m[0]<=10] or [(now,read)]
  span=marks[-1][0]-marks[0][0]
  return read,((marks[-1][1]-marks[0][1])/span if span>=1 else 0.0)
 def process_lane(self,lane,keep_going=lambda:True):
  """F2 (PR #24): one known re-package in an extra lane beside the main one (prepare_cloud.known_repack). False when
  there is none to take."""
  if not getattr(self.native,'outputs',False) or not self.stream:return False
  import prepare_cloud
  return prepare_cloud.process_one(self,keep_going,lane)
 def process_one(self,keep_going=lambda:True):
  self.apply_requests();self.tidy();self.retry_image_subtitles();self.retry_dvd_subtitles()
  if getattr(self.native,'hdr',False):
   for job in self.state['jobs'].values():
    if job.get('blocked') and 'without changing HDR' in job.get('error','') and not job.get('hdr_retried'):
     job.update(blocked=False,status='waiting',retry_after=0,attempts=0,hdr_retried=True);job.pop('error',None)
   self.commit()
  if getattr(self.native,'outputs',False):
   if not self.stream:raise RuntimeError('Drive streaming is required; no phone-file fallback')
   import prepare_cloud
   return prepare_cloud.process_one(self,keep_going)
  candidates=[(slot,job) for slot,job in self.state['jobs'].items() if job.get('status') not in ('done','superseded') and not job.get('blocked') and not job.get('kept') and job.get('retry_after',0)<=self.clock()]
  if not candidates:return False
  working=[slot for slot,job in self.state['jobs'].items() if (self.work/slot).exists() and job.get('status')!='done']
  # Finish a half-downloaded video before starting another (phone space), but only while it can actually run: one
  # stuck in a retry wait must not hold the whole queue (owner, build 156). Every job checks free space itself.
  resumable=[pair for pair in candidates if pair[0] in working]
  free=phone_space.free(self.work)
  def fits(pair):
   slot,job=pair;return free+folder_bytes(self.work/slot)>=space_needed(job['source'],bool(self.stream),job.get('probe'))
  if resumable and not any(fits(pair) for pair in resumable):
   # A half-prepared video that cannot finish gives its space back instead of keeping gigabytes on the phone.
   for slot,job in resumable:
    shutil.rmtree(self.work/slot,ignore_errors=True);job['status']='waiting';job.pop('retry_after',None)
   free=phone_space.free(self.work);resumable=[]
  if resumable:candidates=resumable
  # Only videos that fit start; the others wait (smallest first once space frees up) without failing or notifying.
  waiting=[pair for pair in candidates if not fits(pair)]
  for slot,job in waiting:job['space']=space_needed(job['source'],bool(self.stream),job.get('probe'))
  for slot,job in candidates:
   if (slot,job) not in waiting:job.pop('space',None)
  self.note_space(waiting,free)
  # A half-prepared video finishes first, then what the owner asked to prepare next (latest request first).
  candidates=sorted([pair for pair in candidates if fits(pair)],key=lambda pair:(0 if pair in resumable else 1,-pair[1].get('priority',0)))
  if not candidates:self.commit();return False
  # Always resume the one downloaded working source before allocating space for another movie.
  candidates.sort(key=lambda pair:0 if (self.work/pair[0]).exists() else 1)
  slot,job=candidates[0];folder=self.work/slot;folder.mkdir(exist_ok=True)
  if self.stream:self.stream.wide=False
  source=folder/'source';output=folder/'prepared.mp4';item=job['source'];last=[0]
  def progress(stage,value):
   if not keep_going():raise driveupload.Stop('Preparation paused during playback')
   now=self.clock()
   if now-last[0]<0.5 and value<100:return
   last[0]=now
   # Owner (build 168): "add how fast its moving too": what has been read from Drive and how fast, so the card is
   # never a bare 0%.
   speed=self.read_speed(now)
   self.state['current']={'title':item['name'],'stage':stage,'progress':max(0,min(100,value)),
                         'queued':len(candidates),'running':True,'updated':now,
                         'read':speed[0],'rate':speed[1],'detail':speed_text(*speed)};self.commit()
  try:
   if not keep_going():raise driveupload.Stop('Preparation paused')
   current=metadata(self.drive,item['id'])
   if ready(current) and not job.get('repack') and not job.get('audit'):job['status']='done';self.commit();shutil.rmtree(folder);return True
   # A completed upload can survive a process exit before tagging/cleanup. Recover it from the local output.
   already_uploaded=False
   if output.is_file():
    digest=driveupload.checksum(str(output),keep_going,pace=1)
    already_uploaded=int(current['size'])==output.stat().st_size and current['md5Checksum'].lower()==digest
   if not already_uploaded:
    if identity(current)!=identity(item):raise RuntimeError('Drive source changed; preparation will rescan')
    if self.stream:
     # Streamed from Drive as the converter reads it: nothing downloaded, no copy of the source on the phone.
     # A Drive change meanwhile is caught by replace()'s fresh version/checksum check, and the output is validated.
     source.unlink(missing_ok=True)   # a copy left by an older build gives its space back
     source=self.stream.url(item['id'])
     progress('Step 3 of 3 · Reading from Google Drive',2)
    else:
     if not source.is_file() or source.stat().st_size!=int(item['size']):
      required=max(0,int(item['size'])-(source.stat().st_size if source.exists() else 0))+RESERVE
      if phone_space.free(folder)<required:raise RuntimeError('Free phone space is needed for temporary preparation')
      progress('Step 3 of 3 · Reading the downloaded video',0)
      self.download(self.drive,item,str(source),keep_going,lambda n,total:progress('Step 3 of 3 · Reading the downloaded video',20*n/total))
     if driveupload.checksum(str(source),keep_going,pace=1)!=item['md5Checksum'].lower():
      source.unlink();raise RuntimeError('Source checksum differs; will read it again')
    before=self.native.probe(str(source))
    # F3: a re-package (picture copied) reads Drive with more blocks in flight; a real conversion keeps the usual few.
    if self.stream:self.stream.wide=bool(before.get('copy_video'))
    # Kept with the job: the queue and Library status then use the same estimate as this step (work_bytes).
    job['probe']={k:before.get(k) for k in ('copy_video','audio_work_bytes','duration','width','height','codec','bit_depth','pgs_subtitles')}
    if self.skip_compatible(slot,job,item,before):
     self.state.pop('current',None);self.commit();shutil.rmtree(folder,ignore_errors=True);return True
    # Never trade the selected 4K/HDR source for the live converter's 1080p fallback.
    if not output.is_file():
     needed=work_bytes(item,before)
     used=sum(p.stat().st_size for p in folder.glob('prepared.mp4.track*') if p.is_file())
     if phone_space.free(folder)<max(RESERVE,needed-used)+KEEP_FREE:raise RuntimeError('Free phone space is needed to finish this video; existing Drive file is unchanged')
     progress('Step 3 of 3 · Preparing at source resolution',20)
     self.native.convert(str(source),str(output),keep_going,
      lambda stage,n,t:progress('Step 3 of 3 · '+('Preparing video','Preparing audio','Packaging MP4','Verifying video')[stage],(20,35,50,74)[stage]+(15,15,24,1)[stage]*(n/t if t else 0)))
    after=self.native.probe(str(output))
    if not after.get('ready') or (before['width'],before['height'],before['hdr'])!=(after['width'],after['height'],after['hdr']):
     output.unlink(missing_ok=True);raise RuntimeError('Prepared video did not preserve resolution/HDR; original retained')
    if abs(before.get('duration',0)-after.get('duration',0))>2:raise RuntimeError('Prepared duration differs; original retained')
    progress('Step 3 of 3 · Saving the prepared file to Drive',75)
    if list(folder.glob('prepared.mp4.sub*.sup')):
     job['sidecars']=save_sidecars(self.drive,current,folder,self.state['sessions'],self.commit,keep_going)
    job['status']='committing';self.commit()
    current=replace(self.drive,item,str(output),self.state['sessions'],self.commit,keep_going,
                    lambda n,t:progress('Step 3 of 3 · Saving the prepared file to Drive',75+24*n/t))
   # Mark only after a fresh checksum check; app properties changing alone never imply video conversion.
   digest=driveupload.checksum(str(output),keep_going,pace=1)
   if not driveupload.confirmed(self.drive,item['id'],output.stat().st_size,digest):raise RuntimeError('Prepared Drive file could not be verified; working files kept')
   props=dict(current.get('appProperties') or {});props.update({PROPERTY:PROFILE,CHECKSUM_PROPERTY:digest})
   status,_,_=self.drive.call('PATCH',driveupload.API+'/'+urllib.parse.quote(item['id'],safe=''),json.dumps({'appProperties':props}).encode(),{'Content-Type':'application/json'})
   if status!=200:raise RuntimeError('Preparation verification marker: HTTP %d'%status)
   job['status']='done';job['completed']=self.clock();self.commit()
   driveupload.invalidate_library(str(location(self.profile).parent));shutil.rmtree(folder)
   self.notify('info',t('Ready for Kodi and AirPlay'),drivelibrary.display_title(item['name']));return True
  except driveupload.Stop:
   if job.get('status')!='committing':job['status']='paused'
   job['retry_after']=0;return False
  except Exception as error:
   if job.get('status')!='committing':job['status']='failed'
   job['attempts']=job.get('attempts',0)+1;job['retry_after']=self.clock()+min(3600,60*2**min(job['attempts']-1,6))
   # HTTP exceptions can embed signed URLs: publish only known application errors, never transport text.
   text=str(error) if type(error) is RuntimeError else t('Preparation paused (%s)')%type(error).__name__
   if 'http://' in text or 'https://' in text:text=t('Preparation paused; connection needs a retry')
   if 'source changed' in text:
    job['status']='superseded';self.state['last_scan']=0;shutil.rmtree(folder,ignore_errors=True)
   elif 'tracks MP4 cannot preserve' in text or 'cannot be prepared without changing HDR' in text or 'needs RPU remapping' in text:
    job['blocked']=True;shutil.rmtree(folder,ignore_errors=True)
   elif 'Free phone space' in text:
    # Space ran out after all (the phone filled up meanwhile): give the space back and wait, quietly.
    shutil.rmtree(folder,ignore_errors=True);job['status']='waiting';job['space']=space_needed(item,bool(self.stream),job.get('probe'));job['retry_after']=self.clock()+600
    job['error']=text[:240];return False
   # One notification per video and reason, not one per retry (owner, build 157: the same message five times).
   if job.get('error')!=text[:240]:
    self.notify('problem',t('Video preparation paused'),'%s: %s'%(drivelibrary.display_title(item.get('name','')),text[:200]))
    if job.get('status')!='superseded':
     import transfer_history;transfer_history.failed(self.profile,'conv',item.get('name',''),plain(text),self.clock())
   job['error']=text[:240];return False
  finally:
   if self.stream:self.stream.forget(item['id'])
   current=self.state.get('current') or {}
   current.update(running=False,stage=t('Paused') if job.get('status')=='paused' else job.get('error','Waiting for the next video'),updated=self.clock())
   if job.get('status')=='done':self.state.pop('current',None)
   else:self.state['current']=current
   self.commit()

def snapshot(profile,now=time.time):
 state=load(profile);current=state.get('current') or {}
 import preparation_runtime
 runtime=preparation_runtime.read(profile,now)
 if runtime and current.get('running'):
  state['current']=preparation_runtime.current(current,runtime)
 return state

def cards(profile,now=time.time):
 state=snapshot(profile,now);current=state.get('current') or {}
 waiting=[j for j in state.get('jobs',{}).values() if j.get('status')!='done']
 if not current and not waiting:return []
 current=dict(current)
 if not current:
  job=waiting[0];current={'title':job['source']['name'],'stage':job.get('error') or t('Queued'),'progress':0,'running':False}
 # The video a long press › Cancel conversion keeps as it is: the one running, else the next in line.
 current['id']=running_id(state) or (str(waiting[0]['source'].get('id','')) if waiting else '')
 fresh=current.get('running') and now()-current.get('updated',0)<60   # a 32 MB upload can quiet progress (build 181)
 current['running']=bool(fresh)
 # One fact per line (ISSUE-101): the count lives in the card's summary, the line says what is happening now.
 current['title']=drivelibrary.display_title(current.get('title',''))
 current['queued']=len(waiting)
 current['line']=current.get('stage','Queued')+live_line(current)
 import transfer_control
 if transfer_control.paused(profile,'conv'):current.update(line=t('Paused by you · hold this card to resume'),paused=True,indeterminate=False)
 return [current]
