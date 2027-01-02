"""Install from zip file (RunScript(service.kodi.ios.bootstrap,addon_zip[,path])): the add-ons page's zip route, owner-approved
docs/design/addon-install-mockups.html frames 1 to 3, 6 and 7. A sheet lists the zips Kodi can see (and "Choose from Files"
when the app has the iPhone Files picker), the chosen one is read and confirmed, then unpacked into the add-ons folder, Kodi
installs what it still needs, and the add-on is switched on. The logic is resources/lib/zip_install.py. With a path argument
the chooser is skipped (rig tests)."""
import os,sys,time
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,'resources','lib'))
import zip_install
from reimagined_words import t

PICK_WAIT=600     # seconds the Files picker may stay open
DEP_WAIT=180      # seconds each dependency may take
ON_WAIT=10        # seconds Kodi may take to switch the add-on on
TITLE='Install from zip file'
WINDOWS=os.name=='nt'   # the Windows edition has no Share sheet, AirDrop or Files app (shared file, guarded: the phone's wording is unchanged)

def roots(xbmcvfs):
 from pathlib import Path
 home=Path(xbmcvfs.translatePath('special://home/'))
 docs=next((p for p in (home,*home.parents) if p.name=='Documents'),home.parent)
 return [(str(docs/'Inbox'),t('Shared with Kodi')),(str(docs),t('Kodi folder'))]

def picker():
 """The framework's iPhone Files picker (kodi_pick_zip / kodi_pick_take) when this build has it, else None."""
 import ctypes,xbmcvfs
 try:
  import glassbar
  path=glassbar.library_path(xbmcvfs.translatePath('special://xbmc/'))
  lib=glassbar.load(path) if path else None
 except Exception:return None
 if lib is None or not (hasattr(lib,'kodi_pick_zip') and hasattr(lib,'kodi_pick_take')):return None
 lib.kodi_pick_zip.argtypes=[];lib.kodi_pick_zip.restype=None
 lib.kodi_pick_take.argtypes=[ctypes.c_char_p,ctypes.c_int];lib.kodi_pick_take.restype=ctypes.c_int
 return lib

def pick_from_files(lib,xbmc):
 """Opens the Files picker and waits for a zip: its path, or '' when cancelled. The picker hands back a copy the app owns."""
 import ctypes
 lib.kodi_pick_zip();buffer=ctypes.create_string_buffer(2048);monitor=xbmc.Monitor();end=time.monotonic()+PICK_WAIT
 while time.monotonic()<end and not monitor.waitForAbort(0.3):
  state=lib.kodi_pick_take(buffer,len(buffer))
  if state==1:return buffer.value.decode('utf-8','replace')
  if state in (2,-1):return ''
 return ''

def rpc(xbmc,method,params):
 import json
 answer=json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
 return None if 'error' in answer else (answer.get('result') or {})

def installed_ids(xbmc):
 result=rpc(xbmc,'Addons.GetAddons',{'installed':True}) or {}
 return {a.get('addonid') for a in result.get('addons',[])}

def choose_file(xbmc,xbmcgui,xbmcvfs,lib):
 """The zip to install ('' when the person backs out)."""
 import choice_sheet
 found=zip_install.find_zips(roots(xbmcvfs));rows=[];targets=[]
 if lib is not None:
  rows.append({'label':t('Choose from Files'),'detail':t('Downloads, iCloud Drive and other apps'),'tint':'FF0A84FF','glyph':'folder-open-regular.png'});targets.append(None)
 for item in found:
  # The add-on's own name and version when the zip is one (a file name has no spaces, so it cannot wrap and would be cut short).
  info=zip_install.inspect(item['path'])
  label=info['name'] if info['ok'] else item['name'][:-4].replace('.',' ').replace('_',' ').replace('-',' ')
  facts=[info['version']] if info['ok'] and info['version'] else []
  facts+=[zip_install.size_text(item['size']),zip_install.when_text(item['mtime']),item['where']]
  rows.append({'label':label,'detail':' · '.join(facts),'tint':'FFFF9F0A','glyph':'file-zipper.png'});targets.append(item['path'])
 if not rows:
  xbmcgui.Dialog().ok(t(TITLE),t('No zip files yet. Copy one into the Kodi folder.') if WINDOWS else t('No zip files yet. Send one to Kodi with Share or AirDrop, or copy it into the Kodi folder with the Files app.'))
  return ''
 spec={'heading':t(TITLE),'sub':t('Pick the file to install'),'rows':rows,
       'foot':t('Zips copied into the Kodi folder are listed, newest first.') if WINDOWS else t('Zips sent with Share or AirDrop and ones copied into the Kodi folder are listed, newest first.')}
 index=choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc)
 if not 0<=index<len(rows):return ''
 return pick_from_files(lib,xbmc) if targets[index] is None else targets[index]

def allow_unknown_sources(xbmc,xbmcgui):
 current=rpc(xbmc,'Settings.GetSettingValue',{'setting':'addons.unknownsources'})
 if current is None or current.get('value'):return True
 if not xbmcgui.Dialog().yesno(t('Allow add-ons from zip files?'),t("Kodi is set to block add-ons that don't come from a repository. Allow it for this install?"),nolabel=t('Not now'),yeslabel=t('Allow')):
  return False
 rpc(xbmc,'Settings.SetSettingValue',{'setting':'addons.unknownsources','value':True})
 return True

def wait_for(xbmc,condition,seconds,cancelled=lambda:False):
 """True when `condition` holds before the time is up; False on time-out, Cancel or Kodi quitting."""
 monitor=xbmc.Monitor();end=time.monotonic()+seconds
 while time.monotonic()<end:
  if condition():return True
  if cancelled() or monitor.waitForAbort(0.5):return False
 return False

def switched_on(xbmc,ident):
 found=rpc(xbmc,'Addons.GetAddonDetails',{'addonid':ident,'properties':['enabled']}) or {}
 return bool((found.get('addon') or {}).get('enabled'))

def put_back(copy,folder):
 """The add-on that was there before the install, file for file; its folder itself is never removed."""
 import shutil
 for place,_,names in os.walk(folder,topdown=False):
  before=os.path.join(copy,os.path.relpath(place,folder))
  for name in names:
   if not os.path.isfile(os.path.join(before,name)):os.remove(os.path.join(place,name))
  if not os.path.isdir(before):os.rmdir(place)
 shutil.copytree(copy,folder,dirs_exist_ok=True)

def install(xbmc,xbmcgui,xbmcvfs,path,info,progress=None):
 """Unpack, let Kodi see it, install what it needs, switch it on. (True, '') or (False, plain-words reason). progress: something else than Kodi's box to tell how far it is."""
 import shutil
 progress=progress or xbmcgui.DialogProgress();progress.create(t('Installing %s')%info['name'],t('Unpacking'))
 started=False;folder=spare=''
 def undo():
  # A failed install leaves nothing behind: a new folder goes, also a half-unpacked one, an add-on that was there before is put back, and Kodi looks again.
  nonlocal spare
  if not started:return
  if spare:
   try:put_back(os.path.join(spare,'before'),folder)
   except OSError as error:
    xbmc.log('Kodi iOS zip install: the earlier add-on could not be put back (%s); its copy stays in %s'%(type(error).__name__,spare),xbmc.LOGERROR);spare=''
  else:shutil.rmtree(folder,ignore_errors=True)
  xbmc.executebuiltin('UpdateLocalAddons')
 try:
  addons=xbmcvfs.translatePath('special://home/addons/');folder=os.path.join(addons,info['folder'])
  if os.path.lexists(folder):
   import tempfile
   room=xbmcvfs.translatePath('special://temp/');os.makedirs(room,exist_ok=True)
   spare=tempfile.mkdtemp(prefix='zip-before-',dir=room);shutil.copytree(folder,os.path.join(spare,'before'))
  started=True
  zip_install.unpack(path,info['folder'],addons);progress.update(25,t('Adding it to Kodi'))
  xbmc.executebuiltin('UpdateLocalAddons')
  if not wait_for(xbmc,lambda:info['id'] in installed_ids(xbmc),15):undo();return False,t('Kodi did not pick the add-on up.')
  need=zip_install.missing(info['requires'],installed_ids(xbmc))
  for n,dep in enumerate(need):
   progress.update(40+50*n//max(1,len(need)),t('Adding what it needs: %d of %d')%(n+1,len(need)))
   xbmc.executebuiltin('InstallAddon(%s)'%dep)
   if not wait_for(xbmc,lambda:dep in installed_ids(xbmc),DEP_WAIT,progress.iscanceled):
    undo()
    if progress.iscanceled():return None,''
    xbmc.log('Kodi iOS zip install: dependency %s was not installed'%dep,xbmc.LOGWARNING)
    return False,t('One of the add-ons it needs could not be installed. Check your connection and try again.')
  progress.update(95,t('Switching it on'))
  rpc(xbmc,'Addons.SetAddonEnabled',{'addonid':info['id'],'enabled':True})
  if not wait_for(xbmc,lambda:switched_on(xbmc,info['id']),ON_WAIT):
   xbmc.log('Kodi iOS zip install: %s was not switched on'%info['id'],xbmc.LOGWARNING);undo()
   return False,t('The add-on could not be installed from this file.')
  return True,''
 except Exception as error:
  xbmc.log('Kodi iOS zip install: %s'%type(error).__name__,xbmc.LOGWARNING);undo()
  return False,t('The add-on could not be installed from this file.')
 finally:
  if spare:shutil.rmtree(spare,ignore_errors=True)
  progress.close()

def run(argv=None):
 import xbmc,xbmcgui,xbmcvfs
 argv=argv if argv is not None else sys.argv[1:]
 if not argv and not WINDOWS:      # a phone has its own page (board v1.5/mobile-22 screens 4 to 8)
  import zip_phone
  zip_phone.show();return
 lib=None if argv else picker()
 path=argv[0] if argv else choose_file(xbmc,xbmcgui,xbmcvfs,lib)
 if not path:return
 while True:
  info=zip_install.inspect(path)
  if not info['ok']:
   xbmcgui.Dialog().ok(t(TITLE),info['reason']);return
  need=zip_install.missing(info['requires'],installed_ids(xbmc))
  lines=['%s.'%zip_install.describe(info)]
  if need:lines.append(t('It also needs %d more add-on.' if len(need)==1 else 'It also needs %d more add-ons.')%len(need))
  lines.append(t('Only install add-ons from people you trust. An add-on can read what you watch and use the internet.'))
  if not xbmcgui.Dialog().yesno(t('Install %s?')%info['name'],'[CR]'.join(lines),nolabel=t('Cancel'),yeslabel=t('Install')):return
  if not allow_unknown_sources(xbmc,xbmcgui):return
  ok,reason=install(xbmc,xbmcgui,xbmcvfs,path,info)
  if ok is None:return   # cancelled: nothing was changed
  if ok:
   if xbmcgui.Dialog().yesno(t('Installed %s')%info['name'],t('It is installed and switched on.'),nolabel=t('Done'),yeslabel=t('Open')):
    xbmc.executebuiltin('RunAddon(%s)'%info['id'])
   return
  if not xbmcgui.Dialog().yesno(t('Could not install'),reason+'[CR]'+t('Nothing was changed.'),nolabel=t('Close'),yeslabel=t('Try again')):return

if __name__=='__main__':run()
