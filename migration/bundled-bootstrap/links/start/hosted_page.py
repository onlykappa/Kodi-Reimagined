"""Free hosted files (board v1.2/settings-35-hosted-sources-mockups.html; a phone draws it as board v1.5/mobile-20, resources/lib/hosted_phone_page.py). Opened from
Providers (providers_clean.new_page): the list of 14, then Sootio's page or one source's page on top of it, or that one page alone.
What they say: resources/lib/hosted_view.py. Where it comes from: resources/lib/links_data.py."""
import os,sys,threading,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))      # providers_board.py (the check runner) and providers_page.py stand beside this file
import links_data
from reimagined_words import t
BACK=(9,10,92,110,216,247,257,275)
ROWS,SITES,MAIN,REPAIR,STOP,SWITCH,BACK_BUTTON=61,62,9811,9812,9813,9850,9001
STOP_AFTER=2.0      # Stop stands where Check was: a second press of the same tap must not end the check as it began

def shared():
 """What every window of one visit shares: the check that is running (the runner fills it) and the finished repair."""
 return {'running':'','stop':False,'doing':{},'note':'','order':(),'left':(),'run':(),'offline':False,'repaired':'','repairing':[],'outcomes':{},'began':-STOP_AFTER}

class Page(object):
 """One window's logic; `key` is None for the list, else the source. `ops` answers: state(checking), set_off(key, off), start(items, repair), running(), stop(),
 ago(then, now), limit(). `paint(properties, items)` draws."""
 def __init__(self,ops,state,paint,key=None,clock=time.time,steady=time.monotonic):
  self.ops,self.state,self.paint,self.key,self.clock,self.steady=ops,state,paint,key,clock,steady
  self.data=None;self.drawn=None;self.props={};self.items=[];self.fixing=None;self.fixed=None
 def note(self,what,error):
  import quiet
  quiet.note('hosted %s'%what,error)
 def checking(self):
  doing=(self.state.get('doing')or{}).get('id')
  return (doing[1],)if self.state.get('running')and doing else ()
 def running(self):
  if self.state.get('running'):return True
  try:return bool(self.ops.running())
  except Exception:return False
 def repairing(self):return bool(self.fixing)and self.state.get('running')==self.key
 def settle(self):
  """A repair that has just ended: what came of it, for the cards."""
  if not self.fixing or self.state.get('running'):return
  before,since=self.fixing;self.fixing=None
  record=next((r['record']for r in self.data['rows']if r['key']==self.key),{})
  if record.get('repair_outcome')and(record.get('repair_at')or 0)>=since-1:self.fixed=(record['repair_outcome'],before)
 def draw(self):
  """-> True when something on the window changed."""
  import hosted_view as view
  try:data=self.ops.state(self.checking())
  except Exception as error:
   self.note('state',error);return False
  self.data=data;self.settle()
  running=self.running();note=self.state.get('note')or''
  if running or note==t('Stopped'):note=''
  if self.key is None:props,items=view.list_view(data,running)
  elif self.key==view.SOOTIO:
   props,items=view.sootio_view(data,running,self.ops.ago,self.clock(),self.ops.limit(),note=note,repairing=self.repairing(),repaired=None if running else self.fixed)
  else:props,items=view.source_view(data,self.key,running,self.ops.ago,self.clock(),self.ops.limit(),note=note),[]
  if (props,items)==self.drawn:return False
  self.drawn=(props,items);self.props,self.items=props,items
  self.paint(props,items);return True
 def start(self,keys,repair=False):
  if not keys:return
  self.state['note']='';self.fixed=None
  self.ops.start([('hosted',k)for k in keys],repair)
 def row(self,key):return next(r for r in self.data['rows']if r['key']==key)
 def press(self,action):
  """-> False when the window should close, a source's key when its page should open, else True."""
  if action=='back':return False
  if not self.data:return True
  try:
   kind,_,key=action.partition(':')
   if kind=='open':return key
   if kind=='main':
    if self.running():
     if self.steady()-self.state.get('began',-STOP_AFTER)>=STOP_AFTER:self.state['stop']=True;self.ops.stop()
    elif self.key is None:self.start([r['key']for r in self.data['rows']if r.get('effective_enabled')])
    else:self.start([self.key])
   elif kind=='repair'and self.key and not self.running():
    before=self.data.get('sootio_address','');since=self.clock()
    self.start([self.key],repair=True)
    if self.state.get('running')==self.key or self.state.get('repaired')==self.key:self.fixing=(before,since)
   elif kind in('flip','switch'):
    key=key or self.key
    self.state['note']='';self.fixed=None
    self.ops.set_off(key,bool(self.row(key).get('own_enabled',True)))
  except Exception as error:self.note(action,error)
  self.draw();return True

class Ops(object):
 def __init__(self,profile,state):self.profile,self.shared,self._start=profile,state,None
 def state(self,checking):return links_data.hosted_state(self.profile,checking)
 def set_off(self,key,off):links_data.hosted_set_off(self.profile,key,off)
 def start(self,items,repair):
  if self._start is None:self._start=links_data.hosted_runner(self.profile,self.shared)
  self._start(items,repair=repair)
 def running(self):return links_data.check_running()
 def stop(self):links_data.check_stop()
 def ago(self,then,now):
  import providers_page
  return providers_page.ago(then,now)
 def limit(self):return links_data.check_limit()

def focus_for(props,control):
 """The control under the arrows after a redraw of a source's page: the two buttons become one Stop and back."""
 stop=props.get('hs.button.k')=='stop'
 if stop and control in(MAIN,REPAIR):return STOP
 if not stop and control==STOP:return MAIN
 return control

def fill(control,items,gui):
 """Put the rows in a list without losing the place: rows are changed in place while their number stays the same."""
 same=control.size()==len(items)
 at=control.getSelectedPosition()if control.size()else 0
 made=[]
 for n,item in enumerate(items):
  row=control.getListItem(n)if same else gui.ListItem()
  row.setLabel(item['label']);row.setLabel2(item['label2'])
  for name in('word','state','icon','tone','kind','sw','dim','action'):row.setProperty(name,item[name])
  if 'tall' in item:row.setProperty('tall',item['tall'])      # a phone's card is as high as its words
  made.append(row)
 if not same:
  control.reset();control.addItems(made)
  if made:control.selectItem(max(0,min(at,len(made)-1)))

def run(key=None):
 """The list of 14, or with `key` that source's page."""
 import xbmc,xbmcgui,xbmcaddon,xbmcvfs,hosted_view
 profile=xbmcvfs.translatePath('special://profile/')
 here=xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
 state=shared();ops=Ops(profile,state)
 layout=None if __import__('wide_page').wide() else __import__('hosted_phone_page')      # the same page, drawn and worded for a phone

 class Window(xbmcgui.WindowXMLDialog):
  key=None
  def onInit(self):
   if getattr(self,'logic',None) is not None:return
   self.busy=threading.Lock();self.logic=Page(ops,state,self.paint,self.key)
   self.logic.draw()
   if layout is None:self.setFocusId(ROWS if self.key is None else focus_for(self.logic.props,MAIN))      # a phone starts on Back, as its other pages do
   self.closed=threading.Event()
   threading.Thread(target=self.watch,daemon=True).start()
  def paint(self,props,items):
   if layout is not None:props,items=layout.phone(props,items,self.logic.data,self.key,ops.ago,time.time(),ops.limit())
   for name in hosted_view.KEYS:
    value=props.get(name,'')
    if value:self.setProperty(name,value)
    else:self.clearProperty(name)
   if self.key is None:fill(self.getControl(ROWS),items,xbmcgui)
   elif self.key==hosted_view.SOOTIO and items:fill(self.getControl(SITES),items,xbmcgui)
  def redraw(self):
   on=self.getFocusId()
   if self.logic.draw() and self.key is not None and focus_for(self.logic.props,on)!=on:
    try:self.setFocusId(focus_for(self.logic.props,on))
    except Exception:pass
  def watch(self):
   """A check runs in the background: the page follows it."""
   monitor=xbmc.Monitor()
   while not self.closed.wait(.7) and not monitor.abortRequested():
    if not self.busy.acquire(False):continue
    try:self.redraw()
    except Exception as error:__import__('quiet').note('hosted watch',error)
    finally:self.busy.release()
  def act(self,action):
   if not self.busy.acquire(timeout=3):return
   try:
    on=self.getFocusId()
    answer=self.logic.press(action)
    if answer is True and self.key is not None and focus_for(self.logic.props,on)!=on:self.setFocusId(focus_for(self.logic.props,on))
   finally:self.busy.release()
   if answer is False:self.close()
   elif answer is not True:
    show(answer)
    with self.busy:self.logic.drawn=None;self.logic.draw()      # what was changed there shows here at once
  def onAction(self,action):
   if action.getId() in BACK:self.act('back')
  def onClick(self,control):
   if control==BACK_BUTTON:self.close()
   elif control in(MAIN,STOP):self.act('main')
   elif control==REPAIR:self.act('repair')
   elif control==SWITCH:self.act('switch')
   elif layout is not None and layout.row_of(control):
    ident,n=layout.row_of(control);self.act(self.getControl(ident).getListItem(n).getProperty('action'))
   elif control in(ROWS,SITES):
    item=self.getControl(control).getSelectedItem()
    if item is not None and item.getProperty('action'):self.act(item.getProperty('action'))

 def show(key=None):
  if layout is not None:page=__import__('tool_windows').build(Window,layout.LIST_PAGE if key is None else layout.SOURCE_PAGE)
  else:page=Window('IOSWinHosted.xml' if key is None else 'IOSWinHostedSource.xml',here,'Default','1080i')
  page.key=key
  page.doModal()
  if getattr(page,'closed',None) is not None:page.closed.set()
  del page

 show(key)
 xbmc.log('Kodi iOS Free hosted files page closed',xbmc.LOGINFO)
