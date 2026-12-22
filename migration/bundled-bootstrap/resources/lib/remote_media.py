"""Service-owned foreground HTTP source cache for AirPlay/TV; reuse Drive's byte-range engine.

Only the original resolved stream URL/headers are held in RAM. A per-launch authenticated
loopback control endpoint gives other Kodi interpreters a source URL that survives their exit.
One source at a time, at most 96 MiB cached, no Drive OAuth or media files.
"""
import http.server,ipaddress,json,secrets,socket,threading,time,urllib.error,urllib.parse,urllib.request
import drive_stream,umbrella_recovery
PROPERTY='KodiIOS.RemoteMedia'
BLOCK=4*1024*1024;KEEP=24;AHEAD=4
CAST_AHEAD=10   # blocks read ahead for a TV (40 MB, about a minute of a 5 Mbit/s picture; Kodi's own player keeps AHEAD): owner log bf405ebe, the cast had no lead at all
# ISSUE-259: a video playing in Kodi has its first two blocks and its last block read once it has played steadily for
# WARM_AFTER seconds on Wi-Fi (12 MiB; Matroska usually keeps its index at the end), so Play on TV skips opening the source.
WARM_BLOCKS=2;WARM_AFTER=8
# ISSUE-280 (owner, build 430 log 72b62563: an Umbrella episode sat at "Getting ready to play… 0%" for 32 s, 19 s of it
# inside Kodi's own open of the MKV over one AllDebrid connection, about 0.7 MB/s each: ISSUE-163): Kodi's own player
# reads an Umbrella MKV / AVI / WebM through this cache too: four connections at once, and the file's first blocks and
# its last block (Matroska's tags and index) asked for the moment the link is known. Released after KODI_IDLE seconds
# with no read. False: Kodi reads the link itself, as before.
# OFF (owner, build 442: no Umbrella stream plays, fresh or resumed from Continue Watching): Kodi reads the AllDebrid
# link itself again, as in build 430, until this route is proven on the phone. Play on TV still uses the cache.
KODI_IDLE=120
# ISSUE-300 (owner log 074adcd9, build 466: a resumed Umbrella episode took 23.5 s, 20.2 s of it Kodi opening the MKV over
# one AllDebrid connection): the route is back on. The build-442 failure came from the ISSUE-282 restart loop (a new
# cache every restart, Kodi pointed at an old one), fixed since; the fallback (FIRST_ANSWER) now sees the link's first
# answer at once. Desktop Kodi rig, 0.7 MB/s per connection, an MKV with 20 MB of fonts: 29 s direct, 7.3 s via the cache.
KODI_PLAYBACK=True
DIRECT_ONLY=__import__('os').name=='nt'   # Windows desktop: Kodi plays the link itself at once. The cache cost every open 3.5 s there and then went direct anyway (PC log 2026-12-12: `route: direct (the cache was not ready) wait_ms=3530 blocks=1/3`, three blocks `_SourceClosed`); the phone (not Windows) keeps the cache
# ISSUE-281 (owner: stuck, then a crash on Resume): a paused player reads nothing, so the idle rule closed the source
# under it and Resume reopened a dead 127.0.0.1 address. While Kodi still has this source open (playing or paused) it
# is kept, up to KODI_CAP seconds with no read.
KODI_CAP=30*60
# ISSUE-281 (owner, build 442: an Umbrella episode sat at "Opening the video · 0 of 12 MB", then the app crashed on Resume):
# ISSUE-303: Kodi is handed the cache only after all opening blocks are complete within FIRST_ANSWER seconds;
# a size or one split piece is not enough. Otherwise cancel its reads and preserve the original direct source.
# ISSUE-477 (owner, 2026-11-24: Umbrella openings are inconsistent). 21 Umbrella opens in the logs of builds 640-693: with the opening blocks in (cache 3/3, wait 0-240 ms) the open took 0.2-3.2 s; when the
# cache gave up at about 2 s (`direct 0-2/3 wait 2.0 s`: hopeless() projected a finish just past the 5 s budget) the direct open then took 6-8 s more, 10-18 s to the first picture, and nothing was
# kept for the next time. Giving the blocks up to 8 s is cheaper than that fallback; a server that is dead or really slow (0.2 MB/s needs 60 s) is still dropped after EARLY_LOOK by hopeless().
FIRST_ANSWER=8.0
OWN_FIRST_ANSWER=4.0   # the app's own sources (bare=True): the cache has this long to hold the opening blocks, else the link plays directly (owner 2026-12-07: opens under 5 s)
_BROKER=[None]   # ISSUE-281: one cache per service run; a restarted Drive loop reuses it
# ISSUE-302 (owner, build 470, log 2979ea67: an Umbrella episode sat at "Opening the video · 4 of 12 MB, 33 %", AllDebrid
# "sending it slowly (0.2 MB/s)", no picture after 126 s, on Wi-Fi with nothing else copying): a 4 MiB block came over ONE
# connection and nothing is served until the whole block is here, so at 0.2 MB/s each block took 20 s, and the three
# opening blocks (the first two and the last) were fetched one after another: 60 s before the first picture. Debrid links
# are slow per connection, not per phone (ISSUE-163): each block is now fetched as SPLIT parallel ranges, and the opening
# blocks together. At most PIECES requests run at once, so a link that limits connections is not flooded.
SERIAL_FAMILIES=('debrid.it','real-debrid.com','debrid-link.com','debrid-link.fr','premiumize.me','alldebrid.com','torbox.app');SERIAL_PIECES=2
SPLIT=4;PIECES=6;SPLIT_MIN=256*1024   # PIECES 8 -> 6 (build 646 log d8f39741: the read-ahead blocks 5-8 and the resume blocks were all refused, "Drive answered without the asked byte range", after 4.6-6.5 s while the blocks Kodi waited on came through)
TYPES={'mkv':'video/x-matroska','avi':'video/x-msvideo','webm':'video/webm'}
RACE=20          # ISSUE-315: a Kodi source replaced this soon after it was opened is kept beside the new one
KODI_AHEAD=2     # ISSUE-315: blocks after the opening ones fetched at once for Kodi (it reads the file's start next); 4 -> 2 in build 647: fewer refused ranges
# ISSUE-317 (owner log d3c14036, build 482: the cache route with all three opening blocks ready in 4.3 s still took 31.3 s
# for Kodi to open; the direct link 19.6 s): every read Kodi makes through the cache (offset, length, time, how long it
# waited for blocks) and every block fetched, for READ_LOG_FOR seconds after the source opens (READ_LOG_MAX lines at most).
READ_LOG_FOR=90;READ_LOG_MAX=150
INTEGRITY=('wrong byte range','different file','complete range')   # ISSUE-344: a refused range (whole-file answer) is retried
REFUSED_FOR,REFUSED_PLACES=60,2   # ISSUE-344: after a ranged request answered with the whole file
CALM_FOR=30      # ISSUE-321: seconds of half the request places after an upstream failure
BLOCK_RETRIES=2  # ISSUE-317: more tries for a block a reader waits on (each try is up to 3 requests per piece)
OBSERVE_SECONDS=30;OBSERVE_MAX=16   # Kodi's own opening: the reads in its first 30 s name the blocks the next Continue needs (resume_cache.observe)
OPEN_BLOCKS=2    # ISSUE-317: leading blocks a Kodi source must hold before Kodi is handed it (with the last block)
LOOP_WINDOW=90   # ISSUE-306: seconds in which a second hand-off after one Kodi never read means Umbrella is cycling its sources
_LAST=[0.0]
# ISSUE-488 (owner log ff742bd7, over mobile data): one Dragon Ball Z pick sent Umbrella round its 94 sources for the 7 minutes the log lasts, 1,571 hand-offs, each
# one a cache attempt or a direct check (two 64 KB reads, about a second) on the phone's data line, while the owner opened five more videos. After CYCLE_MAX hand-offs
# in CYCLE_WINDOW seconds the rest get no checks at all: the link goes straight through as Umbrella gave it, which is what a cycling Umbrella needs to finish.
CYCLE_WINDOW,CYCLE_MAX=20.0,4
_CALLS=[];_CYCLE_NOTE=[0.0]
def cycling(now):
 """Record an Umbrella unlock at `now` (umbrella_recovery.remember, the one caller: Continue, Play on TV and the library never count); True when this is more
 than CYCLE_MAX in the last CYCLE_WINDOW seconds."""
 _CALLS.append(now);del _CALLS[:-(CYCLE_MAX+2)]
 yes=len(_CALLS)>CYCLE_MAX and now-_CALLS[0]<CYCLE_WINDOW
 if yes and now-_CYCLE_NOTE[0]>=10:
  _CYCLE_NOTE[0]=now
  try:import xbmc;xbmc.log('Kodi iOS stream opening: Umbrella is cycling its sources (%d unlocks in %d s): no checks for these links'%(len(_CALLS),int(CYCLE_WINDOW)),xbmc.LOGINFO)
  except Exception:pass
 return yes


def eligible(source,bare=False):
 """bare=True (the app's own sources, ISSUE-649): a debrid link whose path has no file ending at all is taken too; a link that names another type (.mp4) is still not."""
 raw=source.partition('|')[0];p=urllib.parse.urlsplit(raw)
 if p.scheme not in ('http','https') or not p.hostname:return False
 if not p.path.lower().endswith(('.mkv','.avi','.webm')):
  import os
  if not (bare and not os.path.splitext(p.path.rstrip('/'))[1]):return False
 if p.hostname.lower()=='localhost':return False
 try:return not ipaddress.ip_address(p.hostname).is_loopback
 except ValueError:return True


class _SourceClosed(RuntimeError):pass


class _Gate:
 """ISSUE-317: at most `size` requests at once, like the semaphore it replaces, but a free place goes to the most urgent
 waiter first: 0 a block Kodi is waiting on, 1 the opening blocks, 2 read-ahead nobody has asked for yet."""
 def __init__(self,size):
  self.free=size;self.size=size;self.cond=threading.Condition();self.waiting=[];self.calm_until=0.0;self.calm_places=size
 def calm(self,seconds=CALM_FOR,places=None):
  """ISSUE-321: after an upstream failure, half the places for a while (a debrid server that resets connections when
  too many arrive at once answers fewer, steadier ones). ISSUE-344: `places` sets a tighter limit (it never loosens one
  still running)."""
  with self.cond:
   limit=max(1,int(places)) if places else max(2,self.size//2)
   until=time.monotonic()+seconds
   if time.monotonic()<self.calm_until:limit=min(limit,self.calm_places)
   self.calm_until=max(self.calm_until,until);self.calm_places=limit
 def _room(self):
  used=self.size-self.free
  return used<(self.calm_places if time.monotonic()<self.calm_until else self.size)
 def acquire(self,timeout=None,priority=2,since=None):
  with self.cond:
   ticket=[priority,since or time.monotonic()];self.waiting.append(ticket)
   try:
    end=None if timeout is None else time.monotonic()+timeout
    while self.free<=0 or not self._room() or min(self.waiting)!=ticket:
     left=None if end is None else end-time.monotonic()
     if left is not None and left<=0:return False
     self.cond.wait(left if left is None else min(left,.05))
    self.free-=1;return True
   finally:
    self.waiting.remove(ticket);self.cond.notify_all()
 def release(self):
  with self.cond:self.free+=1;self.cond.notify_all()


class _Response:
 """A foreground read can be interrupted without changing Drive preparation's shared reader."""
 def __init__(self,owner,response):
  self.owner,self.response=owner,response;self.closed=False
 def __getattr__(self,name):return getattr(self.response,name)
 def read(self,size):
  if self.owner.cancelled.is_set():raise _SourceClosed('Stream cache closed')
  try:data=getattr(self.response,'read1',self.response.read)(size)
  except Exception:
   if self.owner.cancelled.is_set():raise _SourceClosed('Stream cache closed') from None
   raise
  if self.owner.cancelled.is_set():raise _SourceClosed('Stream cache closed')
  return data
 def close(self):
  with self.owner.response_lock:
   if self.closed:return
   self.closed=True;self.owner.responses.discard(self)
  try:self.response.close()
  finally:self.owner.pieces.release()
 def abort(self):
  # HTTPResponse.close alone can wait on a BufferedReader held by a stalled read. Interrupt its socket first.
  sock=getattr(getattr(getattr(self.response,'fp',None),'raw',None),'_sock',None)
  if sock is not None:
   try:sock.shutdown(socket.SHUT_RDWR)
   except OSError:pass
  threading.Thread(target=self.close,daemon=True).start()


class Foreground(drive_stream.DriveStream):
 label='The stream server'   # not Drive: a debrid or other HTTPS stream (owner log a048629b)
 def __init__(self,source,context=None,open_url=None,clock=time.monotonic):
  raw,_,extra=source.partition('|');p=urllib.parse.urlsplit(raw)
  if p.scheme not in ('http','https') or not p.hostname:raise ValueError('Not an HTTP media source')
  self.remote_url=raw
  # ISSUE-300: the file's size as soon as the link's first answer arrives (its Content-Range), not after the whole first
  # 4 MB block: at ~0.7 MB/s that block takes ~6 s, longer than for_kodi's FIRST_ANSWER, so Kodi always fell back.
  self.answered_size=0;self.observed=[]   # the blocks Kodi read while it opened this link (resume_cache.observe)
  self.cancelled=threading.Event();self.response_lock=threading.Lock();self.responses=set()
  # Build 653 log d63069c3: Continue played through this cache and every block after the opening was refused ("Drive answered without the asked byte range",
  # 4-30 s each, Kodi's reads waited up to 28 s): the debrid server answers one or two connections and refuses a crowd. Its links are read one request at a time
  # in 2 places, as Kodi's own player reads them (SERIAL_FAMILIES, and any server a refusal was seen from).
  self.serial=serial_host(source)
  self.split=1 if self.serial else SPLIT
  self.pieces=_Gate(SERIAL_PIECES if self.serial else PIECES);self.urgent=set();self.connect_timeout=20;self.opening_deadline=None
  self.renew_lock=threading.Lock();self.renewal=None;self.renew_link=None;self.renewed=False;self.renewal_state='unavailable'
  self.renew_clock=clock;self.renew_after=0.0
  self.remote_headers={k:v for k,v in urllib.parse.parse_qsl(extra,keep_blank_values=True)
                       if k.lower() not in ('host','range','connection','content-length','transfer-encoding')}
  if not any(k.lower()=='user-agent' for k in self.remote_headers):self.remote_headers['User-Agent']='Kodi-iOS-AirPlay/1'
  opener=open_url or (lambda request,timeout:urllib.request.urlopen(request,timeout=timeout,context=context))
  def remote(request,timeout):
   since=time.monotonic()   # ISSUE-317: its place in the queue is kept while it re-checks cancellation and urgency
   while not self.cancelled.is_set():
    if self.pieces.acquire(timeout=.05,priority=self._priority(request),since=since):break
   else:raise _SourceClosed('Stream cache closed')
   response=None;tracked=False
   try:
    if self.cancelled.is_set():raise _SourceClosed('Stream cache closed')
    # ISSUE-317 (owner log cf038697, build 482: three "Transferred a partial file" cuts while Kodi opened through the cache,
    # 31.3 s): the opening's budget (deadline, short timeouts) is for the blocks that decide the route, not for the next
    # blocks started at 4.3 s with under a second left, nor for Kodi's own reads or read-ahead.
    budgeted=self._priority(request)==1;deadline=self.opening_deadline if budgeted else None
    remaining=None if deadline is None else deadline-time.monotonic()
    if remaining is not None and remaining<=0:raise _SourceClosed('Stream opening budget expired')
    limit=timeout if deadline is None else min(timeout,self.connect_timeout,remaining)
    try:response=self._open_remote(request,limit,opener,budgeted=budgeted)
    except Exception:
     if self.cancelled.is_set():raise _SourceClosed('Stream cache closed') from None
     raise
    guarded=_Response(self,response)
    with self.response_lock:
     if self.cancelled.is_set():raise _SourceClosed('Stream cache closed')
     self.responses.add(guarded);tracked=True
    return guarded
   finally:
    if not tracked:
     self.pieces.release()
     if response is not None:response.close()
  # This is the playing movie, not a background download competing with it.
  super().__init__(lambda:'',context=context,open_url=remote,block_size=BLOCK,keep=KEEP,playback=True)
  self.ahead_blocks=AHEAD
  self.gate=type('ForegroundGate',(),{'after':lambda *args,**kwargs:None})()
  # ISSUE-306 (owner, build 475, log eadd0349: Umbrella handed six sources over one after another, the cache admitted each
  # (blocks 3/3, no errors), and none played): the address Kodi opens now ends in the file's own name and the reply names
  # its video type, as the Drive proxy's does (the one Kodi plays Drive copies from on the phone). It was ".../media/source"
  # with application/octet-stream, an address no Kodi video path had ever played on the phone.
  name=urllib.parse.unquote(urllib.parse.urlsplit(raw).path.rsplit('/',1)[-1]) or 'video.mkv'
  self.content_type=TYPES.get(name.rsplit('.',1)[-1].lower(),'video/x-matroska')
  self.served=0
  self.born=time.monotonic();self.reads=[];self.logged=0   # ISSUE-317: the read trace of the opening
  self.open_blocks=WARM_BLOCKS   # ISSUE-317: leading blocks the opening needs (OPEN_BLOCKS for Kodi's own player)
  self.block_retries=BLOCK_RETRIES   # ISSUE-317: a failed block is fetched again before a reader's read is cut
  self.media_url=self.url('media').rsplit('/',1)[0]+'/'+urllib.parse.quote(name,safe='')

 def _open_remote(self,request,timeout,opener,budgeted=True):
   headers=dict(self.remote_headers);headers['Range']=request.get_header('Range')
   attempted=self.remote_url
   def open_source(url):
    if self.cancelled.is_set():raise _SourceClosed('Stream cache closed')
    deadline=self.opening_deadline if budgeted else None   # read now: a renewal may have used up the budget
    remaining=timeout if deadline is None else min(timeout,deadline-time.monotonic())
    if remaining<=0:raise _SourceClosed('Stream opening budget expired')
    request=urllib.request.Request(url,headers=headers)
    # The system opener buffers a piece and may follow redirects internally; share the entire opening deadline.
    request._kodi_open_deadline=deadline;request._kodi_cancelled=self.cancelled.is_set
    return opener(request,remaining)
   try:response=open_source(attempted)
   except urllib.error.HTTPError as error:
    error.close()
    if error.code not in (401,403,404,410) or not self._renew(attempted):raise
    response=open_source(self.remote_url)
   span=drive_stream.SPAN.match(response.headers.get('Content-Range') or '')
   start=int(headers['Range'][6:].split('-')[0])
   if (getattr(response,'status',None) or response.getcode())==206 and (not span or int(span.group(1))!=start):
    response.close();raise ConnectionError('Stream server returned the wrong byte range')
   if span:
    with self.response_lock:
     total=self.answered_size or self.blocks.sizes.get('media')
     if total and int(span.group(3))!=total:
      response.close();raise ConnectionError('The refreshed stream is a different file')
     self.answered_size=int(span.group(3))
   return response

 def close(self):
  self.cancelled.set()
  with self.response_lock:responses=tuple(self.responses)
  for response in responses:response.abort()
  super().close()

 def _fetch(self,item,start,end):
  """ISSUE-302: the block as SPLIT ranges read at once (joined in order); small or single-piece ranges as before."""
  began=time.monotonic()
  try:
   result=self._fetch_block(item,start,end)
  except _SourceClosed:raise
  except Exception as error:
   # ISSUE-321 (owner log a30fb0aa: every block in flight failed with ConnectionError just after the picture, and Kodi's
   # reads waited 7-23 s): name the error, calm the request rate, and try the block once more over one connection.
   self._trace('block',start//self.block_size,began,error=describe(error))
   # ISSUE-344 (owner log a83e06c7, build 513: "Drive answered without the asked byte range" again and again while Kodi
   # and AirPlay read one AllDebrid link; most pieces in flight failed, single ones went through): the server answers
   # a ranged request with the whole file (200) when too many connections ask at once. Two places for a minute.
   if 'without the asked byte range' in str(error):
    self.pieces.calm(REFUSED_FOR,places=REFUSED_PLACES)
    note_slow(None,self.remote_url)   # this server refuses a crowd: its next source is read serially from the start (serial_host)
   else:self.pieces.calm()
   # Only a failed transfer is tried again; an answer that contradicts the file (a wrong range, another size, pieces
   # that do not make one block) never becomes a block (ISSUE-303 integrity).
   if self.cancelled.is_set() or any(w in str(error) for w in INTEGRITY):raise
   began=time.monotonic()
   # Preserve the previous retry budget for a server that continues refusing after the split requests. Without this,
   # stopping the split attempts early also removes up to eight opportunities for an upstream source to recover.
   fallback_limit=3 if isinstance(error,drive_stream.RangeRefused) else 1
   for fallback in range(fallback_limit):
    try:
     result=super()._fetch(item,start,end);break
    except drive_stream.RangeRefused as again:
     if self.cancelled.is_set() or fallback+1==fallback_limit:
      self._trace('block',start//self.block_size,began,error='retry '+describe(again));raise
     time.sleep(.25*(fallback+1))
    except Exception as again:
     self._trace('block',start//self.block_size,began,error='retry '+describe(again));raise
  self._trace('block',start//self.block_size,began,size=len(result[0]))
  return result

 def want(self,index):
  """ISSUE-317: a reader (Kodi) waits on this block now: its pieces go before read-ahead."""
  with self.response_lock:self.urgent.add(index)

 def _priority(self,request):
  try:index=int(request.get_header('Range')[6:].split('-')[0])//self.block_size
  except Exception:return 2
  if index in self.urgent:return 0
  total=self.answered_size or self.blocks.sizes.get('media') or 0
  if index<self.open_blocks or (total and index==(total-1)//self.block_size):return 1
  return 2

 def relay_tail(self,item,position,end,write):
  """Bytes position..end relayed to `write` from ONE upstream connection as they arrive, for a source read serially (a debrid link). Returns how many were relayed
  (0: not used: not a serial source, the block is in the cache or on its way, or the server did not answer: the block path then reads it as before).
  Build 653 log d63069c3: Continue's cache fetched the file block by block and the debrid server refused almost every one (`RangeRefused`, Kodi's reads waited up to
  28 s); in the same logs Kodi's own direct reads of the same server never were refused. One streaming request from where Kodi reads, like its own, with the
  opening still answered from the kept blocks on the phone: fast to start and smooth after."""
  if not self.serial or self.cancelled.is_set():return 0
  size=self.block_size;index=position//size
  with self.blocks.lock:
   if (item,index) in self.blocks.data or (item,index) in self.blocks.pending:return 0
  self.want(index)
  try:
   response=self.open_url(urllib.request.Request(self.remote_url,headers={'Range':'bytes=%d-%d'%(position,end)}),20)
  except Exception:return 0
  sent=0
  try:
   while position+sent<=end and not self.cancelled.is_set():
    try:chunk=response.read(256*1024)
    except Exception:break   # the server cut it: what was relayed stands, the block path takes over from there
    if not chunk:break
    chunk=chunk[:end-position-sent+1]
    try:write(chunk)
    except OSError as error:raise BrokenPipeError('the reader went away') from error
    sent+=len(chunk)
    at=position+sent
    if at%size==0:   # at a block boundary: a block that is in the cache is served from it (the kept opening, the resume blocks)
     with self.blocks.lock:
      if (item,at//size) in self.blocks.data:break
  finally:
   try:response.close()
   except Exception:pass
  return sent

 def _observe(self,start,end):
  """The blocks Kodi's own opening of this link asks for (its first OBSERVE_SECONDS): kept by resume_cache so the next Continue has them on the phone (owner log 2026-12-14)."""
  try:
   first=start//BLOCK;last=min(end//BLOCK,first+1)   # a read that streams on names its first two blocks
   new=[i for i in range(first,last+1) if i not in self.observed]
   if not new or len(self.observed)>=OBSERVE_MAX:return
   self.observed.extend(new[:OBSERVE_MAX-len(self.observed)])
   import resume_cache
   if len(self.observed)>=3:resume_cache.observe(self.remote_url,self.observed)   # three blocks or more: a play that stops at once leaves the last good list alone
  except Exception as _e:__import__('quiet').note('opening blocks note',_e)

 def on_read(self,start,end,sent,took,waited,waits):
  """ISSUE-317: two lines per read Kodi makes through the cache: as it asks (sent is None) and as it ends."""
  at=time.monotonic()-took-self.born
  if sent is None:
   if at<=OBSERVE_SECONDS:self._observe(start,end)
   self._log('Kodi iOS cache read: at=+%.2fs offset=%d asked=%d'%(at,start,end-start+1));return
  self.reads.append((round(at,3),start,end,sent,round(took,3),round(waited,3)))
  self._log('Kodi iOS cache read done: at=+%.2fs offset=%d sent=%d took=%.2fs waited=%.2fs%s'%(
   at,start,sent,took,waited,(' waited_for=%s'%','.join(map(str,waits[:8]))) if waits else ''))

 def _trace(self,kind,index,began,size=0,error=''):
  now=time.monotonic()
  if kind=='block' and size and not error:   # ISSUE-498: every fetched block is a throughput sample of the real path (connection_speed.py)
   try:
    import connection_speed
    meter=self.__dict__.setdefault('speed_meter',connection_speed.Meter());meter.add(size,began,now);connection_speed.record(meter,now)
   except Exception as _e:__import__('quiet').note('speed meter',_e)
  self._log('Kodi iOS cache %s: index=%d at=+%.2fs took=%.2fs %s'%(kind,index,began-self.born,now-began,
            ('error=%s'%error) if error else 'bytes=%d'%size))

 def _log(self,line):
  if time.monotonic()-self.born>READ_LOG_FOR or self.logged>=READ_LOG_MAX:return
  self.logged+=1
  try:
   import xbmc;xbmc.log(line,xbmc.LOGINFO)
  except Exception:pass

 def _fetch_block(self,item,start,end):
  # Every block read of an opening, in milliseconds (owner, 2026-12-07: "every ms"): which block, how long, how many bytes, or what went wrong.
  began=time.monotonic()
  try:body=self._fetch_block_timed(item,start,end)
  except BaseException as error:
   self._block_line(start,end,began,error=type(error).__name__);raise
  self._block_line(start,end,began,got=len(body[0]));return body
 def _block_line(self,start,end,began,**facts):
  try:
   import flow_trace
   t0=flow_trace.started('open')
   if t0 is not None and 0<=time.time()-t0<180:flow_trace.mark('open','cache block',at_mb=round(start/1048576,1),want_mb=round((end-start+1)/1048576,1),took_ms=int((time.monotonic()-began)*1000),**facts)
  except Exception:pass
 def _fetch_block_timed(self,item,start,end):
  if self.cancelled.is_set():raise _SourceClosed('Stream cache closed')
  total=self.blocks.sizes.get(item);stop=end if total is None else min(end,total-1)
  split=self.split
  if split<=1 or stop-start+1<=split*SPLIT_MIN:return super()._fetch(item,start,end)
  step=-(-(stop-start+1)//split)
  spans=[(start+i*step,min(stop,start+(i+1)*step-1)) for i in range(split) if start+i*step<=stop]
  results=[None]*len(spans);errors=[]
  def piece(i,a,b):
   # A refused split range should yield to the existing single-connection fallback immediately. Retrying each piece
   # three times first can keep every reader waiting and flood a source that is already rejecting parallel requests.
   try:results[i]=super(Foreground,self)._fetch(item,a,b,fail_fast_range=True)
   except urllib.error.HTTPError as error:
    if error.code==416 and i>0:results[i]=(b'',None)   # the file ended inside the block
    else:errors.append(error)
   except Exception as error:errors.append(error)
  threads=[threading.Thread(target=piece,args=(i,a,b),daemon=True) for i,(a,b) in enumerate(spans)]
  for t in threads:t.start()
  for t in threads:t.join()
  if errors or any(r is None for r in results):raise errors[0] if errors else ConnectionError('Stream block was not read')
  size=next((r[1] for r in results if r[1]),total)
  body=b''.join(r[0] for r in results)
  if any(r[1] and r[1]!=size for r in results) or size is None or len(body)!=min(end,size-1)-start+1:
   raise ConnectionError('Stream block pieces do not describe one complete range')
  return body,size

 def configure_renewal(self,record,renew):
  if record and record.get('source')==self.remote_url:
   self.renewal=record;self.renew_link=renew;self.renewal_state='ready'

 def _renew(self,attempted):
  with self.renew_lock:
   if attempted!=self.remote_url:return True  # another reader renewed this source already
   if self.renew_clock()<self.renew_after or not self.renewal or not self.renew_link:return False
   self.renew_after=self.renew_clock()+60   # bound rejected-link loops, not the lifetime of a long movie
   self.renewed=True;self.renewal_state='refreshing'
   try:
    fresh=self.renew_link(self.renewal)
    if not umbrella_recovery.web(fresh) or fresh==self.remote_url:raise ValueError('No fresh stream link')
    self.remote_url=fresh;self.renewal_state='refreshed';return True
   except Exception:
    self.renewal_state='failed';return False


class Broker:
 def __init__(self,context=None,source_factory=None,renew_link=None,open_url=None,playing=None):
  self.playing=playing or (lambda:'')   # ISSUE-281: the file Kodi has open ('' when none)
  self.lock=threading.Lock();self.current=None;self.ident='';self.secret=secrets.token_urlsafe(24)
  self.previous=None   # ISSUE-315: (ident, source, link, opened) of a Kodi source a second hand-off replaced just now
  self.warm=False;self.source=''   # ISSUE-259: current is a warmed source no TV has taken yet
  self.kodi=False;self.opened=0.0  # ISSUE-280: current is what Kodi's own player reads (released when idle)
  self.factory=source_factory or (lambda source:Foreground(source,context=context,open_url=open_url))
  self.renew_link=renew_link or (lambda record:umbrella_recovery.renew(record,context=context))
  broker=self
  class Handler(http.server.BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def do_POST(self):
    if self.path!='/'+broker.secret:self.send_error(404);return
    try:
     size=int(self.headers.get('Content-Length') or 0)
     if not 0<size<=32768:raise ValueError('Invalid request size')
     request=json.loads(self.rfile.read(size))
     with broker.lock:
      action=request.get('action')
      if action=='open':
       source=request.get('source','')
       if not eligible(source,bool(request.get('bare'))):raise ValueError('Not a remote file source')   # bare: a debrid link with no file ending (build 1082 log 9554172b: for_kodi let it through, this refused it with a 400 and every own play went direct)
       # ISSUE-280: the source Kodi's player already reads is shared too (Play on TV asks for the same link).
       warmed=bool(broker.current and (broker.warm or broker.kodi) and broker.source==source)
       shared=warmed and broker.kodi
       if not warmed:
        # ISSUE-315 (owner log bdbdac02: two hand-offs 0.7 s apart for one play; the second closed the first's source, so
        # the first went direct after 1 s and Kodi opened it in 24 s): a Kodi source opened under RACE s ago stays open
        # beside the new one (one at most), so each hand-off finishes on its own source.
        old=broker.previous
        if broker.current and broker.kodi and time.monotonic()-broker.opened<RACE:
         broker.previous=(broker.ident,broker.current,broker.source,broker.opened)
        elif broker.current:broker.current.close()
        if old and old is not broker.previous:
         try:old[1].close()
         except Exception:pass
        broker.current=broker.factory(source)
       broker.ident=secrets.token_urlsafe(18);broker.warm=False;broker.source=source
       broker.current.configure_renewal(request.get('renewal'),broker.renew_link)
       ahead=request.get('ahead')
       if isinstance(ahead,int) and 0<ahead<=16:broker.current.ahead_blocks=ahead   # a TV's reader: a longer lead than Kodi's own (serial hosts still read none ahead)
       broker.kodi=request.get('player')=='kodi' or shared;broker.opened=time.monotonic()
       if broker.kodi and not warmed:
        first=OWN_FIRST_ANSWER if request.get('bare') else FIRST_ANSWER
        broker.current.connect_timeout=min(20,first)
        broker.current.opening_deadline=broker.opened+first
        broker.current.open_blocks=OPEN_BLOCKS
        resume=request.get('resume')
        resume=resume if isinstance(resume,(int,float)) and 0<resume<1 else None
        try:   # the opening kept from the last time this stream was played (resume_cache): in memory before Kodi reads, so the open and the resume seek need no network
         import resume_cache
         seeded=resume_cache.seed(broker.current,source)
         if seeded:
          import xbmc
          xbmc.log('Kodi iOS resume cache: %d kept blocks given to the opening'%seeded,xbmc.LOGINFO)
        except Exception:pass
        threading.Thread(target=prefetch,args=(broker.current,),kwargs={'blocks':OPEN_BLOCKS,'extra':KODI_AHEAD,'resume':resume},daemon=True).start()
       answer={'url':broker.current.media_url,'id':broker.ident,'warmed':warmed}
      elif action=='warm':
       source=request.get('source','')
       if not eligible(source):raise ValueError('Not a remote file source')
       if broker.current and not broker.warm:answer={'busy':True}   # a TV is playing from it: never take it away
       elif broker.current and broker.source==source:answer={'id':broker.ident}
       else:
        if broker.current:broker.current.close()
        broker.current=broker.factory(source);broker.ident=secrets.token_urlsafe(18);broker.warm=True;broker.source=source
        broker.kodi=False
        threading.Thread(target=prefetch,args=(broker.current,),daemon=True).start()
        answer={'id':broker.ident}
      elif action=='cool':
       if broker.warm and request.get('id')==broker.ident:
        if broker.current:broker.current.close()
        broker.current=None;broker.ident='';broker.warm=False;broker.source=''
       answer={'closed':True}
      elif action=='stats':
       # ISSUE-280: the opening card also needs whose source it is and how much of it is in memory (no URL, no id).
       snapshot={}
       ident,current=broker.ident,broker.current
       prev=broker.previous
       if prev and request.get('id') and request.get('id')==prev[0]:ident,current=prev[0],prev[1]   # ISSUE-315
       if current:
        snapshot=current.stats()
        with current.blocks.lock:
         size=int(current.blocks.sizes.get('media') or current.answered_size or 0)
         wanted=set(range(getattr(current,'open_blocks',WARM_BLOCKS)))|{(size-1)//current.block_size} if size else set()
         wanted={i for i in wanted if size and i*current.block_size<size}
         complete=lambda index:len(current.blocks.data.get(('media',index),b''))==min(current.block_size,size-index*current.block_size)
         ready=bool(wanted) and all(complete(index) for index in wanted)
         snapshot.update(kodi=broker.kodi,cached_blocks=len(current.blocks.data),pending_blocks=len(current.blocks.pending),
                         block_size=current.block_size,size=size,source_id=fingerprint(ident),
                         first_block_ready=bool(size and complete(0)),first_block_bytes=len(current.blocks.data.get(('media',0),b'')),
                         opening_ready=ready,opening_blocks=len(wanted),opening_complete=sum(complete(i) for i in wanted),
                         served=int(getattr(current,'served',0)))   # ISSUE-306: bytes a reader (Kodi) really took
        if ready:current.connect_timeout=20;current.opening_deadline=None
       answer={'stats':snapshot}
      elif action=='status':
       answer={'renewal':broker.current.renewal_state if broker.current and request.get('id')==broker.ident else 'closed'}
       if broker.current and request.get('id')==broker.ident:answer['stats']=broker.current.stats()
      elif action=='origin':
       # ISSUE-280: the real link behind the address Kodi plays (Play on TV gives TVs the real link, never 127.0.0.1).
       answer={'source':broker.source if broker.current and request.get('url')==broker.current.media_url else
               (broker.previous[2] if broker.previous and request.get('url')==broker.previous[1].media_url else '')}
      elif action=='drop':
       # ISSUE-281: Kodi was given the real link after all (the cache had no answer in time): let the source go.
       if broker.previous and request.get('id')==broker.previous[0]:
        broker.previous[1].close();broker.previous=None
       elif (request.get('id')==broker.ident or request.get('any')) and broker.kodi:
        if broker.current:broker.current.close()
        broker.current=None;broker.ident='';broker.kodi=False;broker.source=''
       answer={'closed':True}
      elif action=='close':
       # A source Kodi's player reads stays until it is idle (reap), even when Play on TV lets go of it.
       if request.get('id')==broker.ident and not broker.kodi:
        if broker.current:broker.current.close()
        broker.current=None;broker.ident='';broker.warm=False;broker.source=''
       answer={'closed':True}
      else:raise ValueError('Unknown action')
     body=json.dumps(answer).encode();self.send_response(200);self.send_header('Content-Length',str(len(body)))
     self.end_headers();self.wfile.write(body)
    except Exception:
     # Never print source URLs, provider cookies, or request bodies into Kodi's log.
     self.send_error(502,'Media source bridge unavailable')
  self.server=drive_stream._Server(('127.0.0.1',0),Handler)
  self.url='http://127.0.0.1:%d/%s'%(self.server.server_address[1],self.secret)
  self.stopped=threading.Event()
  threading.Thread(target=self.server.serve_forever,daemon=True).start()
  threading.Thread(target=self._reap,daemon=True).start()
 def reap(self,now=None):
  """ISSUE-280: a source Kodi's player opened is closed once nothing has read it for KODI_IDLE seconds (the video
  stopped, or the TV that took it over finished). Returns True when it closed one."""
  now=time.monotonic() if now is None else now
  with self.lock:
   prev=self.previous   # ISSUE-315: the kept source goes once Kodi has left it alone (or never read it) for a minute
   if prev and now-prev[3]>60:
    last=float(prev[1].stats().get('last_read') or 0)
    try:playing=prev[1].media_url in (self.playing() or '')
    except Exception:playing=True
    if not playing and (not last or time.time()-last>KODI_IDLE):
     try:prev[1].close()
     except Exception:pass
     self.previous=None
   if not (self.current and self.kodi):return False
   last=self.current.stats().get('last_read') or 0
   idle=time.time()-last if last else now-self.opened
   if idle<KODI_IDLE:return False
   try:open_in_kodi=self.current.media_url in (self.playing() or '')
   except Exception:open_in_kodi=True   # unsure: keep it (a dead address under the player is the worse failure)
   if open_in_kodi and idle<KODI_CAP:return False
   self.current.close();self.current=None;self.ident='';self.kodi=False;self.source=''
   return True
 def _reap(self):
  while not self.stopped.wait(30):
   try:self.reap()
   except Exception as _e:__import__('quiet').note('cache reap',_e)
 def close(self):
  self.stopped.set();self.server.shutdown();self.server.server_close()
  with self.lock:
   if self.previous:
    try:self.previous[1].close()
    except Exception:pass
    self.previous=None
   if self.current:self.current.close();self.current=None


RESUME_BLOCKS=3   # Continue (owner, build 620 log 80ea6c76: 3.6 s from streams ready to the first picture, the resume seek reading cold): the
                  # block where playback resumes and its neighbours, asked for with the opening blocks

def resume_blocks(fraction,total,size):
 """The block indexes around `fraction` of a file of `total` bytes (a guess from time: bitrate varies), or [] when there is no resume point."""
 try:fraction=float(fraction)
 except (TypeError,ValueError):return []
 if not 0<fraction<1 or total<=0 or size<=0:return []
 at=int(fraction*total)//size;last=(total-1)//size
 return [i for i in range(at-1,at-1+RESUME_BLOCKS) if 0<i<last]

def prefetch(source,blocks=None,extra=0,resume=None):
 """ISSUE-259: the blocks a converter reads first, fetched once (the size comes with block 0). Failures only mean
 Play on TV reads them itself later."""
 try:
  cache=source.blocks;cache.get('media',0);total=cache.sizes['media'];size=cache.block_size
  if getattr(source,'serial',False):extra=min(extra,1)   # a serial server is read one block ahead, not a crowd of them
  last=(total-1)//size
  # ISSUE-302: together, not one after another (each is slow on its own on a debrid link)
  def one(index):
   try:cache.get('media',index)
   except Exception as _e:__import__('quiet').note('cache block read',_e)
  threads=[threading.Thread(target=one,args=(i,),daemon=True) for i in sorted({i for i in range(1,blocks or WARM_BLOCKS) if i<=last}|{last}-{0})]
  # ISSUE-315: and the next blocks Kodi reads while it opens the file (an MKV's start: its tracks and attached fonts).
  # ISSUE-317: started with the opening ones, not after them: the request gate gives the opening blocks their places
  # first, and the rest use whatever places are left instead of waiting idle.
  first=blocks or WARM_BLOCKS
  # ISSUE-321 (owner log a30fb0aa): this Kodi seeks past an MKV's attached fonts, so the blocks after the opening ones
  # were font data it never read (it went from 6 MB straight to the first video at 22.6 MB), fetched just when it needed
  # the video. The file's own layout (in block 0) says where the video starts; the next blocks are fetched from there.
  begins=video_start(cache.data.get(('media',0),b''))
  if begins is not None:first=max(first,begins//size)
  more=[threading.Thread(target=one,args=(i,),daemon=True) for i in range(first,first+extra) if i<last]
  more+=[threading.Thread(target=one,args=(i,),daemon=True) for i in resume_blocks(resume,total,size)]
  for t in threads:t.start()
  # the opening blocks' requests queue first (the gate only orders waiters; a free place goes to whoever asks first)
  gate=getattr(source,'pieces',None);room=getattr(gate,'size',PIECES);want=min(room,getattr(source,'split',SPLIT)*len(threads))
  until=time.monotonic()+1
  while gate is not None and more and time.monotonic()<until and room-gate.free+len(gate.waiting)<want:time.sleep(.01)
  for t in more:t.start()
  for t in threads:t.join()
 except Exception as _e:__import__('quiet').note('cache prefetch threads',_e)


MKV_SEGMENT=0x18538067;MKV_CLUSTER=0x1F43B675


def video_start(data):
 """Where an MKV's first video data (its first Cluster) begins, from the start of the file, or None when it is not an
 MKV or its top-level elements cannot be followed that far. The headers before the video (tracks, attached fonts, tags)
 are walked by their sizes, so a Cluster beyond `data` is still found when the element before it begins inside it."""
 def vint(pos,keep_marker=False):
  if pos>=len(data):return None,0
  first=data[pos];length=1;mask=0x80
  while length<=8 and not first&mask:mask>>=1;length+=1
  if length>8 or pos+length>len(data):return None,0
  value=first if keep_marker else first&(mask-1)
  for byte in data[pos+1:pos+length]:value=(value<<8)|byte
  return value,length
 try:
  ident,n=vint(0,True)
  if ident!=0x1A45DFA3:return None
  size,m=vint(n);pos=n+m+size
  ident,n=vint(pos,True)
  if ident!=MKV_SEGMENT:return None
  size,m=vint(pos+n);pos+=n+m
  for _ in range(64):
   if pos>=len(data):return pos   # the element before ended past block 0: the next one starts here (the video, or tags)
   ident,n=vint(pos,True);size,m=vint(pos+n)
   if ident is None or size is None:return None
   if ident==MKV_CLUSTER:return pos
   pos+=n+m+size
 except Exception:return None
 return None


def start(monitor,window,context=None,open_url=None,playing=None):
 """Register on Kodi's Home window (the service's `home` is a filesystem Path).
 ISSUE-281 (log 6cf2a4c5): the Drive loop restarted every 30-600 s (ISSUE-282) and each start made a new cache and moved
 the Home property to it, so Kodi read one cache while the opening card counted another ("0 of 12 MB"). The cache made by
 the first start is kept for the whole run."""
 old=_BROKER[0]
 if old is not None and not old.stopped.is_set():
  window.setProperty(PROPERTY,old.url);return old
 broker=Broker(context=context,open_url=open_url,playing=playing);_BROKER[0]=broker
 try:
  window.setProperty(PROPERTY,broker.url)
  def close_sources():
   try:
    while not monitor.waitForAbort(30):pass
   finally:
    try:
     if window.getProperty(PROPERTY)==broker.url:window.clearProperty(PROPERTY)
    finally:broker.close()
  threading.Thread(target=close_sources,daemon=True).start()
 except Exception:
  broker.close();raise
 return broker


def _call(endpoint,payload,timeout=5):
 body=json.dumps(payload).encode()
 with urllib.request.urlopen(urllib.request.Request(endpoint,data=body,headers={'Content-Type':'application/json'}),timeout=timeout) as response:
  return json.loads(response.read())


class Lease:
 warmed=False
 def __init__(self,endpoint,ident):self.endpoint,self.ident=endpoint,ident
 def status(self):return _call(self.endpoint,{'action':'status','id':self.ident})
 def close(self):
  if not self.ident:return
  try:_call(self.endpoint,{'action':'close','id':self.ident})
  except Exception as _e:__import__('quiet').note('broker close',_e)
  self.ident=''


def acquire(source,home,bare=False,ahead=None):
 """Leave working Drive/Elementum loopback and HLS sources alone. Older services retain their direct route.
 bare: the app's own links (no file ending) are taken too. ahead: blocks to read ahead of the TV's reader (a host that takes one request at a time reads none ahead)."""
 if not eligible(source,bare):return source,None
 try:
  endpoint=home.getProperty(PROPERTY)
  p=urllib.parse.urlsplit(endpoint)
  if p.scheme!='http' or p.hostname!='127.0.0.1' or not p.port:return source,None
  request={'action':'open','source':source,'renewal':umbrella_recovery.selected(source,home)}
  if bare:request['bare']=True
  if ahead:request['ahead']=int(ahead)
  answer=_call(endpoint,request)
  target=urllib.parse.urlsplit(answer['url'])
  if target.scheme!='http' or target.hostname!='127.0.0.1':return source,None
  lease=Lease(endpoint,answer['id']);lease.warmed=bool(answer.get('warmed'))
  return answer['url'],lease
 except Exception:return source,None


SLOW_SKIP=30*60   # seconds a server family that did not answer the cache's opening in time is played directly without asking again (build 639 log aec66fce: the
                   # first open after each launch still paid 2 s and, with 28 requests in flight, left the debrid server refusing Kodi's own range read: "Requested range was not delivered")
SLOW_PROPERTY='KodiIOS.CacheSlowHost'
OWN_SLOW_SKIP=120   # the app's own links are unlocked fresh each time (another server node, a warm connection after the first miss): one slow answer skips the cache for 2 minutes, not 30 (owner log ee23c441: the second open went straight to Kodi's own 6 s open)

def _host(source):
 """The server family of a link: 'debrid.it' for 8sio2e.debrid.it (every link of one debrid service has its own sub-domain)."""
 try:
  labels=(urllib.parse.urlsplit(str(source).split('|',1)[0]).hostname or '').lower().split('.')
  return '.'.join(labels[-2:]) if len(labels)>=2 else '.'.join(labels)
 except Exception:return ''

def _memory_path():
 try:
  import xbmcvfs,os
  return os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap'),'cache-slow.json')
 except Exception:return None

def note_slow(home,source,now=time.time,path=None):
 """Remember (in the Home window and on disk, so a restart keeps it) that this link's server was too slow for the cache's opening."""
 try:
  host=_host(source)
  if not host:return
  stamp=now()
  try:home.setProperty(SLOW_PROPERTY,'%s|%d'%(host,stamp))
  except Exception:pass
  path=path or _memory_path()
  if path:
   import json,os
   try:data=json.load(open(path,encoding='utf-8'))
   except Exception:data={}
   data=data if isinstance(data,dict) else {}
   data[host]=int(stamp)
   os.makedirs(os.path.dirname(path),exist_ok=True)
   with open(path,'w',encoding='utf-8') as out:json.dump({k:v for k,v in data.items() if now()-float(v)<SLOW_SKIP},out)
 except Exception as _e:__import__('quiet').note('slow-host file save',_e)

def slow_recently(home,source,now=time.time,path=None,window=SLOW_SKIP):
 try:
  host=_host(source)
  if not host:return False
  mine,_,at=(home.getProperty(SLOW_PROPERTY) or '').partition('|')
  if mine==host and 0<=now()-float(at)<window:return True
 except Exception:pass
 try:
  path=path or _memory_path()
  if not path:return False
  import json
  at=json.load(open(path,encoding='utf-8')).get(_host(source))
  return at is not None and 0<=now()-float(at)<window
 except Exception:return False

def serial_host(source):
  """True for a link whose server is read one request at a time: a debrid service, or any server that refused a crowd (or missed the cache's opening) lately."""
  try:return _host(source) in SERIAL_FAMILIES or slow_recently(None,source)
  except Exception:return False

def _kept(source):
 try:
  import resume_cache
  return resume_cache.ready(source)
 except Exception:return False

PREFLIGHT=6.0       # seconds a link's server has to deliver the start of the file before Kodi is given the link to play directly
PREFLIGHT_TRIES=2   # connections asked at once: a debrid node that hangs one connection often answers another

PREFLIGHT_BYTES=32768   # data that must really arrive: a server can answer a one-byte range quickly and then sit on a bigger read for 28 s (build 660 log bbd44482)

def first_byte(source,limit=PREFLIGHT,tries=PREFLIGHT_TRIES,open_url=None,clock=time.monotonic,want=PREFLIGHT_BYTES):
 """Seconds until the server of `source` has really sent `want` bytes of the start of the file (a range read of the first 64 KB), or None when that did not happen
 within `limit`. Owner, build 660 (log bbd44482): the one-byte check answered in 1.4 s and Kodi's own read of the same link then waited 28 s for data, twice. Several
 connections at once, the first that delivers counts; the address never reaches a log. open_url(request,timeout) is injectable (tests)."""
 address,_,tail=str(source).partition('|');headers={'Range':'bytes=0-%d'%(2*want-1)}
 headers.update({k:v for k,v in urllib.parse.parse_qsl(tail)})   # Kodi's own `|Header=value` suffix
 opener=open_url or (lambda request,timeout:urllib.request.urlopen(request,timeout=timeout))
 began=clock();answers=[];done=threading.Event()
 def one():
  try:
   with opener(urllib.request.Request(address,headers=headers),limit) as response:
    if not (getattr(response,'status',None) in (200,206) or response.getcode() in (200,206)):return
    got=0
    while got<want:
     chunk=response.read(min(16384,want-got))
     if not chunk:break
     got+=len(chunk)
    if got>=want or got>0:   # a file shorter than `want` ends early: what it has is what it sends
     if got>=want or not response.read(1):answers.append(clock()-began);done.set()
  except Exception:pass
 threads=[threading.Thread(target=one,daemon=True) for _ in range(max(1,tries))]
 for thread in threads:thread.start()
 done.wait(limit)
 return min(answers) if answers else None

def preflight(source,home,limit=PREFLIGHT,check=None,renew=None,log=None):
 """The link Kodi should be given when it will play it directly (the cache did not answer, or this server was slow a moment ago): `source` when its server sends
 a first byte within `limit`; else the same file unlocked again, which a debrid service serves from another node, when THAT answers; else `source` (as before).
 Owner, build 659 (log 4a05fc8f): Kodi waited 27.6 s for the first bytes of a link whose server was not answering, then read an empty file: 36.7 s of nothing."""
 check=check or first_byte
 log=log or (lambda text:None)
 try:
  waited=check(source,limit)
  if waited is not None:
   log('Kodi iOS stream opening: preflight: the server answered in %d ms'%int(waited*1000))
   return source
  record=umbrella_recovery.selected(source,home)
  if not record:
   log('Kodi iOS stream opening: preflight: no first byte in %d s and no way to unlock the file again'%int(limit))
   return source
  fresh=(renew or umbrella_recovery.renew)(record)
  if fresh and umbrella_recovery.web(fresh) and fresh.partition('|')[0]!=source.partition('|')[0]:
   again=check(fresh,limit)
   if again is not None:
    log('Kodi iOS stream opening: preflight: no first byte in %d s; the file unlocked again answered in %d ms'%(int(limit),int(again*1000)))
    return fresh
  log('Kodi iOS stream opening: preflight: no first byte in %d s and the unlocked-again link did not answer either; playing it as it is'%int(limit))
 except Exception as error:log('Kodi iOS stream opening: preflight failed (%s)'%describe(error))
 return source

def for_kodi(source,home,wait=None,clock=time.monotonic,resume=None,bare=False):
 """ISSUE-280: the address Kodi's own player should open for a link Umbrella just resolved: the service's cache when
 the link is a remote MKV / AVI / WebM and the service answers, else the link itself (nothing changes then)."""
 # Windows plays the link itself at once (DIRECT_ONLY), except when this link's opening was kept on disk when it last stopped (resume_cache): then the cache answers Kodi's open from disk (item H).
 if not KODI_PLAYBACK or (DIRECT_ONLY and not _kept(source)):return source
 if not eligible(source,bare):
  _note_route(home,source);return source   # the open record names why this open did not use the cache (an .mp4 link, for one)
 began=clock();sample={}
 try:
  endpoint=_endpoint(home)
  if not endpoint:return source
  # Build 639 log 9f7b4ab2: both Umbrella opens waited 2 s for the cache's opening blocks (ready=False, 0 of 3) and then went direct. A server that
  # was too slow a moment ago is not asked again for SLOW_SKIP seconds: the link is played directly at once (the cache is tried again afterwards).
  if slow_recently(home,source,window=OWN_SLOW_SKIP if bare else SLOW_SKIP) and not _kept(source):   # unless the opening of this very link is on the phone (resume_cache)
   __import__('flow_trace').mark('open','route: direct (the cache was slow a moment ago)')
   opening_log('direct',0,{},reason='this server did not answer the cache in time a moment ago')
   return _direct(source,home)
  # Owner log 2026-12-14: the first opening block took 2.0-2.5 s last time, so the cache would lose to Kodi's own open of the raw link; play it directly at once (unless this link's opening is on the phone).
  if bare and slow_first_block(home,source) and not _kept(source):
   __import__('flow_trace').mark('open','route: direct (the first block was slow a moment ago)')
   opening_log('direct',0,{},reason='the first opening block took %.1f s a moment ago, Kodi opens the link faster itself'%(first_block_recently(home,source) or 0))
   return _direct(source,home)
  # ISSUE-306: the source handed over last time is still here and Kodi took nothing from it, a moment ago: Umbrella went on
  # to its next source without playing this one. Whatever stops the cache route playing, more of it will not help: this
  # source (and the rest of the cycle) is played directly, as in the builds that played.
  try:before=_call(endpoint,{'action':'stats'},timeout=1).get('stats') or {}
  except Exception:before={}
  if before.get('kodi') and not before.get('served') and _LAST[0] and 0<clock()-_LAST[0]<LOOP_WINDOW:
   try:_call(endpoint,{'action':'drop','id':'','any':True},timeout=1)
   except Exception as _e:__import__('quiet').note('broker drop loop',_e)
   opening_log('direct',clock()-began,before,reason='previous source never read by Kodi')
   return source
  request={'action':'open','source':source,'renewal':umbrella_recovery.selected(source,home),'player':'kodi'}
  if bare:request['bare']=True
  if isinstance(resume,(int,float)) and 0<resume<1:request['resume']=resume   # Continue: where playback resumes, as a share of the file
  first=OWN_FIRST_ANSWER if bare else FIRST_ANSWER
  answer=_call(endpoint,request,timeout=min(1,first))
  target=urllib.parse.urlsplit(answer['url'])
  if target.scheme!='http' or target.hostname!='127.0.0.1':return source
  # A Content-Range header is not video data. Admit only completed opening probes; otherwise preserve direct play.
  marks={}
  took=answered(endpoint,answer.get('id',''),wait=wait,clock=clock,
                  limit=max(0,first-(clock()-began)),sample=sample.update,early=OWN_EARLY_LOOK if bare else EARLY_LOOK,grace=OWN_GRACE if bare else 0.0,marks=marks)
  if bare and marks.get('first_block') is not None:note_first_block(home,source,marks['first_block'])
  if not took:
   try:_call(endpoint,{'action':'drop','id':answer.get('id','')})
   except Exception as _e:__import__('quiet').note('broker drop',_e)
   __import__('flow_trace').mark('open','route: direct (the cache was not ready)',wait_ms=int((clock()-began)*1000),blocks='%s/%s'%(sample.get('opening_complete'),sample.get('opening_blocks')))
   opening_log('direct',clock()-began,sample)
   note_slow(home,source)
   return _direct(source,home,proven=origin_proven(sample))
  __import__('flow_trace').mark('open','route: cache ready',wait_ms=int((clock()-began)*1000),blocks='%s/%s'%(sample.get('opening_complete'),sample.get('opening_blocks')))
  opening_log('cache',clock()-began,sample)
  _LAST[0]=clock()
  return answer['url']
 except Exception as error:
  try:home.setProperty('KodiIOS.OpenRoute','error:%s'%type(error).__name__)   # the hand-over line names it (build 1081 went direct in 0.0 s and said nothing)
  except Exception as _e:__import__('quiet').note('hand-over route record',_e)
  return source


def _note_route(home,source):
 """The open record's route field for a link the cache does not take: its file type only (never the address)."""
 try:
  import os
  ext=os.path.splitext(urllib.parse.urlsplit(source.partition('|')[0]).path.lower())[1].lstrip('.')[:8] or 'none'
  home.setProperty('KodiIOS.OpenRoute','not cached (.%s)'%ext)
 except Exception:pass


def origin_proven(stats):
 """True when the cache's own reads from this server just succeeded (bytes came back, no errors, a 200/206 answer): the server is answering, so a preflight would only add its own wait
 (owner log 0aebe8f1: 1.5 s of preflight after the cache had read 8 MB from the same server 2 s earlier)."""
 try:return int(stats.get('read_bytes') or 0)>0 and int(stats.get('http_errors') or 0)==0 and int(stats.get('last_status') or 0) in (200,206)
 except (TypeError,ValueError,AttributeError):return False

def _direct(source,home,proven=False):
 """The link for a direct open, checked first (preflight), with the failover logged. `proven`: the server just answered the cache, so it is not asked again."""
 try:import xbmc
 except ImportError:return source   # outside Kodi (tests, tools): nothing is asked of the network
 if proven:
  xbmc.log('Kodi iOS stream opening: preflight skipped: the cache has just read from this server',xbmc.LOGINFO)
  return source
 import flow_trace
 flow_trace.mark('open','preflight start')
 answer=preflight(source,home,log=lambda text:xbmc.log(text,xbmc.LOGINFO))
 flow_trace.mark('open','preflight done',same_link=answer==source)
 return answer

def opening_log(route,elapsed,stats,reason=''):
 """One useful, credential-free line per handoff, including failed/stalled probes."""
 try:
  import xbmc
  xbmc.log('Kodi iOS stream opening: route=%s wait_ms=%d ready=%s blocks=%d/%d pending=%d bytes=%d requests=%d errors=%d status=%d'%(
   route,max(0,int(elapsed*1000)),bool(stats.get('opening_ready')),int(stats.get('opening_complete') or 0),
   int(stats.get('opening_blocks') or 0),int(stats.get('pending_blocks') or 0),int(stats.get('read_bytes') or 0),
   int(stats.get('http_requests') or 0),int(stats.get('http_errors') or 0),int(stats.get('last_status') or 0))
   +(' served=%d'%int(stats.get('served') or 0))+((' reason=%s'%reason) if reason else '')+(' origin_answered=%s'%('yes' if int(stats.get('size') or 0)>0 else 'no')),xbmc.LOGINFO)   # origin_answered=no: the debrid server had not even said the file size, so the wait was its slow start, not ours
 except Exception as _e:__import__('quiet').note('hand-over stats line',_e)
 try:   # the one open record line (open_timing.record) names the route this open took
  import xbmcgui
  xbmcgui.Window(10000).setProperty('KodiIOS.OpenRoute','%s %d/%d wait %.1f s%s'%(route,int(stats.get('opening_complete') or 0),int(stats.get('opening_blocks') or 0),max(0.0,elapsed),(' ('+reason+')') if reason else ''))
 except Exception as _e:__import__('quiet').note('hand-over route property',_e)


def describe(error):
 """An error's type and words for the log, without any address in them (a link or a host can carry account tokens)."""
 import re
 text=re.sub(r'\S*://\S*','<address>',str(getattr(error,'reason',None) or error or ''))
 code=getattr(error,'code',None)
 return ('%s%s%s'%(type(error).__name__,' %s'%code if isinstance(code,int) else '',(': '+text[:90]) if text else '')).replace('\n',' ')


def fingerprint(ident):
 """Which source the stats are about, without giving the source's private id away."""
 import hashlib
 return hashlib.sha256(('kodi-ios:'+str(ident or '')).encode()).hexdigest()[:12] if ident else ''


# ISSUE-340 (owner log 218a6000: "route=direct wait_ms=5017 ready=False blocks=0/3 … bytes=3145728"; Umbrella took 15.8 s):
# the cache waited its whole 5 s for opening blocks that were arriving at ~0.6 MB/s and could not finish, then Kodi
# opened the link directly anyway. After EARLY_LOOK seconds the wait stops when, at the speed so far, the opening
# blocks cannot be complete within the budget (or nothing has arrived).
EARLY_LOOK=1.5
OWN_EARLY_LOOK=3.0   # the app's own opens read their blocks side by side: before one block's time has passed the bytes so far say little (build 1087 log 6eb3f37a: given up at 2.5 s with 1 of 3 blocks, the others
                     # arrived 0.1-0.4 s later, and the direct open then took 5 s more than the cache's 1.3 s)

def hopeless(st,elapsed,limit,early=EARLY_LOOK):
 if elapsed<early:return False
 need=int(st.get('opening_blocks') or 0)*BLOCK-int(st.get('read_bytes') or 0)
 if need<=0:return False
 rate=int(st.get('read_bytes') or 0)/max(elapsed,.001)
 return rate<=0 or need/rate>(limit-elapsed)*1.2


LATE_READY=0.08   # seconds past the budget that a ready reply is still taken (the last poll)
OWN_GRACE=2.0   # the app's own opens: when the budget runs out with over half the opening bytes in, the blocks get this much longer (build 1090 log b47118c8: the budget ended 70 ms before the last of three blocks arrived, the link was handed over directly and Kodi then needed 5.1 s instead of the cache's 1.3 s)


# Owner log 2026-12-14 (two own-route opens on a link that gave 4 MiB blocks at 2.0-2.5 s each, about 1.7 MB/s): the cache needs two rounds of two blocks for its opening (about 5 s) and
# then Kodi opens from it in about 1.3 s, while Kodi's own open of the raw link took 4.0-5.1 s, so the wait for the cache (3.7 s, then a fallback) was the slowest way. The time the FIRST
# opening block took is remembered per server family for FIRST_BLOCK_KEEP seconds: when it was between SLOW_FIRST and SLOW_CEIL and no opening of this link is kept on the phone, the
# link is played directly at once. Below SLOW_FIRST the cache is quick enough to win; above SLOW_CEIL the link is so slow (ISSUE-300: 0.7 MB/s, Kodi's own open 20-29 s) that the cache's
# parallel read still beats Kodi's single connection. Only the app's own links (bare=True) use it; Umbrella's own path is unchanged.
SLOW_FIRST=1.8
SLOW_CEIL=4.0
FIRST_BLOCK_KEEP=180
FIRST_BLOCK_PROPERTY='KodiIOS.CacheFirstBlock'

def note_first_block(home,source,seconds,now=time.time):
 """Remember how long the first opening block of this server family took (Home window only: a restart forgets it)."""
 try:
  host=_host(source)
  if host and seconds is not None:home.setProperty(FIRST_BLOCK_PROPERTY,'%s|%.2f|%d'%(host,float(seconds),now()))
 except Exception as _e:__import__('quiet').note('first block note',_e)

def first_block_recently(home,source,now=time.time,window=FIRST_BLOCK_KEEP):
 """Seconds the first opening block took the last time this server family was asked, or None (never asked, too long ago, other family)."""
 try:
  host=_host(source)
  mine,took,at=(home.getProperty(FIRST_BLOCK_PROPERTY) or '').split('|')
  if host and mine==host and 0<=now()-float(at)<window:return float(took)
 except Exception:pass
 return None

def slow_first_block(home,source,now=time.time):
 """True when the cache's opening is known to be slower than Kodi's own open on this link (see SLOW_FIRST)."""
 took=first_block_recently(home,source,now)
 return took is not None and SLOW_FIRST<=took<=SLOW_CEIL


def answered(endpoint,ident,wait=None,clock=time.monotonic,limit=None,sample=None,early=EARLY_LOOK,grace=0.0,marks=None,pieces=SERIAL_PIECES):
 """True only when this source's first/second/tail probes contain validated bytes within the opening budget (plus `grace` when most of the bytes are already in)."""
 wait=wait or time.sleep;limit=FIRST_ANSWER if limit is None else limit;limit0=limit
 began=clock();extended=False
 while True:
  remaining=limit-(clock()-began)
  if remaining<=-1:return False
  try:
   st=_call(endpoint,{'action':'stats','id':ident},timeout=min(1,max(.2,remaining))).get('stats') or {}
   if sample:sample(st)
   if marks is not None and 'first_block' not in marks and int(st.get('opening_complete') or 0)>=1:marks['first_block']=clock()-began   # when the first opening block was in
   if st.get('source_id')==fingerprint(ident) and st.get('opening_ready') and clock()-began<=limit+LATE_READY:return True   # ready is checked before the budget: blocks that arrive on the last poll count, a reply that took longer than the budget does not
   if st.get('source_id')!=fingerprint(ident):return False
   if grace and not st.get('opening_ready') and (marks or {}).get('first_block'):   # the app's own opens: the first block's time says when the rest can be in (the blocks come `pieces` at a time)
    need=int(st.get('opening_blocks') or 0)
    if need>int(st.get('opening_complete') or 0) and marks['first_block']*(-(-need//max(1,pieces)))>limit0+grace:return False
   if clock()-began>=limit:
    need=int(st.get('opening_blocks') or 0)*BLOCK
    if grace and not extended and need and int(st.get('read_bytes') or 0)*2>=need:limit+=grace;extended=True
    else:return False
   elif hopeless(st,clock()-began,limit,early):return False
  except Exception:return False
  if clock()-began>=limit:return False
  if wait(min(.05,max(0,limit-(clock()-began)))):return False


def original(playing,home):
 """ISSUE-280: the link a TV or a file-name check should see for what Kodi plays: the real Umbrella link when Kodi reads
 it through this cache, else playing unchanged."""
 raw=(playing or '').split('|',1)[0]
 if not raw.startswith('http://127.0.0.1:'):return playing
 try:
  endpoint=_endpoint(home)
  source=_call(endpoint,{'action':'origin','url':raw}).get('source','') if endpoint else ''
  return source or playing
 except Exception:return playing


def stats(window):
 """Current source counters only, using the service-owned private loopback endpoint."""
 endpoint=window.getProperty(PROPERTY)
 return (_call(endpoint,{'action':'stats'}).get('stats') or {}) if endpoint else {}


def _endpoint(home):
 endpoint=home.getProperty(PROPERTY);p=urllib.parse.urlsplit(endpoint)
 return endpoint if p.scheme=='http' and p.hostname=='127.0.0.1' and p.port else ''


def watch(home,playing,steady,wifi,wait,clock=time.monotonic,log=None):
 """ISSUE-259: warm the video Kodi is playing so Play on TV starts sooner. playing() is the file Kodi has open ('' when
 none), steady() is true while it plays without buffering, wifi() is true on Wi-Fi. A video is warmed after WARM_AFTER
 steady seconds, once; a pause keeps it; a stop or another video releases it unless a TV took it (the broker ignores
 the release then). Nothing is read on cellular, for local or Drive links, or while a TV plays from the cache."""
 key='';ident='';since=None;tried=False
 while not wait(2):
  try:
   current=(playing() or '').split('|',1)[0]
   if current!=key:
    if ident:
     try:_call(_endpoint(home),{'action':'cool','id':ident})
     except Exception as _e:__import__('quiet').note('broker cool',_e)
    key,ident,since,tried=current,'',None,False
   if not key or tried or not eligible(key):continue
   if not steady():since=None;continue
   since=clock() if since is None else since
   if clock()-since<WARM_AFTER or not wifi():continue
   tried=True;endpoint=_endpoint(home)
   if not endpoint:continue
   answer=_call(endpoint,{'action':'warm','source':key});ident=answer.get('id','')
   if log:log('Kodi iOS Play on TV: %s'%('the playing video is ready for the TV' if ident else 'not warmed, a TV is playing'))
  except Exception:tried=True
