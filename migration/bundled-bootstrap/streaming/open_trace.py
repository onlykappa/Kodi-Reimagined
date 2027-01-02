"""One log line per stream open: where the seconds went (ISSUE-695).

The plugin script (own_play) and the service are different interpreters, so the marks travel in a Home window
property, `KodiIOS.OpenTrace` = "tap@<unix seconds>,link@..,handover@..". The service finishes it at the first
frame (Player.OnAVStart) and logs

  Kodi iOS open summary: 6.2 s to first frame | finding the link 3.1 s | handing over 1.1 s | Kodi starting 2.0 s | route cache 6/8 | link wifi | uploads held | p2p no

Only the stages that were marked appear. A trace older than STALE seconds is dropped (a skipped play must not
claim the next one's time). Nothing here may raise into playback.

Fast start (Sir 2026-12-30): the same line ends with every step, in seconds after the tap, and the same on all devices:

  ... | steps card 1.2, setup 1.3, search 1.4, found 3.4, cache 3.9, ready 3.9, pick 15.0, link 15.9, handover 16.0 | waited 7.1 s | debrid 4k

`waited` is the time to the picture without the time the person took to choose (ready -> pick). No title and no address is ever in the line."""
import time

PROP='KodiIOS.OpenTrace'
STALE=600
STAGES=(('tap','link','finding the link'),('link','handover','handing over'),('handover','frame','Kodi starting'))
STEPS=('card','setup','search','found','cache','ready','pick','link','handover')
KIND='KodiIOS.OpenKind'      # 'debrid 4k', 'hosted 1080p': what was opened, never what it is called

def _busy():
 """(this process, all programs, the time all processors had) in processor seconds; None where Windows is not asked."""
 import os
 if os.name!='nt':return None
 try:
  import ctypes
  idle,kernel,user=(ctypes.c_ulonglong() for _ in range(3))      # kernel holds idle too
  if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle),ctypes.byref(kernel),ctypes.byref(user)):return None
  own=os.times();whole=(kernel.value+user.value)/1e7
  return own.user+own.system,whole-idle.value/1e7,whole
 except Exception:return None

class Steps(object):
 """Where the seconds of a wait go, in one log line: seconds per step, how much of it this thread really worked, and on Windows how busy the PC and Kodi were meanwhile. Little work and
 a busy Kodi: its other scripts were in the way. Little work and a busy PC: other programs were. No title is in the line."""
 def __init__(self,what,clock=time.monotonic,worked=time.thread_time,busy=_busy):
  self.what,self.clock,self.worked,self.busy=what,clock,worked,busy
  self.marks=[('',clock())];self.work=worked();self.load=busy()

 def at(self,name):self.marks.append((name,self.clock()))

 def line(self,least=0.0):
  """'' for a wait shorter than `least` seconds."""
  whole=self.marks[-1][1]-self.marks[0][1]
  if whole<least or len(self.marks)<2:return ''
  parts=[', '.join('%s %.1f'%(name,at-before) for (_,before),(name,at) in zip(self.marks,self.marks[1:])),'worked %.1f of %.1f s'%(self.worked()-self.work,whole)]
  now=self.busy() if self.load else None
  if now and now[2]>self.load[2]:
   had=now[2]-self.load[2];parts.append('processor %d %% busy, Kodi %d %%'%(100*(now[1]-self.load[1])/had,100*(now[0]-self.load[0])/had))
  return 'Kodi iOS steps to %s: %s'%(self.what,' | '.join(parts))

FIRST='KodiIOS.OpenFirst'    # until when (unix seconds) an opening goes before the rows of the page behind it (plugin.video.kodi.ios.watch default.py, behind_the_opening)

def rows_wait(home,clock=time.time):
 try:home.setProperty(FIRST,'%.3f'%(clock()+15))
 except Exception:pass

def rows_may_load(home):
 try:home.clearProperty(FIRST)
 except Exception:pass

def begin(home,clock=time.time):
 rows_wait(home,clock)
 try:home.setProperty(PROP,'tap@%.3f'%clock())
 except Exception:pass

def mark(home,name,clock=time.time):
 if name=='ready':rows_may_load(home)      # the card can be read; from the choice to the link the opening goes first again
 elif name=='pick':rows_wait(home,clock)
 try:
  text=home.getProperty(PROP)
  if text:home.setProperty(PROP,text+',%s@%.3f'%(name,clock()))
 except Exception:pass

def parse(text):
 marks={}
 for part in (text or '').split(','):
  name,_,at=part.partition('@')
  try:marks[name]=float(at)
  except ValueError:pass
 return marks

def first(text):
 """{step: the first time it was marked}: a step marked twice (a second card, a second search) keeps its first."""
 marks={}
 for part in (text or '').split(','):
  name,_,at=part.partition('@')
  try:marks.setdefault(name,float(at))
  except ValueError:pass
 return marks

def summary(text,facts,now):
 """-> the log line, or None when there is no live trace. `facts`: route, link, uploads (bool), p2p (bool)."""
 marks=parse(text)
 if 'tap' not in marks or not 0<=now-marks['tap']<=STALE:return None
 marks['frame']=now
 parts=['%.1f s to first frame'%(now-marks['tap'])]
 last='tap'
 for _,end,label in STAGES:
  if end in marks and last in marks and marks[end]>=marks[last]:
   parts.append('%s %.1f s'%(label,marks[end]-marks[last]));last=end
  elif end!='frame' and end not in marks:continue
 facts=facts or {}
 if facts.get('route'):parts.append('route '+str(facts['route'])[:60])
 if facts.get('link'):parts.append('link '+str(facts['link']))
 parts.append('uploads held' if facts.get('uploads') else 'uploads not held')
 parts.append('p2p '+('yes' if facts.get('p2p') else 'no'))
 once=first(text)
 steps=['%s %.1f'%(name,once[name]-once['tap']) for name in STEPS if name in once and once[name]>=once['tap']]
 if steps:parts.append('steps '+', '.join(steps))
 if 'ready' in once and 'pick' in once and once['pick']>=once['ready']:parts.append('waited %.1f s'%(now-once['tap']-(once['pick']-once['ready'])))
 if facts.get('kind'):parts.append(str(facts['kind'])[:20])
 return 'Kodi iOS open summary: '+' | '.join(parts)

def shown_as(resolution):
 """Kodi's word for the real picture ('1080', '4K', '576') as the box that would have stood for it, or ''."""
 text=str(resolution or '').upper()
 return '4k' if text in ('4K','8K') else '' if not text.isdigit() else '1080p' if int(text)>=1080 else '720p' if int(text)>=720 else 'sd'

def compare(kind,resolution):
 """-> the log line when the picture is not what the box said, or None."""
 said,real=str(kind or '').rpartition(' ')[2],shown_as(resolution)
 return 'Kodi iOS open: the picture is %s, the box said %s'%(real,said) if real and said in ('4k','1080p','720p','sd') and real!=said else None

def look(kind,log,xbmc=None,wait=3):
 """Once per start, a moment after the first picture (Kodi knows its size then). Its own thread: a notification must not wait."""
 def work():
  try:
   kodi=xbmc or __import__('xbmc');kodi.sleep(int(wait*1000));line=compare(kind,kodi.getInfoLabel('VideoPlayer.VideoResolution'))
   if line:log(line)
  except Exception:pass
 import threading;thread=threading.Thread(target=work,name='picture size',daemon=True);thread.start();return thread

def finish(home,facts,log,clock=time.time):
 rows_may_load(home)      # the picture is there
 try:
  text=home.getProperty(PROP);known=dict(facts() if callable(facts) else facts or {});known.setdefault('kind',home.getProperty(KIND))
  line=summary(text,known,clock())
  home.clearProperty(PROP);home.clearProperty(KIND)
  if line:
   log(line)
   if known.get('kind'):look(known['kind'],log)
  return line
 except Exception:
  return None
