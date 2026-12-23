"""RunScript(service.kodi.ios.bootstrap,watch_history_page): the Watch history menu of the first-run page and Finish setting up (board docs/design/simkl-mockups.html, screen 4): Trakt and
Simkl, each with its own Sign in, Done to leave. Neither is required. Words and rules: resources/lib/watch_history_ui.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def run(argv=()):
 import xbmc,xbmcaddon,xbmcgui,xbmcvfs
 import choice_sheet,setup_state,watch_history_ui as ui
 here=os.path.dirname(os.path.abspath(__file__))
 choose=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 def read():
  try:trakt=bool(setup_state.trakt_state(xbmc,xbmcaddon)[0])
  except Exception:trakt=False
  return {'trakt':trakt,'simkl':bool(setup_state.own_signed('simkl'))}
 def names():
  try:
   import more_token;return {'simkl':str(more_token.read('simkl',profile).get('account') or '')}
  except Exception:return {}
 def use():
  try:
   import watch_history_choice as wc;now=read();return wc.resolve(profile,now['trakt'],now['simkl'])
  except Exception:return ''
 go=lambda action:xbmc.executebuiltin(action,True)      # waits: the menu is shown again when the sign-in is done
 opened=ui.run(choose,go,read,names,use)
 xbmc.log('Kodi iOS Watch history menu: %s'%(','.join(opened) or 'nothing opened'),xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
