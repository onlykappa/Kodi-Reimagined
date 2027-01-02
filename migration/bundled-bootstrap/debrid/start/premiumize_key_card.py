"""Windows: the Premiumize API key card (IOSPremiumizeKey.xml, drawn by migration/windows/ui/premiumizekey.py), the same card as the Subtitles key card: three steps, Open key page,
Paste key, Not now. RunScript(service.kodi.ios.bootstrap,premiumize_key_card). The rules are more_signin_ui.card_step; the key is never written to the log or shown in the note."""
import os,sys
from reimagined_words import t
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
ACTIONS={9841:'open',9842:'paste',9843:'later'}

def open_page(url):
 try:
  os.startfile(url);return True
 except Exception:
  try:
   import webbrowser;return bool(webbrowser.open(url))
  except Exception:return False

def run():
 """True when the card was shown and the key was saved."""
 import xbmc,xbmcgui,xbmcvfs
 import more_signin_ui as ui
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 here=os.path.dirname(os.path.abspath(__file__))
 done=[False]
 class Card(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.setProperty('PmKey.note','');self.setFocusId(9841)
  def onClick(self,control):
   action=ACTIONS.get(control)
   if not action:return
   typed=None
   if action=='open' and not open_page(ui.KEY_URL):
    self.setProperty('PmKey.note',t('The browser did not open. Go to premiumize.me, then Account.'));return
   if action=='paste':typed=xbmcgui.Dialog().input(t('Paste your Premiumize key'),type=xbmcgui.INPUT_ALPHANUM,option=xbmcgui.ALPHANUM_HIDE_INPUT)
   state,note=ui.card_step(action,typed,profile=profile)
   self.setProperty('PmKey.note',note)
   if state=='saved':
    done[0]=True;xbmc.log('Kodi iOS Premiumize API-key sign-in: signed-in',xbmc.LOGINFO);xbmc.sleep(900)
   if state in ('closing','saved'):self.close()
  def onAction(self,action):
   if action.getId() in (9,10,92):self.close()
 card=Card('IOSPremiumizeKey.xml',here,'Default','1080i')
 card.doModal();del card
 return done[0]

if __name__=='__main__':run()
