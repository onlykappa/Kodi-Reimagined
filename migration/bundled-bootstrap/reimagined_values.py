"""RunScript(service.kodi.ios.bootstrap,reimagined_values[,open|premiumize]): the live values of Reimagined settings (the debrid service in use, where downloads go, Google Drive accounts,
Premiumize storage and the grey line of the Settings card) are written to Home properties KodiIOS.Rv.*. With `open` (Windows card) the Reimagined settings window opens after; with `premiumize` the
Premiumize cloud row opens its page, or the sign-in when it is not signed in. Words and rules: resources/lib/reimagined_settings.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
from reimagined_words import t
WINDOW_ID=1130

def drive_count():
 try:
  import xbmcaddon,xbmcvfs,pinned_addons
  pinned_addons.use_clouddrive(xbmcaddon,xbmcvfs)
  from clouddrive.common.account import AccountManager
  return len(AccountManager(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.googledrive').getAddonInfo('profile'))).get_accounts())
 except Exception:return 0

def refresh(profile):
 import xbmcgui,debrid_choice,debrid_services,download_route,premiumize_account,reimagined_settings as rs
 from debrid_choose_page import Ops
 import xbmc
 signed=Ops(xbmc,profile).signed();saved=debrid_choice.read(profile) or debrid_choice.DEFAULT
 drive,pm,pc=download_route.drive_signed(),download_route.premiumize_signed(profile),download_route.pc_available()
 where=t('Per type') if download_route.per_type(profile) else t(download_route.LABEL[download_route.current(profile,drive,pm,pc)])
 info=premiumize_account.read(profile) or {}
 used=premiumize_account.size_text(info.get('used')) if pm and 'used' in info else ''
 home=xbmcgui.Window(10000)
 for key,value in rs.values(signed,saved,where,drive_count(),pm,used,os.name=='nt').items():home.setProperty(key,value)
 if os.name=='nt':
  import p2p_switch
  home.setProperty('KodiIOS.Rv.p2p',rs.p2p_value(p2p_switch.state(profile)))

def run(argv=()):
 import xbmc,xbmcvfs
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 what=argv[0] if argv else ''
 if what=='premiumize':
  import download_route
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,%s)'%('premiumize_cloud_page' if download_route.premiumize_signed(profile) else 'more_signin_page,premiumize'));return
 try:refresh(profile)
 except Exception as error:xbmc.log('Kodi iOS Reimagined settings values: %s'%type(error).__name__,xbmc.LOGWARNING)
 if what=='open':xbmc.executebuiltin('ActivateWindow(%d)'%WINDOW_ID)

if __name__=='__main__':run(sys.argv[1:])
