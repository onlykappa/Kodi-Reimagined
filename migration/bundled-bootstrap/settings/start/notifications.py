"""Notification center page (the bell in the hub headers): live Elementum downloads, the Google Drive upload, then
earlier messages. The layout is portrait/IOSNotifications.xml, written by portrait.py; this fills it."""
import os,re,sys,threading
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import page_wait,notice_page,notice_help,notices,prepare_downloads,transfer_artwork,drivelibrary,library_tools,transfer_control
def confirm():
 """Kodi's dialog; on Windows its yes/no is the approved card (board download-4), as the hold menu's Cancel asks (board popups-01)."""
 import win_dialogs,xbmcgui
 return win_dialogs.wrap(xbmcgui.Dialog())

ICON={'download':('download.png','330A84FF'),'drive':('circle-check.png','3330D158'),'problem':('triangle-exclamation.png','33FF453A'),
      'update':('circle-down.png','330A84FF'),'info':('circle-info.png','33FF9F0A'),'general':('bell.png','338E8E93')}
FILTER_KEYS=('all','general','downloads','problems')   # buttons 9101-9104
SLOTS,ROWS=4,15
BACK=(9,10,92,110)   # parent dir, previous menu, nav back, back
# The touch keymap makes a long press a right click (navigation.TOUCH); a right click no control takes becomes
# previous menu (10), which closed the page (owner, build 185). On a transfer card both open its menu instead.

def card_properties(downloads,uploads):
 """Window properties for the Downloading and Uploading cards (only the first SLOTS downloads have a card)."""
 props={'has.dl':'true' if downloads else '','has.up':'true' if uploads else ''}
 running=[d for d in downloads if not d['paused']]
 props['dl.summary']=(t('%d active')%len(running)) if running else (t('Paused') if downloads else '')
 for n in range(1,SLOTS+1):
  d=downloads[n-1] if n<=len(downloads) else {}
  for key in ('title','line','speed'):props['dl.%d.%s'%(n,key)]=d.get(key,'')
  props['dl.%d.pausetext'%n]=(t('Resume') if d.get('paused') else t('Pause')) if d else ''
 u=uploads[0] if uploads else {}
 for key in ('title','line'):props['up.'+key]=u.get(key,'')
 props['up.summary']=' · '.join(x for x in (u.get('folder',''),t('then off the phone')) if x) if u else ''
 return props

def transfer_card(job, running_id=''):
 """Control metadata stays with the model card so its long-press menu can cancel the right job."""
 card=dict(job,progress=job.get('pct') or 0,paused=job.get('state')=='paused_by_you')
 if job.get('kind') in ('conv','repack'):card['id']=job.get('id') or running_id
 if job.get('kind')=='copy':card.update(source='debrid',hash=job.get('hash') or '')
 return card


def model_cards(state,running_id=''):
 """Build 193: the Preparing and Uploading cards from the status model (work_state), the same words as Library status,
 Transfers and the bell. Returns (prepare card or {}, upload line or '')."""
 import work_state
 conv=work_state.job(state,'conv');copy=work_state.job(state,'up');card={}
 if conv:
  card={'title':conv['title'],'line':conv['line'],'progress':conv['pct'],'indeterminate':conv['indeterminate'] or conv['state'] not in work_state.MOVING,
        'running':conv['state'] in work_state.MOVING,'paused':conv['state']==work_state.PAUSED,'id':running_id}
 elif state and state.get('next'):
  first=state['next'][0]
  card={'title':first['title'],'progress':0,'indeterminate':False,'running':False,'id':first['id'],
        'line':t('Paused by you') if first.get('paused') else (state.get('wait') or t('Up next · #1'))}
 if card:card['queued']=len((state or {}).get('next') or [])
 return card,(copy['line'] if copy else '')

def next_text(titles,room=60):   # Kodi cuts the line short of the link (notifications_skin.LINK_W)
 """Board 5: 'Up next: Scary Movie, then Fall 2 Deadpoint ·' with the titles cut short, so the Library status link
 after it always shows."""
 if not titles:return ''
 import re
 cut=lambda t,n:t if len(t)<=n else t[:max(1,n-1)].rstrip()+'…'
 shown=[re.sub(r'\s*\((19|20)\d\d\)$','',t) for t in titles[:2]]
 budget=max(8*len(shown),room-len(t('Up next: '))-(len(t(', then ')) if len(shown)>1 else 0))
 # Each title gets an even share; room one title does not need goes to the other.
 share=budget//len(shown);spare=sum(max(0,share-len(t)) for t in shown)
 return t('Up next: ')+t(', then ').join(cut(t,share+spare) for t in shown)+' ·'

import notifications_skin as ns
from reimagined_words import t, english
IMPORT_REPORT='import_report'   # favourites_import_page.REPORT_ACTION

def ring_texture(pct):
 """C1's progress ring: the ring_00..ring_20 texture nearest the percentage."""
 try:pct=float(pct or 0)
 except (TypeError,ValueError):pct=0
 return 'ring_%02d.png'%max(0,min(20,int(round(pct/5.0))))

def message_properties(items,filter_key,now=None,posters=None):
 """Window properties for the Earlier rows under the chosen filter, and the empty state."""
 kinds=notices.FILTERS.get(filter_key,notices.KINDS);shown=fold([i for i in items if i.get('kind','info') in kinds])[:ROWS]
 props={'has.msg':'true' if shown else ''}
 import time as _time
 now_=_time.time() if now is None else now
 today=_time.localtime(now_)[:3]
 last_section=None
 for n in range(1,ROWS+1):
  i=shown[n-1] if n<=len(shown) else {}
  glyph,tint=ICON.get(i.get('kind'),ICON['info']) if i else ('','')
  if i and i.get('action')==IMPORT_REPORT:glyph,tint=('star.png','33FFD60A')   # mockup N: the Favourites star
  if i and re.match(r'(?i)add-?ons?\b',str(i.get('title') or '')):glyph,tint=('circle-down.png','33BF5AF2')   # mockup A: add-on updates are purple
  # Build 194 (board 5): one grouped card; the tile is the kind's colour at 18 %, its glyph the full colour.
  pos='' if not i else 'only' if len(shown)==1 else 'first' if n==1 else 'last' if n==len(shown) else 'mid'
  help_=notice_help.explain(i) if i else {'title':'','line':'','fixes':[],'good':True}
  fixable=bool(i and i.get('kind')=='problem' and help_['fixes'] and help_['fixes'][0][2] not in ('share_log',))
  props.update({'msg.%d.fix'%n:t('Fix') if fixable else t('Review') if i and i.get('action')==IMPORT_REPORT and 'need a look' in english(i.get('text') or '') else ''})
  props.update({'msg.%d.title'%n:help_['title'] if i else '','msg.%d.text'%n:(help_['line'] or i.get('text','')) if i else '','msg.%d.ago'%n:notices.ago(i['time'],now) if i else '',
                'msg.%d.icon'%n:glyph,'msg.%d.tint'%n:('2E'+tint[2:]) if tint else '','msg.%d.glyph'%n:('FF'+tint[2:]) if tint else '',
                'msg.%d.tone'%n:{'0A84FF':'blue','30D158':'green','FF453A':'red','FF9F0A':'orange','8E8E93':'grey','FFD60A':'yellow','BF5AF2':'purple'}.get(tint[2:] if tint else '',''),
                'msg.%d.pos'%n:pos,'msg.%d.unread'%n:'true' if i and not i.get('was_read') else '',
                'msg.%d.poster'%n:(posters(notice_help.poster_name(i)) or '') if (i and posters and notice_help.poster_name(i)) else ''})
  # C1: the row's height parts (title lines, text lines), the folded-repeat chip and the Today / Earlier headings.
  folded=int(i.get('folded') or 1) if i else 1
  title=props['msg.%d.title'%n];text=props['msg.%d.text'%n]
  chip='\u00d7%d'%folded if folded>1 and not re.match(r'\d+ add-on updates',title) else ''
  section=('TODAY' if _time.localtime(float(i.get('time') or 0))[:3]==today else 'EARLIER') if i else ''
  props.update({'msg.%d.tl'%n:str(ns.lines_in(title,40,ns.TITLE_W-(ns.CHIP_W if chip else 0),3) or 1) if i else '',
                'msg.%d.ll'%n:str(ns.lines(text,ns.TEXT_CHARS,4)) if i and text else '',
                'msg.%d.count'%n:chip,
                'msg.%d.section'%n:t(section) if section and section!=last_section else ''})
  if section:last_section=section
 # C1: Today and Earlier are separate cards, so a row is first / last within its own section.
 secs=[('TODAY' if _time.localtime(float(i.get('time') or 0))[:3]==today else 'EARLIER') for i in shown]
 for n,sec in enumerate(secs,1):
  prev=secs[n-2] if n>1 else None;nxt=secs[n] if n<len(secs) else None
  props['msg.%d.pos'%n]='only' if prev!=sec and nxt!=sec else 'first' if prev!=sec else 'last' if nxt!=sec else 'mid'
 return props,shown

def filter_counts(items):
 """{'count.all': '14', 'count.general': '5', ...}: how many rows each filter shows (repeats folded, as the list shows them), for the Windows page's filter column."""
 return {'count.'+key:str(len(fold([i for i in items if i.get('kind','info') in kinds]))) for key,kinds in notices.FILTERS.items()}

def with_way(items,profile):
 """The notices, those of failed downloads from before they carried their way to Try again with it."""
 try:
  import pc_downloads,transfer_rows
  jobs=pc_downloads.load(transfer_rows._state_dir(profile))['jobs']
  return [dict(i,action=notice_help.download_action(i,jobs) or i.get('action','')) for i in items]
 except Exception as error:_quiet('notifications:way',error);return items

def fold(items):
 """C1: the same notice again (same kind, title and text) joins the newest one as a count ("×2"), read once all are."""
 out,seen=[],{}
 for i in items:
  k=(i.get('kind'),i.get('title'),i.get('text'))
  if k in seen:
   first=seen[k];first['folded']=int(first.get('folded') or 1)+1
   if not i.get('was_read'):first['was_read']=False
   continue
  i=dict(i);seen[k]=i;out.append(i)
 return out

KIND_WORDS={'download':'Downloads','drive':'Google Drive','problem':'Problem','update':'Update','info':'Kodi iOS','general':'General'}
NO_LOG='Kodi wrote nothing else about this around that time.'

def short(text):
 """Log text for a phone screen: app folders cut to their last parts."""
 import re
 return re.sub(r'/(?:private/)?var/(?:mobile|containers)/\S*?/((?:[^/\s"]+/)?[^/\s"]+)(?=["\s,:)]|$)',r'…/\1',str(text))

def sheet_drop(props):
 """How far the sheet comes down so it is as tall as its parts (N2), in notice_page.DROP_STEP steps: the head (taller with a poster), the banner, what happened, the list,
 the timeline and the fixes with Technical details. A page longer than the sheet gets '0' and scrolls."""
 content=270+(notice_page.POSTER_EXTRA if props.get('poster') else 0)+(notice_page.BANNER_H if props.get('banner.title') else 0)+(380 if not props.get('compact') else 230)
 content+=(86+notice_page.LIST_H*sum(1 for n in range(4) if props.get('list.%d.title'%n))) if props.get('list.title') else 0
 content+=230 if props.get('tl.1.text') else 0
 rows=sum(1 for k in ('fix0','fix1','fix2') if props.get(k+'.label'))+(1 if props.get('tech.available') else 0)
 content+=24+150*rows
 room=1780-90-content
 return str(room//notice_page.DROP_STEP*notice_page.DROP_STEP) if room>=notice_page.DROP_STEP else '0'

def detail_properties(item,records,now=None,profile=None,posters=None,waiting=None):
 """Window properties for the details sheet (portrait/IOSNoticeDetail.xml) and its log rows [(label, label2, level)]."""
 import time as _time
 glyph,tint=ICON.get(item.get('kind'),ICON['info'])
 records=notices.relevant(item,records)   # only the lines about this notice
 worst=next((r for level in ('error','fatal','warning') for r in reversed(records) if r['level']==level),None)
 props={'title':item.get('title',''),'icon':glyph,'tint':tint,
        'ago':' · '.join(x for x in (t(KIND_WORDS.get(item.get('kind'),'Kodi iOS')),notices.ago(item['time'],now) if item.get('time') else '') if x),
        'nolog':'' if records else t(NO_LOG)}
 # DEC-046 (boards G/H): plain words, "nothing was lost", the fixes, Technical details' facts.
 import notice_help
 # N2 (owner-approved, docs/design/build442-mockups.html; ISSUE-319): up to three timed steps (notice_models).
 help_=notice_help.detail_model(item,records,profile=profile)
 tone={'blue':'FF0A84FF','orange':'FFFF9F0A','green':'FF30D158'}
 for n in range(1,4):
  step=help_['timeline'][n-1] if n<=len(help_['timeline']) else {}
  props.update({'tl.%d.time'%n:str(step.get('time') or ''),'tl.%d.text'%n:str(step.get('text') or ''),
                'tl.%d.tint'%n:tone.get(step.get('colour_kind'),'FF8E8E93') if step else ''})
 props.update(title=help_['title'],happened=help_['happened'],safe=help_['safe'],good='true' if help_['good'] and not help_.get('generic') else '',
              tint=('FF30D158' if help_['good'] and not help_.get('generic') else 'FFFF9F0A' if help_['warn'] else tint),
              compact='' if (help_['safe'] or len(str(help_['happened']))>110) else 'true')
 name=notice_help.poster_name(item)
 props['poster']=(posters(name) or '') if (posters and name) else ''
 # Mockups C to I: a banner for the state (waiting / needs you / done), and a short list (what is waiting, what is new, what to try).
 tones={'orange':('FFFF9F0A','circle-info.png'),'red':('FFFF453A','triangle-exclamation.png'),'green':('FF30D158','circle-check.png')}
 banner=help_.get('banner')
 color,bicon=tones.get(banner[0],('','')) if banner else ('','')
 props.update({'banner.title':banner[1] if banner else '','banner.text':banner[2] if banner else '','banner.tint':('26'+color[2:]) if color else '',
               'banner.color':color,'banner.icon':bicon})
 listing=help_.get('list')
 if not listing and waiting and re.search(r'(?i)sign in to google drive',english(item.get('title'))):
  rows=waiting()
  if rows:listing=(t('WAITING FOR IT \u00b7 %d')%len(rows),[(head,sub,'') for head,sub in rows[:4]])
 props['list.title']=listing[0] if listing else ''
 for n in range(4):
  head,sub,_=listing[1][n] if listing and n<len(listing[1]) else ('','','')
  props.update({'list.%d.title'%n:head,'list.%d.sub'%n:sub,
                'list.%d.poster'%n:(posters(notice_help.poster_name({'kind':'problem','text':head+': '})) or '') if (head and posters and listing and listing[0].startswith(('WAITING',t('WAITING FOR IT \u00b7 %d').split('\u00b7')[0]))) else ''})
 rows=[n for n in range(4) if props.get('list.%d.title'%n)]
 for n in range(4):props['list.%d.pos'%n]='' if n not in rows else 'only' if len(rows)==1 else 'first' if n==rows[0] else 'last' if n==rows[-1] else 'mid'
 if help_['good'] and not help_.get('generic'):props['icon']='circle-check.png'
 for n in range(3):
  label,sub,action=help_['fixes'][n] if n<len(help_['fixes']) else ('','','')
  props.update({'fix%d.label'%n:label,'fix%d.action'%n:action})
  props['fix%d.sub'%n]=sub
 props['tech.available']='' if help_['good'] and not help_.get('generic') and not records else 'true'
 # N2 board: the fixes and Technical details are one grouped list; each row's place gives its rounded ends.
 props.update({'tech.label':t('Technical details') if props['tech.available'] else '',
               'tech.sub':t('What the app logged \u00b7 Share log') if props['tech.available'] else ''})
 props['drop']=sheet_drop(props)
 shown=[k for k in ('fix0','fix1','fix2','tech') if props.get(k+'.label')]
 for k in ('fix0','fix1','fix2','tech'):
  props[k+'.pos']='' if k not in shown else 'only' if len(shown)==1 else 'first' if k==shown[0] else 'last' if k==shown[-1] else 'mid'
 for n,(label,value) in enumerate((notice_help.facts(item,[{'text':notices.plain_record(r)} for r in records])+[('','')]*5)[:5]):
  props.update({'fact%d.label'%n:label,'fact%d.value'%n:value})
 rows=[]
 for r in reversed(records):     # newest first, as the messages are
  count=r.get('count',1)
  when=_time.strftime('%H:%M:%S',_time.localtime(r['time']))
  rows.append((short(notices.plain_record(r)),'%s · %s%s'%(when,r['level'].capitalize(),t(' · %d times')%count if count>1 else ''),
               r['level'] if r['level'] in ('error','warning') else 'info'))
 return props,rows

def waiting_rows(profile):
 """What waits on a stopped Google Drive sign-in: [(title, what it is waiting to do)] from the copy queue, each video once."""
 try:
  import debrid_drive
  seen,rows=set(),[]
  for j in debrid_drive.load(profile).get('jobs',[]):
   title=str(j.get('title') or '').strip()
   if j.get('status') in ('done','failed') or not title or title.lower() in seen:continue
   seen.add(title.lower());rows.append((title,t('Copy to Google Drive')))
  return rows
 except Exception:return []

def records_for(profile,item,log_path=None):
 """The kodi.log records kept for a message; for one from before they were kept, read now from this launch's log."""
 if 'log' in item:return notices.log_of(profile,item)
 if not log_path:return []
 try:
  with open(log_path,'rb') as handle:
   handle.seek(0,2);size=handle.tell();handle.seek(max(0,size-2*1024*1024))
   return notices.excerpt(notices.parse_log(handle.read().decode('utf-8','replace')),item.get('time',0),item.get('title',''))
 except OSError:return []

def run():
 import xbmc,xbmcgui,xbmcvfs,xbmcaddon
 profile=xbmcvfs.translatePath('special://profile/')
 home=os.path.dirname(os.path.abspath(__file__))
 log_path=os.path.join(xbmcvfs.translatePath('special://logpath/'),'kodi.log')

 class Detail(xbmcgui.WindowXMLDialog):
  def setup(self,props,rows):
   self.props,self.rows,self.chosen=props,rows,False
  def onInit(self):
   for key,value in self.props.items():self.setProperty(key,value)
   items=[]
   for label,label2,level in self.rows:
    li=xbmcgui.ListItem(label,label2);li.setProperty('level',level);items.append(li)
   try:
    listing=self.getControl(notice_page.LOG);listing.reset();listing.addItems(items)
   except Exception as error:_quiet('notifications:detail',error)
   if os.name=='nt' and self.props.get('fix0.action'):   # the marker starts on the main button: it stood on the X, and Enter closed the sheet of a person who read the coloured Open as chosen
    try:self.setFocusId(notice_page.ACTION)
    except Exception as error:_quiet('notifications:focus',error)
  def onAction(self,action):
   if action.getId() in BACK:self.close()
  def onClick(self,control):
   fix={notice_page.ACTION:0,notice_page.FIX1:1,notice_page.FIX2:2}.get(control)
   if fix is not None and self.props.get('fix%d.action'%fix):
    self.chosen=self.props['fix%d.action'%fix];self.close()
   elif control==notice_page.TECH:self.setProperty('tech','true')
   elif control==notice_page.TECH+100:self.setProperty('tech','')
   elif control==notice_page.SHARE:self.chosen='share_log';self.close()
   elif control==notice_page.LOG:
    index=self.getControl(notice_page.LOG).getSelectedPosition()
    if 0<=index<len(self.rows):__import__('text_reader').show(self.rows[index][1],self.rows[index][0])   # Windows: the text reader (board popups-04)
   elif control in (notice_page.CLOSE,notice_page.DIM):self.close()

 class Page(xbmcgui.WindowXMLDialog):
  def onInit(self):
   items=notices.load(profile)
   # The blue dot marks what was new when the page opened; everything counts as read from now on.
   self.items=[dict(i,was_read=i.get('read',False)) for i in with_way(items,profile)];notices.mark_all_read(profile)
   xbmcgui.Window(10000).setProperty('Notices.Unread','')
   import live_window
   self.guard=live_window.Guard(self)   # ISSUE-123: controls only while this page is open
   self.filter='all';self.shown=[];self.downloads=[];self.lock=threading.Lock();self.stop=threading.Event()
   self.attempted=set()
   try:self.artkey=drivelibrary.tmdb_key(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')))
   except Exception:self.artkey=''
   self.show_messages();self.refresh()
   threading.Thread(target=self.loop,daemon=True).start()
   threading.Thread(target=self.art_loop,daemon=True).start()
  def set_all(self,props):
   for key,value in props.items():self.setProperty(key,value)
  def poster_of(self,name):
   """A film or show's poster already on the phone (transfer_artwork's cache); '' until it has been fetched."""
   try:return transfer_artwork.describe(name,drivelibrary.load_json(transfer_artwork.cache_path(profile),{}))['poster'] or ''
   except Exception:return ''
  def show_messages(self):
   props,self.shown=message_properties(self.items,self.filter,posters=self.poster_of)
   props['filter']=self.filter;props.update(filter_counts(self.items));self.set_all(props);self.update_empty()
   self.poster_names=[notice_help.poster_name(i) for i in self.shown if notice_help.poster_name(i)]
  def show_posters(self):
   """Posters arrive after the page is open (art_loop): set the rows' once they are there."""
   for n,item in enumerate(self.shown,1):
    name=notice_help.poster_name(item)
    if name:
     path=self.poster_of(name)
     if path!=self.getProperty('msg.%d.poster'%n):self.setProperty('msg.%d.poster'%n,path)
  def update_empty(self):
   live=self.filter in ('all','downloads') and (self.getProperty('has.dl') or self.getProperty('has.up') or self.getProperty('has.prepare'))
   self.setProperty('empty','' if (self.shown or live) else 'true')
  def refresh(self):
   with self.lock:
    show_live=self.filter in ('all','downloads')
    import work_state
    if show_live:      # the PC's service never writes the engine's rows into the model: read them here (as Library status does)
     import library_status
     torrents=library_status._pc_torrents(notices.downloads)
     model=work_state.current(profile) if torrents is None else work_state.current(profile,torrents=torrents)
    else:model=None
    jobs=(model or {}).get('jobs') or []
    self.downloads=[transfer_card(j) for j in jobs if j['kind']=='down']
    ups=[transfer_card(j) for j in jobs if j['kind'] in ('copy','upload')]
    # Owner (2026-11-12): the bell showed 1 running with its ring while this page said RUNNING NOW over nothing: the job
    # was Google Drive's library check ('check'), which the bell counts and this page had no card for. It shows in
    # the preparing card's place.
    conv=work_state.job(model,'conv') or work_state.job(model,'check')
    current=transfer_card(conv,prepare_downloads.running_id(prepare_downloads.load(profile))) if conv else {}
    self.ups,self.current=ups,current
    self.setProperty('live','true' if jobs else '')
    self.setProperty('live.count',str(len(jobs)) if jobs else '')      # the Windows page's "Working now: N" card (noticepage.py)
    self.setProperty('has.prepare','true' if current else '')
    self.setProperty('has.dl','true' if self.downloads else '')
    self.setProperty('has.up','true' if ups else '')
    cache=drivelibrary.load_json(transfer_artwork.cache_path(profile),{})
    pairs=[('dl.%d.'%(n+1),self.downloads[n] if n<len(self.downloads) else {}) for n in range(SLOTS)]
    import notifications_skin
    # Owner (build 356): the pill said "3 running" while this page showed one copy: every copy lane has its card.
    copies=['up.']+['up.%d.'%k for k in range(2,notifications_skin.COPIES+1)]
    pairs += [(pre,ups[n] if n<len(ups) else {}) for n,pre in enumerate(copies)]+[('prepare.',current)]
    self.artnames=[j.get('name') or j['title'] for j in jobs]+list(getattr(self,'poster_names',[]))
    self.show_posters()
    bars={pre:bar for pre,_,bar in notifications_skin.cards()}
    # C1: the running rows are one grouped card: first / mid / last in page order (notifications_skin.cards()).
    live=[pre for pre,_,_ in notifications_skin.cards() if dict(pairs).get(pre)]
    for pre,_,_ in notifications_skin.cards():
     self.setProperty(pre+'pos','' if pre not in live else 'only' if len(live)==1 else 'first' if pre==live[0] else 'last' if pre==live[-1] else 'mid')
    for pre,j in pairs:
     self.setProperty(pre+'ring',ring_texture(j.get('pct')) if j else '')
     for key in ('title','line'):self.setProperty(pre+key,str(j.get(key,'')))
     self.setProperty(pre+'pct',str(j.get('pct') or 0))
     if pre in bars:self.percent(bars[pre],j.get('pct') or 0)
     self.setProperty(pre+'tint',j.get('tint','') if j.get('state')=='slowed' else j.get('tint_now',''))   # board 5: slowed still moves
     self.setProperty(pre+'poster',transfer_artwork.describe(j.get('name') or j.get('title',''),cache)['poster'] if j else '')
    titles=[j['title'] for j in (model or {}).get('next') or []]
    self.setProperty('next.text',next_text(titles))
    self.update_empty()
  def percent(self,control,value):
   self.guard.percent(control,value or 0)
  def loop(self):
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,1):
    if self.stop.is_set():break
    try:self.refresh()
    except Exception as error:_quiet('notifications:76',error)
  def art_loop(self):
   import urllib.request
   import web_name
   def get(url):
    with web_name.urlopen(url,timeout=8) as response:return response.read(1024*1024)
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,2):
    try:transfer_artwork.hydrate(profile,list(self.artnames),self.artkey,get,lambda:not self.stop.is_set(),self.attempted)
    except Exception as error:_quiet('notifications:artwork',error)
  def onAction(self,action):
   import time,gesture_note,hold_menu
   if not hasattr(self,'_gestures'):self._gestures=gesture_note.Tracker(lambda text:__import__('xbmc').log(text,__import__('xbmc').LOGINFO))
   self._gestures.feed(action)
   code=action.getId()
   if hold_menu.pressed(action):
    card=transfer_control.card_of(self.getFocusId(),SLOTS)
    if card:
     # One long press can arrive as both actions: the second one, just after the menu, does nothing.
     if time.time()-getattr(self,'menu_done',0)<1.5:return
     self.menu_done=time.time()   # before the menu too: the second action comes while it opens (Favourites on Android, 2027-01-01)
     if self.long_press(*card):self.menu_done=time.time();return
   if code in BACK:self.finish()
  def long_press(self,kind,n):
   """The menu for a held transfer card: pause / resume, cancel, the speed graph. False when the card is empty."""
   if kind=='down':item=self.downloads[n] if n<len(self.downloads) else None
   elif kind=='up':item=self.ups[n] if n<len(getattr(self,'ups',None) or []) else None
   else:item=getattr(self,'current',None) or None
   if not item or item.get('kind')=='check':return False   # the Drive library check has nothing to pause or cancel
   queued=len(transfer_control.unfinished_copies(profile)) if kind=='up' else 0
   rows=transfer_control.menu(kind,item,transfer_control.paused(profile,'up'),transfer_control.paused(profile,'conv'),queued)
   import hold_menu   # Windows: our card (board popups-01); the phone: Kodi's menu
   pick=hold_menu.pick(item.get('title') or '',hold_menu.line(kind,dict(item,paused=item.get('paused') or (kind=='conv' and transfer_control.paused(profile,'conv'))),queued),rows)
   if 0<=pick<len(rows):self.act(kind,item,rows[pick][1])
   return True
  def act(self,kind,item,action):
   import transfers
   title=item.get('title','') or t('this video')
   if action=='speed':transfers.run([kind]);return
   if kind=='down':
    if action=='toggle':command='resume' if item.get('paused') else 'pause'
    elif confirm().yesno(t('Cancel download'),t('Stop downloading %s and delete what has downloaded so far?')%title):command='cancel'
    else:return
    if not notices.engine_action(command,item['id']):xbmcgui.Dialog().notification('Elementum',t('The download engine did not answer'),xbmcgui.NOTIFICATION_WARNING,3000)
   elif action=='toggle':
    now=not transfer_control.paused(profile,kind);transfer_control.set_paused(profile,kind,now)
    words={'up':(t('Uploads paused'),t('Uploads resumed')),'conv':(t('Converting paused'),t('Converting resumed'))}[kind]
    xbmcgui.Dialog().notification('Kodi iOS',words[0] if now else words[1],xbmcgui.NOTIFICATION_INFO,2500)
   elif action=='cancel_all':
    n=len(transfer_control.unfinished_copies(profile))
    if confirm().yesno(t('Cancel all downloads'),t('Stop the copy running now and remove all %d downloads to Google Drive from the queue? '
                              'Videos already on Google Drive stay.')%n):
     done=transfer_control.cancel_all_copies(profile)
     xbmcgui.Dialog().notification('Kodi iOS',t('%d downloads cancelled')%done,xbmcgui.NOTIFICATION_INFO,3000)
   elif kind=='up':
    if confirm().yesno(t('Cancel download'),t('Stop copying %s from AllDebrid to Google Drive? What has been copied so far is dropped.')%title):
     transfer_control.cancel_copy(profile,item['hash'])
   elif kind=='conv':
    if confirm().yesno(t('Cancel conversion'),t('Stop converting %s? It stays in your library as it is and plays on this iPhone. Library status can convert it later for Play on TV.')%title):
     prepare_downloads.request(profile,'keep',item['id'])
   self.refresh()
  def finish(self):
   self.stop.set();self.guard.close()
  def run_fix(self,item,action):
   """DEC-046: a fix from the sheet or the row's Fix button: the notice's own action, a page, or retry the copies."""
   import notice_help
   if not action:return
   if action=='notice':
    if item.get('action'):self.finish();xbmc.executebuiltin(item['action'])
    return
   if action=='retry_copies':
    import debrid_drive
    n=debrid_drive.retry_failed(profile)
    xbmcgui.Dialog().notification('Kodi iOS',t('%d download back in line' if n==1 else '%d downloads back in line')%n if n else t('Nothing to try again'),xbmcgui.NOTIFICATION_INFO,3000)
    return
   builtin=notice_help.FIX_ACTIONS.get(action)
   if builtin:self.finish();xbmc.executebuiltin(builtin)
  def report_row(self,n):
   """True when message n is a finished import's: its report page opens (favourites_import_page report)."""
   if not 0<n<=len(self.shown) or self.shown[n-1].get('action')!=IMPORT_REPORT:return False
   self.finish();xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,favourites_import_page,report)')
   return True
  def onClick(self,control):
   if 9700<control<=9700+ROWS or 9800<control<=9800+ROWS:control=9500+control%100   # a row's text and end parts open it like its title part (notifications_skin.message)
   if control==9001:self.finish()
   elif (9600<control<=9600+ROWS or 9501<=control<=9500+ROWS) and self.report_row(control%100):
    pass   # mockup N (owner, 2026-11-15): the import's message opens the report page
   elif 9600<control<=9600+ROWS:
    # DEC-046 board G3: a problem row's Fix button runs its main fix.
    n=control-9600
    if n<=len(self.shown):
     import notice_help
     fixes=notice_help.explain(self.shown[n-1])['fixes']
     if fixes:self.run_fix(self.shown[n-1],fixes[0][2])
   elif control==9002:
    notices.clear(profile);self.items=[];self.show_messages()
   elif 9101<=control<9101+len(FILTER_KEYS):
    self.filter=FILTER_KEYS[control-9101];self.show_messages();self.refresh()
   elif 9411<=control<=9410+SLOTS or 9421<=control<=9420+SLOTS:
    n=control%10
    if n>len(self.downloads):return
    d=self.downloads[n-1]
    if control<9420:command='resume' if d['paused'] else 'pause'
    elif confirm().yesno(t('Cancel download'),t('Stop downloading %s and delete what has downloaded so far?')%d['title']):command='cancel'
    else:return
    if not notices.engine_action(command,d['id']):xbmcgui.Dialog().notification('Elementum',t('The download engine did not answer'),xbmcgui.NOTIFICATION_WARNING,3000)
    self.refresh()
   elif control==9440:
    import library_status;library_status.run()
   elif 9460<=control<=9465:
    if control==9460:self.long_press('conv',0)
    elif control==9461:self.long_press('up',0)
    else:self.long_press('down',control-9462)
   elif control in (9432,9433) or 9436<=control<=9435+SLOTS or 9441<=control<=9445:
    # Owner: the speed graph shows only when a transfer card is tapped.
    import transfers;transfers.run(['up' if control==9432 or control>=9441 else 'conv' if control==9433 else 'down'])
   elif 9501<=control<=9500+ROWS:
    # Owner (build 159): a message opens its details and its part of kodi.log; its own action (if any) is a button there.
    n=control-9500
    if n>len(self.shown):return
    item=self.shown[n-1]
    if library_tools.airplay_notice(item):
     # An AirPlay message opens the AirPlay check: the last Play on TV as steps, and what to try.
     import tool_windows;tool_windows.open_airplay(profile);return
    sheet=Detail(notice_page.SHEET,home,'Default','1080i')
    sheet.setup(*detail_properties(item,records_for(profile,item,log_path),profile=profile,posters=self.poster_of,waiting=lambda:waiting_rows(profile)))
    sheet.doModal();chosen=sheet.chosen;del sheet
    self.run_fix(item,chosen)

 page=Page('IOSNotifications.xml',home,'Default','1080i')
 import page_cover
 with page_cover.covering():   # the window under this opaque page stops drawing while it is open
     page.doModal()
 page.stop.set() if hasattr(page,'stop') else None
 del page

def _quiet(where,error,_seen=set()):
 """Log an error that is deliberately not shown on screen, once per place and kind (loops run every second)."""
 key=(where,type(error).__name__)
 if key in _seen:return
 _seen.add(key)
 try:
  import xbmc,diagnostics;xbmc.log('Kodi iOS %s: %s: %s'%(where,type(error).__name__,diagnostics.error_text(error)),xbmc.LOGWARNING)
 except Exception:pass

if __name__=='__main__':run()
