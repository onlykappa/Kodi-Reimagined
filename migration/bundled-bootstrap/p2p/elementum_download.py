"""Download with Elementum (long press › Download, and Download on a show's seasons page).

Elementum searches the sources; selected /download and /play redirects are intercepted by elementum_cloud
before its local downloader starts. These helpers retain the existing movie/season/episode picker entry points.
"""
import base64,http.client,json,socket,threading,time,urllib.parse,urllib.request
import elementum_engine
from reimagined_words import t
ENGINE='http://127.0.0.1:%d'%elementum_engine.PORT
PLUGIN='plugin://plugin.video.elementum'

def ids(kind,path='',values=None):
 """(tmdb id, season, episode) from what Kodi knows about the item: TMDb Helper puts the show's id in
 Property(tvshow.tmdb_id) and both ids in its folder paths (…&tmdb_id=1399&season=2)."""
 values={k:str(v).strip() for k,v in (values or {}).items() if v not in (None,'')}
 query={k:v[0] for k,v in urllib.parse.parse_qs(urllib.parse.urlsplit(path or '').query).items()}
 num=lambda v:v if v and v.isdigit() else None
 if kind=='movie':
  tmdb=num(values.get('tmdb')) or (num(query.get('tmdb_id')) if query.get('tmdb_type','movie')=='movie' else None)
  return tmdb,None,None
 show=num(values.get('tvshow.tmdb_id')) or num(query.get('tmdb_id')) or (num(values.get('tmdb')) if kind=='tvshow' else None)
 season=num(values.get('season')) or num(query.get('season'))
 episode=num(values.get('episode')) or num(query.get('episode'))
 return show,season,episode

def plugin_url(kind,tmdb,season=None,episode=None):
 if kind=='movie':return '%s/movie/%s/download'%(PLUGIN,tmdb)
 if kind=='episode':return '%s/show/%s/season/%s/episode/%s/download'%(PLUGIN,tmdb,season,episode)
 return '%s/show/%s/season/%s/download'%(PLUGIN,tmdb,season)

PLUGIN_PREFIX='plugin://plugin.video.elementum'

class Canceled(RuntimeError):
 """An explicit source search was canceled; never follow a selected-media redirect afterward."""

def _interruptible_get(url,timeout,cancel):
 """Only the engine HTTP wait runs in a worker. Closing its socket interrupts headers/body waits on Cancel.
 Redirects and their queue side effects stay in the caller, after its cancellation check."""
 import urllib.error
 parts=urllib.parse.urlsplit(url)
 if parts.scheme not in ('http','https'):raise ValueError('Unsupported engine redirect')
 connection=(http.client.HTTPSConnection if parts.scheme=='https' else http.client.HTTPConnection)(parts.hostname,parts.port,timeout=timeout)
 done=threading.Event();stopped=threading.Event();result={};started=time.monotonic()
 def receive():
  try:
   connection.request('GET',urllib.parse.urlunsplit(('', '', parts.path or '/',parts.query,'')))
   result['socket']=connection.sock
   if stopped.is_set():raise Canceled('Source search canceled')
   response=connection.getresponse()
   try:
    if response.status>=300:raise urllib.error.HTTPError(url,response.status,response.reason,response.headers,None)
    while response.read(65536):
     if stopped.is_set():raise Canceled('Source search canceled')
   finally:response.close()
  except Exception as error:result['error']=error
  finally:connection.close();done.set()
 thread=threading.Thread(target=receive,daemon=True);thread.start()
 while not done.wait(.1):
  aborted=cancel()
  if aborted or time.monotonic()-started>=timeout:
   stopped.set()
   sock=result.get('socket') or connection.sock
   if sock is not None:
    try:sock.shutdown(socket.SHUT_RDWR)
    except OSError:pass
   connection.close()
   thread.join(1)
   if aborted:raise Canceled('Source search canceled')
   raise TimeoutError('Source search deadline reached')
 if cancel():raise Canceled('Source search canceled')
 if 'error' in result:raise result['error']

def _torrent_gate(stream=False):
 """Before anything reaches Elementum's own torrent engine: ask (torrent_prompt.py), with a hint whether a VPN looks active. Raises Canceled (quietly ends the caller) when
 declined. A no-op outside Kodi, so the host tests run without it."""
 try:
  import xbmc
 except ImportError:return
 import p2p_switch
 if not p2p_switch.windows():raise Canceled('A phone has no P2P')      # no card: there is nothing to turn on. Before the other imports: a missing one must not open the way
 try:
  import xbmcgui,cache_tune,vpn_hint,torrent_prompt
 except ImportError:return
 if not p2p_switch.allowed():      # P2P is off, or a debrid service is in use (board settings-14 screen 6): nothing is asked of anyone
  import p2p_cards
  p2p_cards.blocked(stream)
  raise Canceled('P2P is not on')
 import engine_want
 if not engine_want.wait_up(_halted()):raise Canceled('Stopped while the engine was starting')      # before the VPN is looked at, never instead of it
 found=vpn_hint.current(cache_tune.local_address,cache_tune.interfaces)
 log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)
 if not torrent_prompt.ask(found,xbmcgui.Dialog(),log,stream):
  declined=tuple(t(w) for w in (torrent_prompt.STREAM_DECLINED if stream else torrent_prompt.DECLINED))
  import os
  if os.name!='nt':xbmcgui.Dialog().notification(declined[0],declined[1],xbmcgui.NOTIFICATION_INFO,4000)      # Windows: the VPN card already said it
  raise Canceled(declined[1])
 if _open_engine() is False:
  raise Canceled('The VPN could not be confirmed')
 import os
 if os.name=='nt':      # board settings-15, screens 5-7: the first time at a VPN address, is data getting through? Blocked until it is
  import p2p_test
  try:works=p2p_test.check(log)
  except Exception as error:
   __import__('quiet').note('p2p test',error);works=False
  if not works:
   import engine_reload,xbmcaddon
   engine=xbmcaddon.Addon('plugin.video.elementum');engine_reload.shut(engine.getSetting,engine.setSetting,log)
   raise Canceled('P2P did not pass its test')

def _halted():
 """-> a function: was this try stopped (p2p_stop) since now?"""
 try:
  import p2p_stop
  before=p2p_stop.HALTED.is_set()
  return lambda:p2p_stop.HALTED.is_set() and not before
 except Exception:return lambda:False

def _open_engine():
 """Windows: the engine is kept shut (engine_net.lock, at the service start) until this point, where the question has passed: DHT goes on, and with no VPN the engine returns to
 the system route (the phone's yes to being seen). Windows never takes that route: with the VPN not confirmed at this look the engine stays shut and False comes back.
 Never raises: a failure leaves the engine shut."""
 import os
 if os.name!='nt':return
 try:
  import xbmc,xbmcaddon,engine_net,peer_permit
  engine=xbmcaddon.Addon('plugin.video.elementum')
  if not peer_permit.look().get('tunnel'):return False
  import engine_ready,engine_reload
  before=engine_ready.mark()
  changed=engine_net.open_after_gate(engine.getSetting,engine.setSetting,True)
  if changed:xbmc.log('Kodi iOS forwarded port: %s'%('found' if engine.getSetting('listen_autodetect_port')=='false' else 'none'),xbmc.LOGINFO)      # never the number
  import time,xbmcgui
  xbmcgui.Window(10000).setProperty(engine_net.OPENED,'%.3f'%time.time())      # the service's watch shuts the engine again when nothing is running (engine_net.Watch)
  if changed:
   xbmc.log('Kodi iOS engine: opened after the question (%s)'%', '.join(changed),xbmc.LOGINFO)
  if changed or not engine_reload.has():      # also when an earlier reload was missed
   # It is told now, not by Elementum's settings callback (engine_reload.py), and its own log is read for what it took. No swarm is added before that.
   began=time.monotonic();port=engine.getSetting('listen_port_min') if engine.getSetting('listen_autodetect_port')=='false' else ''
   missing=engine_reload.opened(before,port,'disable_dht' in changed,xbmc.Monitor().waitForAbort)
   if missing is not None:
    xbmc.log('Kodi iOS engine ready: %s, %.1f s'%('NOT proven, its log does not show: '+', '.join(missing) if missing else 'DHT on, '+('forwarded port open' if port else 'no forwarded port'),time.monotonic()-began),xbmc.LOGINFO)
   else:xbmc.log('Kodi iOS engine ready: NO, it did not answer the reload in %.1f s; DHT and the forwarded port may be off'%(time.monotonic()-began),xbmc.LOGINFO)
 except Exception as error:
  __import__('quiet').note('engine open',error)

def background_gate():
 """The gate for work nobody asked for at that moment (the follow-shows job): if AllDebrid does not take it, nothing starts and nothing is asked. Owner, 2026-11-23,
 build 677 log 94a6a00c: the person pressed Done on the Leagues page and the "Download this torrent directly?" dialog appeared over it, from a followed show's automatic
 download. A question belongs to a download the person started; this one is skipped (Canceled ends it quietly, the check is tried again later) and the log says so."""
 try:
  import xbmc
  xbmc.log('Kodi iOS torrent prompt: not asked; an automatic download that AllDebrid did not take is skipped, never started as a direct torrent',xbmc.LOGINFO)
 except ImportError:pass
 raise Canceled('Automatic downloads never start a direct torrent')

def _is_search(url):
 """An Elementum route that looks for sources (a movie, show or episode page, or a free search), as opposed to one that handles a torrent it was given."""
 path=urllib.parse.urlsplit(url).path
 return path.startswith(('/movie/','/show/','/search'))

def _search_look(quiet):
 """Windows with no debrid service: with P2P off the engine does not search at all. With P2P on: an engine search fetches .torrent files over the PC's own route, not one tied to the VPN, and the VPN watch only looks while a torrent is at work.
 So the VPN is looked at right before the search. Not confirmed, or not known, raises Canceled: with the usual card, or in silence for work nobody asked for right now."""
 import p2p_switch
 if not p2p_switch.windows():return      # a phone never searches through an engine (download.py and episode_watch take the app's own route)
 if not p2p_switch.allowed():      # P2P is off, or a debrid service is in use: only the debrid one may search (torrent_gate.py)
  import torrent_gate
  if torrent_gate.debrid():return
  if not quiet:
   try:
    import p2p_cards
    p2p_cards.blocked(False)
   except Exception as error:
    __import__('quiet').note('search p2p card',error)
  raise Canceled('P2P is not on')
 import engine_want
 engine_want.wait_up()      # an engine still coming up is waited for before the look, so the look is fresh when the search goes out
 try:
  if quiet:
   import peer_permit
   confirmed=peer_permit.look(fresh=True).get('tunnel')
  else:
   import xbmc,xbmcgui,torrent_prompt
   confirmed=torrent_prompt.ask(None,xbmcgui.Dialog(),lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
 except Exception as error:
  __import__('quiet').note('search vpn look',error);confirmed=False
 if not confirmed:raise Canceled('The VPN could not be confirmed')

def _hash_of(value):
 """The info hash (40 hex) of a magnet or of a bare hash; '' for anything else (a .torrent link: it is not read here)."""
 magnet=urllib.parse.urlsplit(value)
 if magnet.scheme=='magnet':
  found=[v[9:] for v in urllib.parse.parse_qs(magnet.query).get('xt',[]) if v.lower().startswith('urn:btih:')]
  value=found[0] if found else ''
  if len(value)==32:
   try:value=base64.b32decode(value.upper()).hex()
   except ValueError:value=''
 return value.lower() if len(value)==40 and all(c in '0123456789abcdefABCDEF' for c in value) else ''

def _record_download(url):
 """A torrent asked of Elementum's own routes is a download: the end of a stream of the same one must leave it and its files alone (p2p_streams.theirs). When the link does not
 tell which torrent it is, no stream may delete anything: every stream note goes (the stream is still stopped, provider_fallback_hooks.ended)."""
 try:
  import xbmcvfs,p2p_streams,peer_download
  from pathlib import Path
 except ImportError:return      # outside Kodi there is no stream
 try:
  state_dir=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap')
  params=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
  found=_hash_of((params.get('uri') or [''])[0]) or _hash_of((params.get('resume') or [''])[0])
  if found:
   added=Path(state_dir)/peer_download.ADDED_NAME
   peer_download.remember_added(added,found)
   if found in peer_download.added(added):return
  for noted in p2p_streams.hashes(state_dir):p2p_streams.discard(state_dir,noted)
 except Exception as error:__import__('quiet').note('download record',error)

def follow(url,opener=None,hops=6,timeout=600,route=None,engine=None,cancel=None,gate=None):
 """Run an Elementum plugin link over its HTTP API, following its redirects. Owner (build-133): a season download
 picked a version, then Elementum answered with a redirect to plugin://.../download (and that to /play?background)
 which Kodi dropped when the link was run with RunPlugin, so no torrent was added. Returns the last URL reached."""
 import urllib.error
 class Stop(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*a,**k):return None
 if route is None:
  if opener is None:
   import elementum_cloud
   route=lambda url:elementum_cloud.route(url,gated=True)
  else:route=lambda url:False
 interruptible=cancel is not None and opener is None
 if engine is None and opener is None:
  import elementum_engine
  engine=(lambda:elementum_engine.ensure_here(cancel=cancel)) if cancel else elementum_engine.ensure_here
 opener=opener or urllib.request.build_opener(Stop)
 url=url.replace(PLUGIN_PREFIX,ENGINE,1)
 approved=set()
 for _ in range(hops):
  if cancel and cancel():raise Canceled('Source search canceled')
  if route(url):return url
  # Not the AllDebrid route: a chosen torrent (Elementum's /play or /download) would start on the phone itself, so that is where the question belongs. A search is not a torrent
  # starting (owner, 2026-11-30, build 856 log a54d32b6: Build Season fired 52 searches at once and the gate asked 52 times, "Download this torrent directly?", over the season sheet,
  # before a single source was found).
  if urllib.parse.urlsplit(url).path.rstrip('/') in ('/play','/download'):
   params=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
   approval=(params.get('uri') or params.get('resume') or [url])[0]
   if approval not in approved:
    (gate or _torrent_gate)();approved.add(approval)
  if _is_search(url):_search_look(gate is background_gate)
  if engine is not None:engine();engine=None
  if cancel and cancel():raise Canceled('Source search canceled')
  path=urllib.parse.urlsplit(url).path.rstrip('/')
  if path=='/play' or path.endswith('/download'):_record_download(url)      # before the engine is asked: it may add the torrent at once
  try:
   if interruptible:_interruptible_get(url,timeout,cancel)
   else:
    response=opener.open(url,timeout=timeout)
    try:response.read()
    finally:response.close()
   return url
  except urllib.error.HTTPError as error:
   location=error.headers.get('Location') if error.code in (301,302,303,307,308) else None
   if not location:raise
   url=urllib.parse.urljoin(url,location.replace(PLUGIN_PREFIX,ENGINE,1))
 return url

def torrents(get=None):
 if get is None and __import__('engine_want').off():return set()      # off on purpose: nothing to ask
 get=get or (lambda url:urllib.request.urlopen(url,timeout=5).read())
 try:return {t['id'] for t in json.loads(get(ENGINE+'/torrents/list')) if t.get('id')}
 except Exception:return set()

def added(before,wait,get=None,attempts=600):
 """The torrent Elementum adds after a download starts (the version the owner picked), or None if none appeared
 (cancelled, or after `attempts` seconds). wait() sleeps ~1 s and returns True to give up."""
 for _ in range(attempts):
  new=torrents(get)-set(before)
  if new:return sorted(new)[0]
  if wait():return None
 return None

def download_all_when_added(before,wait,get=None,attempts=600):
 """After a season download starts: the new torrent (the pack the owner picked) gets every file. wait() sleeps
 ~1 s and returns True to give up. Returns the torrent id, or None if none appeared."""
 get=get or (lambda url:urllib.request.urlopen(url,timeout=10).read())
 tid=added(before,wait,get,attempts)
 if tid is None or wait():return None
 get(ENGINE+'/torrents/downloadall/'+tid);return tid

# "Download only" or "Download and watch": both start Elementum's download, which shows the quality and Choose a version
# pages; watching then plays from that same torrent once it is added, so it keeps downloading after the video stops.
MODES=['Download only','Download and watch']

def mode_labels(kind,episodes=None):
 """The two choices; with several episodes the watched one is the first."""
 if kind=='season' and episodes:return [t(MODES[0]),t('Download and watch episode %d')%min(episodes)]
 if kind=='season':return [t(MODES[0]),t('Download and watch episode 1')]
 return [t(mode) for mode in MODES]

def watch_url(kind,tmdb,torrent=None,season=None,episode=None):
 """Play from the downloading torrent: a movie by its torrent id; an episode through Elementum's episode page with
 silent=1, which plays the matching file of the torrent already on the phone (also a season pack) without asking."""
 if kind=='movie':return '%s/play?%s'%(PLUGIN,urllib.parse.urlencode({'resume':torrent,'tmdb':tmdb,'type':'movie'}))
 return '%s/show/%s/season/%s/episode/%s/play?silent=1'%(PLUGIN,tmdb,season,episode)

def season_path(tmdb,season):
 """TMDb Helper's episode list for a season (what the seasons page shows)."""
 return 'plugin://plugin.video.themoviedb.helper/?info=episodes&tmdb_id=%s&season=%s&tmdb_type=tv'%(tmdb,season)

def episode_choices(files):
 """[(episode number, label)] from a Files.GetDirectory result, in episode order; folders and specials skipped."""
 out=[]
 for f in files or []:
  number=f.get('episode')
  if f.get('filetype')=='directory' or not isinstance(number,int) or number<1:continue
  title=f.get('title') or f.get('label') or ''
  label=title if title.startswith('%d.'%number) else '%d. %s'%(number,title)
  out.append((number,label.strip()))
 return sorted(set(out))

def download_each(episodes,start,wait,get=None,per_episode=300):
 """Start one episode download at a time: Elementum may ask which source to use, so the next one starts once
 the previous torrent was added (or after per_episode seconds, if the owner cancelled that one).
 start(n) begins episode n. Returns the episodes whose torrent appeared."""
 added=[]
 for n in episodes:
  before=torrents(get);start(n)
  for _ in range(per_episode):
   if wait():return added
   if torrents(get)-before:added.append(n);break
 return added


# --- already downloaded? (owner, build 152: check for duplicates before downloading) -----------------------------
def where(copy):
 import device_words
 return t('on '+device_words.this_device()) if (copy or {}).get('source')=='local' else t('on Google Drive')

def mark_owned(labels,owned):
 """Episode chooser labels with the ones already downloaded marked."""
 return ['%s  ·  %s'%(label,t('Downloaded')) if have else label for label,have in zip(labels,owned)]

def season_question(season,owned,total):
 """(heading, text) asking before a whole-season download, or None when nothing of it is downloaded yet."""
 if not owned:return None
 if owned>=total:return (t('Already downloaded'),t('All %d episodes of season %s are already downloaded. Download the season again?')%(total,season))
 return (t('Some already downloaded'),t('%d of %d episodes of season %s are already downloaded. Elementum downloads the whole season. Download it?')%(owned,total,season))
