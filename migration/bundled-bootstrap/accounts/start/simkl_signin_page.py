"""Accounts › Simkl › Sign in: RunScript(service.kodi.ios.bootstrap,simkl_signin_page). Signs in with a code (Simkl's PIN flow) on the same code sheet Real-Debrid and Premiumize use
(owner-approved board docs/design/simkl-mockups.html, screen 2). The logic is resources/lib/simkl_signin_ui.py; the sheet is IOSSignInSimkl.xml (signin_dialogs.py)."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def _opener():
 """The PC's browser opener on Windows, native_open.open_url on the phone when this build can open a link, else None (no Open link row)."""
 try:
  if os.name=='nt':
   import webbrowser;return lambda url:webbrowser.open(url)
  import native_open
  return native_open.open_url if native_open.library() is not None else None
 except Exception:return None

def run(argv=()):
 import xbmc,xbmcgui
 import choice_sheet,notices,signin_sheet,simkl_signin_ui
 here=os.path.dirname(os.path.abspath(__file__))
 plain=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 choose=lambda spec:signin_sheet.choose(spec,plain,xbmcgui=xbmcgui,path=here)
 profile=None
 try:
  import xbmcvfs;profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 except Exception:pass
 result=simkl_signin_ui.run(choose,lambda:signin_sheet.close_open_sheet(lambda:xbmc.executebuiltin('Dialog.Close(all,true)')),notices.note,profile=profile,open_link=_opener())
 xbmc.log('Kodi iOS Simkl sign-in: %s'%result,xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
