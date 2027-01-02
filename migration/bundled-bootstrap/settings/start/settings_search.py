"""Search Settings (the field at the top of portrait Settings, RunScript(service.kodi.ios.bootstrap,settings_search)),
owner-approved mockup board 11. On the iPhone the field is the native search field (glassbar, kodi_search_context: the
real iOS keyboard, results update as you type, ISSUE-162); without the glassbar a Kodi edit control stands in. The page shows the matching settings as a grouped list that updates as you type, and "No settings match" when none does.
Picking a result runs its action once the page has closed: a Settings row's own action, or Kodi's settings window at the
setting's category. The results come back once that page is left, with the same word and the same row. The index is resources/lib/settings_search.py; matching and bold are resources/lib/settings_find.py."""
import os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,'resources','lib'))
import page_wait,settings_page,settings_search,settings_find
from reimagined_words import t

FIELD=settings_page.SEARCH_FIELD;LIST=settings_page.SEARCH_LIST;BACK=9001
BACK_KEYS=(9,10,92,110)
POLL=0.3   # seconds between reads of the field

RETURN='Settings.Search.Return'   # Home, while the results wait: the category page a result opened ('player,subtitles') or 'wait'. A page of ours answers 'back' when it is left for good
NEXT='Settings.Search.Next'   # Home: the page that closes now opens another one, so nothing being up is not the end (section_page.py, settings_category.py)
CATEGORY='RunScript(service.kodi.ios.bootstrap,settings_category,'
GONE=(10000,10025,10502,12005,12006)   # Home, videos, music, a film or music playing: the person went somewhere else
PHONE=os.name!='nt'
if PHONE:GONE+=(11103,11105)   # the bar at the bottom: Library and Search
TOPS=('custom','reimagined')   # the two of them that hold others
INSIDE='SetProperty(Settings.Page,'   # a phone's Settings pages that are no window of their own: leaving one changes this property of window 10004

def came_back(where,base,answer,sleep,clock,opens=15.0,still=1.2,coming=lambda:False,came=lambda:None):
 """Waits for the page a result opened to be left: True when what was under the search stands alone again, False when the person went elsewhere. where() -> (window, pop-up);
 answer() -> True when the page itself said so; coming() -> True when it said that another one follows, came() takes that away. Other pages say neither, and between two of them nothing
 is up for a moment, hence `still`."""
 began=clock();seen=False;since=None
 while True:
  if answer():return True
  now=where()
  if now[0]!=base[0] and now[0] in GONE:return False
  if now!=base:
   if since is not None:came()
   seen,since=True,None
  elif not seen:
   if clock()-began>opens:return False   # nothing opened: a result that only did something
  elif since is None:since=clock()
  elif clock()-since>=(8.0 if coming() else still):return True
  if sleep(0.1):return False

def left_inside(where,base,page,name,sleep,clock,opens=5.0):
 """The same for a page inside Settings (a phone): True when Back or the arrow led up from it, False when the person left Settings or the page never came. A page opened from it is still inside.
 Back and the arrow lead one page up (settings_page.back_key). 'home': Back closed Settings from such a page all the same, because nothing on it had the focus."""
 began=clock();seen=False;up=('',) if name in TOPS else ('',)+TOPS
 while True:
  if where()[0]!=base[0] and where()[0] in GONE:return 'home' if seen and where()==(10000,9999) and page() else False   # 9999: no pop-up
  if page()==name:seen=True
  elif seen:
   if page() in up:return where()[0]==base[0]
  elif clock()-began>opens:return False
  if sleep(0.1):return False

def native_field():
 """The glassbar library when it can host Settings' search (kodi_search_context), else None."""
 import xbmcvfs
 try:
  import glassbar
  path=glassbar.library_path(xbmcvfs.translatePath('special://xbmc/'))
  lib=glassbar.load(path) if path else None
 except Exception:return None
 return lib if lib is not None and hasattr(lib,'kodi_search_context') else None

def run():
 import threading,xbmc,xbmcgui,xbmcvfs
 lib=native_field();home=xbmcgui.Window(10000)
 entries=settings_search.page_entries(settings_page)
 try:
  with xbmcvfs.File(settings_search.KODI_SETTINGS) as f:entries+=settings_search.kodi_entries(f.read(),xbmc.getLocalizedString)
 except Exception as error:xbmc.log('Kodi iOS Settings search index: '+type(error).__name__,xbmc.LOGWARNING)

 class Search(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.query=None;self.found=[];self.chosen=None;self.row=0
   self.setProperty('rows','0');self.setProperty('empty','')
   self.refresh('')   # nothing typed yet: Settings' own rows, so the page is never blank and a tap still goes somewhere
   if lib is not None:
    # searchbar.py (the service) shows the native field in Settings' place and writes what is typed to Home.
    self.setProperty('native','1')
    # The word of results that come back stands in Query already: the native field takes it from there, and the keyboard stays down.
    home.clearProperty('Settings.Search.Close')
    if before:home.setProperty('Settings.Search.Query',before[0])
    else:home.clearProperty('Settings.Search.Query')
    home.setProperty('Settings.Search.Active','1')
    try:
     if before:self.refresh(before[0]);self.row_again(before[1])
     else:self.setFocusId(LIST)
    except Exception:pass
   else:
    try:
     if before:self.show_again(*before)
     else:self.setFocusId(FIELD)
    except Exception:pass
   threading.Thread(target=self.poll,daemon=True).start()
  def show_again(self,query,row):
   self.getControl(FIELD).setText(query);self.refresh(query);self.row_again(row)
  def row_again(self,row):
   self.getControl(LIST).selectItem(min(row,max(len(self.found)-1,0)));self.setFocusId(LIST)
  def typed(self):
   if lib is None:return self.getControl(FIELD).getText()
   if home.getProperty('Settings.Search.Close')=='1':self.finish();return None
   return home.getProperty('Settings.Search.Query')
  def poll(self):
   monitor=xbmc.Monitor();raised=lib is None or bool(before and before[0])
   while not page_wait.idle(self.stop,monitor,POLL):
    if not raised:lib.kodi_search_focus(1);raised=True   # the mockup opens with the keyboard up
    try:query=self.typed()
    except Exception:break
    if query is None:break
    if query!=self.query:self.refresh(query)
  def refresh(self,typed):
   query=' '.join(str(typed or '').split());self.query=typed
   found=settings_find.search(entries,query) if query else [e for e in entries if e[1]=='Settings']
   if query.lower()=='scroll test':found=[(t('Run the scroll test'),t('Developer'),'RunScript(service.kodi.ios.bootstrap,sports,scrolltest)')]   # ISSUE-429: only for this exact query
   self.found=found
   control=self.getControl(LIST);control.reset()
   for n,(label,where,_) in enumerate(found):
    item=xbmcgui.ListItem(settings_find.bold(label,query) if query else label,where)
    item.setProperty('first','1' if n==0 else '')
    control.addItem(item)
   self.setProperty('rows',str(min(len(found),settings_page.SEARCH_CARD)))
   self.setProperty('empty','1' if query and not found else '')
   if lib is not None and found:self.list_again()
  def list_again(self):
   """The iPhone: emptying the list costs it the focus when Kodi draws in between, and no visible field takes it. Kodi still names the list then (on the PC's page also the hidden field), so only the back arrow is left alone."""
   try:at=self.getFocusId()
   except Exception:at=0
   try:
    if at!=BACK:self.setFocusId(LIST)
   except Exception:pass
  def onClick(self,control):
   if control==BACK:self.finish()
   elif control==LIST:
    index=self.getControl(LIST).getSelectedPosition()
    if 0<=index<len(self.found):self.row=index;self.chosen=self.found[index][2];self.finish()
  def onAction(self,action):
   if action.getId() in BACK_KEYS:self.finish()
  def finish(self):
   self.stop.set();self.close()

 before=None   # (word, row) once a result was opened
 where=lambda:(xbmcgui.getCurrentWindowId(),xbmcgui.getCurrentWindowDialogId())
 while True:
  page=Search('IOSSettingsSearch.xml',HERE,'Default','1080i')
  try:page.doModal()
  finally:
   if hasattr(page,'stop'):page.stop.set()
   if lib is not None:
    for key in ('Active','Query','Close'):home.clearProperty('Settings.Search.'+key)
    lib.kodi_search_focus(0);lib.kodi_search_show(0)
  chosen=getattr(page,'chosen',None);before=(getattr(page,'query',None) or '',getattr(page,'row',0));del page
  if not chosen:return
  monitor=xbmc.Monitor();monitor.waitForAbort(0.1);base=where()
  home.clearProperty(NEXT)   # the pages set it without a search too
  home.setProperty(RETURN,','.join(chosen[len(CATEGORY):-1].split(',')[:2]) if chosen.startswith(CATEGORY) else 'wait')
  inside=chosen[len(INSIDE):].split(',')[0] if PHONE and chosen.startswith(INSIDE) else ''
  for action in chosen.split('\x00'):xbmc.executebuiltin(action)
  import time
  try:
   if inside:
    settings=xbmcgui.Window(10004)
    left=left_inside(where,base,lambda:settings.getProperty('Settings.Page'),inside,monitor.waitForAbort,time.time)
    if not left:return
    settings.clearProperty('Settings.Page')
    if left=='home':   # Settings stands under the results again
     xbmc.executebuiltin('ActivateWindow(10004)')
     for _ in range(30):
      if where()[0]==base[0]:break
      if monitor.waitForAbort(0.1):return
   elif not came_back(where,base,lambda:home.getProperty(RETURN)=='back',monitor.waitForAbort,time.time,
    coming=lambda:home.getProperty(NEXT)=='1',came=lambda:home.clearProperty(NEXT)):return
  finally:home.clearProperty(RETURN);home.clearProperty(NEXT)

if __name__=='__main__':run()
