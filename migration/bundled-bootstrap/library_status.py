"""Settings › Library › Library status (portrait/IOSLibraryStatus.xml, drawn by resources/lib/library_page.py).

Shows every video in Google Drive › Kodi Downloads: what is ready for Kodi and AirPlay, what is being prepared,
downloaded or uploaded, what waits (and why), and what is kept as it is. Refreshes every two seconds while open.
Check now (top right) asks the service to look at Google Drive again; a row opens that video's details sheet
(portrait/IOSLibraryItem.xml) with what can be done about it (prepare next, try again, keep as it is), which the
service applies on its next pass (prepare_downloads.request)."""
import os,shutil,sys,threading,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import page_wait,library_page,library_rows,prepare_downloads,tool_windows,transfer_control,transfer_history
p_side=54   # portrait.SIDE: the summary card's left edge

BACK=(9,10,92,110)
LONG=(101,117)   # right click, context menu (a long press on the phone; it can arrive as 10 too)
# By id: a script started through RunScript(service.kodi.ios.bootstrap,...) runs via default.py's runpy, and Kodi
# cannot tell which add-on an Addon call without an id means (build 159: the page never opened).
ADDON='service.kodi.ios.bootstrap'
FILTER_BASE=9101


def cancel_words(title):
 """The Cancel download question. PC #122: the Windows dialog cut the long second sentence off, so there it is one short line."""
 if os.name=='nt':return 'Stop copying %s? What was copied is dropped.'%title
 return 'Stop copying %s from AllDebrid to Google Drive? What has been copied so far is dropped.'%title

def folder_size(path):
 total=0
 for root,_,names in os.walk(str(path)):
  for name in names:
   try:total+=os.path.getsize(os.path.join(root,name))
   except OSError:pass
 return total

def quality_key(height):
 """drivelibrary.quality (2160, 1080...) as the source picker names it ('4k', '1080p'...); '' when unknown."""
 try:height=int(height or 0)
 except (TypeError,ValueError):return ''
 return '4k' if height>=2000 else '1440p' if height>=1400 else '1080p' if height>=1000 else '720p' if height>=700 else '480p' if height>=400 else ''

def _pc_torrents(downloads):
 """The engine's rows on the PC, where no service writes them into the status model (work_state.current); None elsewhere."""
 try:
  import peer_view
  rows=downloads() if peer_view.windows() else None
  return rows or None      # nothing on the engine: the model as it is (the PC has no saved engine rows to replace)
 except Exception:return None


def snapshot(profile,downloads,uploads):
 """library_view() for the page right now (never raises: an empty library on any error)."""
 # Choices not yet applied by the service show at once (it applies them before its next video).
 import work_state
 # Build 193: "preparing" and its words come from the status model, as on every other page and the bell.
 torrents=_pc_torrents(downloads)
 model=work_state.current(profile) if torrents is None else work_state.current(profile,torrents=torrents)
 state=work_state.align(prepare_downloads.snapshot(profile),model)
 state=prepare_downloads.apply_to(state,prepare_downloads.pending_requests(profile),time.time())
 work=prepare_downloads.location(profile).parent/'preparing-videos'
 import phone_space
 try:free=phone_space.free(str(work if work.exists() else work.parent))
 except OSError:free=None
 view=prepare_downloads.library_view(state,[],[],free,folder_size(work) if work.exists() else 0,pc_ready=os.name=='nt')
 view=library_rows.with_model(view,model)
 if os.name=='nt':
  try:
   import pc_downloads
   view=pc_downloads.add_to_view(view,[],pc_downloads.status_rows(os.path.join(str(profile),'addon_data','service.kodi.ios.bootstrap'))[1])   # downloads saved to This PC: Downloading while they run, Ready once they are in Library
  except Exception:pass
 return state,view


_PCT={}
def with_eta(job,now=None):
 """A job without its own time left gets one from how fast its percentage moved (owner, build 442: every row shows
 its time). Kept per title for the page's life; needs 10 s of progress."""
 import time as _t
 if not job or job.get('eta_s') or not job.get('title'):return job
 now=_t.time() if now is None else now
 pct=float(job.get('pct') or 0);seen=_PCT.setdefault(job['title'],[])
 if not seen or seen[-1][1]!=pct:seen.append((now,pct));del seen[:-30]
 first=seen[0]
 if now-first[0]>=10 and pct>first[1] and pct<100:
  job=dict(job,eta_s=(100-pct)*(now-first[0])/(pct-first[1]))
 return job

def preparation_slots(model):
 """Keep the main preparation worker separate from its extra lanes.
 work_state.job('conv') may return an extra lane when the main worker is idle.
 Selecting that lane twice duplicates the row, graph and working-row count.
 Never collapse jobs by display title: different files may share one title.
 """
 jobs=(model or {}).get('jobs') or []
 main=next((j for j in jobs if j.get('kind') in ('conv','repack') and j.get('lane') is None),{})
 lanes=[j for j in jobs if j.get('lane') is not None][:library_page.LANES]
 return main,lanes


def slim_slots(conv,lanes,downs,jobs):
 """[(prefix, job)] for the WORKING NOW rows (library_page.RUN_SLOTS): the conversion, the extra lanes, and each copy
 row matched to its model job by title (for its speed and time left); {} where a slot is empty."""
 import library_page
 by_title={str(j.get('title')):j for j in jobs or [] if j.get('title')}
 out=[('work.',conv or {})]+[('lane.%d.'%n,lanes[n] if n<len(lanes) else {}) for n in range(library_page.LANES)]
 for n in range(6):
  i=downs[n] if n<len(downs) else {}
  if not i:out.append(('down.%d.'%n,{}));continue
  r=dict(i.get('row') or {});j=by_title.get(str(i.get('label') or ''),{})
  job=dict(j);job.update(title=str(i.get('label') or ''),pct=r.get('pct',j.get('pct')),fallback=str(i.get('label2') or ''))
  out.append(('down.%d.'%n,job))
 return [(k,with_eta(j)) for k,j in out]

def slim_rows(slots):
 """DEC-051 board A: each WORKING NOW row's properties. Every row reads the same way (owner, build 442: "they should
 all look like the first one with a graph and time"): its step, speed and time left; why it waits in orange. Line
 counts come from the text's width (rows grow instead of cutting, DEC-050, and are even otherwise)."""
 import library_page,library_rows,notifications_skin as ns
 out={};live=[]
 part=lambda t:str(t or '').strip().strip('\u00b7').strip()
 for k,j in slots:
  title=str(j.get('title') or '')
  moving=j.get('state') not in ('paused','waiting','stale','queued') if j else False
  speed,left=library_rows.speed_left(j) if j else ('','')
  step=j.get('step') or j.get('line') or j.get('fallback') or ''
  status=' \u00b7 '.join(x for x in map(part,(step,speed,left)) if x) if moving else part(j.get('line') or step)
  if j.get('peer_line'):status=j['peer_line']      # Windows P2P board: down, up, peers and time left (peer_view.row_line)
  pct=0 if j.get('indeterminate') else float(j.get('pct') or 0)
  tint=(str(j.get('tint') if j.get('state')=='slowed' else j.get('tint_now','')) or
        ('FF0A84FF' if k.startswith('down.') else 'FFBF5AF2')) if j else ''
  if j.get('state') in ('paused','stale'):tint='4DEBEBF5'
  out.update({k+'title':title,k+'ring':library_rows.ring_name(pct),k+'num':'' if j.get('indeterminate') or not title else '%d'%int(pct),
              k+'status':status,k+'warn':'' if moving or not title else 'true',k+'tint':tint,
              k+'tl':str(ns.lines_in(title,35,library_page.SLIM_TEXT_W,2,True) or 1),
              k+'sl':str(ns.lines_in(status,30,library_page.SLIM_TEXT_W,2) or 1)})
  if title:live.append(k)
 for k,_ in slots:
  out[k+'pos']='' if k not in live else 'only' if len(live)==1 else 'first' if k==live[0] else 'last' if k==live[-1] else 'mid'
 out['run.heading']='WORKING NOW \u00b7 %d'%len(live) if live else ''
 out['run.resume']='true' if any('for playback' in str(out.get(k+'status','')) for k in live) else ''   # Resume now (ISSUE-483)
 return out

def run(args=()):
 import xbmc,xbmcaddon,xbmcgui,xbmcvfs
 import drivelibrary,notices,transfer_artwork
 profile=xbmcvfs.translatePath('special://profile/');addon=xbmcaddon.Addon(ADDON);dialog=xbmcgui.Dialog()
 here=os.path.dirname(os.path.abspath(__file__))
 # Posters as in the Library: TMDb with TMDb Helper's key, cached; looked up in the background, one at a time.
 try:
  key=drivelibrary.tmdb_key(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')))
 except Exception:key=''
 import urllib.request
 def get(url):
  with urllib.request.urlopen(url,timeout=8) as response:return response.read(1024*1024)
 cache=drivelibrary.load_json(transfer_artwork.cache_path(profile),{});posters={};asked=set();lock=threading.Lock()
 def poster(row):
  name=row.get('name') or row.get('title') or ''
  cached=transfer_artwork.describe(name,cache)['poster']
  if cached:return cached
  if name in posters or not key:return posters.get(name,'')
  with lock:
   if name in asked:return ''
   asked.add(name)
  def fetch():
   try:
    info=drivelibrary.parse(name)
    posters[name]=drivelibrary.artwork('tv' if info['season'] else 'movie',info['title'],info['year'],key,cache,get).get('poster','')
   except Exception:posters[name]=''
  threading.Thread(target=fetch,daemon=True).start()
  return ''

 class Details(xbmcgui.WindowXMLDialog):
  def setup(self,sheet,row,fresh=None):
   self.sheet,self.row,self.chosen,self.fresh=sheet,row,None,fresh
   self.recovery=''
  def onInit(self):
   import live_window
   self.guard=live_window.Guard(self)   # ISSUE-123: controls only while this sheet is open
   self.stop=threading.Event();self.graphs=transfer_history.GraphCache('item')
   self.show(self.sheet)
   if not self.sheet['actions']:
    try:self.setFocusId(9200)
    except Exception:pass
   # Build 177: a moving movie's sheet stays live (speed card, graph, rows) every 2 s while open.
   if self.fresh:threading.Thread(target=self.loop,daemon=True).start()
  def show(self,s):
   for k in ('title','status','tone','quality','sentence'):self.setProperty(k,s.get(k,''))
   for n,(label,tint) in enumerate(s.get('steps',[])):
    self.setProperty('step%d.label'%n,label);self.setProperty('step%d.tint'%n,tint)
    pct=(100 if self.row['state']=='ready' else float(s.get('bar') or 0)) if n==2 else (100 if tint=='FF30D158' else 50)
    if s.get('peer') and n==1:pct=float((s.get('live') or {}).get('pct') or (s.get('live') or {}).get('progress') or 0)   # a download from peers: the bar is the real percentage
    # Build 194: Kodi cannot size a progress bar from a window property, so the script sets each step bar.
    self.guard.percent(library_page.STEP_BARS+n,pct)
   for k in ('title','text','button'):self.setProperty('need.'+k,s.get('need',{}).get(k,''))
   self.setProperty('poster',poster(self.row))
   self.setProperty('card',s.get('card',''))
   self.setProperty('bar',s.get('bar',''));self.setProperty('bar.tint',s.get('bar_tint',''))
   self.setProperty('facts.n',str(len(s['facts'])))
   for n in range(library_rows.FACTS):
    label,value=s['facts'][n] if n<len(s['facts']) else ('','')
    self.setProperty('fact%d.label'%n,label);self.setProperty('fact%d.value'%n,value)
    self.setProperty('fact%d.tint'%n,'FF30D158' if s.get('tone')=='ok' and n<2 else 'FFFFFFFF')
   for n in range(3):
    label,action=s['actions'][n] if n<len(s['actions']) else ('','')
    self.setProperty('action%d.label'%(n+1),label)
    # "Keep as it is" stays red (it gives up on preparing); the others are ordinary buttons.
    if n:self.setProperty('action%d.colour'%(n+1),'FFFF453A' if action in ('keep','') or (s.get('peer') and action=='cancel') else 'FFFFFFFF')
   # Windows P2P board (owner approved 2026-12-19): eight tiles and the VPN hint for a download from peers; empty otherwise
   peer=s.get('peer') or []
   self.setProperty('peer','true' if peer else '');self.setProperty('peer.hint',s.get('peer_hint','') if peer else '')
   for n in range(8):
    label,value=peer[n] if n<len(peer) else ('','')
    self.setProperty('peer%d.label'%n,label);self.setProperty('peer%d.value'%n,value)
   if s.get('card') and not peer:self.speed(s)
  def speed(self,s):
   import transfer_history
   history=transfer_history.load(profile)
   jobs=history.get('jobs') or {}
   j=jobs.get(s['card']) or {}
   # ISSUE-273: a copy's graph is the history lane copying this job ('up' or 'up.<slot>'), whatever its title says.
   if s.get('live_job') and s['card']=='up':
    j=next((v for k,v in jobs.items() if k.split('.')[0]=='up' and v.get('job')==s['live_job']),j)
   points=j.get('points') or [] if (j.get('title')==s['title'] or (s.get('live_job') and j.get('job')==s['live_job'])) else []
   live=s.get('live') or {}
   points=live.get('speed_history') or points
   rate=float(live.get('rate') or 0)
   moving=live.get('state') in ('running','slowed') and rate>0
   props=dict(library_rows.speed_card_text(live,j,self.row.get('size'),s.get('bar')))
   ok=len(points)>1 and any(pt[1]>0 for pt in points)
   import work_state
   folder=os.path.join(xbmcvfs.translatePath('special://skin/'),'extras','portrait','graph')
   props['card.graph']=self.graphs.image(work_state.job_key(live),points,
      live.get('tint_now') or library_rows.DOWN,folder,'special://skin/extras/portrait/graph',
      width=library_page.PLOT_W,height=library_page.GRAPH[3]-54,scale=transfer_history.device_scale(),start=j.get('start'),
      now=points[-1][0] if points else None) if ok else ''
   # No graph yet: the step while it moves, else the model's own line (a stale state reads 'Updating…').
   props['card.wait']='' if ok else ((live.get('step') or 'Measuring…') if live.get('state') in ('running','slowed') else live.get('line','Updating…'))
   if ok:
    labels=transfer_history.graph_labels(points,j.get('start'))
    for k,v in labels.items():
     if isinstance(v,str):props['card.'+k]=v
    gx,gy,gw,gh=library_page.GRAPH
    x=int(54+gx+min(library_page.PLOT_W-300,max(0,labels['peak_x']*library_page.PLOT_W+8)))
    self.guard.run(lambda:self.guard.control(library_page.PEAK).setPosition(x,gy+round((gh-54)*.2)-52))
   for k,v in props.items():self.setProperty(k,v)
  def loop(self):
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,2):
    try:
     fresh=self.fresh() if self.fresh else None
     if fresh:self.sheet,self.row=fresh
     elif self.fresh:
      self.sheet=dict(self.sheet,live={'state':'stale','line':'Updating…'},status='Updating…',actions=self.sheet['actions'] if self.sheet.get('peer') else [])   # a peer download keeps its Pause and Cancel when one refresh misses the row
     self.show(self.sheet)
    except Exception as error:
     import diagnostics;xbmc.log('Library status sheet: %s: %s'%(type(error).__name__,diagnostics.error_text(error)),xbmc.LOGWARNING)
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def onClick(self,control):
   if control==9004 and self.sheet.get('need',{}).get('action'):
    self.recovery=self.sheet['need']['action'];self.finish()
   elif control in (9201,9202,9203) and len(self.sheet['actions'])>control-9201:
    self.chosen=self.sheet['actions'][control-9201];self.finish()
   elif control in (9200,9099):self.finish()
  def finish(self):
   self.stop.set();self.guard.close()

 class Page(xbmcgui.WindowXMLDialog):
  # Owner (build 329): "scrolling is just not smooth like it doesnt scroll far with my scrolls". Every 2 s refresh
  # wrote ~1,130 window properties (141 pooled rows x 8) and every bar, each taking Kodi's GUI lock while the finger
  # or the glide moved the list. Only what changed is written now.
  def setProperty(self,key,value):
   value=str(value)
   seen=self.__dict__.setdefault('_props',{})
   if seen.get(key)==value:return
   seen[key]=value
   xbmcgui.WindowXMLDialog.setProperty(self,key,value)
  def bar(self,ident,value):
   seen=self.__dict__.setdefault('_bars',{});value=float(value or 0)
   if seen.get(ident)==value:return
   seen[ident]=value
   self.guard.percent(ident,value)
  def onInit(self):
   import live_window
   self.__dict__.pop('_props',None);self.__dict__.pop('_bars',None);self.__dict__.pop('_segments',None)   # a new window: write everything once
   self.guard=live_window.Guard(self)   # ISSUE-123: controls only while this page is open
   self.offset=0;self.graphs=transfer_history.GraphCache('spark');self.filter=getattr(self,'filter','all');self.checking=0;self.shown=None;self.view=None
   self.stop=threading.Event();self.busy=threading.Lock()
   self.setProperty('filter',self.filter);self.setProperty('title',library_rows.TITLES.get(self.filter,'Library status'))
   self.refresh(force=True)
   threading.Thread(target=self.loop,daemon=True).start()
  def check_card(self,state):
   """The live check card (docs/design/library-status-live-mockups.html): the scan's own progress, a video at a time, and Wi-Fi when it waits."""
   import re
   state=prepare_downloads.snapshot(profile)   # the scan's own record; the status model's copy is aligned to the converter and says "not running" for a scan
   cur=state.get('current') or {}
   on=bool(cur.get('running')) and cur.get('title')=='Movies and shows' and time.time()-float(cur.get('updated') or 0)<120
   if not on:
    self.check_began=None
    for k in ('title','count','line','wait','left'):self.setProperty('check.'+k,'')
    return
   found=re.search(r'(\d+) of (\d+)',str(cur.get('stage') or ''))
   pct=float(cur.get('progress') or 0)
   if getattr(self,'check_began',None) is None or pct<getattr(self,'check_from',(0,0))[1]:self.check_began=time.time();self.check_from=(time.time(),pct)
   began,first=self.check_from
   left=''
   if time.time()-began>=15 and pct>first:   # the time left comes from how fast it has counted since this page saw it
    seconds=(time.time()-began)*(100-pct)/(pct-first)
    left='%d min left'%max(1,round(seconds/60)) if seconds>=60 else 'under a minute left'
   name=str(cur.get('stage') or '').split(' · ',1)[1] if ' · ' in str(cur.get('stage') or '') else ''
   self.setProperty('check.title','Checking your library')
   if found:self.check_last=found.groups()   # the compatibility stage names the video but not the count; the last count stays
   last=getattr(self,'check_last',None)
   self.setProperty('check.count','%s of %s'%last if last else '')
   self.setProperty('check.line',name)
   self.setProperty('check.wait','Paused · waiting for Wi-Fi' if state.get('wifi_hold') else '')
   self.setProperty('check.left','' if state.get('wifi_hold') else left)
   self.bar(library_page.CHECK_BAR,pct)
  def loop(self):
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,2):
    if self.stop.is_set():break
    try:self.refresh()
    except Exception as error:import diagnostics;xbmc.log('Library status: %s'%diagnostics.error_text(error),xbmc.LOGWARNING)
  def refresh(self,force=False):
   with self.busy:
    state,view=snapshot(profile,notices.downloads,lambda:notices.uploads(profile))
    if self.checking and (state.get('library') or {}).get('checked',0)>=self.checking:self.checking=0
    if self.checking and time.time()-self.checking>300:self.checking=0
    self.view=view
    import library_index
    scan=state.get('current') or {}
    scanning=bool(scan.get('running')) and scan.get('title')=='Movies and shows' and time.time()-float(scan.get('updated') or 0)<120
    # A Refresh waits for the videos being made (ISSUE-230/246): say so instead of "checking now…" for as long as that takes.
    waiting_check='waiting' if self.checking and time.time()-self.checking>20 and not scanning and any(j.get('status') not in ('done','superseded') for j in (state.get('jobs') or {}).values()) else bool(self.checking)
    props=library_rows.page_properties(view,waiting_check,library_index.load(profile))   # DEC-052: the one index's counts
    for k,v in props.items():self.setProperty(k,v)
    items=library_rows.list_items(view,self.filter)
    self.items=items
    # Build 194: one pool of rows per section (library_page.POOLS), as the approved boards draw them.
    arc_title=lambda season:__import__('onepace_show').arc_name(profile,season)
    pools=library_rows.pools(library_rows.group_seasons(items,(view.get('rows') or {}).get('ready') or [],arc_title))   # ISSUE-501: a season is one row
    self.pools=pools
    self.setProperty('empty','' if items or (view.get('model') or {}).get('jobs') or view.get('total') else 'No downloaded videos here yet.')
    model=view.get('model') or {}
    self.check_card(state)
    self.setProperty('queue','true' if model.get('next') or model.get('drive_next') or any(j.get('kind') in ('copy','upload','down') for j in model.get('jobs',[])) else '')
    self.setProperty('queue.label','Edit order' if model.get('next') else 'View queue')
    for k in ('title','text','button'):self.setProperty('need.'+k,(model.get('needs') or [{}])[0].get(k,''))
    import work_state
    conv,lanes=preparation_slots(model)
    for k in ('title','line','step','state'):self.setProperty('work.'+k,str(conv.get(k,'')))
    # DEC-044 board D: the extra preparation lanes (F2), each its own row; the card's eyebrow counts them all.
    self.lanes=lanes
    self.setProperty('work.eyebrow','WORKING ON NOW · %d'%(1+len(lanes)) if lanes else 'WORKING ON NOW')
    for n in range(library_page.LANES):
     j=lanes[n] if n<len(lanes) else {}
     values={'title':j.get('title',''),'pct':'%d%%'%int(j.get('pct') or 0) if j else '','sub':j.get('line') or j.get('step',''),
             'tint':'4DEBEBF5' if j.get('state') in ('paused','stale') else 'FFBF5AF2'}
     for k,v in values.items():self.setProperty('lane.%d.%s'%(n,k),str(v))
     if j:self.bar(library_page.LANE_BARS+n,float(j.get('pct') or 0))
    # Board 2: slowed by AirPlay still moves, so the ring keeps the job's colour; paused or stale turns it grey.
    self.setProperty('work.tint',str(conv.get('tint') if conv.get('state')=='slowed' else conv.get('tint_now','')))
    speed,left=library_rows.speed_left(conv)
    self.setProperty('work.speed',speed);self.setProperty('work.left',left)
    self.setProperty('work.metrics',work_state.metrics_line(conv))
    self.setProperty('work.ring',library_rows.ring_name(conv.get('pct')))
    self.setProperty('work.percent','' if conv.get('indeterminate') else '%d%%'%float(conv.get('pct') or 0))
    for n in (0,1):self.bar(library_page.WORK_BAR+n,0 if conv.get('indeterminate') else float(conv.get('pct') or 0))
    self.setProperty('work.poster',poster(conv))
    graph=''
    try:graph=self.graph(conv)
    except Exception as error:xbmc.log('Library status: graph not drawn (%s)'%type(error).__name__,xbmc.LOGWARNING)
    self.setProperty('work.graph',graph)
    self.draw_rows(pools,props)
    slots=slim_slots(conv,lanes,pools.get('down',[]),model.get('jobs'))
    for k,v in slim_rows(slots).items():self.setProperty(k,v)
    self.sparks(slots)
  def sparks(self,slots):
   """Owner (build 442): every WORKING NOW row has its speed line. A job's own history when the service keeps one
   (transfer_history, matched by title), else the speeds this page has seen for that row since it opened."""
   import time as _t,transfer_history as th,work_state
   hist=list((th.load(profile).get('jobs') or {}).values())
   seen=self.__dict__.setdefault('_seen',{})
   folder=os.path.join(xbmcvfs.translatePath('special://skin/'),'extras','portrait','spark')
   for k,j in slots:
    graph=''
    try:
     if j and j.get('title'):
      h=next((x for x in hist if x.get('title')==j['title'] and len(x.get('points') or [])>1),None)
      mine=seen.setdefault(j['title'],[])
      if float(j.get('rate') or 0)>0:mine.append([_t.time(),float(j['rate']),1]);del mine[:-60]
      points=(h or {}).get('points') or (mine if len(mine)>1 else [])
      if points:
       tint=j.get('tint_now') or ('FF0A84FF' if k.startswith('down.') else 'FFBF5AF2')
       graph=self.graphs.image(work_state.job_key(j) if j.get('kind') else k+j['title'],points,tint,folder,
        'special://skin/extras/portrait/spark',width=438,height=81,scale=th.device_scale(),guides=False)
    except Exception as error:xbmc.log('Library status: speed line not drawn (%s)'%type(error).__name__,xbmc.LOGWARNING)
    self.setProperty(k+'graph',graph)
  def graph(self,conv):
    graph=''
    if conv:
     import transfer_history as th,work_state
     j=(th.load(profile).get('jobs') or {}).get('conv') or {}
     if j.get('title')==conv.get('title') and len(j.get('points') or [])>1:
      folder=os.path.join(xbmcvfs.translatePath('special://skin/'),'extras','portrait','spark')
      graph=self.graphs.image(work_state.job_key(conv),j['points'],conv['tint_now'],folder,
       'special://skin/extras/portrait/spark',width=438,height=81,scale=th.device_scale(),guides=False)
    return graph
  def draw_rows(self,pools,props):
    for key,base,slots,_ in library_page.POOLS:
     rows=pools.get(key,[])
     for n in range(slots):
      i=rows[n] if n<len(rows) else {}
      r=i.get('row',{});iprops=i.get('props',{})
      values=dict(title=i.get('label',''),sub=i.get('label2',''),number=iprops.get('number',''),state=iprops.get('state',''),
                  pos=iprops.get('pos','only'),off=iprops.get('off',''),pct='%d%%'%int(r.get('pct') or 0) if key=='down' and i else '',
                  poster=poster(r) if r and key in ('down','next') else '')
      for k,v in values.items():self.setProperty('%s.%d.%s'%(key,n,k),v)
      if key=='down':
       self.bar(library_page.DOWN_BARS+n,r.get('pct') or 0)
    # The segmented summary bar: one segment per count, 8-unit gaps (Kodi cannot size these from a property).
    for n,(x,width) in enumerate(library_rows.segments([int(props.get('count.'+k) or 0) for k in ('ready','working','next','kept')],
                                                      library_page.BAR_W,library_page.BAR_GAP)):
     placed=self.__dict__.setdefault('_segments',{})
     if placed.get(n)==(x,width):continue
     placed[n]=(x,width)
     def segment(n=n,x=x,width=width):
      c=self.guard.control(library_page.SEGMENTS+n);c.setPosition(p_side+library_page.BAR_X+x,library_page.BAR_Y);c.setWidth(max(0,width))
      c.setVisible(width>0)
     self.guard.run(segment)
  def set_filter(self,key):
   # A folder (Waiting, Ready, Kept) or a filter: the page's title says which; Back returns to All.
   self.offset=0;self.filter=key;self.setProperty('filter',key);self.setProperty('title',library_rows.TITLES.get(key,'Library status'))
   self.refresh(force=True)
  def finish(self):
   self.stop.set();self.guard.close()
  def go_back(self):
   if getattr(self,'filter','all')!='all':self.set_filter('all')
   else:self.finish()
  def onAction(self,action):
   code=action.getId()
   # Owner (build 328): "holding down on the show that is converting should show a cancel button"; build 347: a long
   # press closed the page behind the menu, and download rows had none. iOS delivers a long press as action 10 as
   # well as 101/117 (Notifications reads it the same way), so on a card it opens the menu and never means Back; the
   # second action of the same press, just after the menu, does nothing.
   if (code in LONG or code==10) and self.getFocusId()==library_page.CHECK:
    # ISSUE-247: Refresh opens only new, changed or not-ready videos; holding it offers to read every video again.
    if time.time()-getattr(self,'menu_done',0)<1.5:return
    self.menu_done=time.time()
    if dialog.yesno('Check Every Video','Refresh opens only videos that are new, changed or not ready yet. Check every video '
                    'on Google Drive again? It reads each one, which takes a while.',nolabel='Cancel',yeslabel='Check Every Video'):
     self.checking=time.time();prepare_downloads.request_check(profile,inspect='full');self.refresh()
    return
   if code in LONG or code==10:
    held=self.held_row(self.getFocusId())
    if held:
     if time.time()-getattr(self,'menu_done',0)<1.5:return
     if held=='conv':self.conversion_menu()
     elif isinstance(held,dict) and held.get('lane_title'):self.conversion_menu(held['lane_title'])
     else:self.transfer_menu(held)
     self.menu_done=time.time();return
   if code in BACK:self.go_back()
  def held_row(self,control):
   """'conv' for the Working on now card, a Downloading / Up next transfer row, or None (not a card to hold)."""
   if control in (library_page.WORK,library_page.WORK+100):import work_state;return 'conv' if work_state.job((self.view or {}).get('model'),'conv') else None
   if library_page.LANE<=control<library_page.LANE+library_page.LANES:
    lanes=getattr(self,'lanes',[]);n=control-library_page.LANE
    return {'lane_title':lanes[n]['title']} if n<len(lanes) else None
   for key,base,slots,_ in library_page.POOLS:
    if key in ('down','next') and base<=control<base+slots:
     rows=getattr(self,'pools',{}).get(key,[])
     row=(rows[control-base].get('row') or {}) if control-base<len(rows) else {}
     return row if transfer_control.row_menu(row) else None
   return None
  def transfer_menu(self,row):
   # The same choices and words as the transfer cards' long press in Notifications.
   kind,item,rows=transfer_control.row_menu(row,transfer_control.paused(profile,'up'),len(transfer_control.unfinished_copies(profile)))
   pick=dialog.contextmenu([label for label,_ in rows])
   if not 0<=pick<len(rows):return
   action,title=rows[pick][1],item.get('title') or 'this video'
   if kind=='down':
    if action=='toggle':command='resume' if item.get('paused') else 'pause'
    elif dialog.yesno('Cancel download','Stop downloading %s and delete what has downloaded so far?'%title,nolabel='Keep',yeslabel='Stop'):command='cancel'
    else:return
    if not notices.engine_action(command,item['id']):dialog.notification('Elementum','The download engine did not answer',xbmcgui.NOTIFICATION_WARNING,3000)
   elif action=='toggle':
    now=not transfer_control.paused(profile,'up');transfer_control.set_paused(profile,'up',now)
    dialog.notification('Kodi iOS','Uploads paused' if now else 'Uploads resumed',xbmcgui.NOTIFICATION_INFO,2500)
   elif action=='cancel_all':
    self.cancel_all();return
   elif action=='cancel' and dialog.yesno('Cancel download',cancel_words(title),
                                         nolabel='Keep',yeslabel='Stop'):
    transfer_control.cancel_copy(profile,item['hash'])
   self.refresh(force=True)
  def conversion_menu(self,title=None):
   import work_state
   conv=work_state.job(self.view.get('model'),'conv') if title is None else {'title':title}
   row=next((r for r in self.view['rows']['preparing'] if conv and r['title']==conv['title']),None)
   if not row:return
   rows=transfer_control.menu('conv',{'id':row.get('id')},conv_paused=transfer_control.paused(profile,'conv'))
   rows=[r for r in rows if r[1]!='speed']
   pick=dialog.contextmenu([label for label,_ in rows])
   if pick<0:return
   if rows[pick][1]=='toggle':transfer_control.set_paused(profile,'conv',not transfer_control.paused(profile,'conv'))
   elif dialog.yesno('Cancel conversion','Stop converting %s? It stays in your library as it is and plays on this iPhone. '
                     'Library status can convert it later for Play on TV.'%row['title'],nolabel='Keep Converting',yeslabel='Stop'):
    prepare_downloads.request(profile,'keep',row['id'])
   self.refresh(force=True)
  def cancel_all(self):
   # Every queued AllDebrid -> Drive copy goes, after one question (the heading's Cancel All and the copy's sheet).
   import transfer_control
   n=len(transfer_control.unfinished_copies(profile))
   if dialog.yesno('Cancel all downloads','Stop the copy running now and remove all %d downloads to Google Drive from the queue? '
                   'Videos already on Google Drive stay.'%n,nolabel='Keep',yeslabel='Remove All'):   # red: the alert marks Remove
    dialog.notification('Kodi iOS','%d downloads cancelled'%transfer_control.cancel_all_copies(profile),xbmcgui.NOTIFICATION_INFO,3000)
   self.refresh(force=True)
  def onClick(self,control):
   if control==library_page.BACK:self.go_back()
   elif control==library_page.CHECK:self.check()
   elif control==library_page.RESUME:
    import slowdown
    slowdown.force_run(xbmcgui.Window(10000))
    xbmc.log('Kodi iOS Library status: Resume now pressed; work that waited for a play goes on',xbmc.LOGINFO)
    dialog.notification('Kodi iOS','Downloads and uploads go on',xbmcgui.NOTIFICATION_INFO,3000);self.refresh(force=True)
   elif control in (library_page.EDIT,library_page.VIEW_QUEUE):
    # Waiting › Edit order: the Queue page (▲ ▼); this page shows the new order when it comes back.
    tool_windows.open_queue(profile);self.refresh(force=True)
   elif FILTER_BASE<=control<FILTER_BASE+len(library_page.FILTERS):self.set_filter(library_page.FILTERS[control-FILTER_BASE][0])
   elif control==library_page.NEED:
    need=((self.view.get('model') or {}).get('needs') or [{}])[0]
    if need.get('action'):self.finish();xbmc.executebuiltin(need['action'])
   elif library_page.LANE<=control<library_page.LANE+library_page.LANES:
    lanes=getattr(self,'lanes',[]);n=control-library_page.LANE
    if n<len(lanes):
     row=next((r for r in self.view['rows']['preparing'] if r['title']==lanes[n]['title']),None)
     if row:self.open_item({'kind':'row','row':row})
   elif control in (library_page.WORK,library_page.WORK+100):
    import work_state
    conv=work_state.job(self.view.get('model'),'conv')
    if conv:
     row=next((r for r in self.view['rows']['preparing'] if r['title']==conv['title']),None)
     if row:self.open_item({'kind':'row','row':row})
   else:
    for key,base,slots,_ in library_page.POOLS:
     if base<=control<base+slots:
      rows=getattr(self,'pools',{}).get(key,[])
      if control-base<len(rows):self.open_item(rows[control-base])
      break
  def control_for(self,item):
   """The button id that opens this row (its section's pool, library_page.POOLS)."""
   key=lambda i:(i.get('props',{}).get('id'),i.get('title'))
   for name,base,slots,_ in library_page.POOLS:
    rows=[key(r) for r in getattr(self,'pools',{}).get(name,[])]
    if key(item) in rows and rows.index(key(item))<slots:return base+rows.index(key(item))
   return library_page.WORK if item.get('props',{}).get('state')=='preparing' else None
  def check(self):
   if not addon.getSettingBool('prepare_downloads'):
    if not dialog.yesno('Library status','Preparing videos for Kodi and AirPlay is turned off. Turn it on and check now?',
                        nolabel='Cancel',yeslabel='Turn on'):return
    addon.setSettingBool('prepare_downloads',True)
   self.checking=time.time();prepare_downloads.request_check(profile,inspect=True);self.refresh()
  def open_row(self,position):
   items=getattr(self,'items',[])
   if not 0<=position<len(items):return
   self.open_item(items[position])
  def open_item(self,item):
   if item['kind']=='folder':self.set_filter(item['props']['folder']);return
   if item['kind']!='row':return
   try:sheet=Details(library_page.ITEM,here,'Default','1080i')
   except RuntimeError:
    xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'),'portrait')+'/')   # a page added while Kodi runs (build 173)
    sheet=Details(library_page.ITEM,here,'Default','1080i')
   wanted=item['row']
   def fresh():
    _,view=snapshot(profile,notices.downloads,lambda:notices.uploads(profile))
    for rows in view['rows'].values():
     for r in rows:
      if r.get('id')==wanted.get('id') and (r.get('title')==wanted.get('title') or wanted.get('work_key')):return library_rows.details(r,view),r
    matches=[r for group in view['rows'].values() for r in group if wanted.get('state')=='preparing' and r.get('state') in ('preparing','ready') and r.get('title')==wanted.get('title')]
    if len(matches)==1:return library_rows.details(matches[0],view),matches[0]
    return None
   sheet.setup(library_rows.details(item['row'],self.view),item['row'],fresh)
   sheet.doModal()
   chosen=sheet.chosen;recovery=sheet.recovery;chosen_row=sheet.row;live=sheet.sheet.get('live') or {}
   if hasattr(sheet,'stop'):sheet.stop.set()
   del sheet
   if recovery:self.finish();xbmc.executebuiltin(recovery);return
   if chosen and chosen[1] in ('play','tv'):
    play(chosen_row,chosen[1]=='tv');return
   if chosen and chosen[1]=='cancel_all':
    self.cancel_all();return
   if chosen and chosen[1] in ('toggle','cancel'):
    import transfer_control
    kind=live.get('kind')
    action=chosen[1]
    if kind=='down':
     command='resume' if live.get('state')=='paused_by_you' else 'pause'
     if action=='cancel':
      if not dialog.yesno('Cancel download','Stop downloading %s and delete what has downloaded so far?'%live.get('title','this video')):return
      command='cancel'
     if live.get('id') and not notices.engine_action(command,live['id']):
      dialog.notification('Elementum','The download engine did not answer',xbmcgui.NOTIFICATION_WARNING,3000)
    elif action=='toggle':
     channel='conv' if kind in ('conv','repack') else 'up'
     transfer_control.set_paused(profile,channel,not transfer_control.paused(profile,channel))
    elif kind=='copy' and live.get('hash'):
     if dialog.yesno('Cancel download',cancel_words(live.get('title','this video'))):
      transfer_control.cancel_copy(profile,live['hash'])
    self.refresh(force=True);return
   if chosen and chosen[1]=='quicker':
    find_quicker(item['row']);return
   if chosen and chosen[1]=='now':
    # Owner (build 178): start this one now, over the one converting (which starts over later: no resume yet).
    state=prepare_downloads.load(profile);running=prepare_downloads.running_id(state)
    if running and running!=str(item['row']['id']):
     title=prepare_downloads.drivelibrary.display_title((state.get('current') or {}).get('title',''))
     if not dialog.yesno('Start converting now','Start %s now? %s stops and starts again from the beginning later.'%(item['row']['title'],title),
                         nolabel='Cancel',yeslabel='Start now'):return
   if chosen:
    label,action=chosen
    if not addon.getSettingBool('prepare_downloads'):
     if not dialog.yesno('Library status','Preparing videos for Kodi and AirPlay is turned off. Turn it on so this can happen?',
                         nolabel='Cancel',yeslabel='Turn on'):return
     addon.setSettingBool('prepare_downloads',True)
    prepare_downloads.request(profile,action,item['row']['id'])
    dialog.notification('Library status','%s: %s'%(label,item['row']['title']),xbmcgui.NOTIFICATION_INFO,2500)
    self.refresh(force=True)

 def find_quicker(row):
  """Library status › a movie that must be re-encoded › "Find a version without converting": Elementum's sources for
  the same movie or episode, only those that need no conversion, at the same quality (deck_picker.avoid_request). The
  new copy goes to Drive the usual way; the library keeps it and sends the AV1 copy to the bin (Queue.unique)."""
  try:
   info=drivelibrary.parse(row.get('name') or '')
   found=drivelibrary.artwork('tv' if info['season'] else 'movie',info['title'],info['year'],key,cache,get) if key else {}
  except Exception as error:
   import diagnostics;xbmc.log('Library status: TMDb lookup failed: %s'%diagnostics.error_text(error),xbmc.LOGWARNING);info,found={},{}
  tmdb=str((found or {}).get('tmdb_id') or '')
  if not tmdb:
   dialog.ok('Find a version without converting','TMDb did not recognise "%s", so its other versions cannot be looked up.'%row.get('title',''));return
  quality=quality_key(drivelibrary.quality(row.get('name') or ''))
  xbmcgui.Window(10000).setProperty('KodiIOS.AvoidAV1','%s|%d'%(quality,int(time.time())))
  # Owner (build 185): once a replacement is picked, this one stops converting (elementum_cloud → 'replace').
  xbmcgui.Window(10000).setProperty('KodiIOS.Replacing','%s|%d'%(row.get('id',''),int(time.time())))
  if info.get('season'):
   args='kind=episode,tvshow.tmdb_id=%s,season=%s,episode=%s,replace=1'%(tmdb,info['season'],info.get('episode') or '')
  else:args='kind=movie,tmdb=%s,replace=1'%tmdb
  xbmc.log('Library status: looking for a version of %s without conversion (%s)'%(row.get('title',''),quality or 'any quality'),xbmc.LOGINFO)
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download,%s)'%args)

 def play(row,tv):
  """A ready movie's sheet: Play (Kodi plays it from Drive) or Play on TV (the same, then the AirPlay picker)."""
  import navigation
  try:_,driveid=drivelibrary.client()
  except Exception:driveid=None
  if not driveid:dialog.notification('Library status','Sign in to Google Drive first',xbmcgui.NOTIFICATION_WARNING,3000);return
  page.finish()
  xbmc.executebuiltin('PlayMedia(%s)'%drivelibrary.play_url(driveid,row['id']))
  if tv:
   def picker():
    monitor=xbmc.Monitor()
    for _ in range(40):   # up to 20 s for playback to start, then Play on TV opens over it
     if xbmc.Player().isPlayingVideo():xbmc.executebuiltin(navigation.CAST_SCRIPT);return
     if monitor.waitForAbort(0.5):return
   threading.Thread(target=picker,daemon=True).start()
 page=Page(library_page.WINDOW,here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page

if __name__=='__main__':run(sys.argv[1:])
