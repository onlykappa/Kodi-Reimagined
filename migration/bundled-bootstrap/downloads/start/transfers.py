"""The Transfers page (portrait/IOSTransfers.xml), opened by tapping a transfer card in Notifications (owner: "I only
want the graph to show in notifications if i tap on it"). One job at a time (owner, build 172): the graph follows the
card that was tapped; when that job ends it moves on to the next one still running. Refreshes every 2 s."""
import os,sys,threading,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import page_wait,transfer_history as th,transfer_rows,transfers_page as tp
import wide_page
from reimagined_words import english, say, t

BACK=(9,10,92,110)
GB=1024**3

MODEL_KIND={'conv':'conv','repack':'conv','copy':'up','upload':'up','down':'down'}

def live(history,model):
 """History with only the jobs the status model has moving or paused (build 193: one rule for "running" everywhere;
 a history record up to 30 s old used to keep a stopped job on screen, or a quiet one off it)."""
 if model is None:return history
 import work_state
 kinds={MODEL_KIND[j['kind']] for j in model.get('jobs') or [] if j.get('kind') in MODEL_KIND and j.get('state')!=work_state.STALE_STATE}
 return dict(history,jobs={k:v for k,v in (history.get('jobs') or {}).items() if k in kinds})

def model_entries(model):
 """Every published job has its own chip, including simultaneous jobs of the same kind."""
 counts={}
 out=[]
 for j in (model or {}).get('jobs') or []:
  base=MODEL_KIND.get(j.get('kind'))
  if not base:continue
  counts[base]=counts.get(base,0)+1
  key=base if counts[base]==1 else '%s.%d'%(base,counts[base])
  out.append((key,j))
 return out

def with_failed(model,profile):
 """The status model with this phone's failed downloads after the rest: they stay on the page until they are tried again or removed (Windows keeps them in History)."""
 try:
  import pc_downloads
  return dict(model,jobs=list(model.get('jobs') or [])+pc_downloads.failed_rows(transfer_rows._state_dir(profile)))
 except Exception:return model

def model_job(model,kind):
 return next((j for key,j in model_entries(model) if key==kind),None)


def page_state(history,now,wanted,queued,model=None,first_seen=None):
 """(window properties, bar percent, shown kind, the other running kinds) for one refresh (pure: tested without Kodi).
 model: the status model (work_state.load); it decides what runs, its words and the empty state's words."""
 history=live(history,model)
 waiting=set()
 if model is not None:
  import work_state
  entries=model_entries(model)
  first_seen={} if first_seen is None else first_seen
  active={work_state.job_key(j) for _,j in entries}
  for identity in list(first_seen):
   if identity not in active:first_seen.pop(identity)
  jobs={}
  for k,j in entries:
   old=(history.get('jobs') or {}).get(k) or (history.get('jobs') or {}).get(k.split('.')[0],{})
   if old.get('title')!=j['title']:old={}
   identity=work_state.job_key(j)
   start=first_seen.setdefault(identity,old.get('start',now))
   start=min(start,old.get('start',start));first_seen[identity]=start
   if len(j.get('speed_history') or [])>1 or (j.get('speed_history') and not old.get('points')):   # a single fresh sample must not replace a saved history
    points=transfer_rows.window(j['speed_history'])   # about the last two minutes (board: "2 min ago" to "now")
    old=dict(old,points=points,peak=max([float(j.get('peak') or 0)]+[p[1] for p in points]),sum=sum(p[1] for p in points),n=len(points))
   jobs[k]=dict(old,kind=k,title=j['title'],start=start,last=now,
                pct=j.get('pct'),done=j.get('sent') or 0,total=j.get('total') or 0)
  history=dict(history,jobs=jobs)
 if model is not None:
  # A waiting job is in the Queued section, not the top card; the top card is the one tapped, else the fastest.
  waiting={k for k,j in model_entries(model) if j.get('state')==work_state.QUEUED and j.get('hold')!='connection'}      # a cut one stays a card (board mobile-15)
  live_keys=[k for k in history.get('jobs',{}) if k not in waiting]
  rate_of=lambda k:float((model_job(model,k) or {}).get('rate') or 0)
  kind=wanted if wanted in live_keys else (max(live_keys,key=rate_of) if live_keys else None)
 else:kind=th.pick(history,wanted,now)
 base=(kind or '').split('.')[0]
 props={k:'' for k in ('kind','tint','title','now','peak','avg','started','from','line','graph','number','units','step','axis0','axis1','axis2','wait','dest.line','size.chip','pct.text','done.text','left.text','can.pause','can.cancel','pause.label','poster')}
 props['pause.label']=t('Pause')
 pct=0.0;others=[]
 if kind:
  job=history['jobs'][kind]
  pts=job.get('points') or []
  done,total=float(job.get('done') or 0),float(job.get('total') or 0)
  rate=pts[-1][1] if pts else 0.0
  if kind=='conv':
   pct=float(job.get('pct') or 0);extra=job.get('extra') or {}
   # Build 177 (approved mockup): how much of the film is done and how fast, not how much was read.
   film=film_text(extra.get('film_done'),extra.get('film_total'))
   pace=t('%.1f× the film\'s speed')%float(extra['pace']) if extra.get('pace') else ''
   line=' · '.join(x for x in ('%d%%'%pct if pct>=1 else '',film,pace) if x) or t('Starting')
  else:
   pct=100.0*done/total if total else 0.0
   line=t('%s of %s')%(th.size(done),th.size(total)) if total else ''
  left=_left(kind,job,rate,pct,now)
  if left:line=' · '.join(x for x in (line,left) if x)
  m=model_job(model,kind)
  if m is not None:
   # Slowed, paused by you or waiting for the network: the model's own words (never "Starting…" or a stale speed).
   line=m['line'];rate=float(m.get('rate') or 0);pct=float(m.get('pct') or 0)
  props.update(kind=th.LABELS[base].upper(),tint=th.TINTS[base],title=job['title'],
               now=th.mb(rate) if rate>0 else ((m or {}).get('line') if m is not None and m.get('state')!='running' else t('Starting…')),
               peak=th.mb(job.get('peak')),
               avg=th.mb(job.get('sum',0)/max(1,job.get('n',1))),started=th.ago(now-job['start']),line=line)
  props['from']=th.ago(now-job['start']).replace(t('just now'),t('a moment ago'))
  props['tint']=(m or {}).get('tint_now') or props['tint']
  props['step']=((m or {}).get('step') or th.LABELS[base]) + (' · %d%%'%pct if not (m or {}).get('indeterminate') else '')
  props['number']='%.1f'%(rate/1048576.) if rate else '–'
  props['units']='MB/s'+(' · '+_left(kind,job,rate,pct,now) if model is None else '')
  if m and m.get('eta_s'):
   import prepare_downloads
   props['units']=t('MB/s · ')+say(prepare_downloads.eta_text(m['eta_s']).replace('about ',''))
  props.update({k:v for k,v in th.graph_labels(pts,max(job['start'],(pts[0][0] if pts else job['start'])),now).items() if isinstance(v,str)})
  props['peak']=th.mb(job.get('peak'))
  import library_rows
  props['started']=library_rows.clock12(job['start'])
  props['wait']='' if len(pts)>1 and any(pt[1]>0 for pt in pts) else ((m or {}).get('step') or t('Measuring…'))
  if m is not None:
   d=transfer_rows.describe(m,now)
   props.update({'dest.line':d['where'],'size.chip':d['size_text'],'pct.text':d['pct_text'] or '–','done.text':d['done_text'],'left.text':d['left_text'] or '–',
                 'can.pause':'true' if d['can_pause'] else '','can.cancel':'true' if d['can_cancel'] else '','pause.label':d['pause_label'],'poster':d.get('poster','')})
   if not english(props['step']).startswith('Trying'):props['step']=''      # the destination line already says "Saving to This PC"; only a source switch adds a line
   if m.get('state')==work_state.RUNNING:props['tint']=d['tint']
   if d['peak']>0:props['peak']=d['peak_text']
   if d['cloud']:
    # Premiumize only says a percent: no speed, no graph, no MB (it is fetching the file on its own servers).
    props.update(number=d['pct_text'] or '–',units=t('Premiumize is fetching it'),peak='–',wait=t('Premiumize is fetching it · no speed graph for the cloud'),graph='')
    props['left.text']='';props['done.text']=''
  others=[k for k in history.get('jobs') or {} if k not in waiting and k!=kind] if model is not None else list(history.get('jobs') or {})
 props.setdefault('headline',(model or {}).get('headline',''))
 startable=[transfer_rows.can_start_now(r) for r in transfer_rows.queued_rows(model)] if model is not None else []
 for n in range(1,tp.OTHERS+1):
  k=others[n-1] if n<=len(others) else ''
  j=(history.get('jobs') or {}).get(k,{})
  props['other.%d.label'%n]=(t('Converting') if k.startswith('conv') else t('Downloading')) if k else ''
  props['other.%d.tint'%n]=(model_job(model,k) or {}).get('tint_now') or th.TINTS.get(k,'')
  props['other.%d.rate'%n]=''
  props['other.%d.on'%n]='true' if k and k==kind else ''
  for suffix in ('title','sub','pct','value'):props['other.%d.%s'%(n,suffix)]=''
  shown=min(len(others),tp.OTHERS)
  props['other.%d.pos'%n]='' if n>shown else 'only' if shown==1 else 'first' if n==1 else 'last' if n==shown else 'mid'
  row=model_job(model,k) if k else None
  if row is not None:
   r=transfer_rows.describe(row,now)
   props['other.%d.tint'%n]=r['row_tint'];props['other.%d.rate'%n]=r['row_rate']
   props.update({'other.%d.title'%n:r['title'],'other.%d.sub'%n:r['sub'],'other.%d.pct'%n:r['pct_text'],'other.%d.value'%n:'%d'%r['pct']})
 if model is not None:
  queued=[(r['title'],r['line']) for r in transfer_rows.queued_rows(model)]
  props['headline']=model.get('headline','')
  moving=sum(float(j.get('rate') or 0) for _,j in entries if j.get('state') in ('running','slowed'))
  if moving>0:props['headline']=' · '.join(x for x in (props['headline'],t('%s total')%th.mb(moving)) if x)
 # Owner (build 176): "it says finished? but its clearly not finished": stopped attempts stay in History only.
 finished=[f for f in history.get('finished') or [] if now-f.get('end',0)<24*3600 and th.outcome(f)=='done']
 for n in range(1,tp.DONE+1):
  f=finished[n-1] if n<=len(finished) else None
  props['done.%d.title'%n]=f['title'] if f else ''
  # A job that ended part-way says so (build 174: a restarted conversion looked finished).
  stopped=f and th.outcome(f)=='stopped'
  props['done.%d.line'%n]=' · '.join(x for x in ((t('stopped at %d%%')%float(f['pct']) if f.get('kind')=='conv' else t('stopped')) if stopped else
                                                 (th.size(f['size']) if f.get('size') else ''),th.took(f['end']-f['start']),
                                                 t('peak ')+th.mb(f['peak'])) if x) if f else ''
 for n in range(1,tp.NEXT+1):
  r=queued[n-1] if n<=len(queued) else ('','')
  props['next.%d.title'%n],props['next.%d.line'%n]=r
  props['next.%d.start'%n]='true' if model is not None and n<=len(startable) and startable[n-1] else ''
  shown=min(len(queued),tp.NEXT)
  props['next.%d.pos'%n]='' if n>shown else 'only' if shown==1 else 'first' if n==1 else 'last' if n==shown else 'mid'
 # "Nothing is moving" only when nothing runs, waits or needs you (owner, build 192: it said so while converting).
 import work_state
 mode=(model or {}).get('mode',work_state.STALE_STATE)
 props['empty.title']=t('Nothing is moving right now') if mode==work_state.IDLE else ((model or {}).get('headline') or t('Updating…'))[:1].upper()+((model or {}).get('headline') or t('Updating…'))[1:]
 props['empty.text']=(t('Downloads, Drive copies and conversions show here while they run.') if mode==work_state.IDLE else
                      (((model or {}).get('needs') or [{}])[0].get('text') or (model or {}).get('wait') or t('The next one starts on its own.')))
 return props,pct,kind,others

def history_properties(rows):
 """The History tab's window properties from transfer_rows.history(): hist.N.title / sub / status / tone / act ('Play' | 'Retry' | '') / head (the day's name on its first row) / tint / pos / stopped ('true': by a person), hist.empty."""
 rows=rows[:tp.HISTS]
 props={'hist.empty':'' if rows else t('Nothing has finished yet.')}
 for n in range(1,tp.HISTS+1):
  r=rows[n-1] if n<=len(rows) else None
  props.update({'hist.%d.%s'%(n,k):(r.get(v,'') if r else '') for k,v in (('title','title'),('sub','sub'),('status','status'),('tone','tone'),('act','action'),('head','head'),('tint','tint'),('poster','poster'),('stopped','stopped'))})
  props['hist.%d.pct'%n]='%d'%int(r.get('percent') or 0) if r else ''
  if r:
   mine=[x for x in rows if x['day']==r['day']];first=mine[0] is r;last=mine[-1] is r
   props['hist.%d.pos'%n]='only' if first and last else 'first' if first else 'last' if last else 'mid'
  else:props['hist.%d.pos'%n]=''
 return props

def film_text(done,total):
 """'46 of 148 min of film' ('' before the film's length is known)."""
 try:done,total=float(done or 0),float(total or 0)
 except (TypeError,ValueError):return ''
 return t('%d of %d min of film')%(done//60,round(total/60)) if total>0 else ''

def _left(kind,job,rate,pct,now):
 """'about 25 min left' from the job's own pace, or ''."""
 import prepare_downloads
 if kind=='conv':
  # This attempt's own estimate (prepare_cloud): a restarted conversion keeps its history job, so its start is older.
  return say((job.get('extra') or {}).get('eta') or '')
 else:
  total,done=float(job.get('total') or 0),float(job.get('done') or 0)
  if not rate or not total:return ''
  seconds=(total-done)/rate
 return say(prepare_downloads.eta_text(seconds))

def queue_lists(profile,now):
 """Up next as [(title, line)] from the preparation queue."""
 import drivelibrary,prepare_downloads
 state=prepare_downloads.load(profile);running=(state.get('current') or {}).get('title')
 nexts=[]
 for job in (state.get('jobs') or {}).values():
  src=job.get('source') or {};name=src.get('name','')
  if job.get('status') in ('waiting','paused') and name!=running and not job.get('kept') and not job.get('blocked'):
   # A repack (prepared before build 191) is already Ready and plays; it is only rearranged to open faster (owner,
   # build 192: "all my stuff is re converting even though it says ready").
   import work_state;what=work_state.next_what(job)
   nexts.append((drivelibrary.display_title(name),'%s · %.1f GB'%(say(what),int(src.get('size') or 0)/GB)))
 return nexts

def set_bars(guard,props,pct,phone):
 """The widths of the page's bars, which Kodi takes from the page itself, after its properties. The History rows have bars on phones only (board mobile-15)."""
 guard.percent(tp.BAR,pct or 0)
 for n in range(1,tp.OTHERS+1):guard.percent(tp.OTHER_BAR+n,float(props.get('other.%d.value'%n) or 0))
 if phone:
  for ident,value in tp.hist_bars(props):guard.percent(ident,value)

def retry_button(rows,ident):
 """The button (Try again, or Play when it is saved since) of the download `ident` among the History rows shown, 0 when it is not there."""
 return next((tp.HACT+n for n,row in enumerate(rows[:tp.HISTS],1) if points_at(row,ident)),0)

def points_at(row,ident):
 """True for the row of the failed download `ident`, or of the saved film at the place `ident`."""
 return bool(ident) and tuple(row.get('ref') or ()) in (('retry_pc',ident),('play',ident))

def with_point(rows,ident):
 """The History rows the page has room for; the download `ident` takes the last place when newer ones would leave it out."""
 at=next((n for n,row in enumerate(rows) if points_at(row,ident)),0)
 if at<tp.HISTS:return rows[:tp.HISTS]
 first=rows[:tp.HISTS-1];row=rows[at]
 return first+[dict(row,head=row['day'] if row['day']!=first[-1]['day'] else '')]

def where_is(folder,ident):
 """-> (tab, what its row is known by) of the download a notice points at: 'history' (it can be tried again, or it is saved since: then its place on the disk), 'running' (tried again
 already), '' when the list does not have it any more."""
 import pc_downloads
 job=pc_downloads.get(folder,ident) or {};status=job.get('status')
 return ('history' if status in ('failed','cancelled','done') else 'running' if status in ('queued','working','paused') else '',str(job.get('path') or '') if status=='done' else ident)

def run(args=()):
 import xbmc,xbmcgui,xbmcvfs
 args=list(args) or ['conv']
 point=args[1] if args[0]=='history' and len(args)>1 else ''      # opened from the notice of a failed download: History, on that one
 wanted='conv' if args[0]=='history' else args[0]
 phone=os.name!='nt'
 home=xbmcgui.Window(10000);opened=phone and not home.getProperty('KodiIOS.Transfers.Opened')      # the first time since Kodi started
 home.setProperty('KodiIOS.Transfers.Opened','true')
 profile=xbmcvfs.translatePath('special://profile/')
 folder=os.path.join(xbmcvfs.translatePath('special://skin/'),'extras','portrait','graph')
 here=os.path.dirname(os.path.abspath(__file__))
 class Page(xbmcgui.WindowXMLDialog):
  def onInit(self):
   import live_window
   self.guard=live_window.Guard(self)   # ISSUE-123: controls only while this page is open
   self.tab='history' if args[0]=='history' else 'running';self.shown=None;self.queued=[];self.hist=[];self.wanted=wanted;self.others=[];self.first_seen={};self.graphs=th.GraphCache('transfers');self.stop=threading.Event();self.lock=threading.Lock()
   self.gone=False;self.at=''
   if point:
    found,self.at=where_is(transfer_rows._state_dir(profile),point);self.gone=not found;self.tab=found or 'history'
   self.refresh();threading.Thread(target=self.loop,daemon=True).start()
  def loop(self):
   monitor=xbmc.Monitor()
   if self.gone:xbmcgui.Dialog().notification(t('This download is not in the list any more'),t('Search for the title to save it again.'),xbmcgui.NOTIFICATION_INFO,6000)
   button=retry_button(self.hist,self.at)
   if button and not page_wait.idle(self.stop,monitor,.2):      # the row is drawn first
    self.guard.run(lambda:self.setFocusId(button))
   while not page_wait.idle(self.stop,monitor,2):
    try:self.refresh()
    except Exception as error:
     import diagnostics;xbmc.log('Kodi iOS Transfers: %s: %s'%(type(error).__name__,diagnostics.error_text(error)),xbmc.LOGWARNING)
  def refresh(self):
   with self.lock:
    now=time.time();history=th.load(profile)
    nexts=[]   # queue order and words come from the same published snapshot as the jobs
    import work_state
    model=work_state.current(profile,now) or {'mode':'stale','headline':t('Updating…'),'jobs':[],'next':[]}
    if phone:model=with_failed(model,profile)
    props,pct,kind,self.others=page_state(history,now,self.wanted,nexts,model,self.first_seen)
    self.shown=model_job(model,kind) if kind else None
    self.queued=transfer_rows.queued_rows(model)[:tp.NEXT]
    if phone:props.update(tp.phone(self.shown,[j for j in (model_job(model,k) for k in self.others) if j],opened))      # board mobile-15
    props['tab']=self.tab
    self.hist=with_point(transfer_rows.history(profile,now,limit=1000 if point else tp.HISTS),self.at) if self.tab=='history' else []
    props.update(history_properties(self.hist))
    if self.gone and not self.hist:props['hist.empty']=t('This download is not in the list any more')
    if kind:
     job=(history.get('jobs') or {}).get(kind) or (history.get('jobs') or {}).get(kind.split('.')[0]) or {}
     if job.get('title')!=props['title']:job={}
     fresh=(model_job(model,kind) or {}).get('speed_history') or []
     pts=transfer_rows.window(fresh if len(fresh)>1 or not job.get('points') else job['points'])
     # Build 194: no flat zero graph while nothing is measured yet; the card says what it is doing instead (props['wait']).
     plot=tp.WIN_PLOT if wide_page.wide() else tp.PLOT
     props['graph']=self.graphs.image(work_state.job_key(model_job(model,kind)),pts,
      props['tint'],folder,'special://skin/extras/portrait/graph',width=plot[2],height=plot[3],scale=th.device_scale(),
      start=max(job.get('start') or 0,pts[0][0] if pts else 0),now=(pts or [[now]])[-1][0]) if not props.get('wait') else ''
    for k,v in props.items():self.setProperty(k,v)
    set_bars(self.guard,props,pct,phone)
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def onClick(self,control):
   if control==tp.BACK:self.finish()
   elif control in (tp.TAB_RUN,tp.TAB_HIST):
    self.tab='history' if control==tp.TAB_HIST else 'running';self.refresh()
   elif control==tp.WHERE and phone:xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download_route_page)')
   elif control==tp.PAUSE and self.shown:
    transfer_rows.pause(profile,self.shown);self.refresh()
   elif control==tp.CANCEL and self.shown:
    transfer_rows.cancel(profile,self.shown);self.refresh()
   elif tp.OTHER<control<=tp.OTHER+tp.OTHERS and control-tp.OTHER<=len(self.others):
    self.wanted=self.others[control-tp.OTHER-1];self.refresh()
   elif tp.START<control<=tp.START+tp.NEXT and control-tp.START<=len(self.queued):
    transfer_rows.start_now(profile,self.queued[control-tp.START-1]);self.refresh()
   elif tp.HACT<control<=tp.HACT+tp.HISTS and control-tp.HACT<=len(self.hist):
    ref=self.hist[control-tp.HACT-1].get('ref')
    if transfer_rows.act_on_history(profile,ref,play=lambda path:((__import__('p2p_leave').first(xbmc),xbmc.executebuiltin('PlayMedia("%s")'%path))[1])):
     if ref[0]=='play':self.finish()
     elif phone:self.refresh()
     else:   # its row leaves History and the next one takes its place under the marker: a second press would start another film, so the page goes where the download is now
      self.tab='running';self.refresh();self.guard.run(lambda:self.setFocusId(tp.TAB_RUN))
    else:self.refresh()
  def finish(self):
   self.stop.set();self.guard.close()
 skin=xbmcvfs.translatePath('special://skin/')
 try:page=Page(tp.WINDOW,here,'Default','1080i')
 except RuntimeError:
  # Added while Kodi was running: Kodi's directory cache may not list it yet (build 173). Re-read and try once more.
  xbmcvfs.listdir(os.path.join(skin,'portrait')+'/')
  page=Page(tp.WINDOW,here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page

if __name__=='__main__':run(sys.argv[1:])
