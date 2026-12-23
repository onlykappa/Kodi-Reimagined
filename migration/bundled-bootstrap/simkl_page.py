"""RunScript(service.kodi.ios.bootstrap,simkl_page): the Simkl page. Opened by the Simkl row in Accounts when Simkl is signed in (board docs/design/simkl-mockups.html, screen 3). Layout
IOSSimkl.xml (phone: settings_page.py, Windows: migration/windows/ui/simklpage.py); words and rules: resources/lib/simkl_page_ui.py. Rows 9611-9617, back 9001."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
BACK=(9,10,92,110)
ROW_BASE=9610

def run(argv=()):
 import threading,xbmc,xbmcgui,xbmcvfs
 import choice_sheet,notices,page_wait,simkl_page_ui as ui
 here=os.path.dirname(os.path.abspath(__file__))
 choose=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.show()
   threading.Thread(target=self.loop,daemon=True).start()
  def show(self):
   for key,value in ui.props(profile).items():self.setProperty(key,value)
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
   if 1<=n<=ui.ROWS and ui.tap(n,profile,choose,notices.note)=='close':
    self.finish();return
   self.show()

 import simkl_api
 if not simkl_api.signed_in(profile):      # signed out meanwhile (or opened by hand): the sign-in is the page for that
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,simkl_signin_page)');return
 page=Window('IOSSimkl.xml',here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page

if __name__=='__main__':run(sys.argv[1:])
