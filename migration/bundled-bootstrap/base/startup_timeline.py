"""One log line for the whole start-up: seconds per stage (ISSUE-695).

`stage()` in service.py already logs each stage as "+N s since start". Reading a slow first launch meant subtracting
those by hand. This turns the list of (stage, seconds since start) into "stage N s" pieces, the last one running up to `end`."""

def line(stages,end,imports=None,first_open=False,outcome=''):
 parts=[]
 if imports is not None:parts.append('imports %.1f s'%imports)
 for (name,at),nxt in zip(stages,[t for _,t in stages[1:]]+[end]):
  parts.append('%s %.1f s'%(name,max(0.0,nxt-at)))
 slow=max(((max(0.0,nxt-at),name) for (name,at),nxt in zip(stages,[t for _,t in stages[1:]]+[end])),default=None)
 head='Kodi iOS startup timeline: %.1f s set-up%s%s'%(end,' (first open)' if first_open else '',(' ('+outcome+')') if outcome else '')
 if slow and slow[0]>=1:head+=' | slowest %s %.1f s'%(slow[1],slow[0])
 return head+' | '+' | '.join(parts) if parts else head
