"""The portrait tab bar as a native Liquid Glass view, from Kodi.app/Frameworks/KodiGlassBar.framework
(migration/glassbar-ios). Kodi's OpenGL skin cannot blur or refract what is behind it; this bar can.
The skin draws its own tab bar only on a phone without this framework (Skin.HasSetting(Portrait.NativeTabBar))."""
import os
# Home, Movies and TV are groups of the Home window, picked by Window(Home).Property(Portrait.Tab) (portrait.py).
TAB='Window(Home).Property(Portrait.Tab)'
PAGES=[('Window.IsActive(home) + String.IsEmpty(%s)'%TAB,'Home'),('Window.IsActive(home) + String.IsEqual(%s,movies)'%TAB,'Movies'),
       ('Window.IsActive(home) + String.IsEqual(%s,tv)'%TAB,'TV'),('Window.IsActive(1103) | Window.IsActive(1104)','Library'),
       ('Window.IsActive(1105)','Search')]
KEYS=('home','movies','tv','library','search')   # the five tabs of KodiGlassBar r9 and older; PAGES[i] is the page of KEYS[i]
PAGE_OF=dict(zip(KEYS,PAGES))                    # tab key -> (condition, name). 'live' has no page: it opens its own screen
# KodiGlassBar r10 shows 3-6 tabs from kodi_glassbar_set_tabs("home,movies,live,tv,library,search"); select and take_tap then count positions in that list.
# The tab actions come from portrait.tab_actions (one definition for the skin tab bar and this one).

def library_path(xbmc_home):
 """special://xbmc lies inside Kodi.app; the framework sits in Kodi.app/Frameworks."""
 app=str(xbmc_home).rstrip('/')
 while app and not app.endswith('.app') and os.path.dirname(app)!=app:app=os.path.dirname(app)
 path=os.path.join(app,'Frameworks','KodiGlassBar.framework','KodiGlassBar')
 return path if app.endswith('.app') and os.path.isfile(path) else None

def load(path):
 import ctypes
 lib=ctypes.CDLL(path)
 lib.kodi_glassbar_show.argtypes=[ctypes.c_int];lib.kodi_glassbar_show.restype=None
 lib.kodi_glassbar_select.argtypes=[ctypes.c_int];lib.kodi_glassbar_select.restype=None
 lib.kodi_glassbar_take_tap.argtypes=[];lib.kodi_glassbar_take_tap.restype=ctypes.c_int
 if hasattr(lib,'kodi_glassbar_native_owner'):lib.kodi_glassbar_native_owner.argtypes=[];lib.kodi_glassbar_native_owner.restype=ctypes.c_int
 if hasattr(lib,'kodi_glassbar_set_tabs'):lib.kodi_glassbar_set_tabs.argtypes=[ctypes.c_char_p];lib.kodi_glassbar_set_tabs.restype=ctypes.c_int
 if hasattr(lib,'kodi_glassbar_knows'):lib.kodi_glassbar_knows.argtypes=[ctypes.c_char_p];lib.kodi_glassbar_knows.restype=ctypes.c_int
 return lib

def knows(lib,key):
 """Whether this framework has the tab: the six of r10 by their names, anything newer only when the framework says so (r11+). A tab it skipped would shift the positions."""
 if key in KEYS or key=='live':return True
 ask=getattr(lib,'kodi_glassbar_knows',None)
 return bool(ask and ask(key.encode())>0)

def can_set_tabs(lib):
 return hasattr(lib,'kodi_glassbar_set_tabs')

def set_tabs(lib,keys):
 """Hand the framework the tabs to show (r10+). True when it took them; False for an older framework, which keeps its five."""
 if not can_set_tabs(lib) or len(keys)<2:return False
 return lib.kodi_glassbar_set_tabs(','.join(keys).encode())>0

def native_owner(lib):
 """True when the Kodi executable (r22+) already drives this bar (framework r5+): Kodi loads the framework and shows
 the bar as Home opens, seconds before Python starts, and runs the tab taps itself. The add-on must then not run a
 second controller on the same bar. False with an older framework or Kodi executable: the add-on drives it."""
 try:return bool(hasattr(lib,'kodi_glassbar_native_owner') and lib.kodi_glassbar_native_owner())
 except Exception:return False

def page(visible,keys=KEYS):
 """Position in `keys` of the tab page on screen, or None (another window, a dialog over it, or the page's tab is switched off)."""
 if visible('System.HasActiveModalDialog'):return None
 for key in KEYS:
  if visible(PAGE_OF[key][0]):return keys.index(key) if key in keys else None
 return None

def controller(lib,visible,portrait,invoke,actions,on_show=None,tabs=None):
 """tick(): show the bar on the tab pages in portrait and mark the page; poll(): run a tapped tab.
 Without `tabs`, `actions` is a list for the five KEYS. With `tabs` (a function giving the tab keys to show, 3-6 of them, e.g. with Live) the
 framework is told the layout when it changes (r10+; an older framework keeps its five and so do we) and `actions` is a function key -> actions."""
 state={'shown':False,'page':None,'keys':list(KEYS)}
 def layout():
  if not tabs:return
  keys=[k for k in tabs() if knows(lib,k)] if can_set_tabs(lib) else list(KEYS)
  if keys!=state['keys'] and (set_tabs(lib,keys) if can_set_tabs(lib) else True):state['keys']=keys;state['page']=None
 def tick():
  layout()
  index=page(visible,state['keys']) if portrait() else None
  show=index is not None
  if index is not None and index!=state['page']:lib.kodi_glassbar_select(index)
  state['page']=index
  if show!=state['shown']:
   state['shown']=show;lib.kodi_glassbar_show(int(show))
   if show and on_show:on_show()
 def poll():
  tapped=lib.kodi_glassbar_take_tap()
  keys=state['keys']
  if 0<=tapped<len(keys) and tapped!=state['page']:
   for condition,action in (actions(keys[tapped]) if tabs else actions[tapped]):
    if not condition or visible(condition):invoke(action)
 def close():
  if state['shown']:lib.kodi_glassbar_show(0)
 return tick,poll,close
