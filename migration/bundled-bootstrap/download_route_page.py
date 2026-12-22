"""RunScript(service.kodi.ios.bootstrap,download_route_page): Where downloads go. A sheet of the two places (Google Drive, Premiumize cloud): the one new downloads go to is ticked,
a place that is not signed in is greyed out. Opened from Accounts, Settings and the Premiumize cloud page. Rules: resources/lib/download_route.py."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))

def run(argv=()):
 import xbmc,xbmcgui,xbmcvfs
 import choice_sheet,download_route
 here=os.path.dirname(os.path.abspath(__file__))
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 drive,pm=download_route.drive_signed(),download_route.premiumize_signed(profile)
 pick=choice_sheet.choose(download_route.route_spec(profile,drive,pm),xbmcgui=xbmcgui,xbmc=xbmc,path=here)
 word=download_route.pick(pick,profile,drive,pm)
 if word:
  xbmc.log('Kodi iOS downloads go to %s'%download_route.LABEL[word],xbmc.LOGINFO)
  import notices;notices.note('info','Downloads go to %s'%download_route.LABEL[word],'New downloads are sent there now.')

if __name__=='__main__':run(sys.argv[1:])
