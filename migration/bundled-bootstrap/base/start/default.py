"""Script entry of service.kodi.ios.bootstrap: RunScript(service.kodi.ios.bootstrap[,page[,arguments...]]).

The phone's buttons (bell, Play on TV, speed, Accounts, gear menu...) used to run their scripts by file path, so Kodi
could not tell which add-on they belong to: it logged "Script invoked without an addon" and put every installed
add-on's modules on the Python path before each one started (owner's logs, ISSUE-071). By add-on id it sets up only
this add-on. Without a page this is the recovery script, as the add-on's script entry always was.
"""
import os,runpy,sys
HERE=os.path.dirname(os.path.abspath(__file__))
PAGES=('coming_soon','stop_cut','files_browser','reimagined_values','onboarding','source_watch','drive_accounts_page','addon_changelog','addon_search','addons_page','addon_zip','notify_test','setup_open','setup_home','setup_banner_action','open_url','drive_attention','debrid_signin_page','torbox_signin_page','more_signin_page','premiumize_cloud_page','simkl_signin_page','simkl_page','trakt_page','watch_history_page','download_route_page','live','live_edit','playlist_page','tabs_sync','debrid_choose_page','export_logs','notifications','cast','airplay_settings','speed','accounts_page','profiles_page','favourites_page','item_state','how_it_works_page','providers_page','favourites_manager','favourites_import_page','anticipated_bell','settings_search','addon_updates','navigation_menu','check_updates','download','season_menu','library_scan','prepare_check','library_status','tool_pages','tools_phone','refresh_rows','customise_counts','customise_rows','sports','sports_live','sports_jet_run','next_episode','tracks','resume_uploads','section_page','settings_category','subtitle_test','addon_settings','skin_settings_page','upscale_test','upscale_settings','library_manager','library_repair_page','picture_page','copy_problems','quality_choice','sports_upcoming','sports_leagues','sports_edit','sports_game','sports_league','peer_details','p2p_page','person','trailer','recover')

PAGES += ('saved_sources', 'report_page', 'transfers')


def target(argv):
 """(script path, its argv) for RunScript's arguments."""
 page=argv[1] if len(argv)>1 and argv[1] in PAGES else 'recover'
 rest=argv[2:] if len(argv)>1 and argv[1] in PAGES else argv[1:]
 path=os.path.join(HERE,page+'.py')
 return path,[path]+list(rest)

if __name__=='__main__':
 path,sys.argv=target(sys.argv)
 import time,xbmc,xbmcvfs
 sys.path.insert(0,os.path.join(HERE,'resources','lib'))
 import diagnostics
 diagnostics.attach(HERE,xbmcvfs.translatePath('special://profile/'))
 write=lambda message:xbmc.log(message,xbmc.LOGINFO)
 page=os.path.basename(path);page=page[:-3] if page.endswith('.py') else page;begun=time.monotonic()   # not str.removesuffix: Kodi on Windows runs Python 3.8
 diagnostics.event(write,'ui','open',page=page)
 if page.startswith('sports') and page not in ('sports_jet_run','sports_remind'):   # a Sports page was opened: source prefetch may run for a few hours (sports_sources_prefetch)
  try:
   import xbmcgui;xbmcgui.Window(10000).setProperty('KodiIOS.SportsSeen',str(time.time()));xbmcgui.Window(10000).setProperty('KodiIOS.SportsPoke','1')   # and the service looks for sources now
  except Exception:pass
 twice=False
 if page.startswith('sports') and page not in ('sports_jet_run','sports_remind'):
  # Owner log 90250176: three taps on Sports within a second started three hubs at once, each taking 2.4 s on a cold start (alone about 1.5 s): while a page of this name
  # was started less than 6 s ago and is still open, another tap is ignored. The mark is cleared when the page closes.
  try:
   import xbmcgui;home=xbmcgui.Window(10000);mark='KodiIOS.Opening.'+page;began_at=home.getProperty(mark)
   if began_at and time.time()-float(began_at)<6:twice=True
   else:home.setProperty(mark,str(time.time()))
  except Exception:pass
 if os.name=='nt' and page=='sports':twice=False   # page_guard.py below decides there: it also takes the circle away
 guard=None
 if os.name=='nt':   # Windows: one tap opens one page, for every page with a window (page_guard.py); the phone keeps its own way
  try:
   import page_guard,xbmcgui;guard=page_guard.start(xbmc,xbmcgui,page,sys.argv[1:])
   if guard is False:twice=True
  except Exception as error:   # page_guard.py itself did not load: the page opens without the tap guard, but never past the app lock
   guard=None;write('Kodi iOS page: tap guard not used (%s)'%type(error).__name__)
   try:twice=bool(xbmc.getCondVisibility('System.HasLocks') and not xbmc.getCondVisibility('System.IsMaster'))
   except Exception:twice=True
 def tell(word):   # whoever waits for this page (page_wait.until_done) hears that it runs, and that it has ended
  try:
   import xbmcgui;home=xbmcgui.Window(10000);mark='KodiIOS.Waits.'+page
   if home.getProperty(mark):home.setProperty(mark,word)
  except Exception:pass
 tell('' if twice else 'open')
 if twice:
  if guard is not False:write('Kodi iOS page: %s not opened again (already opening) or locked'%page)   # page_guard has logged its own reason
 else:
  counted=page.startswith('sports') and page not in ('sports_jet_run','sports_remind')   # a Sports page: source searching runs only while one is open (sports_presence)
  if counted:
   try:
    import sports_presence,xbmcgui;home=xbmcgui.Window(10000)
    if sports_presence.close_stale_card(xbmc,home):write('Kodi iOS page: closed an old Opening your game card')
    sports_presence.enter(home);write('Kodi iOS page: %s started (%d Sports page(s) open)'%(page,sports_presence.count(home)))
   except Exception:counted=False
  try:runpy.run_path(path,run_name='__main__')
  except Exception as error:
   diagnostics.log_exception(xbmc,'ui',error,page=page);raise
  finally:
   diagnostics.event(write,'ui','close',page=page,elapsed_s=round(time.monotonic()-begun,3))
   if guard:guard.end()
   tell('')
   if counted:
    try:import sports_presence,xbmcgui;sports_presence.leave(xbmcgui.Window(10000),time.time())
    except Exception:pass
   if page.startswith('sports'):
    try:import xbmcgui;xbmcgui.Window(10000).clearProperty('KodiIOS.Opening.'+page)
    except Exception:pass
