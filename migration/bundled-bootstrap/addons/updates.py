"""In-app updates from this repository's GitHub test builds (prereleases tagged build-N with a raw .ipa).
iOS cannot install an IPA from inside Kodi, so the update is saved where the Files app shows it and the
sideloader installs it from there."""
import hashlib,json,re,time
from pathlib import Path
REPO='onlykappa/Kodi-Ios'
API='https://api.github.com/repos/'+REPO+'/releases?per_page=20'

UNSURE='It could not be checked whether there is a newer version. Try again later.'

def build_number(tag):
 match=re.fullmatch(r'build-(\d+)',tag or '');return int(match.group(1)) if match else None

def digest_of(asset,release):
 """The sha256 GitHub records for the file ("sha256:<hex>"), else one the release text states for it. Never guessed (as on Windows, updater.digest_of)."""
 value=str(asset.get('digest') or '')
 if value.startswith('sha256:') and re.fullmatch(r'[0-9a-f]{64}',value[7:]):return value[7:]
 found=re.search(r'sha256[:\s]+([0-9a-f]{64})',str(release.get('body') or ''),re.I)
 return found.group(1).lower() if found else ''

def newest(releases,current):
 """The highest build-N release above the installed build with an iPhone file (.ipa) and a checksum to check it against, else None.
 Without the installed build's number nothing is offered: it could be older than what is installed."""
 best=None
 if not current:return None
 for release in releases if isinstance(releases,list) else []:
  number=build_number(release.get('tag_name'))
  assets=[a for a in release.get('assets',[]) if str(a.get('name','')).endswith('.ipa')]
  if number is None or not assets or release.get('draft') or number<=int(current):continue
  sha=digest_of(assets[0],release)
  if sha and (best is None or number>best['number']):
   best={'number':number,'name':release.get('name') or release['tag_name'],'asset':assets[0],'notes':release.get('body') or '','size':int(assets[0].get('size') or 0),'sha256':sha}
 return best

def unsure(releases,current):
 """True when newest() offers nothing but that does not mean "up to date": the installed build has no number, or a newer iPhone file came without a checksum."""
 if not current:return True
 for release in releases if isinstance(releases,list) else []:
  number=build_number(release.get('tag_name'))
  if number is not None and number>int(current) and not release.get('draft') and any(str(a.get('name','')).endswith('.ipa') for a in release.get('assets',[])):return True
 return False

def verified(path,size,sha256):
 """True only for a finished file of the stated size whose sha256 matches."""
 path=Path(path)
 if not path.is_file() or (size and path.stat().st_size!=size):return False
 digest=hashlib.sha256()
 with open(path,'rb') as handle:
  for chunk in iter(lambda:handle.read(1<<20),b''):digest.update(chunk)
 return digest.hexdigest()==sha256

def fetch_checked(stream,update,folder):
 """Save the update into `folder`. `stream(path)` writes the download there and returns the bytes written, or None when the person stopped it.
 -> (file, 'done'), (None, 'stopped') or (None, 'failed'). A half or wrong file never stays."""
 folder=Path(folder);name=Path(str(update['asset'].get('name') or '')).name
 if not name.endswith('.ipa'):return None,'failed'
 folder.mkdir(parents=True,exist_ok=True)
 dest=folder/name;temp=dest.with_suffix('.part')
 try:
  if temp.exists():temp.unlink()
  got=stream(temp)
  if got is None:return None,'stopped'
  if not verified(temp,update['size'],update['sha256']):return None,'failed'
  temp.replace(dest)
  return dest,'done'
 except Exception:
  return None,'failed'
 finally:
  if temp.exists():temp.unlink()

LEFT_OUT=r'(?i)install|checksum|sha-?256|verif|by hand|file code|how to'      # as on Windows (updater.release_notes)

def page_notes(body):
 """The release text for the page's notes box: every point and sub-point, the install steps and the file code left out."""
 def words(text):
  text=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',text)
  text=re.sub(r'\*\*(.+?)\*\*',r'[B][COLOR FFFFFFFF]\1[/COLOR][/B]',text)
  return re.sub(r'[`]|(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w)','',text).strip()
 out,skip=[],False
 for line in str(body or '').splitlines():
  heading=re.match(r'^\s{0,3}#{1,6}\s*(.*)',line)
  if heading:
   skip=bool(re.search(LEFT_OUT,heading.group(1)));continue
  point=re.match(r'^(\s*)[-*\u2022]\s+(\S.*)',line)
  if skip or not point or re.search(r'\b[0-9a-f]{64}\b',point.group(2),re.I) or re.match(LEFT_OUT,point.group(2)):continue
  if len(point.group(1).expandtabs(4))>=2:out.append('      \u2022 '+words(point.group(2)))
  else:
   if out:out.append('')
   out.append('\u2022 '+words(point.group(2)))
 return '\n'.join(out)

def short_name(name):
 """'Kodi Reimagined: Version 1.5' as the board has it: 'Version 1.5'."""
 found=re.search(r'\bVersion \d.*',str(name or ''))
 return found.group(0).strip() if found else str(name or '')

def version_name(releases,current):
 from reimagined_words import t
 for release in releases if isinstance(releases,list) else []:
  if current and build_number(release.get('tag_name'))==int(current) and release.get('name'):return short_name(release['name'])
 return t('Build %d')%int(current) if current else t('This version')

NAME_FILE='installed-version.json'
def remember_name(folder,build,name):
 """The name GitHub gave the installed build ('Version 1.5'), kept so Reimagined settings can say it without asking."""
 try:(Path(folder)/NAME_FILE).write_text(json.dumps({'build':str(build),'name':name}),encoding='utf-8')
 except OSError:pass

def known_name(folder,build):
 """'Version 1.5' once a check has seen this build's release, 'Build 1400' before that, '' for a copy without a number."""
 from reimagined_words import t
 try:
  kept=json.loads((Path(folder)/NAME_FILE).read_text(encoding='utf-8'))
  if build and kept.get('build')==str(build) and kept.get('name'):return str(kept['name'])
 except (OSError,ValueError,AttributeError):pass
 return t('Build %d')%int(build) if build else ''

def release_notes(body,most=4):
 """The bullet lines of a release's text ("- Sports opens on the first tap"), for the update notice's "What is new"."""
 import re
 lines=[re.sub(r'^[-*\u2022]\s+','',l.strip()) for l in str(body or '').splitlines() if re.match(r'^\s*[-*\u2022]\s+\S',l)]
 return [re.sub(r'[`*_]','',l)[:140] for l in lines][:most]

def headers(token,binary=False):
 values={'User-Agent':'Kodi-iOS-updater','Accept':'application/octet-stream' if binary else 'application/vnd.github+json'}
 if token:values['Authorization']='Bearer '+token
 return values

def updates_folder(home):
 """Documents is shared with the Files app on a sideloaded Kodi; fall back next to Kodi's home."""
 home=Path(home)
 for parent in [home,*home.parents]:
  if parent.name=='Documents':return parent/'Kodi Updates'
 return home.parent/'Kodi Updates'

def installed_build(addon_path):
 """This IPA's build number (build.json, written by the IPA build), or '' for a build without one."""
 try:
  value=json.loads((Path(addon_path)/'build.json').read_text()).get('build')
  return str(int(value)) if value else ''
 except (OSError,ValueError,TypeError):return ''

def run(check_only=False):
 import urllib.parse,xbmc,xbmcaddon,xbmcgui,xbmcvfs
 addon=xbmcaddon.Addon('service.kodi.ios.bootstrap');token=addon.getSettingString('github_token').strip()
 build=Path(addon.getAddonInfo('path'))/'build.json'
 current=json.loads(build.read_text()).get('build') if build.exists() else None
 def fetch(url,binary=False,progress=None,dest=None):
  # Kodi's own curl: Python TLS has failed on this device for some hosts.
  url=url+'|'+urllib.parse.urlencode(headers(token,binary))
  if dest is None:
   # readBytes() returns nothing without a Content-Length, which GitHub's API often omits; copy instead.
   temp=Path(xbmcvfs.translatePath('special://temp/'))/'kodi-ios-releases.json'
   try:return temp.read_bytes() if xbmcvfs.copy(url,str(temp)) else b''
   finally:
    if temp.exists():temp.unlink()
  f=xbmcvfs.File(url)
  try:
   size=f.size() or 0;done=0
   with open(dest,'wb') as out:
    while True:
     chunk=bytes(f.readBytes(1<<20))
     if not chunk:break
     out.write(chunk);done+=len(chunk)
     if progress and progress(done,size):return None
   return done
  finally:f.close()
 from reimagined_words import t
 if not check_only and xbmcvfs.exists('special://skin/portrait/'+PAGE):
  folder=updates_folder(xbmcvfs.translatePath('special://home/'))
  return show_page(xbmc,xbmcgui,addon,current,fetch,folder,xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'))
 body=fetch(API)
 try:releases=json.loads(body or b'[]')
 except ValueError:releases=[]
 if not isinstance(releases,list):releases=[]
 if not releases:
  if not check_only:xbmcgui.Dialog().ok(t('Check for updates'),t('Could not read GitHub releases. A private repository needs a read-only GitHub token in this add-on\'s settings (or make the repository public).'))
  return None
 update=newest(releases,current)
 if update is None:
  if not check_only:xbmcgui.Dialog().ok(t('Check for updates'),t(UNSURE) if unsure(releases,current) else t('You have the newest build (build %d).')%int(current))
  return None
 if check_only:
  import notices
  notices.note('update',update['name']+' is available','Tap to update','RunScript(service.kodi.ios.bootstrap,check_updates)',extra={'installed':current or 0,'notes':release_notes(update.get('notes'))})
  return update   # the bell shows it (no pop-up: owner choice)
 asset=update['asset'];size=int(asset.get('size') or 0)
 if not xbmcgui.Dialog().yesno(t('Update available'),t('%s\n%.0f MB. Download it to the Files app now?')%(update['name'],size/1e6)):return None
 folder=updates_folder(xbmcvfs.translatePath('special://home/'));folder.mkdir(parents=True,exist_ok=True)
 progress=xbmcgui.DialogProgress();progress.create(t('Downloading update'),update['name'])
 def report(done,total):
  progress.update(int(done*100/(total or size or 1)),t('%.0f of %.0f MB')%(done/1e6,(total or size)/1e6));return progress.iscanceled()
 try:dest,how=fetch_checked(lambda temp:fetch(asset['url'] if token else asset['browser_download_url'],binary=True,progress=report,dest=temp),update,folder)
 finally:progress.close()
 if dest is None:
  if how=='failed':xbmcgui.Dialog().ok(t('Update not downloaded'),t('The download did not complete. Try again on Wi-Fi.'))
  return None
 xbmcgui.Dialog().ok(t('Update downloaded'),t('Saved to Files › On My iPhone › Kodi › Kodi Updates › %s')%dest.name+t('\n\nOpen your sideloader (SideStore/AltStore), tap + and pick that file to install it as an update.'))
 return dest

PAGE='IOSPhoneUpdates.xml'
CHECK_AGAIN,CLOSE,DOWNLOAD,LATER,CANCEL,TRY_AGAIN,DONE,BAR,NOTES=9611,9612,9613,9614,9615,9616,9617,9620,9630

def show_page(xbmc,xbmcgui,addon,current,fetch,folder,profile):
 """Check for updates as the approved phone page (board mobile-09): checks, shows the new version with its notes, downloads with a bar and Cancel,
 then says the one step left. It only downloads after Download is pressed and never installs."""
 import threading
 from reimagined_words import t
 token=addon.getSettingString('github_token').strip()

 class Page(xbmcgui.WindowXMLDialog):
  state,update,found,stop='checking',None,[],False

  def show(self,state,title,sub='',focus=None,**more):
   for key,value in dict(more,title=title,sub=sub).items():self.setProperty('up.'+key,value)
   self.state=state;self.setProperty('up.state',state)
   for _ in range(20 if focus else 0):      # Kodi refuses a button that is not drawn yet
    self.setFocusId(focus)
    try:
     if self.getFocusId()==focus:break
    except RuntimeError:pass
    xbmc.sleep(50)

  def onInit(self):self.check()

  def check(self):
   self.show('checking',t('Checking\u2026'))
   threading.Thread(target=self._check,daemon=True).start()

  def _check(self):
   try:
    found=json.loads(fetch(API) or b'[]')
    if not isinstance(found,list) or not found:raise ValueError('no releases')
   except Exception as error:
    xbmc.log('Kodi iOS update check failed: '+type(error).__name__,xbmc.LOGWARNING)
    return self.show('nocheck',t('Could not check'),t('Check your internet connection.'),TRY_AGAIN)
   self.found=found;self.update=newest(found,current);mine=version_name(found,current)
   if mine.startswith('Version'):
    remember_name(profile,current,mine)
    xbmcgui.Window(10000).setProperty('KodiIOS.Rv.updates',mine)      # Reimagined settings is still open under this page
   if self.update is None and unsure(found,current):return self.show('nocheck',t('Could not check'),t(UNSURE),TRY_AGAIN)
   if self.update is None:return self.show('current',t('You are up to date'),t('%s \u00b7 checked just now')%mine,CHECK_AGAIN)
   size='%.0f MB \u00b7 '%(self.update['size']/1e6) if self.update['size'] else ''
   self.show('ready',t('%s is ready')%short_name(self.update['name']),size+t('your accounts, library and settings stay'),DOWNLOAD,
             heading=t('New since %s')%mine if mine.startswith('Version') else t('What is new'),
             notes=page_notes(self.update['notes']) or t('The release has no notes.'))

  def fetch(self):
   self.stop=False
   self.show('downloading',t('Downloading %s')%short_name(self.update['name']),t('Keep Kodi open. You install it when this ends.'),CANCEL,done='')
   try:self.getControl(BAR).setPercent(0)
   except Exception:pass
   threading.Thread(target=self._fetch,daemon=True).start()

  def _fetch(self):
   asset=self.update['asset'];size=self.update['size'];monitor=xbmc.Monitor()
   def report(done,total):
    total=total or size
    try:self.getControl(BAR).setPercent(done*100.0/(total or 1))
    except Exception:pass
    self.setProperty('up.done',t('%.0f of %.0f MB')%(done/1e6,(total or done)/1e6))
    return self.stop or monitor.abortRequested()
   def stream(temp):
    got=fetch(asset['url'] if token else asset['browser_download_url'],binary=True,progress=report,dest=temp)
    return None if self.stop else got
   dest,how=fetch_checked(stream,self.update,folder)
   if how=='stopped':return self.check()                       # Cancel changes nothing: the new version's card again
   if dest is None:return self.show('failed',t('Download did not finish'),t('Nothing was changed. Try again on Wi-Fi.'),TRY_AGAIN)
   self.show('done',t('Downloaded. One more step'),t('%s is not installed yet')%short_name(self.update['name']),DONE)

  def onClick(self,ident):
   if ident==CHECK_AGAIN or (ident==TRY_AGAIN and self.state=='nocheck'):self.check()
   elif (ident==DOWNLOAD and self.state=='ready') or (ident==TRY_AGAIN and self.state=='failed'):self.fetch()
   elif ident==CANCEL:self.stop=True
   elif ident in (CLOSE,LATER,DONE,9001):
    self.stop=True;self.close()

  def onAction(self,action):
   if action.getId() in (9,10,92):
    self.stop=True
    if self.state!='downloading':self.close()      # Back during a download stops it, like Cancel

 page=Page(PAGE,addon.getAddonInfo('path'),'Default','1080i')
 page.doModal()
 page.stop=True
 del page
