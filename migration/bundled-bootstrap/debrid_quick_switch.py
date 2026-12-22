"""RunScript(service.kodi.ios.bootstrap,debrid_quick_switch): the quick switch of Reimagined settings' Debrid service row (owner-approved Screen 3). A small sheet lists the four services: a
signed-in one shows its premium date and one tap makes it the one in use (the others turn off, DEC-103) with the toast "<service> is now in use"; one not signed in says Sign in; the link
opens Accounts. The on/off rule is the Debrid services page's (debrid_services.toggle) through reimagined_settings.make_current. Phone: a bottom sheet; Windows: the same sheet."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def run(argv=()):
 import xbmc,xbmcgui,xbmcvfs
 import choice_sheet,debrid_choice,debrid_services as ds,notices,reimagined_settings as rs
 from debrid_choose_page import Ops
 here=os.path.dirname(os.path.abspath(__file__))
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 ops=Ops(xbmc,profile)
 signed=ops.signed();saved=debrid_choice.read(profile) or debrid_choice.DEFAULT
 spec,keys=rs.switch_spec(signed,saved,ops.details())
 pick=choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 if pick==len(keys):
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,accounts_page)');return
 if isinstance(pick,int) and 0<=pick<len(keys):
  key=keys[pick]
  if signed.get(key):rs.make_current(key,signed,saved,profile,notices.note)
  else:
   ops.sign_in(key)
   if ops.signed().get(key):ds.after_sign_in(key,signed,profile)
 try:import reimagined_values;reimagined_values.refresh(profile)
 except Exception:pass

if __name__=='__main__':run(sys.argv[1:])
