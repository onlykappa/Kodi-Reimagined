"""Settings › Add-on Updates (RunScript(service.kodi.ios.bootstrap,addon_updates)), owner-approved mockup board 12.
portrait/IOSAddonUpdates.xml. With add-ons to update it lists them: tapping one updates it here (InstallAddon; Kodi's own add-on list
(addons://outdated/) opens only when nothing starts). With none it says everything is up to date, when the check last ran, and
offers Check Now, which runs Kodi's UpdateAddonRepos and then reads the list again.

The list is Kodi's own addons://outdated/ directory, read with JSON-RPC Files.GetDirectory (the new version is not in
that listing, so rows say "Update available"). Pure logic: resources/lib/addon_outdated.py."""
import json,os,sys,threading,time
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,'resources','lib'))
import addon_outdated,settings_page
from reimagined_words import t

OPEN_LIST='ActivateWindow(addonbrowser,addons://outdated/,return)'
ROW_BASE=settings_page.UPDATE_ROW;CHECK=settings_page.UPDATE_CHECK;BACK=9001
BACK_KEYS=(9,10,92,110)
UPDATE_WAIT=180   # seconds an update may take before the page stops watching it
BUSY_WINDOWS=('yesnodialog','progressdialog','extendedprogressdialog','okdialog')
REFRESH_WAIT=5   # seconds given to Kodi's repository check before the list is read again (no completion callback exists)
STAMP_DIR='special://profile/addon_data/service.kodi.ios.bootstrap/'
STAMP=STAMP_DIR+'addon_updates.json'

def rpc(xbmc,method,params):
 """JSON-RPC result, or None when Kodi answers with an error."""
 answer=json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
 return None if 'error' in answer else answer.get('result') or {}

def outdated(xbmc,xbmcvfs=None):
 """[{'id','name','icon','version'}] of the outdated add-ons, or None when Kodi's list cannot be read. The ids come from Kodi's own listing through xbmcvfs.listdir
 (JSON-RPC Files.GetDirectory refuses addons://outdated/, ISSUE-506); the names, icons and installed versions from Addons.GetAddons."""
 try:
  if xbmcvfs is None:import xbmcvfs
  dirs,files=xbmcvfs.listdir(addon_outdated.LISTING)
  ids=addon_outdated.own(addon_outdated.ids_from_listing(list(dirs)+list(files)),addon_outdated.app_folders(xbmcvfs))      # not what the app brought: that updates with the app
 except Exception as error:
  xbmc.log('Kodi iOS Add-on Updates: add-on list not read (%s)'%type(error).__name__,xbmc.LOGWARNING);return None
 if not ids:return []
 try:details=(rpc(xbmc,'Addons.GetAddons',{'properties':['name','thumbnail','version']}) or {}).get('addons') or []
 except Exception:details=[]
 return addon_outdated.rows(ids,details)

def read_stamp(xbmcvfs):
 try:
  with xbmcvfs.File(STAMP) as f:return addon_outdated.parse_stamp(f.read())
 except Exception:return None

def write_stamp(xbmc,xbmcvfs,now):
 try:
  xbmcvfs.mkdirs(STAMP_DIR)
  f=xbmcvfs.File(STAMP,'w')
  try:f.write(addon_outdated.stamp_text(now))
  finally:f.close()
 except Exception as error:xbmc.log('Kodi iOS Add-on Updates: check time not saved: '+type(error).__name__,xbmc.LOGWARNING)

def run():
 import xbmc,xbmcgui,xbmcvfs
 # Windows has its own updates page, which leaves out what comes with the app; this one listed those too (reached by tapping an updates notice). The phone: as before.
 if os.name=='nt':
  xbmc.executebuiltin(OPEN_LIST)
  return

 class Updates(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.then=None;self.checking=False;self.closed=threading.Event()
   self.setProperty('button',t('Check Now'))
   self.show(stamp=read_stamp(xbmcvfs))
  def show(self,stamp):
   found=outdated(xbmc,xbmcvfs);rows=found or [];self.rows=rows
   if found is not None:addon_outdated.publish(xbmcgui.Window(10000),len(rows))      # the badges agree with this page at once
   self.setProperty('rows',str(min(len(rows),settings_page.UPDATE_ROWS)))
   for n in range(1,settings_page.UPDATE_ROWS+1):
    row=rows[n-1] if n<=len(rows) else {}
    self.setProperty('upd.%d.name'%n,row.get('name',''));self.setProperty('upd.%d.icon'%n,row.get('icon',''))
   self.setProperty('heading',t('Add-on List Unavailable') if found is None else t('Everything Is Up to Date'))
   self.setProperty('checked',addon_outdated.status(stamp,time.time(),len(rows),failed=found is None))
  def check(self):
   if self.checking:return
   self.checking=True;self.setProperty('button',t('Checking…'))
   threading.Thread(target=self.check_and_show,daemon=True).start()
  def check_and_show(self):
   xbmc.executebuiltin('UpdateAddonRepos')
   self.closed.wait(REFRESH_WAIT)
   now=time.time();write_stamp(xbmc,xbmcvfs,now)
   try:
    if not self.closed.is_set():self.show(stamp=now)
    if not self.closed.is_set():self.setProperty('button',t('Check Now'))
   except Exception as error:xbmc.log('Kodi iOS Add-on Updates: page closed during the check: '+type(error).__name__,xbmc.LOGINFO)
   self.checking=False
  def onClick(self,control):
   if control in CHECK:self.check()
   elif ROW_BASE<control<=ROW_BASE+settings_page.UPDATE_ROWS:
    row=(getattr(self,'rows',None) or [{}]*99)[control-ROW_BASE-1] if control-ROW_BASE-1<len(getattr(self,'rows',None) or []) else {}
    if row.get('pinned'):xbmcgui.Dialog().notification(t('Kept by the app'),t('The app updates this one itself, with its fixes. Updating it here would undo them.'),xbmcgui.NOTIFICATION_INFO,6000)
    elif row.get('id'):self.update(row)
    else:self.then=OPEN_LIST;self.finish()
   elif control==BACK:self.finish()
  def update(self,row):
   """Owner, 2026-12-04: tapping an add-on updates it from this page; Kodi's own list is not opened. Kodi's InstallAddon builtin is asked for the add-on; if nothing
   starts in a few seconds (a Kodi that does not update an installed add-on that way) Kodi's own list opens instead, as before."""
   if self.checking:return
   self.checking=True;self.setProperty('button',t('Updating…'))
   def work():
    try:
     before=row.get('version','')
     xbmc.executebuiltin('InstallAddon(%s)'%row['id'],False)
     started=False;waited=0.0
     while waited<UPDATE_WAIT and not self.closed.is_set():
      busy=any(xbmc.getCondVisibility('Window.IsActive(%s)'%w) for w in BUSY_WINDOWS)
      now=(rpc(xbmc,'Addons.GetAddonDetails',{'addonid':row['id'],'properties':['version']}) or {}).get('addon',{}).get('version','')
      if busy or (now and now!=before):started=True
      if started and not busy and now!=before:break
      if started and not busy and waited>UPDATE_WAIT/2:break
      self.closed.wait(1);waited+=1
     if self.closed.is_set():return
     if not started:self.then=OPEN_LIST;self.finish();return
     write_stamp(xbmc,xbmcvfs,time.time());self.show(stamp=time.time());self.setProperty('button',t('Check Now'))
    except Exception as error:xbmc.log('Kodi iOS Add-on Updates: update not run: '+type(error).__name__,xbmc.LOGWARNING)
    finally:self.checking=False
   threading.Thread(target=work,daemon=True).start()
  def onAction(self,action):
   if action.getId() in BACK_KEYS:self.finish()
  def finish(self):
   self.closed.set();self.close()

 page=Updates('IOSAddonUpdates.xml',HERE,'Default','1080i')
 try:page.doModal()
 finally:page.closed.set()
 then=getattr(page,'then',None);del page
 if then:xbmc.executebuiltin(then)

if __name__=='__main__':run()
