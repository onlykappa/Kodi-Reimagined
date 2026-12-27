import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'resources','lib'))
def windows():
 """Windows (Version 1.2 board settings-13): every Check for updates (settings.xml check_now, the Settings and navigation rows, the bell notice)
 opens the Windows app's own page; the phone updater (updates.py) never runs there, and its quiet check is the Windows service's own."""
 try:
  import xbmc
  return bool(xbmc.getCondVisibility('System.Platform.Windows'))
 except Exception:
  return False
if windows():
 if not (len(sys.argv)>1 and sys.argv[1]=='--check'):
  import xbmc
  xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,update)')
else:
 import updates
 updates.run(check_only=len(sys.argv)>1 and sys.argv[1]=='--check')
