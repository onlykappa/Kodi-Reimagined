"""RunScript(service.kodi.ios.bootstrap,premiumize_cloud_page): the Premiumize cloud page. Opened by the Premiumize cloud row in Accounts when Premiumize is signed in. Layout
IOSPremiumizeCloud.xml (phone: settings_page.py, Windows: migration/windows/ui/premiumizecloudpage.py); words and rules: resources/lib/premiumize_cloud_ui.py. Rows 9611-9614, back 9001."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
BACK=(9,10,92,110)
ROW_BASE=9610

def run(argv=()):
 import threading,xbmc,xbmcgui,xbmcvfs
 import choice_sheet,debrid_services,download_route,page_wait,premiumize_account,premiumize_cloud_ui as ui
 from debrid_choose_page import Ops
 here=os.path.dirname(os.path.abspath(__file__))
 choose=lambda spec,toggle=None:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here,toggle=toggle)
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 logic=debrid_services.Page(choose,Ops(xbmc,profile),profile)

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.asking=False;self.show()
   threading.Thread(target=self.loop,daemon=True).start()
  def show(self):
   for key,value in ui.props(profile,download_route.drive_signed()).items():self.setProperty(key,value)
  def loop(self):
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,3):
    try:
     if premiumize_account.old(profile) and not self.asking:
      self.asking=True
      try:premiumize_account.refresh(profile)
      finally:self.asking=False
     self.show()
    except Exception:pass
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def finish(self):
   self.stop.set();self.close()
  def onClick(self,control):
   if control==9001:self.finish();return
   n=control-ROW_BASE
   if n==ui.LIBRARY:
    on=ui.flip_library(profile)
    xbmc.log('Kodi iOS Premiumize cloud in the Library: %s'%('on' if on else 'off'),xbmc.LOGINFO)
    import notices;notices.note('info','Premiumize cloud %s'%('is in the Library' if on else 'is hidden from the Library'),'Movies and TV shows update by themselves.')
   elif n==ui.BROWSE:xbmc.executebuiltin(ui.browse_command())
   elif n==ui.ROUTE:xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download_route_page)',True)
   elif n==ui.SIGN_OUT:
    if choose(ui.sign_out_spec())==0 and logic.sign_out_flow('premiumize'):self.finish();return
   self.show()

 page=Window('IOSPremiumizeCloud.xml',here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page

if __name__=='__main__':run(sys.argv[1:])
