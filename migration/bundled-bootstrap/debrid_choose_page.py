"""Debrid services: the menu of AllDebrid, TorBox, Real-Debrid and Premiumize (Version 1.1, board docs/design/debrid-services-mockups.html). The sheet is the app's choice sheet;
the rules are resources/lib/debrid_services.py. Opened by the first-run Debrid services tile and by the Debrid services row in Accounts."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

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
  import more_debrid
  out={}
  for key in ('realdebrid','premiumize'):
   name,until=more_debrid.details(key,self.profile)
   if name or until:out[key]=' · '.join(x for x in (name,('expires '+until) if until else '') if x)
  return out
 def sign_in(self,key):
  page={'alldebrid':'debrid_signin_page','torbox':'torbox_signin_page'}.get(key)
  self.xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,%s)'%(page if page else 'more_signin_page,'+key),True)   # waits: the menu is shown again when the code sheet is done
 def sign_out(self,key):
  if key=='alldebrid':import debrid_account;debrid_account.sign_out(self.profile)
  elif key=='torbox':import torbox_account;torbox_account.sign_out(self.profile)
  else:import more_debrid;more_debrid.sign_out(key,self.profile)
  self.notify('info','%s signed out'%__import__('debrid_services').NAME[key],'This device no longer holds a key.')
 def notify(self,kind,title,text):
  import notices;notices.note(kind,title,text)

def run(argv=()):
 import xbmc,xbmcgui,xbmcvfs
 import choice_sheet,debrid_services
 here=os.path.dirname(os.path.abspath(__file__))
 choose=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 debrid_services.run(choose,Ops(xbmc,profile))
 xbmc.log('Kodi iOS Debrid services menu closed',xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])
