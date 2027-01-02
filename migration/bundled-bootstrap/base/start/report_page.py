"""RunScript(service.kodi.ios.bootstrap,report_page): Settings > Reimagined settings > Help > Report a problem, on a phone (board v1.5/mobile-13). The person makes one file about what went
wrong and sends it, or not: nothing is sent from here. The layout is resources/lib/report_phone_page.py, what goes in resources/lib/report_rules.py, what stays out report_privacy.py."""
import os,sys,threading
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import report_phone_page as layout
import report_privacy as privacy
import report_rules as rules
from reimagined_words import t
BACK=(9,10,92,110)
HERE=os.path.dirname(os.path.abspath(__file__))

def machine():
 """iPhone15,2 and the like; '' where the system does not say (a report is made without it too)."""
 try:return os.uname().machine
 except (AttributeError,OSError):return ''

class Work(object):
 """Making one file, away from the page: it goes on when the page is left. `ops` answers what only Kodi knows. step: 0 collecting, 1 taking out, 2 packing."""
 def __init__(self,ops):self.ops,self.step,self.state,self.report,self.path,self.why=ops,0,layout.MAKING,None,'',('','')
 def failing(self):return rules.failing(self.ops.providers())
 def reason(self,error):return rules.why(error)      # the PC has its own words for both (report_win.py)
 def keep(self):return rules.save(self.report,self.ops.folder())      # the PC knows a second folder
 def run(self):
  try:
   logs=self.ops.logs();about=self.ops.about();providers=self.failing()
   self.step=1
   self.report=rules.make(logs,about,providers,self.ops.titles(),self.ops.phrases())
   self.step=2
   self.path=self.keep();self.state=layout.SAVED
  except Exception as error:
   self.why=self.reason(error);self.state=layout.FAILED
   self.ops.log('Report a problem: not saved (%s)'%type(error).__name__)

class Page(object):
 """The page's logic. paint(properties), fill(rows), close(), say(heading, text); `begin(work)` starts the work in the background.
 The PC's page is a child of this one: `layout` holds the ids and the words, `Work` makes the file."""
 layout,Work=layout,Work
 def __init__(self,ops,paint,fill,close,say,begin):
  self.ops,self.paint,self.fill,self.close,self.say,self.begin=ops,paint,fill,close,say,begin
  self.state=layout.START;self.work=None;self.drawn=None;self.fails=None
 def open(self):
  """The page at once; whether a provider fails is read from many files, that line follows with the next draw (the page stood empty for 2-3 s, 2026-12-30)."""
  self.paint(dict(self.layout.words(layout.START,self.ops.android,version=rules.VERSION),**{'rp.l2':''}))
 def place(self):return rules.place(self.ops.android)
 def first(self):return layout.LIST if self.state==layout.INSIDE else layout.BACK
 def draw(self):
  """-> True when the page changed to another state."""
  if self.state==layout.MAKING and self.work.state!=layout.MAKING:self.state=self.work.state
  more={}
  if self.state==layout.START:
   if self.fails is None:self.fails=self.ops.failing()
   more={'failing':self.fails,'version':rules.VERSION}
  elif self.state==layout.MAKING:more={'step':self.work.step}
  elif self.state==layout.SAVED:more={'name':os.path.basename(self.work.path),'size':rules.size_words(self.ops.size(self.work.path)),'place':self.place()}
  elif self.state==layout.FAILED:more={'why':self.work.why}
  props=self.layout.words(self.state,self.ops.android,**more)
  if props==self.drawn:return False
  moved=not self.drawn or self.drawn['rp.state']!=self.state
  self.drawn=props;self.paint(props);return moved
 def make(self):self.work=self.Work(self.ops);self.state=layout.MAKING;self.begin(self.work.run)
 def press(self,control):
  if control==layout.BACK:self.back()
  elif self.state in(layout.START,layout.FAILED)and control==layout.MAIN:self.make()
  elif self.state==layout.FAILED and control==layout.SECOND:self.close();return
  elif self.state==layout.SAVED and control==layout.MAIN:self.share()
  elif self.state==layout.SAVED and control==layout.SECOND:self.look()
  elif self.state==layout.SAVED and control==layout.PLACE:self.where()
  self.draw()
 def back(self):
  if self.state==layout.INSIDE:self.state=layout.SAVED;self.draw()
  else:self.close()
 def look(self):
  try:rows=rules.view(self.work.report,self.ops.width,self.layout.SIZE)
  except rules.Unclean:self.unclean();return
  self.fill(rows);self.state=layout.INSIDE
 def share(self):
  """The file is looked at once more just before the phone gets it."""
  try:rules.check(rules.inside(self.work.path),self.work.report.titles)
  except rules.Unclean:self.unclean();return
  except Exception:self.say(t('The file is not there any more'),t('Go back and make it again.'));return
  if not self.ops.share(self.work.path):self.where()
 def unclean(self):self.work.why=self.work.reason(rules.Unclean());self.state=layout.FAILED
 def where(self):
  self.say(rules.place(self.ops.android),t('Look in your phone’s files, find it there and share it.')+'\n'+os.path.basename(self.work.path))

class Ops(object):
 """What only Kodi knows."""
 def __init__(self):
  import xbmc,xbmcvfs,portrait
  self.xbmc,self.path=xbmc,xbmcvfs.translatePath
  self.android=bool(xbmc.getCondVisibility('System.Platform.Android'));self.width=layout.text_width(portrait)
  self.profile=self.path('special://profile/')
 def log(self,text):self.xbmc.log('Kodi iOS '+text,self.xbmc.LOGINFO)
 def logs(self):
  folder=self.path('special://logpath/');return tuple(rules.read_log(os.path.join(folder,name))for name in('kodi.old.log','kodi.log'))
 def about(self):
  import diagnostics
  build=str(diagnostics.build_info(HERE).get('build')or'')
  return ['Kodi Reimagined %s%s'%(rules.VERSION,' \u00b7 build '+build if build.isdigit()else''),
   rules.system_line(self.xbmc.getInfoLabel('System.OSVersionInfo'),self.android,''if self.android else machine())]
 def providers(self):return rules.provider_rows(self.profile)
 def failing(self):return bool(rules.failing(self.providers()))
 def titles(self):return rules.known_titles(self.profile,self.xbmc.executeJSONRPC)
 def phrases(self):
  addons=os.path.dirname(HERE);return privacy.Phrases.read([HERE]+[p for p in(os.path.join(addons,name)for name in rules.ADDONS)if os.path.isdir(p)and p!=HERE])
 def folder(self):return rules.folder(self.path('special://home/'),self.android)
 def size(self,path):
  try:return os.path.getsize(path)
  except OSError:return 0
 def share(self,path):
  import report_share;return report_share.share(path,self.android)

def window(ops,page=Page):
 """The Kodi window that runs `page`."""
 import xbmc,xbmcgui
 layout=page.layout
 ops.phrases=privacy.once(ops.phrases)

 class Window(xbmcgui.WindowXMLDialog):
  logic=None
  def onInit(self):
   if self.logic is not None:return
   self.busy=threading.RLock();self.stop=threading.Event()      # set by tool_windows once the window is gone
   self.logic=page(ops,self.paint,self.fill,self.close,lambda heading,text:xbmcgui.Dialog().ok(heading,text),lambda work:threading.Thread(target=work,name='kodi-report',daemon=False).start())
   self.logic.open();self.aim();threading.Thread(target=self.watch,daemon=True).start()
   threading.Thread(target=self.early,name='kodi-report-sentences',daemon=True).start()
  def early(self):
   try:ops.phrases()
   except Exception:pass      # noqa: BLE001  the button reads them again and says what is wrong
  def paint(self,props):
   for name in layout.KEYS:self.setProperty(name,props.get(name,''))
  def fill(self,rows):
   control=self.getControl(layout.LIST);control.reset();items=[]
   for row in rows:
    item=xbmcgui.ListItem(row['label'],offscreen=True);item.setProperty('kind',row['kind']);item.setProperty('pos',row['pos']);items.append(item)
   control.addItems(items)
  def aim(self):
   """The buttons of the state before are gone: the focus goes to one that is there."""
   xbmc.sleep(60)
   try:self.setFocusId(self.logic.first())
   except RuntimeError:pass
  def watch(self):
   monitor=xbmc.Monitor()
   try:
    self.logic.fails=ops.failing()      # not under the lock: a press on Make the file does not wait for it
    with self.busy:self.logic.draw()
   except Exception as error:__import__('quiet').note('report providers',error)
   while not self.stop.wait(.3)and not monitor.abortRequested():
    with self.busy:
     try:
      if self.logic.state==layout.MAKING and self.logic.draw():self.aim()
     except Exception as error:__import__('quiet').note('report watch',error)
  def act(self,work):
   with self.busy:
    before=self.logic.state;work()
    if self.logic.state!=before:self.aim()
  def onAction(self,action):
   if action.getId()in BACK:self.act(self.logic.back)
  def onClick(self,control):self.act(lambda:self.logic.press(control))
 return Window

def run():
 import tool_windows,p2p_switch
 if p2p_switch.windows():return      # the PC has its own page (report_win.py in the Windows add-on)
 tool_windows.show(window(Ops()),layout.WINDOW)

if __name__=='__main__':run()
