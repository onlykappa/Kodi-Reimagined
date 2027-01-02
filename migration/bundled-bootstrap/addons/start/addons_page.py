"""The Add-ons page's own small jobs (portrait/AddonBrowser.xml, resources/lib/pages.py addon_browser; board v1.2/mobile-look screens 2 and 3).

RunScript(service.kodi.ios.bootstrap,addons_page)        the counts under the front page's rows, kept right while the page is open
RunScript(service.kodi.ios.bootstrap,addons_page,repos)  Search repositories: by name, among the ones that are here
RunScript(service.kodi.ios.bootstrap,addons_page,needs,<id>)  how many add-ons that one needs, for its own page
RunScript(service.kodi.ios.bootstrap,addons_page,kept)    Pre-integrated add-ons (kept_phone.py)
RunScript(service.kodi.ios.bootstrap,addons_page,installing,<id>,<name>)  follows an Install pressed there and says so when there was no internet

The counts are the length of Kodi's own lists (addons://user/all/ and addons://running/), so a number always agrees with the list its row opens."""
import json,os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,'resources','lib'))
import addon_outdated,addons_phone_page,device_words,kept_phone,phone_kept_addons
from reimagined_words import t

KEY='KodiIOS.Addons.'
OPEN='Window.IsActive(addonbrowser)'
ROOT='String.IsEqual(Container.FolderPath,addons://) | String.IsEmpty(Container.FolderPath)'
MINE='String.StartsWith(Container.FolderPath,addons://user)'
POLL=1.0;AGAIN=15      # seconds between looks at the page; looks before an open front page is counted again

def counted(xbmcvfs,folder):
 """How many add-ons Kodi lists there, or None when it gives no list."""
 try:dirs,files=xbmcvfs.listdir(folder)
 except Exception:return None
 return len(addon_outdated.ids_from_listing(list(dirs)+list(files)))

def repositories(xbmc):
 """[{'addonid','name'}] by name, or None when Kodi does not answer."""
 try:
  ask={'jsonrpc':'2.0','id':1,'method':'Addons.GetAddons','params':{'type':'xbmc.addon.repository','enabled':True,'properties':['name']}}
  found=json.loads(xbmc.executeJSONRPC(json.dumps(ask)))['result'].get('addons') or []
 except (ValueError,KeyError,TypeError,AttributeError):return None
 return sorted(found,key=lambda r:(r.get('name') or r['addonid']).lower())

def lines(installed,updates,running,repos):
 """The grey line of each row; a count that is not known leaves its line empty."""
 return {'Installed':'' if installed is None else t('%d installed')%installed,
         'Updates':(t('%d add-on can update') if updates==1 else t('%d add-ons can update'))%updates if updates else '',
         'Running':'' if running is None else t('%d working in the background')%running if running else t("Only the app's own parts"),
         'Repos':t('Browse add-ons')if repos is None else t('Browse add-ons \u00b7 ')+t('%d repository' if repos==1 else '%d repositories')%repos}

def chip_words(counts):
 """{chip: word and number} for My add-ons (board mobile-22 screen 2); a count Kodi does not give leaves the word alone."""
 return {key:t(word)+('' if counts.get(key) is None else ' %d'%counts[key]) for key,word,_ in addons_phone_page.CHIPS}

def count(xbmc,xbmcgui,xbmcvfs):
 try:updates=int(xbmcgui.Window(10000).getProperty(addon_outdated.WAITING) or 0)
 except ValueError:updates=0
 repos=repositories(xbmc);home=xbmcgui.Window(10000)
 counts={key:counted(xbmcvfs,addons_phone_page.chip_folder(folder)) for key,_,folder in addons_phone_page.CHIPS}
 for key,text in chip_words(counts).items():home.setProperty(KEY+'Chip.'+key,text)
 for key,text in lines(counts['all'],updates,counted(xbmcvfs,'addons://running/'),None if repos is None else len(repos)).items():
  home.setProperty(KEY+key,text)

def follow(xbmc,xbmcgui,xbmcvfs,mark):
 """Counts when the front page comes up, and now and then while it stays; ends with the page, or when a newer one took over."""
 home=xbmcgui.Window(10000);home.setProperty(KEY+'Mark',mark)
 for key,text in chip_words({}).items():
  if not home.getProperty(KEY+'Chip.'+key):home.setProperty(KEY+'Chip.'+key,text)      # the words at once, their numbers a moment later
 monitor=xbmc.Monitor();left=0;opening=5
 while home.getProperty(KEY+'Mark')==mark:
  if xbmc.getCondVisibility(OPEN):
   opening=0
   if not (xbmc.getCondVisibility(ROOT) or xbmc.getCondVisibility(MINE)):left=0
   elif left<=0:count(xbmc,xbmcgui,xbmcvfs);left=AGAIN
   else:left-=1
  elif opening<=0:return
  else:opening-=1      # the script can start a moment before the page counts as open
  if monitor.waitForAbort(POLL):return

def matching(repos,text):
 words=(text or '').lower().split()
 return [r for r in repos if words and all(w in ((r.get('name') or '')+' '+r['addonid']).lower() for w in words)]

def search(xbmc,xbmcgui):
 repos=repositories(xbmc) or [];text='';found=[]
 while not found:
  text=xbmcgui.Dialog().input(t('Search repositories'),text)
  if not text.strip():return
  found=matching(repos,text)
  if not found and not xbmcgui.Dialog().yesno(t('Nothing found'),t(device_words.here(
    'No repository on this PC is called \u201c%s\u201d. To look for an add-on, use Search add-ons on the Add-ons page.'))%text.strip(),t('Close'),t('Search again')):return
 pick=0
 if len(found)>1:
  pick=xbmcgui.Dialog().select(t('%d repositories found')%len(found),[r.get('name') or r['addonid'] for r in found])
  if pick<0:return
 folder='addons://%s/'%found[pick]['addonid']      # Kodi's address of one repository; addons://repos/<id>/ is the list of repositories again
 for _ in range(20):
  if not xbmc.getCondVisibility('System.HasActiveModalDialog'):break
  xbmc.sleep(100)
 xbmc.executebuiltin(('Container.Update(%s)' if xbmc.getCondVisibility(OPEN) else 'ActivateWindow(addonbrowser,%s,return)')%folder)

def needs(xbmc,xbmcgui,ident):
 """The number beside Dependencies on one add-on's page (addon_info_page.py); empty when Kodi does not say."""
 home=xbmcgui.Window(10000);home.clearProperty(KEY+'Needs')
 found=phone_kept_addons.details(xbmc,ident or xbmc.getInfoLabel('ListItem.Property(Addon.ID)'))
 if found:home.setProperty(KEY+'Needs',kept_phone.how_many(len(phone_kept_addons.needs(found))))

def run(argv):
 import time,xbmc,xbmcgui
 if argv[1:2]==['needs']:needs(xbmc,xbmcgui,argv[2] if len(argv)>2 else '');return
 if argv[1:2]==['repos']:search(xbmc,xbmcgui);return
 if argv[1:2]==['kept']:kept_phone.show();return
 if argv[1:2]==['installing'] and len(argv)>3:
  import zip_phone
  zip_phone.watch(argv[2],','.join(argv[3:]));return
 import xbmcvfs
 follow(xbmc,xbmcgui,xbmcvfs,repr(time.time()))

if __name__=='__main__':run(sys.argv)
