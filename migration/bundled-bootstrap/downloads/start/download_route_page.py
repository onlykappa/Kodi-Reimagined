"""RunScript(service.kodi.ios.bootstrap,download_route_page): the Where downloads go page (Version 1.1, board docs/design/where-downloads-go-page-mockups.html, approved by the owner
2026-12-22). A full page, not a sheet: a row for each place (This PC on Windows, Google Drive, Premiumize cloud) with its tile, a radio button, its folder and free space and its sign-in
state; tapping a signed-in row switches at once, a row that is not signed in is greyed and opens its sign-in; This PC has Change folder; Advanced: per type is a switch that adds Films and
TV shows rows. Opened from Accounts, the Premiumize cloud page, Reimagined settings and the Download card. Layout IOSDownloadRoute.xml (phone: settings_page.py, Windows:
migration/windows/ui/downloadroutepage.py); words and rules: resources/lib/download_route_ui.py and download_route.py. Row ids: 9611 This PC, 9612 Google Drive, 9613 Premiumize cloud,
9651 Change folder, 9620 the per-type switch, 9621 Films, 9622 TV shows, 9001 back."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
from reimagined_words import t
BACK=(9,10,92,110)
PLACE={9611:'pc',9612:'drive',9613:'premiumize'}
SWITCH,KIND=9620,{9621:'movie',9622:'episode'}
CHANGE_ID=9651

class Ops(object):
 """What the page does on the device: who is signed in, the disk and Drive figures, the folder picker, the sign-in pages and the notices."""
 def __init__(self,xbmc,xbmcgui,profile,here):
  import download_route as dr
  self.xbmc,self.xbmcgui,self.profile,self.here=xbmc,xbmcgui,profile,here
  self.pc=dr.pc_available();self.wide=os.name=='nt'     # wide: the PC's longer lines and Change folder
 def signed(self):
  import download_route as dr
  return dr.drive_signed(),dr.premiumize_signed(self.profile)
 def disk_free(self,folder):
  import download_route as dr
  return dr.disk_free(folder)
 def drive_free(self):
  import drive_quota;return drive_quota.free_bytes(self.profile)
 def pm_info(self):
  import premiumize_account;return premiumize_account.read(self.profile)
 def browse(self,folder):
  # Windows: the picker page (board popups-05 screen 1: 'Choose a folder', 'For downloads to This PC').
  import file_picker;start=folder if os.path.isdir(folder or '') else ''
  return file_picker.browse(3,t('Choose a folder'),'files','',False,True,start,sub=t('For downloads to This PC'),
                            fallback=lambda:self.xbmcgui.Dialog().browse(3,t('Folder for downloads to This PC'),'files','',False,True,start))
 def look(self,folder):
  import folder_check
  return folder_check.once(folder,ask=True)
 def say(self,title,text):
  import win_dialogs
  win_dialogs.wrap(self.xbmcgui.Dialog()).ok(title,text)
 def sign_in(self,word):
  """The same sign-in the Accounts page opens: the Google Drive accounts page, the Premiumize key card."""
  try:
   import accounts
   action=next(s['sign_in'] for s in accounts.SERVICES if s['key']==word)
  except Exception:
   action={'drive':'RunScript(service.kodi.ios.bootstrap,drive_accounts_page)','premiumize':'RunScript(service.kodi.ios.bootstrap,more_signin_page,premiumize)'}.get(word,'')
  if action:import page_wait;page_wait.until_done(self.xbmc,action)     # the page redraws when the sign-in window is done
 def notify(self,kind,title,text):
  self.xbmc.log('Kodi iOS downloads: %s'%title,self.xbmc.LOGINFO)
  import notices;notices.note(kind,title,text)
 def choose(self,spec):
  import choice_sheet
  return choice_sheet.choose(spec,xbmcgui=self.xbmcgui,xbmc=self.xbmc,path=self.here)

def run(argv=()):
 import threading,xbmc,xbmcgui,xbmcvfs
 import download_route_ui,drive_quota,page_wait,premiumize_account
 here=os.path.dirname(os.path.abspath(__file__))
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 ops=Ops(xbmc,xbmcgui,profile,here)
 logic=download_route_ui.Page(ops)

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.show()
   drive_quota.refresh_in_background(profile,done=self.show)      # Drive's free space: the kept figure shows now, a fresh one when Google answers
   threading.Thread(target=self.look,daemon=True).start()
  def show(self):
   for key,value in logic.props().items():self.setProperty(key,value)
  def look(self):
   monitor=xbmc.Monitor()
   if ops.wide:      # the folder really used: Videos, or Downloads when Windows refuses it
    try:
     import pc_downloads
     pc_downloads.usable_folder(leave=False);self.show()
    except Exception:pass
   while not page_wait.idle(self.stop,monitor,3):
    try:
     if ops.signed()[1] and premiumize_account.old(profile):premiumize_account.refresh(profile)
     self.show()        # a sign-in finishes in another window: the row changes by itself
    except Exception:pass
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def finish(self):
   self.stop.set();self.close()
  def onClick(self,control):
   if control==9001:self.finish();return
   if control in PLACE:logic.tap_place(PLACE[control])
   elif control==CHANGE_ID:logic.change_folder()
   elif control==SWITCH:logic.tap_switch()
   elif control in KIND:logic.tap_kind(KIND[control])
   self.show()

 page=Window('IOSDownloadRoute.xml',here,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page
 xbmc.log('Kodi iOS Where downloads go page closed',xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
