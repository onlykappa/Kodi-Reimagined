"""Accounts › AllDebrid: sign in with a code (or sign out). The sheet is the app's choice sheet; the logic is resources/lib/debrid_signin_ui.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def _opener():
 """native_open.open_url when this build has the r9 framework, else None (no Open link row)."""
 try:
  import native_open
  return native_open.open_url if native_open.library() is not None else None
 except Exception:return None

def run(argv=()):
 import xbmc,xbmcgui
 import choice_sheet,debrid_signin_ui,notices
 here=os.path.dirname(os.path.abspath(__file__))
 plain=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 import signin_sheet
 choose=lambda spec:signin_sheet.choose(spec,plain,xbmcgui=xbmcgui,path=here)   # the code sheet is the Drive / Trakt sign-in look; anything else is the choice sheet
 profile=None
 try:
  import xbmcvfs;profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 except Exception:pass
 import debrid_account,debrid_token
 def recheck():
  token=debrid_token.get()
  return bool(token and debrid_account.verify(token,debrid_account.shared_health()) and not debrid_account.unpaid(debrid_account.shared_health().data))
 result=debrid_signin_ui.run(choose,lambda:signin_sheet.close_open_sheet(lambda:xbmc.executebuiltin('Dialog.Close(all,true)')),notices.note,manage='manage' in argv,again='again' in argv,subscribe='subscribe' in argv,recheck=recheck,profile=profile,health=debrid_account.shared_health(),open_link=_opener(),share=debrid_token.share_with_umbrella)
 xbmc.log('Kodi iOS AllDebrid sign-in: %s'%result,xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
