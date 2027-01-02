"""Elementum's engine on iOS runs inside Kodi (elementum.framework, loaded by the add-on's service).
running(): whether it answers on its local port. restart(): start it now when this session skipped it.
ensure(): the engine is not started at launch (performance 1E.1: ~300 log lines, a libtorrent listener and a Go
runtime for nothing); whoever needs it asks here. The patched Elementum service (build_customized_ipa.py) waits for
the window property below and then starts the engine in the same session, without restarting the add-on."""
import source_fence  # noqa: F401  from the source folder the engine on this PC is out of reach
import urllib.error,urllib.request
ADDON='plugin.video.elementum'
PORT=18220   # the engine's HTTP port; Elementum's own default 65220 lies in iOS's range for outgoing connections and was found taken three launches in a row (ISSUE-567)
OLD_PORT=65220
URL='http://127.0.0.1:%d/'%PORT
ENGINE_VPN='KodiIOS.EngineVPN'  # the VPN state ('tunnel', 'direct', 'unknown') when the engine was started this session
WANTED='KodiIOS.ElementumEngine'  # Home window property; the service starts the engine when it reads '1'

def running(url=URL,open_url=urllib.request.urlopen):
 try:open_url(url,timeout=2).close();return True
 except urllib.error.HTTPError:return True  # any HTTP answer: the engine is up
 except Exception:return False

def restart(api,wait,is_running=running,attempts=45):
 """Turn Elementum off and on: Kodi restarts its service, which loads the engine. wait() sleeps ~1 s and returns
 True to give up (Kodi closing or the owner cancelled). Only for a session where the engine is not loaded: the
 Go runtime cannot be started twice in one process."""
 api('Addons.SetAddonEnabled',{'addonid':ADDON,'enabled':False})
 if wait():return False
 api('Addons.SetAddonEnabled',{'addonid':ADDON,'enabled':True})
 for _ in range(attempts):
  if is_running():return True
  if wait():return False
 return False

BUSY_TEXT='address already in use'

def port_busy(log_text):
 """True when the engine's own log says it could not open its port (the engine then never runs in this session; the Go runtime cannot be started twice in one process)."""
 text=str(log_text or '')
 return 'PanicWithCode' in text and BUSY_TEXT in text and ('%d'%PORT in text or '%d'%OLD_PORT in text)

def ensure(want,wait,is_running=running,attempts=45,failed=lambda:False):
 """True once the engine answers. want() asks the Elementum service to start it (idempotent); wait() sleeps ~1 s and
 returns True to give up. An engine already running costs one local request. failed(): the engine is known to have died at THIS start (port_busy): stop waiting at once
 instead of for 45 s. It is asked only after want(): before it, the engine's log is the one a launch ago and says nothing about this session (owner, build 863: "not working even
 after a restart"; the old panic in that file made the Download page refuse to even try)."""
 if is_running():return True
 want()
 for _ in range(attempts):
  if is_running():return True
  if failed() or wait():return False
 return False

DIED=[False]   # the last ensure_here ended because the engine died at its start (download.py says what to do then)

def log_path():
 import xbmcvfs
 return xbmcvfs.translatePath('special://profile/addon_data/plugin.video.elementum/elementum.log')

def died_at_start(path=None,newer_than=0):
 """The engine's last start ended in a busy port (its log, truncated at every start, ends with the panic) and that log was written after newer_than (a log left by an earlier launch does not count)."""
 import os
 try:
  target=path or log_path()
  if newer_than and os.path.getmtime(target)<newer_than-1:return False
  with open(target,'rb') as handle:
   handle.seek(0,2);size=handle.tell();handle.seek(max(0,size-60000))
   return port_busy(handle.read().decode('utf-8','replace'))
 except Exception:return False

def ensure_here(attempts=45,cancel=None):
 """ensure() for code running inside Kodi: the property goes on the Home window, waiting follows Kodi's abort."""
 import os,time,xbmc,xbmcgui
 import engine_want
 if not engine_want.ask():return False      # a phone has no engine; Windows: off until P2P is on (engine_hold.py starts it then), a debrid search may ask for it
 monitor=xbmc.Monitor()
 began=time.time();DIED[0]=False
 def wait():
  for _ in range(10):
   if (cancel and cancel()) or monitor.waitForAbort(.1):return True
  return False
 def dead():
  if died_at_start(newer_than=began):DIED[0]=True
  return DIED[0] or __import__('engine_want').state()=='failed'      # Windows: it was started and did not come up
 def want():
  home=xbmcgui.Window(10000)
  # The engine opens its network sockets now and keeps them: note whether a VPN was carrying the phone at this moment (the service warns if that changes, vpn_change.py).
  home.setProperty(ENGINE_VPN,home.getProperty('KodiIOS.VPNLook') or 'unknown')
  home.setProperty(WANTED,'1')
 return ensure(want,wait,attempts=attempts,failed=dead)
