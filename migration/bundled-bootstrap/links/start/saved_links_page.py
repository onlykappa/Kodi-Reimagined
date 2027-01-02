"""Providers > Saved links (board v1.2/settings-34-saved-links-mockups.html; on a phone v1.5/mobile-19, drawn and worded by
resources/lib/saved_links_phone_page.py). Opened from Providers (providers_clean.new_page).
What each state says: resources/lib/saved_links_view.py. Where the data comes from: resources/lib/links_data.py."""
import os,sys,threading,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import links_data
from reimagined_words import t,thousands
BACK=(9,10,92,110,216,247,257,275)
BACK_BUTTON,MAIN,DEVICE,DRIVE,AUTO,IMPORT,EXPORT,LEFT,RIGHT,OK=9001,9811,9801,9802,9803,9804,9805,9821,9822,9820
ACTIONS={MAIN:'main',DEVICE:'device',DRIVE:'drive',AUTO:'auto',IMPORT:'import',EXPORT:'export',LEFT:'left',RIGHT:'right',OK:'left'}
SHEET_KEYS=('sl.sheet','sl.sheet.title','sl.sheet.body')
ASKED_FOR=15          # seconds the page says "Saving" while the background service has not picked the press up yet

class Page(object):
 """The page's logic. `ops` answers: state(), configure(**choices), save_now(), stop(), accounts(), pick_import(), pick_folder(), target(folder), exists(path),
 import_file(path), export_file(path). `paint(properties)` draws."""
 def __init__(self,ops,paint,clock=time.time):
  self.ops,self.paint,self.clock=ops,paint,clock
  self.state={};self.props={};self.asked=None;self.sheet=('','','');self.pending='';self.exported=''
 def read(self):
  try:return self.ops.state()
  except Exception as error:
   self.note('state',error);return {'unique_links':0,'catalogue_available':False,'state':'sync-unavailable'}
 def note(self,what,error):
  import quiet
  quiet.note('saved links %s'%what,error)
 def waiting(self,state):
  """Save now was pressed and nothing has changed yet: the service starts the save a few seconds later."""
  if not self.asked:return False
  at,last,was=self.asked
  if state.get('state')=='saving' or state.get('last_successful_save')!=last or state.get('state')!=was or self.clock()-at>ASKED_FOR:
   self.asked=None;return False
  return True
 def draw(self):
  import saved_links_view
  self.state=self.read()
  props=saved_links_view.view(self.state,self.clock(),self.waiting(self.state))
  if self.exported:props['sl.import']=t('Saved as %s')%self.exported
  props.update(zip(SHEET_KEYS,self.sheet))
  changed=props!=self.props;self.props=props
  if changed:self.paint(props)
  return changed
 def ask(self,kind,title,body):self.sheet=(kind,title,body)
 def press(self,action):
  """-> False when the page should close."""
  if self.sheet[0]:return self.answer(action)
  if action=='back':return False
  try:getattr(self,'do_'+action)()
  except Exception as error:self.note(action,error)
  self.draw();return True
 def answer(self,action):
  """The sheet's buttons. Back and the left one are the safe way out; only "Replace" writes over a file."""
  replace=self.sheet[0]=='replace' and action=='right'
  if action not in ('left','right','back'):return True
  target,self.pending,self.sheet=self.pending,'',('','','')
  if replace and target:
   try:self.export_to(target)
   except Exception as error:self.failed_export(error)
  self.draw();return True
 def do_main(self):
  if self.props.get('sl.button.k')=='stop':self.asked=None;self.ops.stop()
  elif self.props.get('sl.button.k')=='white':
   self.asked=(self.clock(),self.state.get('last_successful_save'),self.state.get('state'));self.ops.save_now()
 def do_device(self):self.asked=None;self.ops.configure(save_to_drive=False)
 def do_drive(self):
  if not self.state.get('has_google_drive_account'):self.ops.accounts()
  else:self.ops.configure(save_to_drive=True)
 def do_auto(self):
  if self.props.get('sl.auto.on'):self.ops.configure(save_automatically=not self.state.get('save_automatically'))
 def do_import(self):
  source=self.ops.pick_import()
  if not source:return
  try:result=self.ops.import_file(source)
  except Exception as error:
   self.note('import',error);self.ask('done',t('Import'),t('That file could not be read. Nothing was added.'));return
  self.exported=''
  self.ask('done',t('Import finished'),'[B]%s[/B] %s'%(t('%s new links added.')%thousands(int(result.get('new_links',0))),t('Links you already had were not added twice.')))
 def do_export(self):
  folder=self.ops.pick_folder()
  if not folder:return
  target=self.ops.target(folder)
  if self.ops.exists(target):
   self.pending=target
   self.ask('replace',t('Replace the exported file?'),t('A file called %s is already in that folder. The old file will be replaced.')%links_data.EXPORT_NAME)
   return
  try:self.export_to(target)
  except Exception as error:self.failed_export(error)
 def export_to(self,target):
  result=self.ops.export_file(target)
  self.exported=result.get('path') or target
 def failed_export(self,error):
  self.note('export',error);self.exported='';self.ask('done',t('Export'),t('The file could not be saved in that folder.'))

class Ops(object):
 def __init__(self,xbmc,gui,vfs,profile):self.xbmc,self.gui,self.vfs,self.profile=xbmc,gui,vfs,profile
 def state(self):return links_data.saved_state(self.profile)
 def configure(self,**choices):links_data.saved_configure(self.profile,**choices)
 def save_now(self):links_data.saved_save_now(self.profile)
 def stop(self):links_data.saved_stop(self.profile)
 def accounts(self):self.xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,drive_accounts_page)')
 def pick_import(self):return self.gui.Dialog().browse(1,t('Import saved links'),'files','.json')
 def pick_folder(self):return self.gui.Dialog().browse(0,t('Export saved links'),'files')
 def target(self,folder):return os.path.join(self.vfs.translatePath(folder),links_data.EXPORT_NAME)
 def exists(self,path):return os.path.exists(path)
 def busy(self,work):
  self.xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
  try:return work()
  finally:self.xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
 def import_file(self,source):return self.busy(lambda:links_data.saved_import(self.profile,self.vfs.translatePath(source)))
 def export_file(self,target):return self.busy(lambda:links_data.saved_export(self.profile,target))

def focus_for(props,wanted):
 """Where the arrows stand after a redraw: the control last used when it can still be chosen, else the big button, else "This device"."""
 if props.get('sl.sheet'):return LEFT if props['sl.sheet']=='replace' else OK
 usable={BACK_BUTTON,DEVICE,DRIVE,IMPORT,EXPORT}
 if props.get('sl.main'):usable.add(MAIN)
 if props.get('sl.auto.on'):usable.add(AUTO)
 if wanted in usable:return wanted
 return MAIN if props.get('sl.main') else DEVICE

def run():
 import xbmc,xbmcgui,xbmcaddon,xbmcvfs,saved_links_view
 look=None
 if not __import__('wide_page').wide():import saved_links_phone_page as look
 keys=saved_links_view.KEYS+SHEET_KEYS+(look.CARD_KEYS if look else ())
 profile=xbmcvfs.translatePath('special://profile/')
 here=xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   if getattr(self,'logic',None) is not None:return
   self.busy=threading.Lock();self.wanted=MAIN;self.logic=Page(Ops(xbmc,xbmcgui,xbmcvfs,profile),self.paint)
   self.logic.draw();self.focus(self.wanted)
   self.closed=threading.Event()
   threading.Thread(target=self.watch,daemon=True).start()
  def paint(self,props):
   if look:props=look.words(dict(props),self.logic.state)
   for key in keys:
    value=props.get(key,'')
    if value:self.setProperty(key,value)
    else:self.clearProperty(key)
  def focus(self,control):
   try:self.setFocusId(look.safe(self.logic.props) if look and self.logic.props.get('sl.sheet') else focus_for(self.logic.props,control))
   except Exception:pass
  def watch(self):
   """A save runs in the background service: the page follows it."""
   monitor=xbmc.Monitor()
   while not self.closed.wait(1) and not monitor.abortRequested():
    if not self.busy.acquire(False):continue
    try:
     on=self.getFocusId()
     if self.logic.draw() and on not in (BACK_BUTTON,OK,LEFT,RIGHT) and focus_for(self.logic.props,on)!=on:self.focus(on)      # the control under the arrows went away
    except Exception as error:__import__('quiet').note('saved links watch',error)
    finally:self.busy.release()
  def act(self,action,control):
   if not self.busy.acquire(timeout=3):return      # the watcher's redraw is short: a press waits for it instead of being lost
   try:
    sheet=self.logic.props.get('sl.sheet')
    if not sheet and control:self.wanted=control
    if not self.logic.press(action):self.close();return
    if self.logic.props.get('sl.sheet')or sheet or action in ('main','device','drive','auto'):self.focus(self.wanted)
   finally:self.busy.release()
  def onAction(self,action):
   if action.getId() in BACK:self.act('back',0)
  def onClick(self,control):
   if control==BACK_BUTTON:self.close();return
   action=(look.action(control,self.logic.props) if look else '')or ACTIONS.get(control)
   if action:self.act(action,control)

 if look:
  import tool_windows
  page=tool_windows.build(Window,look.WINDOW)
 else:page=Window('IOSWinSavedLinks.xml',here,'Default','1080i')
 page.doModal()
 if getattr(page,'closed',None) is not None:page.closed.set()
 del page
 xbmc.log('Kodi iOS Saved links page closed',xbmc.LOGINFO)
