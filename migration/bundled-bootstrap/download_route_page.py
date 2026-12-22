"""RunScript(service.kodi.ios.bootstrap,download_route_page): Where downloads go. A sheet of the places (This PC on Windows, Google Drive, Premiumize cloud): the one new downloads go
to is ticked, a place that is not signed in is greyed out, and the last row, Advanced: per type, sends films and shows to different places. Opened from Accounts and from the
Premiumize cloud page. Rules: resources/lib/download_route.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def run(argv=()):
 import xbmc,xbmcgui,xbmcvfs
 import choice_sheet,download_route as dr
 here=os.path.dirname(os.path.abspath(__file__))
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 sheet=lambda spec:choice_sheet.choose(spec,xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 def now():return dr.drive_signed(),dr.premiumize_signed(profile),dr.pc_available()
 def say(word):
  xbmc.log('Kodi iOS downloads go to %s'%dr.LABEL[word],xbmc.LOGINFO)
  import notices;notices.note('info','Downloads go to %s'%dr.LABEL[word],'New downloads are sent there now.')
 def per_type():
  while True:
   drive,pm,pc=now()
   pick=sheet(dr.per_type_spec(profile,drive,pm,pc))
   if pick in (0,1):
    kind=dr.KINDS[pick];word=dr.pick_kind(kind,sheet(dr.kind_spec(kind,profile,drive,pm,pc)),profile,drive,pm,pc)
    if word:say(word)
   elif pick==2:
    dr.set_per_type(False,profile,drive,pm,pc);return
   else:return
 drive,pm,pc=now()
 if dr.per_type(profile):per_type();return
 pick=sheet(dr.route_spec(profile,drive,pm,pc))
 if pick==dr.advanced_row(pc):
  dr.set_per_type(True,profile,drive,pm,pc);per_type();return
 word=dr.pick(pick,profile,drive,pm,pc)
 if word:say(word)

if __name__=='__main__':run(sys.argv[1:])
