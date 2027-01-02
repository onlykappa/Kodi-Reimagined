"""Lightweight owner of the native tab bar/search field, independent of setup, feeds and layout generation."""
import time
import glassbar,ios_tabs

NATIVE_TAB_BAR='Portrait.NativeTabBar'

FAST=0.05;SLOW=0.5

def fast(polls):
 """True when a poll needs the 50 ms rhythm. A poll without a `needed` hook always does; False when none does."""
 return any(getattr(p,'needed',lambda:True)() for p in polls)

def poll_wait(polls,playing):
 return SLOW if playing or not fast(polls) else FAST

def run(xbmc,xbmcvfs,monitor,fuse='skin.arctic.fuse.3'):
 started=time.monotonic();close=None;find_close=None;native=False
 xbmc.log('Kodi iOS startup: native UI worker entered',xbmc.LOGINFO)
 try:
  path=glassbar.library_path(xbmcvfs.translatePath('special://xbmc/'))
  if not path:
   if xbmc.getCondVisibility('Skin.HasSetting(%s)'%NATIVE_TAB_BAR):xbmc.executebuiltin('Skin.Reset(%s)'%NATIVE_TAB_BAR)
   return
  lib=glassbar.load(path)
  # Kodi r22 + KodiGlassBar r5: Kodi showed the bar as Home opened and runs its taps (and sets the skin flag); this
  # worker attaches to it and keeps only the Search field. Older pieces: this worker drives the bar as before.
  native=glassbar.native_owner(lib)
  if native:xbmc.log('Kodi iOS startup: native tab bar already driven by Kodi; the add-on keeps the Search field',xbmc.LOGINFO)
  elif not xbmc.getCondVisibility('Skin.HasSetting(%s)'%NATIVE_TAB_BAR):xbmc.executebuiltin('Skin.SetBool(%s)'%NATIVE_TAB_BAR)
  def portrait():
   if xbmc.getSkinDir()!=fuse:return False
   try:return int(xbmc.getInfoLabel('System.ScreenHeight'))>int(xbmc.getInfoLabel('System.ScreenWidth'))
   except (ValueError,TypeError):return False
  logged=False
  def shown():
   nonlocal logged
   if not logged:
    logged=True;xbmc.log('Kodi iOS startup: native tab bar show requested +%.3fs (UI worker clock)'%(time.monotonic()-started),xbmc.LOGINFO)
  ticks=[];polls=[]
  if not native:
   bar,poll,close=glassbar.controller(lib,xbmc.getCondVisibility,portrait,xbmc.executebuiltin,
                                   ios_tabs.tab_actions,on_show=shown,tabs=lambda:ios_tabs.phone_shown(
                                    xbmc.getCondVisibility('Skin.HasSetting(%s)'%ios_tabs.HAS_LIVE),
                                    {k for k in ios_tabs.PHONE_SWITCHABLE if xbmc.getCondVisibility('Skin.HasSetting(%s%s)'%(ios_tabs.OFF,k))}))
   # Before search/GUI imports, feed add-on lookup, setup, portrait generation or the first polling wait.
   bar()
   ticks=[bar];polls=[poll]
  try:
   import searchbar
   if searchbar.bind(lib):
    import xbmcgui
    home=xbmcgui.Window(10000)
    find,typed,find_close=searchbar.controller(lib,searchbar.taker(lib),xbmc.getCondVisibility,portrait,
                                             home.setProperty,time.monotonic,info=xbmc.getInfoLabel)
    home.setProperty('Portrait.SearchBar','1');ticks.append(find);polls.append(typed)
  except Exception as error:xbmc.log('Kodi iOS search field unavailable: '+type(error).__name__,xbmc.LOGWARNING)
  if not ticks:return  # Kodi drives the bar and there is no native Search field: nothing left to poll
  # Roadmap 1E.7: the ticks run every half second. Only a shown Search field (typing) or the Python-driven tab bar
  # needs the 50 ms poll; otherwise the loop sleeps the whole half second (1200 -> 120 wake-ups a minute).
  playing=False;count=0
  while not monitor.waitForAbort(poll_wait(polls,playing)):
   count+=1
   if playing or not fast(polls) or count%10==0:
    playing=bool(xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'))
    for tick in ticks:tick()
   if not playing:
    for take in polls:take()
 except Exception as error:
  xbmc.log('Kodi iOS native UI unavailable: '+type(error).__name__,xbmc.LOGWARNING)
  # With Kodi driving the bar it stays on screen: the skin's bar must not come back under it (two bars).
  if not native:xbmc.executebuiltin('Skin.Reset(%s)'%NATIVE_TAB_BAR)
 finally:
  if find_close:find_close()
  if close:close()
