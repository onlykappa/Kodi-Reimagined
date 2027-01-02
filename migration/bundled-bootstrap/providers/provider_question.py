"""TMDb Helper's own question "TMDbHelper Sync Provider" never stops the first setup.

Fresh install (Android emulator round 2, 2026-12-28; the code is shared): a Home row without a service opened the question while the setup waited for every yes/no box to be gone. Nobody
could answer it under the Getting ready screen, so after 30 s the setup said "Setup could not finish". Two guards: `later` says "ask me later" before Home can ask, and `skin_loaded` closes the
question when it was there first. Only that one box is ever closed: Kodi's own "keep this change?" and every other question stay for the person."""
import time

LATER='TMDbHelper.SyncProviderSetup.Later'   # Window(Home); the same word as bootstrap.TRAKT_LATER, kept here so the first lines of the service need no big import
HELPER='plugin.video.themoviedb.helper'
HEADING=32550   # TMDb Helper's own text id of the heading, so it is found in every language
YESNO='Window.IsVisible(yesnodialog)'
ASKED='Window(Home).Property(TMDbHelper.SyncProviderSetup.Prompt)'   # TMDb Helper counts its questions here, just before each opens

def later(window):
 window.setProperty(LATER,'True')

_answered=['']   # the count when a question of TMDb Helper was last seen: a box without a heading at the same count is a later one of somebody else

def is_it(xbmc,want):
 """The open yes/no box is TMDb Helper's: its heading says so. Kodi gives the heading of the window on top, so where a page of ours lies over the box there is none; then TMDb Helper's own
 count of its questions says one was opened. Never through xbmcgui.Window(10100).getControl: that closed Kodi itself while the box was opening (desktop rig, 2026-12-28)."""
 heading=str(xbmc.getInfoLabel('Control.GetLabel(1)') or '').strip()
 asked=str(xbmc.getInfoLabel(ASKED) or '')
 return heading==want or (not heading and bool(asked) and asked!=_answered[0])

def close(xbmc,xbmcaddon):
 """-> True when the open box was TMDb Helper's question and it was closed (TMDb Helper takes that as "Later")."""
 try:
  if not xbmc.getCondVisibility(YESNO):return False
  want=str(xbmcaddon.Addon(HELPER).getLocalizedString(HEADING) or '').strip()
  if not want or not is_it(xbmc,want):return False
  _answered[0]=str(xbmc.getInfoLabel(ASKED) or '')
 except Exception:return False   # TMDb Helper not there: then it is not its question
 xbmc.executebuiltin('Dialog.Close(yesnodialog,true)')
 xbmc.log('Kodi iOS setup: TMDb Helper asked for a sync provider during the setup; put off until later',xbmc.LOGINFO)
 return True

def skin_loaded(xbmc,xbmcaddon,monitor,skin,clock=time.monotonic,seconds=30,settle=3):
 """-> True once `skin` is in use and no question is open, False when that does not come (or Kodi closes)."""
 start=clock()
 while clock()-start<seconds:
  if monitor.waitForAbort(0.25):return False
  close(xbmc,xbmcaddon)
  if clock()-start>settle and xbmc.getSkinDir()==skin and not xbmc.getCondVisibility(YESNO):return True
 return False
