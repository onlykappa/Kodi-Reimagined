"""Debrid services › Real-Debrid / Premiumize: sign in with a code. RunScript(service.kodi.ios.bootstrap,more_signin_page,realdebrid|premiumize). The sheet is the same code sheet
AllDebrid and TorBox use; the logic is resources/lib/more_signin_ui.py and more_debrid.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
from reimagined_words import t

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
 if key=='premiumize':
  # Premiumize: an API key (hidden keyboard) or, when this build has a client id, the code; the choice sheet is the same list sheet the code sheet is made from
  ready=bool(more_debrid.Premiumize.client_id())
  picked=0 if not ready else plain(more_signin_ui.method_spec(True))
  if picked not in (0,1):return      # Cancel or Back
  if picked==0 and os.name=='nt':
   import premiumize_key_card;premiumize_key_card.run();return      # Windows: the same card as the Subtitles key page
  if picked==0:
   ask=lambda:xbmcgui.Dialog().input(t('Premiumize API key'),type=xbmcgui.INPUT_ALPHANUM,option=xbmcgui.ALPHANUM_HIDE_INPUT)
   result=more_signin_ui.run_key(ask,notices.note,profile=profile,choose=plain,open_link=_opener())
   xbmc.log('Kodi iOS Premiumize API-key sign-in: %s'%result,xbmc.LOGINFO);return
 result=more_signin_ui.run(service,choose,lambda:signin_sheet.close_open_sheet(lambda:xbmc.executebuiltin('Dialog.Close(all,true)')),notices.note,profile=profile,open_link=_opener())
 xbmc.log('Kodi iOS %s sign-in: %s'%(service.NAME,result),xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
