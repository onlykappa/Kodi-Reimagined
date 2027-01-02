"""Link history, which shows the links (board v1.2/settings-36-link-history-mockups.html; on a phone v1.5/mobile-21,
resources/lib/link_history_phone_page.py). Opened from Providers (providers_clean.new_page).
Argument: none for Link history, 'all' or 'all:g|r|y' for All links, 'links:<section>:<key>[:g|r|y]' for one provider's links. What the pages say:
resources/lib/link_history_view.py. Where it comes from: resources/lib/links_data.py."""
import os,sys,threading,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))      # providers_board.py, providers_page.py and providers_clean.py stand beside this file
import links_data
from reimagined_words import t
BACK=(9,10,92,110,216,247,257,275)
FIVE,LIST,PROVIDERS=63,61,62      # the three lists
MAIN,VIEW,BACK_BUTTON=71,70,9001
MENU=(9851,9852,9853,9854)        # All, Working, Broken, Not checked; on one link: Open the film page, Remove from history
FILTER_STATE={'':None,'g':'working','r':'broken','y':''}
PAGE=50                           # how many rows are read at a time; the next are read as the ring comes near the end
STOP_AFTER=2.0                    # Stop stands where Check was: a second press of the same tap must not end the check as it began

def start_of(argument):
 """(screen, filter, provider) for the RunScript argument."""
 parts=(argument or '').split(':')
 if parts[0]=='all':return 'all',parts[1] if len(parts)>1 and parts[1] in FILTER_STATE else '',''
 if parts[0]=='links' and len(parts)>2:return 'all',parts[3] if len(parts)>3 and parts[3] in FILTER_STATE else '',parts[2]
 return 'home','',''

def shared():
 return {'running':'','stop':False,'doing':{},'note':'','links_left':None,'began':-STOP_AFTER}

class Page(object):
 """One window's logic. screen: 'home' | 'all' | 'link'. `ops` answers: count(provider, state), rows(offset, count, provider, state), one(title, link), remove(link),
 ever(), names(), ago(then, now), check(title, link, only), stop(), stamp(). `paint(properties, items)` draws."""
 def __init__(self,ops,state,paint,screen='home',chosen='',provider='',link=None,clock=time.time,steady=time.monotonic):
  self.ops,self.state,self.paint,self.screen,self.chosen,self.provider,self.link=ops,state,paint,screen,chosen,provider,link
  self.clock,self.steady=clock,steady
  self.wanted=PAGE;self.top=1;self.caption=True;self.drawn=None;self.props={};self.items=[];self.gone=False;self.total=0
 def note(self,what,error):
  import quiet
  quiet.note('link history %s'%what,error)
 def counts(self):
  return {tone:self.ops.count(self.provider or None,FILTER_STATE[tone])for tone in ('g','r','y')}
 def read(self):
  import link_history_view as view
  names=self.ops.names()
  if self.screen=='link':
   full=self.ops.one(*self.link)
   if full is None:
    self.gone=True;return None
   return view.one(full,names,self.state,self.ops.ago,self.clock())
  counts=self.counts()
  if self.screen=='home':
   ever,older=self.ops.ever()
   return view.home(counts,ever,older,self.ops.rows(0,view.HOME_ROWS,None,None)[1],names,self.state)
  rows=self.ops.rows(0,self.wanted,self.provider or None,FILTER_STATE[self.chosen])[1]
  self.total=counts[self.chosen] if self.chosen else sum(counts.values())
  named=names.get(self.provider,('',self.provider))[1] if self.provider else ''
  return view.all_links(counts,self.chosen,rows,names,self.state,named,self.top)
 def draw(self):
  """-> True when something on the window changed."""
  try:got=self.read()
  except Exception as error:
   self.note('read',error);return False
  if got is None or got==self.drawn:return False
  self.drawn=got;self.props,self.items=got
  self.paint(*got);return True
 def moved(self,at):
  """The ring stands on row `at` (from 0) of All links: the caption follows, and more rows are read near the end."""
  import link_history_view as view
  if self.screen!='all' or not self.items:return
  top=self.top
  if at+1<self.top:self.top=at+1
  elif at+1>self.top+view.LIST_ROWS-1:self.top=at+2-view.LIST_ROWS
  if len(self.items)<self.total and len(self.items)>=self.wanted and at>len(self.items)-3*view.LIST_ROWS:
   self.wanted+=PAGE;self.draw()
  elif self.top!=top and self.caption:      # a phone's list has no "1 TO 7 OF 213" above it
   self.props['lh.cap']=view.cap_of(self.top,self.total);self.paint(self.props,self.items)
 def press(self,action):
  """-> False to close the window, ('all', filter) or ('link', (title, link)) to open a page, ('film', title), ('provider', argument), else True."""
  if action=='back':return False
  try:
   kind,_,rest=action.partition(':')
   if kind=='filter':
    if self.screen=='home':return ('all',rest)
    if rest!=self.chosen:
     self.chosen,self.wanted,self.top=rest,PAGE,1;self.state['note']=''
   elif kind=='view':return ('all','')
   elif kind=='link':
    title,_,link=rest.partition('|')
    return ('link',(title,link))
   elif kind=='main':
    if self.state.get('running'):      # a check from another window: ops.check says so
     if self.steady()-self.state.get('began',-STOP_AFTER)>=STOP_AFTER:self.state['stop']=True;self.ops.stop()
    elif self.screen=='link':self.ops.check(self.link[0],self.link[1],None)
    else:self.ops.check('','',self.provider or None)
   elif kind=='film':return ('film',self.link[0])
   elif kind=='remove':
    self.ops.remove(self.link[1]);return False
   elif kind=='provider':
    section,_,key=rest.partition(':')
    return ('provider','%s:%s'%(section,key))
  except Exception as error:self.note(action,error)
  self.draw();return True

def action_for(screen,control):
 """What a button of a window does; '' for none."""
 if control==MAIN:return 'main'
 if control==VIEW:return 'view'
 if control in MENU:
  n=MENU.index(control)
  if screen=='link':return ('film','remove')[n] if n<2 else ''
  return 'filter:%s'%('','g','r','y')[n]
 return ''

class Ops(object):
 def __init__(self,profile,state):self.profile,self.state,self._names=profile,state,None
 def count(self,provider,state):return links_data.history_count(self.profile,provider,state)
 def rows(self,offset,count,provider,state):return links_data.history_rows(self.profile,offset,count,provider,state)
 def one(self,title,link):return links_data.history_one(self.profile,title,link)
 def remove(self,link):links_data.history_remove(self.profile,link)
 def ever(self):return links_data.history_ever(self.profile)
 def names(self):
  if self._names is None:self._names=links_data.provider_names(self.profile)
  return self._names
 def check(self,title,link,only):links_data.check_links(self.profile,self.state,title,link,only)
 def stop(self):links_data.check_stop()
 def stamp(self):return links_data.history_stamp(self.profile)
 def ago(self,then,now):
  import providers_page
  return providers_page.ago(then,now)

def fill(control,items,gui):
 """Put the rows in a list without losing the place."""
 same=control.size()==len(items);last=len(items)-1
 at=control.getSelectedPosition()if control.size()else 0
 made=[]
 for n,item in enumerate(items):
  row=control.getListItem(n)if same else gui.ListItem()
  row.setLabel(item['label']);row.setLabel2(item['label2'])
  for name in('word','tone','tag','tagw','action'):row.setProperty(name,item[name])
  row.setProperty('last','1' if n==last else '')
  made.append(row)
 if not same:
  control.reset();control.addItems(made)
  if made:control.selectItem(max(0,min(at,len(made)-1)))

WINDOWS={'home':('IOSWinLinks.xml',FIVE),'all':('IOSWinAllLinks.xml',LIST),'link':('IOSWinLink.xml',PROVIDERS)}

def run(argument=''):
 import xbmc,xbmcgui,xbmcaddon,xbmcvfs,link_history_view as view
 look=None
 if not __import__('wide_page').wide():import link_history_phone_page as look
 profile=xbmcvfs.translatePath('special://profile/')
 here=xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
 state=shared();ops=Ops(profile,state)
 leaving={}      # where to go once every window of this page is closed

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   if getattr(self,'logic',None) is not None:return
   self.busy=threading.Lock();screen,chosen,provider,link=self.what
   self.list=WINDOWS[screen][1]
   self.logic=Page(ops,state,self.paint,screen,chosen,provider,link)
   self.logic.caption=not look
   self.logic.draw()
   self.aim()
   self.closed=threading.Event()
   threading.Thread(target=self.watch,daemon=True).start()
  def place(self):
   """The list this screen fills now: on a phone All links without a filter has the list alone."""
   if look:self.list=look.list_of(self.logic.screen,self.logic.chosen,self.logic.provider)
   return self.list
  def paint(self,props,items):
   if look:self.setProperty('lh.bare','1' if look.bare(self.logic.screen,self.logic.chosen,self.logic.provider) else '')
   for name in view.KEYS:
    value=props.get(name,'')
    if look and name=='lh.file':value=look.file_lines(value)
    if value:self.setProperty(name,value)
    else:self.clearProperty(name)
   fill(self.getControl(self.place()),items,xbmcgui)
  def aim(self):
   self.setFocusId(self.list if self.logic.items else MAIN if self.logic.props.get('lh.button') else BACK_BUTTON)
  def watch(self):
   """A check runs in the background, and the ring moves down the long list: the page follows both."""
   monitor=xbmc.Monitor();seen=None
   while not self.closed.wait(.4) and not monitor.abortRequested():
    if not self.busy.acquire(False):continue
    try:
     now=(state['running'],str(state['doing']),state['note'],ops.stamp())      # read again only when something happened
     if seen is not None and now!=seen:self.logic.draw()
     seen=now
     if self.logic.screen=='all' and self.logic.items:self.logic.moved(max(0,self.getControl(self.list).getSelectedPosition()))
    except Exception as error:__import__('quiet').note('link history watch',error)
    finally:self.busy.release()
  def act(self,action):
   if not action or not self.busy.acquire(timeout=3):return
   try:answer=self.logic.press(action)
   finally:self.busy.release()
   if answer is False:return self.close()
   if answer is True:return
   where,value=answer
   if where=='all':show(('all',value,'',None))
   elif where=='link':show(('link','','',value))
   elif where=='provider':
    xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,providers_page,%s)'%value);return
   elif where=='film':
    leaving['film']=value;return self.close()
   if leaving:return self.close()
   with self.busy:      # what was changed there shows here at once
    self.logic.drawn=None;self.logic.draw()
  def onAction(self,action):
   if action.getId() in BACK:self.act('back')
  def onClick(self,control):
   if control==BACK_BUTTON:return self.close()
   if look and control==look.STOP:control=MAIN
   if control==self.list:
    item=self.getControl(control).getSelectedItem()
    if item is not None:self.act(item.getProperty('action'))
   elif control==MENU[1] and self.logic.screen=='link':
    if xbmcgui.Dialog().yesno(t('Remove from history'),t('Remove this link from this device?')):self.act('remove')
   else:self.act(action_for(self.logic.screen,control))

 def show(what):
  if what[0]=='link' and ops.one(*what[3]) is None:return
  if look:
   import tool_windows
   page=tool_windows.build(Window,look.WINDOWS[what[0]])
  else:page=Window(WINDOWS[what[0]][0],here,'Default','1080i')
  page.what=what
  page.doModal()
  if getattr(page,'closed',None) is not None:page.closed.set()
  del page

 screen,chosen,provider=start_of(argument)
 show((screen,chosen,provider,None))
 if leaving.get('film'):
  import providers_clean
  xbmc.executebuiltin('Dialog.Close(all,true)',True)      # Kodi opens no window while a dialog is up (the Providers window this page may stand on)
  xbmc.executebuiltin('ActivateWindow(Videos,%s,return)'%providers_clean.film_url(leaving['film']))
 xbmc.log('Kodi iOS Link history page closed',xbmc.LOGINFO)
 return bool(leaving.get('film'))      # True: whoever opened this page leaves too
