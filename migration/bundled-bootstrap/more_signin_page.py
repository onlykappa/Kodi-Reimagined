"""Debrid services › Real-Debrid / Premiumize: sign in with a code. RunScript(service.kodi.ios.bootstrap,more_signin_page,realdebrid|premiumize). The sheet is the same code sheet
AllDebrid and TorBox use; the logic is resources/lib/more_signin_ui.py and more_debrid.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def _opener():
 """native_open.open_url when this build can open a link (the phone's r9 framework), the PC's browser opener on Windows, else None (no Open link row)."""
 try:
  if os.name=='nt':
   import webbrowser;return lambda url:webbrowser.open(url)
  import native_open
  return native_open.open_url if native_open.library() is not None else None
 except Exception:return None

def run(argv=()):
 import xbmc,xbmcgui
 import choice_sheet,more_debrid,more_signin_ui,notices,signin_sheet
 key=argv[0] if argv else ''
 service=more_debrid.SERVICES.get(key)
 if service is None:
  xbmc.log('Kodi iOS Debrid sign-in: unknown service %r'%key,xbmc.LOGWARNING);return
 here=os.path.dirname(os.path.abspath(__file__))
 plain=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 choose=lambda spec:signin_sheet.choose(spec,plain,xbmcgui=xbmcgui,path=here)
 profile=None
 try:
  import xbmcvfs;profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 except Exception:pass
 result=more_signin_ui.run(service,choose,lambda:signin_sheet.close_open_sheet(lambda:xbmc.executebuiltin('Dialog.Close(all,true)')),notices.note,profile=profile,open_link=_opener())
 xbmc.log('Kodi iOS %s sign-in: %s'%(service.NAME,result),xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
