"""Notification center: what the app has to tell the owner, kept in one place instead of toasts.

Messages (Drive uploads, Play on TV refusals, Elementum restarts, new builds, problems) are kept in
addon_data/service.kodi.ios.bootstrap/notices.json, newest first, at most MAX. Live work (Elementum downloads from
its engine, the Drive upload in progress) is read when the page is open. The bootstrap service publishes the unread
count and whether a download runs as Home window properties for the bell (Notices.Unread, Notices.Active).

Every Kodi pop-up (any add-on's or Kodi's own toast) lands here too and is never shown: the portrait Kodi app (r10)
appends each one to toasts.jsonl in the same folder (creating it on a first start), and ingest() moves them into the
store (General, or Problems for warnings and errors).
"""
import json,os,time,urllib.request
import drivelibrary
from reimagined_words import english, say, t as _t
from pathlib import Path

MAX=50
import elementum_engine
ENGINE='http://127.0.0.1:%d'%elementum_engine.PORT
KINDS=('download','drive','problem','update','info','general')
FILTERS={'all':KINDS,'general':('general','info','update'),'downloads':('download','drive'),'problems':('problem',)}

def store(profile):return Path(profile)/'addon_data/service.kodi.ios.bootstrap/notices.json'

def installed_build():
 """This IPA's build number (build.json next to the add-on), 0 when it has none (a desktop rig, a test)."""
 try:return int(json.loads((Path(__file__).resolve().parents[2]/'build.json').read_text(encoding='utf-8')).get('build') or 0)
 except (OSError,ValueError,TypeError,IndexError):return 0

def stale_update(item,installed=None):
 """An "Update available: build N" notice for a build that is installed already (owner, 2026-11-29: it stayed after installing 840)."""
 if item.get('kind')!='update':return False
 import re
 m=re.search(r'(?i)build\s*(\d+)',str(item.get('title') or ''))
 have=installed_build() if installed is None else installed
 return bool(m and have and int(m.group(1))<=have)

def load(profile):
 try:items=json.loads(store(profile).read_text(encoding='utf-8'))
 except (OSError,ValueError):return []
 return [i for i in items if isinstance(i,dict) and i.get('title') and not routine(i) and not stale_update(i)] if isinstance(items,list) else []

# ISSUE-289 (owner, build 442: "hide these notifications permanently; the only time it should appear is if it doesn't
# start or there is an error with Trakt/Elementum, because it's a given they start every time"): the start-up successes
# of Trakt and Elementum are never kept. A notice about them that reports trouble (a problem, or words such as failed,
# error, could not) still shows.
ROUTINE_OK=None
def routine(item):
 import re
 global ROUTINE_OK
 if ROUTINE_OK is None:
  ROUTINE_OK=re.compile(r'(?i)\b(trakt\b.*\b(connected|authori[sz]ed|signed in)|elementum\b.*\b(started|starting|running|ready)|daemon has started)\b')
 if item.get('kind')=='problem':return False
 words='%s %s'%(item.get('title') or '',item.get('text') or '')
 if not ROUTINE_OK.search(words):return False
 return not re.search(r'(?i)\b(fail\w*|errors?|could not|couldn.t|cannot|can.t|stopped|refused|denied|missing|timed out|not start\w*)\b',words)

def save(profile,items):
 path=store(profile);path.parent.mkdir(parents=True,exist_ok=True)
 temp=path.with_suffix('.tmp');temp.write_text(json.dumps(items[:MAX],indent=1),encoding='utf-8');os.replace(temp,path)

import re as _re
_EPISODE=_re.compile(r'^S\d+\s?E\d+$')

def subject(text):
 """The show or film a message is about: its text up to the first " · " or ": " ("Naruto Shippuuden · S2 E33 · …")."""
 return _re.split(r' \u00b7 |: ',str(text or ''),maxsplit=1)[0].strip()

def grouped_text(text,count):
 """"Naruto Shippuuden · 21 episodes · straight from AllDebrid…": the subject, the count, and the rest without the episode."""
 parts=[p for p in _re.split(r' \u00b7 ',str(text or '')) if p.strip()]
 head,rest=(parts[0] if parts else ''),parts[1:]
 if ': ' in head:head,reason=head.split(': ',1);rest=[reason]+rest
 rest=[_re.sub(r'^S\d+\s?E\d+(: )?','',p.strip()) for p in rest]
 rest=[p for p in rest if p]
 return ' \u00b7 '.join([head,_t('%d episodes')%count]+rest)

_SAVING=('Saving to This PC','Saving to This iPhone')
_TRYING='Trying another source'
_ENDS={'Saved to this PC':' \u00b7 in Library',"Couldn't download this":': ',"Couldn't save to this PC":': ','Already on this PC':' \u00b7 It is in Library',
       'Saved to this iPhone':' \u00b7 in Library',"Couldn't save to this iPhone":': ','Already on this iPhone':' \u00b7 It is in Library'}

def _gone(items,label,retries):
 waiting=label+' \u00b7 It is in Library when it finishes'
 # The rows are kept in the language they were shown in; code reads them in English.
 return [i for i in items if not ((english(i.get('title')) in _SAVING and (i.get('text')==waiting or english(i.get('text'))==waiting)) or
                                  (retries and english(i.get('title')).startswith(_TRYING) and i.get('text')==label))]

def _saving_label(items,text):
 """The name on the "Saving" row this saved download began with: the longest one its text starts with. A film is not the episode of a show with the same name."""
 end=' \u00b7 It is in Library when it finishes';found=[]
 for i in items:
  waiting=str(i.get('text') or '');waiting=waiting if waiting.endswith(end) else english(waiting)
  if english(i.get('title')) not in _SAVING or not waiting.endswith(end):continue
  name=waiting[:-len(end)]
  if text.startswith(name+' \u00b7 ') and not _re.match(r'S\d+\s?E\d+',text[len(name)+3:]):found.append(name)
 return max(found,key=len,default='')

def ended_download(items,title,text):
 """The "Saving to This PC \u00b7 It is in Library when it finishes" row of a download goes when that download finishes or fails (a "Saved to this PC", "Already on this PC" or failure row takes its place), so the page never lists both.
 A failure also takes the download's "Trying another source (2 of 3)" rows with it: the three tries ended in that one failure."""
 title=english(title);cut=_ENDS.get(title)
 if cut is None:return items
 text=str(text or '');label=(text if cut in text else english(text)).split(cut,1)[0].strip()
 if title in ('Saved to this PC','Saved to this iPhone'):label=_saving_label(items,text) or label   # the text may say more: a lower quality, another folder
 if not label:return items
 return _gone(items,label,title not in ('Saved to this PC','Already on this PC','Saved to this iPhone','Already on this iPhone'))

def dismiss_download(profile,label):
 """A cancelled download leaves no row behind: its "Saving to This PC" and "Trying another source" rows go (nothing takes their place)."""
 if not label:return
 items=load(profile);kept=_gone(items,str(label),True)
 if len(kept)!=len(items):save(profile,kept)

def add(profile,kind,title,text='',action='',now=None,group='',extra=None):
 """Record a message (newest first). The same message within a minute is not repeated.
 ISSUE-268 (owner: "per episode alerts should only appear when I download per episode, and full season alerts when I do a
 full season"): group is the season request a download came from (Build Season, Repair of several episodes, the quality
 choice); '' for one episode. A message of the same kind and title from the same group as an unread one joins it
 ("Naruto Shippuuden · 21 episodes · …"), moved to the top. One episode's messages stay one each."""
 now=time.time() if now is None else now;kind=kind if kind in KINDS else 'info'
 if routine({'kind':kind,'title':title,'text':text}):return None   # ISSUE-289
 items=load(profile)
 if items and items[0].get('title')==title and items[0].get('text')==text and now-items[0].get('time',0)<60:return items[0]
 items=ended_download(items,title,text)
 if group:
  for n,old in enumerate(items[:MAX]):
   if not old.get('read') and old.get('group')==group and old.get('kind')==kind and old.get('title')==title:
    count=int(old.get('count') or 1)+1
    old.update(time=now,count=count,text=grouped_text(text,count),last=text)
    save(profile,[old]+items[:n]+items[n+1:]);toast(kind,title,old.get('text','') or text);return old
 item={'id':'%d-%d'%(int(now*1000),len(items)),'time':now,'kind':kind,'title':title,'text':text,'action':action,'read':False}
 if group:item['group']=group
 if extra:item.update({k:v for k,v in extra.items() if k not in item})   # what a detail page shows beyond the text (an update's installed build and release notes)
 save(profile,[item]+items);toast(kind,title,text);return item

# Windows (owner approved 2026-12-19, 40 Design/windows-notifications-board/toasts.png): every message also shows as a toast card, drawn by the Windows
# DialogNotification.xml (windows/ui/toasts.py). The kind travels in the icon, which the card turns into its tile and eyebrow. The iPhone keeps its own way.
TOAST_ICON={'download':'circle-down.png','drive':'cloud-arrow-up.png','problem':'triangle-exclamation.png'}
TOAST_SECONDS={'problem':12000}
_TOASTED={}
def toast(kind,title,text='',show=None,clock=None):
 """Show a message as a toast on the PC. Not on the iPhone, never the same title twice within 10 s, never raises."""
 import time
 if os.name!='nt' or not title:return False
 now=(clock or time.monotonic)()
 if now-_TOASTED.get(title,-1e9)<10:return False
 _TOASTED[title]=now
 icon=('special://skin/extras/icons/'+TOAST_ICON[kind]) if kind in TOAST_ICON else ''
 try:
  if show is None:
   import xbmcgui
   show=lambda h,t,i,ms:xbmcgui.Dialog().notification(h,t,i or xbmcgui.NOTIFICATION_INFO,ms,False)
  show(str(title)[:120],str(text or '')[:200],icon,TOAST_SECONDS.get(kind,6000));return True
 except Exception as error:
  _quiet('notices:toast',error);return False

def note_group(kind,title,text='',action='',group=''):
 """note() with a season group (ISSUE-268)."""
 try:
  import xbmcvfs
  return add(xbmcvfs.translatePath('special://profile/'),kind,title,text,action,group=group)
 except Exception:return None

def toasts(profile):return Path(profile)/'addon_data/service.kodi.ios.bootstrap/toasts.jsonl'

def ingest(profile):
 """Move the pop-ups Kodi recorded (toasts.jsonl, one JSON object per line, oldest first) into the store. The file is
 renamed before it is read, so a pop-up Kodi writes meanwhile starts a new file and is taken next time. Returns how
 many were added."""
 source=toasts(profile);taken=source.with_suffix('.taking')
 try:
  if not taken.exists():os.replace(source,taken)
  lines=taken.read_text(encoding='utf-8',errors='replace').splitlines()
 except OSError:return 0
 added=0
 for line in lines:
  try:entry=json.loads(line)
  except ValueError:continue
  if not isinstance(entry,dict):continue
  title=str(entry.get('caption') or '').strip();text=str(entry.get('description') or '').strip()
  if not title and not text:continue
  kind='problem' if entry.get('type') in ('warning','error') else 'general'
  try:when=float(entry.get('time'))
  except (TypeError,ValueError):when=None
  add(profile,kind,title or 'Kodi',text,now=when);added+=1
 try:taken.unlink()
 except OSError:pass
 return added

# ---- Each message's part of kodi.log (owner, build 159: "when i tap a notification it brings me to that log") ----
# Kodi starts a new kodi.log at every launch, so the lines are copied next to the message as soon as it arrives.
import re
LOG_LINE=re.compile(r'^\ufeff?(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\.(\d{3}) T:\d+\s+(\w+) <[^>]*>: ?(.*)$')
# Kodi's 'has been asked to focus, but it can't' is skin navigation (a hidden control), never the cause of a message
# (owner, build 191: an AllDebrid failure showed one as "What happened").
NOISE=('[GIN]','JSONRPC Server:','Touch at ','Tap at ','Click at ','has been asked to focus, but it can')
ANSI=re.compile(r'\x1b?\[\d+(?:;\d+)*m')
TROUBLE=re.compile(r'\b(fail\w*|errors?|paused|skipped|refused|unavailable|cannot|could not|denied|missing|timed out)\b')
def logs(profile):return Path(profile)/'addon_data/service.kodi.ios.bootstrap/notice-logs'

def parse_log(text):
 """kodi.log text -> [{'time','level','text','more':[continuation lines]}] (a Python error report is one record)."""
 records=[]
 for line in text.splitlines():
  m=LOG_LINE.match(line)
  if m:
   try:when=time.mktime(time.strptime(m.group(1),'%Y-%m-%d %H:%M:%S'))+int(m.group(2))/1000.0
   except (ValueError,OverflowError):continue
   records.append({'time':when,'level':m.group(3).lower(),'text':ANSI.sub('',m.group(4)).strip(),'more':[]})
  elif records and line.strip():records[-1]['more'].append(line.strip())
 return records

def diagnostic_sentence(text):
 """A 'Kodi iOS diagnostic {json}' line in words (owner, build 192: "What happened" showed the raw JSON), or ''."""
 if not text.startswith('Kodi iOS diagnostic {'):return ''
 try:data=json.loads(text[text.index('{'):])
 except ValueError:return ''
 where=str(data.get('component') or '').replace('_',' ')
 errors=data.get('errors') or []
 if errors:
  first=errors[0];frames=first.get('frames') or []
  return '%s: %s%s'%(where,first.get('message') or first.get('type') or 'error',' (%s, line %s)'%(frames[-1].get('file'),frames[-1].get('line')) if frames else '')
 if data.get('event')=='http_error':
  return '%s: HTTP %s from %s'%(where,data.get('status') or data.get('error') or '?',data.get('host') or '?')
 return '%s: %s'%(where,data.get('event') or 'event')

def plain_record(record):
 """One record in a sentence: a Python error report becomes 'RuntimeError: … (library_status.py, line 39)'."""
 said=diagnostic_sentence(record.get('text',''))
 if said:return said
 more=record.get('more') or []
 error=next((l for l in reversed(more) if re.match(r'^[A-Za-z_.]+(Error|Exception|Stop|Exit)\b',l)),'')
 if not error:
  contents=next((l for l in more if l.startswith('Error Contents:')),'')
  error=contents[len('Error Contents:'):].strip()
 where=[re.search(r'([^/"]+\.py)", line (\d+)',l) for l in more]
 where=[w for w in where if w and not w.group(1).startswith('<')]
 if error:return error+(' (%s, line %s)'%(where[-1].group(1),where[-1].group(2)) if where else '')
 return record['text']

GENERIC={'kodi','automatic','setup','recovery','check','information','more','with','from','this','that','have','will'}
ROUTINE=('listing cache','portrait files checked','startup:','background: may sleep')
def excerpt(records,when,title='',before=90,after=1,limit=30):
 """The records that explain a message at `when`, from `before` seconds before it to `after` seconds after: every
 error; warnings that name the message's add-on (title words, not generic ones); Kodi iOS lines from the last 15
 seconds that report trouble. Elementum's web server and its own info lines, touch tracing and routine lines are left out, the bare 'EXCEPTION:' line before a
 Python error report is dropped, and repeats are merged (count). The newest `limit`, oldest first."""
 words={w.lower() for w in re.findall(r'[A-Za-z]{4,}',title or '')}-GENERIC
 def wanted(r):
  if not when-before<=r['time']<=when+after or any(n in r['text'] for n in NOISE):return False
  low=r['text'].lower()
  if 'preparation' in words and not ('preparation' in low or 'prepare_cloud.py' in str(r.get('more','')) or 'prepare_downloads.py' in str(r.get('more',''))):return False
  if r['level'] in ('error','fatal'):return not (low.startswith('exception:') and not r['more'])
  if any(n in low for n in ROUTINE):return False
  inner=re.search(r'\b(INFO|NOTI|DEBU|WARN|ERRO|FATA)\b',r['text'])
  if inner and (inner.group(1) in ('INFO','NOTI','DEBU') or 'logAlerts' in r['text']):return False   # Elementum's own levels
  if re.match(r'^\[[a-z0-9_.]+\]',r['text']) and not inner and not TROUBLE.search(low):return False   # an add-on's chatter
  if 'kodi ios' in low:return r['time']>=when-15 and (r['level']!='info' or TROUBLE.search(low))
  return r['level']=='warning' and any(w in low for w in words)
 out=[]
 for r in records:
  if not wanted(r):continue
  key=(r['level'],plain_record(r))
  same=next((o for o in out if (o['level'],plain_record(o))==key),None)
  if same:out.remove(same);r=dict(r,count=same.get('count',1)+1)
  out.append(r)
 return out[-limit:]

def relevant(item,records):
 """Only the log lines that are about this notice (owner, 2026-11-29: a movie notice listed a Crew version check and TMDb Helper errors, "explains nothing"): a line stays when
 it names a word of the notice's title or text (four letters or more, not a generic one) or repeats the notice's own message. What was logged stays in the file Share Log sends."""
 words={w.lower() for w in re.findall(r'[A-Za-z]{4,}',' '.join(str(item.get(k) or '') for k in ('title','text')))}-GENERIC-{'again','available','found','list','from','removed','sources','source','the','and'}
 own=str(item.get('text') or '').strip().lower()[:30]
 if not words:return list(records or [])   # nothing in the title tells what to look for ("Kodi iOS Automatic Setup"): keep what Kodi wrote around it
 out=[]
 for r in records or []:
  low=plain_record(r).lower()+' '+str(r.get('text','')).lower()
  if (own and len(own)>=8 and own in low) or any(w in low for w in words):out.append(r)
 return out

def attach_logs(profile,log_path,now=None,settle=2,window=900):
 """Copy each new message's part of kodi.log next to it (notice-logs/<id>.json). A message gets its lines once,
 `settle` seconds after it arrived (Kodi writes the error report first, the pop-up after); older than `window`
 seconds it gets none (its lines may be in a previous launch's log). Returns how many were attached."""
 now=time.time() if now is None else now
 items=load(profile);due=[i for i in items if 'log' not in i and now-window<=i.get('time',0)<=now-settle]
 if not due:return 0
 try:
  with open(log_path,'rb') as handle:
   handle.seek(0,2);size=handle.tell();handle.seek(max(0,size-2*1024*1024))
   records=parse_log(handle.read().decode('utf-8','replace'))
 except OSError:records=[]
 folder=logs(profile);folder.mkdir(parents=True,exist_ok=True)
 for item in due:
  lines=excerpt(records,item['time'],item.get('title',''))
  item['log']=bool(lines)
  if lines:(folder/(item['id']+'.json')).write_text(json.dumps([dict(r,more=r['more'][:40]) for r in lines]),encoding='utf-8')
 keep={i['id']+'.json' for i in items}
 for path in folder.glob('*.json'):
  if path.name not in keep:path.unlink(missing_ok=True)
 current=load(profile)    # a message added meanwhile stays; only the attached flags are written back
 marks={i['id']:i['log'] for i in due}
 for i in current:
  if i.get('id') in marks:i['log']=marks[i['id']]
 save(profile,current);return len(due)

def log_of(profile,item):
 """The records copied for a message, or []."""
 if not item.get('log'):return []
 try:return json.loads((logs(profile)/(item['id']+'.json')).read_text(encoding='utf-8'))
 except (OSError,ValueError,KeyError):return []

def unread(profile):return sum(1 for i in load(profile) if not i.get('read'))

def mark_all_read(profile):
 items=load(profile)
 if any(not i.get('read') for i in items):save(profile,[dict(i,read=True) for i in items])

def clear(profile):
 save(profile,[])
 for path in logs(profile).glob('*.json'):path.unlink(missing_ok=True)

def ago(then,now=None):
 seconds=max(0,(time.time() if now is None else now)-then)
 if seconds<60:return 'now'
 if seconds<3600:return '%dm'%(seconds//60)
 if seconds<86400:return '%dh'%(seconds//3600)
 return '%dd'%(seconds//86400)

def size_text(num):
 for unit,scale in (('GB',1024**3),('MB',1024**2),('KB',1024)):
  if num>=scale:return ('%.1f %s'%(num/scale,unit)) if unit=='GB' else '%d %s'%(num//scale,unit)
 return '%d B'%num

def eta_text(seconds):
 if seconds<=0:return ''
 if seconds<3600:return '%d min'%max(1,seconds//60)
 return '%dh %02dm'%(seconds//3600,(seconds%3600)//60)

_LIST={'at':-1e9,'data':None}
def torrent_list(get=None,ttl=2.0,clock=None):
 """Elementum's /torrents/list, shared for `ttl` seconds: the bell (every 3 s) and the background keep-alive (every
 5 s) asked the engine for it separately (performance pass). A custom get() always asks."""
 import time
 now=(clock or time.monotonic)()
 if get is None and __import__('engine_want').off():return []      # Windows, P2P off: the engine is off on purpose, so nothing is asked and nothing waits
 if get is None and _LIST['data'] is not None and now-_LIST['at']<ttl:return _LIST['data']
 data=json.loads((get or (lambda url:urllib.request.urlopen(url,timeout=3).read()))(ENGINE+'/torrents/list'))
 if get is None:_LIST.update(at=now,data=data)
 return data

def downloads(get=None):
 """Elementum's torrents that are still downloading or paused, for the Downloading cards."""
 try:torrents=torrent_list(get)
 except Exception:torrents=None
 out=[]
 if get is None:      # ISSUE-742: a swarm being tried has no engine row yet; Library status shows it while the app looks for peers
  try:
   import peer_download
   out.extend(peer_download.for_library())
  except Exception as error:_quiet('notices:peer_download',error)
  try:      # This PC and Premiumize cloud downloads: the one list Transfers reads too (download_jobs.py)
   import download_jobs,xbmcvfs
   out.extend(download_jobs.local_rows(xbmcvfs.translatePath('special://profile/')))
  except Exception as error:_quiet('notices:download_jobs',error)
 if get is None and os.name=='nt':      # unfinished when P2P was switched off: they stay listed, paused, until it is on again
  try:
   import p2p_held
   torrents=list(torrents or [])+p2p_held.rows(torrents)
  except Exception as error:_quiet('notices:p2p_held',error)
 if torrents is None:return out
 for t in torrents or []:
  progress=float(t.get('progress') or 0);status=str(t.get('status') or '')
  if progress>=100 or status.lower() in ('seeding','finished'):continue
  size=float(t.get('size_bytes') or 0);rate=float(t.get('download_rate') or 0)*1024  # engine reports KB/s
  done=size*progress/100;paused=status.lower()=='paused'
  out.append({'id':t.get('id',''),'title':drivelibrary.display_title(t.get('name','')),'progress':progress,'paused':paused,
              'sent':done,'total':size,'rate':0 if paused else rate,'eta_s':(size-done)/rate if rate>0 and not paused else 0,
              'line':'%d%%  ·  '%progress+_t('%s of %s')%(size_text(done),size_text(size)),
              'speed':_t('Paused') if paused else ('%.1f MB/s  ·  %s'%(rate/1024**2,eta_text((size-done)/rate)) if rate>0 else _t('Waiting for peers'))})
  try:      # Windows P2P page (owner approved 2026-12-19): up speed, peers and seeds from the same engine row, and the row's own line
   import peer_view
   out[-1].update(peer_view.fields(t))
   if peer_view.windows():out[-1]['peer_line']=peer_view.row_line(out[-1])
  except Exception as error:_quiet('notices:peer_view',error)
 return out

def uploads(profile):
 """The Google Drive upload in progress (driveupload records it), and a download going straight to Drive through
 AllDebrid (debrid_drive), for the Uploading card, the activity pill and Library status."""
 out=[]
 try:state=json.loads((Path(profile)/'addon_data/service.kodi.ios.bootstrap/drive-uploads.json').read_text(encoding='utf-8'))
 except (OSError,ValueError):state={}
 now=state.get('current') if isinstance(state,dict) else None
 if now and now.get('total'):
  progress=100.0*now.get('sent',0)/now['total']
  out.append({'title':drivelibrary.display_title(now.get('name','')),'folder':now.get('folder',''),'progress':progress,'source':'phone',
              'line':'%d%%  ·  '%progress+_t('%s of %s')%(size_text(now.get('sent',0)),size_text(now['total']))})
 try:
  import debrid_drive
  jobs=[j for j in debrid_drive.load(profile).get('jobs',[]) if j.get('status') not in ('done','failed')]
  copy_hash=jobs[0].get('hash','') if jobs else ''   # the job debrid_drive.step works on (long press › Cancel)
  for d in debrid_drive.uploads(profile):
   progress=100.0*d.get('sent',0)/d['total']
   import prepare_downloads
   rate=float(d.get('rate') or 0);eta=say(prepare_downloads.eta_text(d.get('eta_s') or 0))
   speed='%.1f MB/s'%(rate/1024**2) if rate else ''
   if d.get('stage')=='fetching':
    line=(__import__('download_fallback').words({'source':d.get('source')},_t('AllDebrid is fetching it'))+' · %d%%'%progress);short=line
   else:
    line='  ·  '.join(x for x in ('%d%%'%progress,_t('%s of %s')%(size_text(d.get('sent',0)),size_text(d['total'])),speed,eta) if x)
    short=' · '.join(x for x in ('%d%%'%progress,speed,eta) if x)
   title=drivelibrary.display_title(d.get('name',''))
   if d.get('file') and int(d.get('count') or 0)<=1 and ' · S' not in title:
    import re as _re
    m=_re.search(r'(?i)\bS(\d{1,2})[ ._-]?E(\d{1,3})\b',str(d['file']))   # four lanes of one show: each card names its episode
    if m:title='%s · S%d E%d'%(title,int(m.group(1)),int(m.group(2)))
   out.append({'title':title,'folder':d.get('folder',''),'progress':progress,'line':line,
               'short':short,'source':'debrid','hash':copy_hash,'sent':d.get('sent',0),'total':d['total'],'rate':rate,'eta':eta,'stage':d.get('stage','')})
 except Exception as error:_quiet('notices:debrid',error)
 return out

def engine_action(command,torrent,get=None):
 """Pause, resume or cancel (delete, keeping nothing) one Elementum download from the page."""
 get_given=get is not None
 get=get or (lambda url:urllib.request.urlopen(url,timeout=5).read())
 path={'pause':'/torrents/pause/','resume':'/torrents/resume/','cancel':'/torrents/delete/'}[command]+torrent
 if command=='cancel':
  path+='?files=true&torrent=true'
  if not get_given:
   try:      # a swarm still being tried (peer_download) has no engine row: the loop stops at its next poll
    import peer_download
    if peer_download.read(peer_download.state_path()).get('id')==torrent:peer_download.request_cancel(peer_download.state_path())
   except Exception as error:_quiet('notices:peer_cancel',error)
 held=False
 if os.name=='nt' and not get_given:
  try:
   import engine_want,p2p_held
   held=p2p_held.has(torrent)
   if command=='pause' and held:return p2p_held.pause(torrent)
   if command=='cancel' and held:
    if engine_want.off():return p2p_held.cancel(torrent)
    p2p_held.forget([torrent])
   if command!='resume' and engine_want.off():return True      # nothing is running
  except Exception as error:_quiet('notices:held',error)
 if command=='resume' and os.name=='nt' and not get_given:      # a Stop leaves the session paused and the engine locked: resume opens it the way a start does
  try:
   import elementum_download,p2p_engine_rest
   elementum_download._torrent_gate(stream=False)
   if held:return bool(p2p_held.go_on(only=torrent.lower()))      # the gate has passed; it looks at the VPN once more itself
   if not p2p_engine_rest.wake():return False
  except Exception as error:_quiet('notices:resume',error);return False
 try:get(ENGINE+path);return True
 except Exception:return False

def note(kind,title,text='',action='',extra=None):
 """add() from any Kodi script (cast, updates, menus): the profile comes from Kodi. Never raises."""
 try:
  import xbmcvfs
  return add(xbmcvfs.translatePath('special://profile/'),kind,title,text,action,extra=extra)
 except Exception:return None

def badge(profile,get=None,now=None):
 """What the bell shows: (unread count as text, '' when none; 'true' while something moves, else ''). Build 193: whether
 something moves comes from the status model (work_state), the same one every page reads."""
 import work_state
 count=unread(profile);state=work_state.load(profile,now)
 return (str(min(count,99)) if count else '',work_state.bell_properties(state)['Notices.Active'] if state else '')

def publish(window,profile,wait,busy=lambda:False,every=3,log_path=None):
 """Keep the bell's Home properties current for the session (not while a video plays: the bell is hidden). Pop-ups
 Kodi recorded are taken in first, also the ones from before the service started (startup failures)."""
 last=None
 while not wait(every):
  try:ingest(profile)
  except Exception as error:_quiet('notices:152',error)
  if log_path:
   try:attach_logs(profile,log_path)
   except Exception as error:_quiet('notices:attach',error)
  if busy():continue
  try:now=badge(profile)
  except Exception:continue
  # Notices.Active and the ring's state are set by work_state.publish (the status model), every 2 s.
  if now!=last:
   window.setProperty('Notices.Unread',now[0]);last=now

def _quiet(where,error,_seen=set()):
 """Log an error that is deliberately not shown on screen, once per place and kind (loops run every second)."""
 key=(where,type(error).__name__)
 if key in _seen:return
 _seen.add(key)
 try:
  import xbmc,diagnostics;xbmc.log('Kodi iOS %s: %s: %s'%(where,type(error).__name__,diagnostics.error_text(error)),xbmc.LOGWARNING)
 except Exception:pass
