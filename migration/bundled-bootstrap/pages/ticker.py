"""One thread for the slow housekeeping loops (ISSUE-696, roadmap reliability item 8).

The service ran about 60 threads, 20 of them small pollers that each slept in `waitForAbort(n)` and woke to look at one
thing. Each thread costs memory and a wake-up on the iPhone 7. A Ticker runs many such tasks in ONE thread: a task is
`step()` that does one round and returns the seconds until it wants to run again (None keeps its last interval).
A step that raises is logged once (quiet.note) and tried again after its interval; it never stops the others.
Steps run one after another, so a slow step delays the rest: keep only quick checks here (not downloads, not
anything that waits on the network)."""
import time

def stacks(limit=14,depth=5,frames=None):
 """One line per Python thread: its name and the innermost `depth` calls (file:line function), so a log of a frozen screen says where each thread is waiting (owner iPhone 7 log 8b99f0e2:
 the driver thread stopped inside a step and nothing said which)."""
 import sys,threading,os
 names={t.ident:t.name for t in threading.enumerate()}
 out=[]
 for ident,frame in (frames if frames is not None else sys._current_frames()).items():
  if ident==threading.get_ident():continue
  trail=[]
  while frame is not None and len(trail)<depth:
   trail.append('%s:%d %s'%(os.path.basename(frame.f_code.co_filename),frame.f_lineno,frame.f_code.co_name));frame=frame.f_back
  out.append('%s < %s'%(names.get(ident,str(ident)),' < '.join(trail)))
 return out[:limit]

class Ticker:
 def __init__(self,wait,clock=time.monotonic,log=None):
  self.wait=wait;self.clock=clock;self.log=log;self.tasks=[]   # [due, every, name, step]
  self.running=None   # (name, started) of the step in progress: a step that never returns is named in the log by watch() (owner iPhone 7 log 18efd33f: the ticker stopped after 13:52:23 and nothing said which poller held it)

 def add(self,name,every,step,first=None):
  self.tasks.append([self.clock()+(every if first is None else first),every,name,step])

 def run_once(self):
  """Runs what is due; returns seconds until the next one is (never negative, at most 60)."""
  now=self.clock()
  for task in self.tasks:
   if task[0]<=now:
    began=self.clock();self.running=(task[2],began)
    try:
     nxt=task[3]()
     if nxt is not None:task[1]=float(nxt)
    except Exception as error:
     try:__import__('quiet').note('ticker '+task[2],error,self.log)
     except Exception:pass
    self.running=None
    took=self.clock()-began
    if took>1.0 and self.log:
     try:self.log('Kodi iOS ticker: step %s took %d ms'%(task[2],int(took*1000)))
     except Exception:pass
    task[0]=self.clock()+task[1]
  return max(0.05,min(60.0,min((t[0] for t in self.tasks),default=60.0)-self.clock()))

 def run(self):
  """The thread body: until wait(seconds) says Kodi is quitting."""
  while True:
   if self.wait(self.run_once()):return

 def watch(self,after=8.0,every=10.0):
  """A second thread's body: says so in the log while one step has not returned for `after` seconds (then every `every` seconds)."""
  said=None
  while not self.wait(2):
   current=self.running
   if not current:said=None;continue
   name,began=current;age=self.clock()-began
   if age>=after and (said is None or self.clock()-said>=every):
    said=self.clock()
    if self.log:
     try:self.log('Kodi iOS ticker: step %s has not returned for %d s'%(name,int(age)))
     except Exception:pass
     if True:
      try:
       for line in stacks():self.log('Kodi iOS stuck: '+line)
      except Exception:pass
