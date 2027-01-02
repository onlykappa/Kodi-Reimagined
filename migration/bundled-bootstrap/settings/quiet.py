"""A failure that must not stop playback still gets one log line (ISSUE-694).

`except Exception:pass` hid, among others, the line that says why a stream opened slowly. `note(where, error)` logs
"Kodi iOS quiet failure: <where>: <ErrorType> <short text>" once per place and error type per session, so a loop that
fails every second writes one line, not thousands. It never raises."""
_SEEN=set()
LIMIT=200

def note(where,error,log=None):
 try:
  key=(where,type(error).__name__)
  if key in _SEEN or len(_SEEN)>=LIMIT:return False
  _SEEN.add(key)
  text='Kodi iOS quiet failure: %s: %s %s'%(where,type(error).__name__,str(error)[:80].replace('\n',' '))
  if log is None:
   import xbmc;log=lambda line:xbmc.log(line,xbmc.LOGINFO)
  log(text);return True
 except Exception:
  return False
