"""RunScript(service.kodi.ios.bootstrap,watch_history_page): the Watch history menu of the first-run page and Finish setting up (board docs/design/simkl-mockups.html, screen 4): Trakt and
Simkl, each with its own Sign in, Done to leave. Neither is required. Words and rules: resources/lib/watch_history_ui.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
from reimagined_words import t

def _sheet_on_pc(xbmc,xbmcgui,read,names,use,go):
 """The PC's Watch history sheet (IOSWatchHistory.xml, drawn like the debrid picker): Back top left, a row per service with Sign in \u203a (or Open \u203a once signed in), Done under the list.
 The d-pad and Enter work on every control. A sign-in runs the same code page Accounts uses and the sheet is filled again when it is done."""
 import firstrun,tool_windows,watch_history_ui as ui
 opened=[]
 class Sheet(xbmcgui.WindowXMLDialog):
  def onInit(self):self.fill()
  def fill(self):
   signed=read();say=names();now=use()
   for n,(key,name,_t,_g,_s,_m) in enumerate(ui.SERVICES):
    on=bool(signed.get(key));detail=(say.get(key) or t('Signed in')) if on else t('Not signed in')
    if on and now:detail+=t(' \u00b7 In use') if now==key else t(' \u00b7 Paused')
    self.setProperty('wh.%d.sub'%n,detail);self.setProperty('wh.%d.action'%n,t('Open') if on else t('Sign in'));self.setProperty('wh.%d.done'%n,'true' if on else '')
  def onAction(self,action):
   if action.getId() in tool_windows.BACK:self.close()
  def onClick(self,ident):
   if ident in (9001,9749):self.close();return
   n=ident-9741
   if 0<=n<len(ui.SERVICES):
    key,_a,_b,_c,sign_in,manage=ui.SERVICES[n];opened.append(key)
    go(manage if read().get(key) else sign_in);self.fill()
 tool_windows.show(Sheet,firstrun.WATCH)
 return opened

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
 opened=_sheet_on_pc(xbmc,xbmcgui,read,names,use,go) if os.name=='nt' else ui.run(choose,go,read,names,use)
 xbmc.log('Kodi iOS Watch history menu: %s'%(','.join(opened) or 'nothing opened'),xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
