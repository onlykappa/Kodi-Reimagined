"""Debrid services: the full page of AllDebrid, TorBox, Real-Debrid and Premiumize (Version 1.1, board docs/design/debrid-services-mockups.html): one row per service with its
status on the right, an on/off switch on each signed-in row and Sign in on the others. The layout is IOSDebridServices.xml (phone: settings_page.py, Windows:
migration/windows/ui/debridservicespage.py); the rules are resources/lib/debrid_services.py. Opened by the first-run Debrid services tile and by the Debrid services row
in Accounts. Row n is button 9610+n, its switch is 9640+n, back is 9001."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def debrid_services_keys():
 return ('alldebrid','torbox','realdebrid','premiumize')

class Ops(object):
 """What the menu does on the device: who is signed in, the grey line of each, the sign-in pages and signing out."""
 def __init__(self,xbmc,profile):self.xbmc=xbmc;self.profile=profile
 def signed(self):
  import setup_state
  out={'alldebrid':bool(setup_state.own_signed('alldebrid')),'torbox':bool(setup_state.own_signed('torbox'))}
  import more_token
  for key in more_token.KEYS:out[key]=more_token.has(key,self.profile)
  return out
 def details(self):
  import debrid_expiry
  return debrid_expiry.details(debrid_services_keys(),self.profile)
 def sign_in(self,key):
  page={'alldebrid':'debrid_signin_page','torbox':'torbox_signin_page'}.get(key)
  self.xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,%s)'%(page if page else 'more_signin_page,'+key),True)   # waits: the menu is shown again when the code sheet is done
 def sign_out(self,key):
  if key=='alldebrid':import debrid_account;debrid_account.sign_out(self.profile)
  elif key=='torbox':import torbox_account;torbox_account.sign_out(self.profile)
  else:import more_debrid;more_debrid.sign_out(key,self.profile)
  if key=='premiumize':
   try:
    import premiumize_library,premiumize_account;premiumize_library.forget(self.profile);premiumize_account.forget(self.profile)   # its videos and its storage line leave with the sign-in
   except Exception:pass
  import debrid_expiry;debrid_expiry.forget(key,self.profile)
  self.notify('info','%s signed out'%__import__('debrid_services').NAME[key],'This device no longer holds a key.')
 def drive_signed(self):
  import download_route;return download_route.drive_signed()
 def notify(self,kind,title,text):
  import notices;notices.note(kind,title,text)

BACK=(9,10,92,110)   # parent dir, previous menu, nav back, back
ROW_BASE,SWITCH_BASE=9610,9640

def run(argv=()):
 import threading,xbmc,xbmcgui,xbmcvfs
 import choice_sheet,debrid_services,debrid_expiry,page_wait
 here=os.path.dirname(os.path.abspath(__file__))
 choose=lambda spec,toggle=None:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here,toggle=toggle)
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 logic=debrid_services.Page(choose,Ops(xbmc,profile),profile)

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.show()
   threading.Thread(target=self.look,daemon=True).start()
  def show(self):
   for key,value in logic.props().items():self.setProperty(key,value)
  def look(self):
   # The premium expiry comes from each service itself, not from the sign-in: asked once now (and again after a few hours), the page redraws when an answer changed
   monitor=xbmc.Monitor()
   try:
    if debrid_expiry.refresh([k for k,on in logic.ops.signed().items() if on],profile):self.show()
   except Exception as error:xbmc.log('Kodi iOS Debrid services: expiry lookup failed (%s)'%type(error).__name__,xbmc.LOGWARNING)
   while not page_wait.idle(self.stop,monitor,3):
    try:self.show()      # a sign-in finishes in another window: the row changes by itself
    except Exception:pass
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def finish(self):
   self.stop.set();self.close()
  def onClick(self,control):
   if control==9001:self.finish()
   elif SWITCH_BASE<control<=SWITCH_BASE+len(debrid_services.ORDER):
    if logic.tap_switch(control-SWITCH_BASE):xbmc.log('Kodi iOS Debrid services: %s'%debrid_services.NAME[debrid_services.ORDER[control-SWITCH_BASE-1]],xbmc.LOGINFO)
    self.show()
   elif ROW_BASE<control<=ROW_BASE+len(debrid_services.ORDER):
    logic.tap_row(control-ROW_BASE)
    self.show()
    threading.Thread(target=lambda:debrid_expiry.refresh([k for k,on in logic.ops.signed().items() if on],profile) and self.show(),daemon=True).start()

 page=Window('IOSDebridServices.xml',here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page
 xbmc.log('Kodi iOS Debrid services page closed',xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
