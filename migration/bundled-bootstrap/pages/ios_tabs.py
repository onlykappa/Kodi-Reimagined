"""Shared tab identities and actions. Deliberately independent of layout generation and add-on/network work."""
TAB_PROPERTY='Portrait.Tab'
HUB_TABS=('home','movies','tv')
HUB_OFFSET={'home':0,'movies':10000,'tv':20000}
# Preloader (owner, build-135: "bring back the preloader, it was game changing"). The three hubs share Home.xml and
# every row of Home, Movies and TV loads as soon as Home opens, then keeps its titles: switching tabs finds them
# filled. Home's hero and rows come first in the window, so Kodi queues them first. The performance pass had made
# Movies/TV wait for their first visit (and Home's lower rows two seconds), which the owner felt as every menu
# saying "Loading...". Fuse's startup scripts stay off and there is still one tab bar.
def tab_actions(key):
 """[(condition, builtin)] for one tab: hubs set the property (and come back to Home), the others open their window."""
 if key in HUB_TABS:
  return [('','ClearProperty(%s,home)'%TAB_PROPERTY if key=='home' else 'SetProperty(%s,%s,home)'%(TAB_PROPERTY,key)),
          ('!Window.IsActive(home)','ReplaceWindow(Home)'),('','SetFocus(%d)'%(4000+HUB_OFFSET[key]))]
 if key in ('live','sports'):return [('','RunScript(service.kodi.ios.bootstrap,%s)'%key)]
 return [('','ReplaceWindow(%s)'%{'library':1103,'search':1105}[key])]
# The native glass bar: KodiGlassBar r9 and older hold exactly these five (TABS); r10+ takes a tab list from kodi_glassbar_set_tabs (glassbar.set_tabs, and the
# Kodi executable's own copy of `shown`) so it can show ALL minus Live-without-a-playlist and switched-off tabs (DEC-082). The skin's own bar
# (a phone without the native bar, and the desktop rig) uses ALL: Live sits between Movies and TV (owner, 2026-12-04) and shows only when a playlist exists.
TABS=[('home','Home','house.png'),('movies','Movies','film.png'),('tv','TV','tv.png'),('library','Library','layer-group.png'),
      ('search','Search','magnifying-glass.png')]
ALL=[TABS[0],TABS[1],('live','Live','tower-broadcast.png')]+TABS[2:]
SWITCHABLE=('movies','live','tv')    # the tabs with an on/off switch in Settings > Tabs (owner, 2026-12-04); Home is always first, Library and Search always last
# The phone's bar has Sports too, right after Live (board mobile-07, Sir 2026-12-28: "have live off by default and sports on instead"). ALL stays as it is: the PC's menu
# numbers its tabs from it. A native bar shows Sports only when it says it knows the tab (glassbar.knows: KodiGlassBar r11).
PHONE_ALL=ALL[:3]+[('sports','Sports','trophy.png')]+ALL[3:]
PHONE_SWITCHABLE=('movies','live','sports','tv')
OFF='Portrait.TabOff.'          # skin setting set when a tab is switched off
HAS_LIVE='Portrait.HasLive'      # skin setting set while a playlist is added
COUNT='Portrait.TabCount'        # skin string: how many tabs the skin bar shows (it draws one capsule width per count)

def shown(has_live,off):
 """Keys of the tabs the bar shows, in order. `off` is the set of switched-off keys."""
 return [t[0] for t in ALL if t[0] not in SWITCHABLE or (t[0]!='live' or has_live) and t[0] not in off]

def phone_shown(has_live,off):
 """The same, for the phone's bar with Sports."""
 return [k for k,_,_ in PHONE_ALL if k not in PHONE_SWITCHABLE or (k!='live' or has_live) and k not in off]

def sync(has_live,off,run,keys=shown):
 """Write the skin settings the skin bar reads: the playlist flag and the tab count. `run` is xbmc.executebuiltin."""
 run('Skin.SetBool(%s)'%HAS_LIVE if has_live else 'Skin.Reset(%s)'%HAS_LIVE)
 run('Skin.SetString(%s,%d)'%(COUNT,len(keys(has_live,off))))
