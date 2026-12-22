"""Accounts › TorBox: sign in with a code (or sign out). The sheet is the app's choice sheet; the logic is resources/lib/torbox_signin_ui.py. Twin of debrid_signin_page.py."""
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
 import choice_sheet,torbox_signin_ui,notices
 here=os.path.dirname(os.path.abspath(__file__))
 plain=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 import signin_sheet
 choose=lambda spec:signin_sheet.choose(spec,plain,xbmcgui=xbmcgui,path=here)   # the code sheet is the Drive / Trakt sign-in look; anything else is the choice sheet
 profile=None
 try:
  import xbmcvfs;profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 except Exception:pass
 import torbox_account,torbox_token
 health=torbox_account.shared_health()
 def recheck():
  token=torbox_token.get()
  return bool(token and torbox_account.verify(token,health) and not torbox_account.unpaid(health.data))
 result=torbox_signin_ui.run(choose,lambda:signin_sheet.close_open_sheet(lambda:xbmc.executebuiltin('Dialog.Close(all,true)')),notices.note,manage='manage' in argv,again='again' in argv,subscribe='subscribe' in argv,recheck=recheck,profile=profile,health=health,open_link=_opener(),share=torbox_token.share_with_umbrella)
 xbmc.log('Kodi iOS TorBox sign-in: %s'%result,xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
