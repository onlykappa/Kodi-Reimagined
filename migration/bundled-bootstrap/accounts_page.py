"""Accounts page (the profile card at the top of Settings): Elementum, Umbrella, Google Drive, Trakt and TMDb Helper
with their sign-in state. Tapping a signed-in service opens its settings; otherwise it starts that add-on's sign-in.
The layout is portrait/IOSAccounts.xml, written by portrait.py (settings_page.py); this fills it."""
import os,sys,threading
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import accounts,page_wait

BACK=(9,10,92,110)   # parent dir, previous menu, nav back, back
ROW_BASE=9600        # service n is button 9600+n
PILL_BASE=9640       # the pill switch of service n is button 9640+n
ADD_SERVICE,PLAYLIST_BASE=9620,9630   # Add a service; Add a playlist is 9630, playlist n is 9630+n
LINK_BASE=9610       # accounts.LINKS[i] is button 9611+i

def run():
 import xbmc,xbmcaddon,xbmcgui,xbmcvfs
 home=os.path.dirname(os.path.abspath(__file__))

 def installed(addon):return xbmc.getCondVisibility('System.HasAddon(%s)'%addon)
 def reader(addon):
  try:a=xbmcaddon.Addon(addon)
  except Exception:return lambda key:''
  def get(key):
   try:return a.getSetting(key)
   except Exception:return ''
  return get
 def drive_accounts():
  try:
   import pinned_addons;pinned_addons.use_clouddrive(xbmcaddon,xbmcvfs)   # ISSUE-270
   from clouddrive.common.account import AccountManager
   store=AccountManager(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.googledrive').getAddonInfo('profile')))
   return list((store.get_accounts() or {}).values())
  except Exception as error:
   xbmc.log('Kodi iOS accounts: Google Drive accounts unreadable: '+type(error).__name__,xbmc.LOGWARNING);return []
 def playlists():
  try:
   import live_tv;return live_tv.playlists(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'))
  except Exception:return []
 def own_signed(key):
  try:
   if key in ('premiumize','simkl'):
    import more_token;return more_token.has(key,profile_dir())
   if key=='torbox':
    import torbox_token;return torbox_token.has()
   import debrid_token;return debrid_token.has()
  except Exception:return False
 def signed_out():
  mark=xbmcgui.Window(10000).getProperty('KodiIOS.DriveSignedOut')
  return bool(mark) and accounts.refused(mark,drive_accounts())
 def refused(key='alldebrid'):
  try:
   import setup_state
   return setup_state.torbox_refused(xbmcvfs) if key=='torbox' else setup_state.alldebrid_refused(xbmcvfs)
  except Exception:return ''
 def states():
  out=[]
  sample=xbmcgui.Window(10000).getProperty('KodiIOS.AccountsSample')   # the rig: 'attention' draws the Google Drive row as Google having refused its sign-in
  for s in accounts.SERVICES:
   ok=True if (s.get('own') or s.get('pm') or s.get('simkl')) else installed(s['addon'])
   if sample == 'attention' and s.get('drive'):
    out.append(accounts.status(s,True,lambda key:'',[{'name':'Jane Doe'}],drive_signed_out=True));continue
   out.append(accounts.status(s,ok,reader(s['addon']) if ok else (lambda key:''),drive_accounts() if ok and s.get('drive') else (),own=own_signed,
                              drive_signed_out=signed_out(),own_refused=bool(s.get('own')) and bool(refused(s['key'])),pm_line=pm_line() if s.get('pm') else '',simkl_name=simkl_name() if s.get('simkl') else '',simkl_again=simkl_again() if s.get('simkl') else False))
  return out
 def simkl_name():
  try:
   import more_token;return str(more_token.read('simkl',profile_dir()).get('account') or '')
  except Exception:return ''

 def simkl_again():
  try:
   import more_token;return bool(more_token.read('simkl',profile_dir()).get('again'))
  except Exception:return False

 def pm_line():
  try:
   import premiumize_account;return premiumize_account.line(profile_dir())
  except Exception:return ''
 def profile_dir():return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 def debrid_signed():
  try:
   import debrid_services;return any(own_signed(k) if k in ('alldebrid','torbox') else __import__('more_token').has(k) for k in debrid_services.ORDER)
  except Exception:return False
 def watch_signed(states):
  return {s['key']:bool(st['signed']) for s,st in zip(accounts.SERVICES,states) if s['section']==accounts.WATCH}
 def watch_use(states):
  # Watch history is one at a time: the first service signed in is in use by itself (watch_history_choice)
  try:
   import watch_history_choice as wc;signed=watch_signed(states)
   return wc.resolve(profile_dir(),signed.get('trakt'),signed.get('simkl'))
  except Exception:return None
 def choice():
  try:
   import debrid_choice;return debrid_choice.read() or ''
  except Exception:return ''

 class Page(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stop=threading.Event();self.states=[];self.refresh();self.asking=False
   threading.Thread(target=self.loop,daemon=True).start()
  def refresh(self):
   self.states=states()
   props=accounts.properties(self.states,xbmc.getInfoLabel('System.ProfileName'),xbmc.getInfoLabel('System.ProfileThumb'),playlists(),choice(),debrid_signed(),watch_use(self.states))
   for key,value in props.items():self.setProperty(key,value)
  def loop(self):
   # Sign-ins finish in other windows (the add-on's settings, a code on trakt.tv); pick them up when they do.
   monitor=xbmc.Monitor()
   while not page_wait.idle(self.stop,monitor,2):
    if self.stop.is_set():break
    try:self.refresh();self.look()
    except Exception as error:_quiet('accounts_page:54',error)
  def look(self):
   # Premiumize cloud: the used space and premium date come from Premiumize itself, asked in the background when the kept answer is old (never on this redraw's own thread)
   if self.asking or not own_signed('premiumize'):return
   import premiumize_account
   if not premiumize_account.old(profile_dir()):return
   self.asking=True
   def ask():
    try:premiumize_account.refresh(profile_dir())
    finally:self.asking=False
   threading.Thread(target=ask,daemon=True).start()
  def onAction(self,action):
   if action.getId() in BACK:self.finish()
  def flip(self,n):
   # a pill switch: the one that is on goes off (both off: peer-to-peer), an off one goes on, a greyed one does nothing (debrid_choice.after_tap)
   import debrid_choice
   key=accounts.SERVICES[n-1]['key']
   if accounts.SERVICES[n-1]['section']==accounts.WATCH:      # a Watch history switch: turning one on turns the other off
    import watch_history_choice as wc;signed=watch_signed(self.states)
    wc.tap(profile_dir(),key,signed.get('trakt'),signed.get('simkl'));self.refresh();return
   tapped={'alldebrid':debrid_choice.ALLDEBRID,'torbox':debrid_choice.TORBOX}.get(key)
   signed=accounts.stream_names(self.states);now=debrid_choice.read() or debrid_choice.DEFAULT
   new=debrid_choice.after_tap(tapped,signed,now)
   if new!=now:debrid_choice.write(new)
   self.refresh()
  def finish(self):
   self.stop.set();self.close()
  def onClick(self,control):
   if control==9001:self.finish()
   elif PILL_BASE<control<=PILL_BASE+len(accounts.SERVICES):
    self.flip(control-PILL_BASE)
   elif ROW_BASE<control<=ROW_BASE+len(accounts.SERVICES):
    n=control-ROW_BASE
    if n<=len(self.states):xbmc.executebuiltin(self.states[n-1]['action'])
   elif control==ADD_SERVICE:xbmc.executebuiltin(accounts.ADD_SERVICE)
   elif control==PLAYLIST_BASE:xbmc.executebuiltin(accounts.ADD_PLAYLIST)
   elif PLAYLIST_BASE<control<=PLAYLIST_BASE+accounts.PLAYLISTS:
    lists=playlists();n=control-PLAYLIST_BASE
    if n<=len(lists):xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,playlist_page,manage,%d)'%(n-1))
   elif LINK_BASE<control<=LINK_BASE+len(accounts.LINKS):
    xbmc.executebuiltin(accounts.LINKS[control-LINK_BASE-1][3])

 page=Page('IOSAccounts.xml',home,'Default','1080i')
 page.doModal()
 if hasattr(page,'stop'):page.stop.set()
 del page

if __name__=='__main__':run()

def _quiet(where,error,_seen=set()):
 """Log an error that is deliberately not shown on screen, once per place and kind (loops run every second)."""
 key=(where,type(error).__name__)
 if key in _seen:return
 _seen.add(key)
 try:
  import xbmc,diagnostics;xbmc.log('Kodi iOS %s: %s: %s'%(where,type(error).__name__,diagnostics.error_text(error)),xbmc.LOGWARNING)
 except Exception:pass
