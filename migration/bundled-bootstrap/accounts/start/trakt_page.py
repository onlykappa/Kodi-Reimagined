"""RunScript(service.kodi.ios.bootstrap,trakt_page): the Trakt page. Opened by the Trakt row in Accounts when Trakt is signed in (board docs/design/trakt-page-mockups.html). Layout
IOSTrakt.xml (phone: settings_page.py, Windows: migration/windows/ui/traktpage.py); words and rules: resources/lib/trakt_page_ui.py. Rows 9611-9617, back 9001. Row 1 (Use Trakt) is there only while paused."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
BACK=(9,10,92,110)
ROW_BASE=9610

def run(argv=()):
 import threading,xbmc,xbmcaddon,xbmcgui,xbmcvfs
 import choice_sheet,notices,page_wait,trakt_page_ui as ui
 here=os.path.dirname(os.path.abspath(__file__))
 choose=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 trakt=xbmcaddon.Addon(ui.ADDON)

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.show()
   if self.getProperty('row.1.show'):self.setFocusId(ROW_BASE+1)      # paused: open on Use Trakt
   threading.Thread(target=self.loop,daemon=True).start()
  def show(self):
   for key,value in ui.props(profile,addon_=trakt).items():self.setProperty(key,value)
  def loop(self):
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,5):      # "last sync N min ago" moves on by itself
    try:self.show()
    except Exception:pass
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def finish(self):
   self.stop.set();self.close()
  def onClick(self,control):
   if control==9001:self.finish();return
   n=control-ROW_BASE
   if 1<=n<=ui.ROWS and ui.tap(n,profile,choose,notices.note,trakt,xbmc.executebuiltin)=='close':
    self.finish();return
   self.show()

 if not ui.trakt_signed(trakt):      # signed out meanwhile (or opened by hand): Trakt's own sign-in is the page for that
  xbmc.executebuiltin('RunScript(script.trakt,action=auth_info)');return
 page=Window('IOSTrakt.xml',here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page

if __name__=='__main__':run(sys.argv[1:])
