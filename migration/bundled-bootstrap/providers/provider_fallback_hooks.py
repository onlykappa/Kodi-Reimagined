"""Fallback behind existing source searches; keep the same picker/ranking and resolve by source origin.

Only verified movie/episode identities enter the broker. A user cancellation never starts another provider.
No provider-native result is given to Umbrella's Coco resolver or to an Elementum source-list index.
"""
import ast,json,os,sys,time,urllib.parse
from reimagined_words import t

MARKER='# KODI-IOS-PROVIDER-FALLBACK'
MANUAL='KodiIOS.ProviderFallback.Request'


def broker():
 import provider_fallback
 return provider_fallback


def cancel_callback(cancel=None):
 if cancel is not None:return cancel
 try:
  import xbmc
  return xbmc.Monitor().abortRequested
 except ImportError:return lambda:False


def playback_uncertain():
 """A player is open, opening or buffering: a backup would start a second one. Unknown (no Kodi) counts as certain."""
 try:
  import xbmc
  return bool(xbmc.getCondVisibility('Player.HasMedia | Player.Caching'))
 except Exception:return False


def candidate_key(candidate):
 """Same torrent (info hash) or same release name and size is one source."""
 return str(candidate.get('torrent_hash') or '').lower() or (str(candidate.get('name') or '').lower(),round(float(candidate.get('size') or 0),1))


def dedupe(candidates):
 """One row per source within a picker round, keeping the best-seeded copy. A failed origin is not remembered here: another
 provider's copy of the same release must stay available as the next round's alternative."""
 best={}
 for c in candidates:
  k=candidate_key(c)
  if k not in best or (c.get('seeders') or 0)>(best[k].get('seeders') or 0):best[k]=c
 return [c for c in candidates if best[candidate_key(c)] is c]


def usable(deck,items,profile=None):
 profile=profile or {}
 kept=[p for p in items if p.get('seeds',0)>0 and not deck.is_bad(p)]
 if profile.get('strict_quality') and profile.get('quality'):
  kept=[p for p in kept if p['quality']==profile['quality'] and not deck.below_quality(p,profile['quality'],int(profile.get('runtime') or 0))]
 return bool(kept)


def _attempt(home,auto=None):
 return str((auto or {}).get('request_id') or (home.getProperty(MANUAL) if home else ''))


def _mark(home,auto=None):
 ident=_attempt(home,auto)
 if home is not None and ident:home.setProperty('KodiIOS.ProviderFallback.Done.'+ident,'true')


def _resolved(deck,exp,title,mode,auto=None,cancel=None,timeout=60):
 """Reuse the existing picker, retry only failed resolver origins, and bound the whole fallback turn."""
 pf=broker();base_cancel=cancel_callback(cancel);deadline=time.monotonic()+max(0,float(timeout));excluded=set()
 if playback_uncertain():return None
 profile=dict((auto or {}).get('profile') or {})
 purpose=(auto or {}).get('purpose') or ('stream' if mode=='stream' else 'download')
 request=pf.request_from_expected(exp,purpose,profile)
 if mode=='stream':request['integrated_stream']=True
 if os.name=='nt' and not auto:      # the person asked and a torrent search is due: the P2P or VPN card when the gate is closed (torrent_gate.py)
  import torrent_gate
  if not torrent_gate.ask(stream=mode=='stream'):raise pf.Canceled('Source search canceled')
 home=deck._home()
 generation=_attempt(home,auto)
 def cancel():
  # A newer request replaced this one (its id left the Home window): this search is stale and must stop.
  return base_cancel() or (bool(generation) and home is not None and _attempt(home,auto)!=generation)
 _mark(home,auto)
 try:
  import pick_trace
  pick_trace.fallback_started(home,'umbrella gave no playable stream' if not auto else 'automatic search')
 except Exception as _e:__import__('quiet').note('fallback pick trace',_e)
 while len(excluded)<len(pf.PROVIDERS) and time.monotonic()<deadline:
  if cancel():raise pf.Canceled('Source search canceled')
  candidates=pf.search(request,primary='umbrella' if mode=='stream' else 'elementum',cancel=cancel,
                       timeout=max(.1,deadline-time.monotonic()),exclude=tuple(excluded))
  if cancel():raise pf.Canceled('Source search canceled')    # replaced or cancelled while searching: never show or start it
  candidates=dedupe(candidates)
  if mode=='stream':candidates=__import__('pack_rule').streamable(candidates,request)      # a phone never streams from a pack
  if not candidates:return None
  # Broker identity/quality checks and the current picker's codec/size checks both apply.
  labels=pf.picker_items(candidates);parsed=deck.parse_all(labels) or []
  if not usable(deck,parsed,profile):
   excluded.update(c['provider'] for c in candidates)
   continue
  # Foreign candidates are represented only as labels in the existing picker; the index maps back here.
  def source_check(parsed):
   index=parsed.get('idx')
   if not isinstance(index,int) or not 0<=index<len(candidates):return False
   candidate=candidates[index]
   return bool(pf.verified([candidate],request,candidate.get('provider')))
  if mode=='stream' and not auto and os.name!='nt' and direct_wanted():      # Windows: the person picks (board settings-14), below
   # Owner, 2026-12-06: with no streaming service the app picks the best peer-to-peer source itself and opens it; no list of versions (stream_best ranks and tries the next on a failure).
   return {'candidates':candidates,'candidate':candidates[0],'request':request,'p2p_auto':True}
  index=deck.run(title,labels,expect=exp,mode=mode,fallback=False,source_check=source_check)
  if auto and purpose in ('scan','survey'):
   return {'scan':True,'request':request}
  if index is None or index<0:raise pf.Canceled('Source selection canceled')
  if index>=len(candidates):return None
  chosen=candidates[index]
  begun=time.monotonic();error=None;trace=None
  try:
   import pick_trace as trace
  except Exception:trace=None
  try:
   url=pf.resolve(chosen,request,cancel=cancel,timeout=min(15,max(.1,deadline-time.monotonic())))
   if url:
    if trace:trace.attempt(chosen,'resolved',time.monotonic()-begun)
    return {'candidate':chosen,'url':url,'request':request}
   if trace:trace.attempt(chosen,'no_link',time.monotonic()-begun)
  except pf.Canceled:
   if trace:trace.attempt(chosen,'canceled',time.monotonic()-begun)
   raise
  except (RuntimeError,OSError,ValueError,TimeoutError) as failure:
   if trace:trace.attempt(chosen,trace.outcome_name(failure),time.monotonic()-begun)
  excluded.add(chosen['provider'])
 return None


def stream_url(url,request=None):
 if urllib.parse.urlsplit(url).scheme!='magnet':return url
 # The iPhone's Elementum /play route saves to Drive. Never turn Stream into a download.
 raise ValueError('This source requires the torrent download route')


def direct_wanted():
 """A torrent Stream may go to peers (behind the torrent prompt) when there is no debrid key at all, or once debrid has been failing (three
 service-level failures in a row, still cooling down). A working debrid or an unknown state keeps the old refusal."""
 try:
  import p2p_switch
  return p2p_switch.allowed()      # Windows: P2P runs only when the person turned it on (board settings-15: never by itself). A phone: never
 except Exception:return False


def direct(selected,request,cancel=None):
 """Step 18: stream the chosen torrent from peers with the bundled Elementum engine. True when playing; False when declined, canceled or no peers.
 selected['close_card'] (Windows, own_play): the quality card is still up, its Back and Cancel seen by cancel(); it is closed once the P2P card is on screen. The gate's own
 windows open on top of it, so it stays up until then."""
 if not __import__('p2p_switch').windows():return False      # a phone has no P2P (Version 1.5): nobody is looked for, no card opens
 import xbmcgui,elementum_download,backup_playback,p2p_rules,debrid_account,source_contract,flow_trace as trace
 home=xbmcgui.Window(10000);bar=[]
 trace.begin('p2p',home,candidates=len(selected.get('candidates') or [selected.get('candidate')]))
 def show(text,percent=0):
  """Kodi's own progress dialog, in the skin's style, with its Cancel button: "Streaming from peers" / "Waiting for peers · 80 s". Closed when done."""
  import p2p_stop
  if text and p2p_stop.HALTED.is_set():return      # a stopped try never brings its card back
  try:
   home.setProperty(p2p_rules.STATUS,text) if text else home.clearProperty(p2p_rules.STATUS)
   if not text:
    if bar:trace.mark('p2p','progress dialog close',home);bar.pop().close();trace.mark('p2p','progress dialog closed',home)
    return
   if not bar:
    trace.mark('p2p','progress dialog create',home)
    dialog=None
    if os.name=='nt':   # Windows: the app's own card (peer_window.py, board p2p-dialogs.png); any trouble falls back to Kodi's box
     try:import peer_window;dialog=peer_window.progress()
     except Exception as _e:__import__('quiet').note('peer card window',_e)
    if dialog is None:dialog=xbmcgui.DialogProgress();dialog.create(t('Streaming from peers'),text)
    bar.append(dialog);trace.mark('p2p','progress dialog created',home)
   bar[0].update(percent or 0,text)
  except Exception as _e:__import__('quiet').note('peer progress dialog',_e)
 said=[];other=[]
 def stop():
  try:xbmc.sleep(1)      # Kodi hands a press on the card to this script only inside a wait like this
  except Exception:pass
  outside=bool(cancel and cancel());button=bool(bar and bar[0].iscanceled())
  if bar and not button and getattr(bar[0],'another',lambda:False)():button=True;other.append(1)      # Try another stream on a slow start: this one ends as with Stop, then the list opens
  if button and not said:
   import own_play;own_play.person_cancelled()
  if (outside or button) and not said:said.append(1);trace.mark('p2p','stop requested',home,reason='outside cancel' if outside else 'the dialog Cancel button')
  return outside or button     # its Cancel button ends the wait and never moves on to another swarm
 import p2p_engine_rest,p2p_stop,engine_net,xbmcaddon,xbmc
 note=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)
 # Sir, 2026-12-23: "the app MUST check what others will see BEFORE any stream is ever sent". The torrent question (and the VPN check behind it) comes first: no engine wake, no tracker
 # scan, no DHT question until it has passed. A decline sends nothing at all. (Before this, the wake and the scans ran first and the question was asked inside stream_best.)
 if cancel and cancel():
  trace.mark('p2p','cancelled before the question',home);return False
 def settings():
  engine=xbmcaddon.Addon('plugin.video.elementum');return engine.getSetting,engine.setSetting
 def close_card():
  if bar:bar.pop().close()
  if selected.get('close_card'):selected['close_card']()
 attempt=p2p_stop.Attempt(home,stop,lambda:p2p_stop.shut(settings(),log=note),lambda:os.name!='nt' or engine_net.locked(settings()[0]),close_card)
 try:
  answer=_direct(selected,request,cancel,attempt,home,bar,show,stop,note)
  return 'another' if other and answer is False else answer
 finally:attempt.finish()

def _direct(selected,request,cancel,attempt,home,bar,show,stop,note):
 aside=None;pictured=False      # the versions set aside (Windows), and whether a picture came
 import xbmcgui,elementum_download,backup_playback,p2p_rules,debrid_account,source_contract,flow_trace as trace
 import p2p_engine_rest,xbmc,os,time
 pressed=stop
 stop=lambda:attempt.stopped() or pressed()
 cancel=(lambda outer:lambda:attempt.stopped() or bool(outer and outer()))(cancel)
 awake=lambda:not attempt.stopped() and p2p_engine_rest.vpn_confirmed()      # nothing of a stopped try wakes the engine
 home.setProperty('KodiIOS.P2PBeat','%.3f'%time.time())      # from the first moment: an earlier film's delayed rest never pauses the engine under this try
 card=None;closed=[]
 def make_card():
  card=None
  try:   # the fuller card (ISSUE-699): which version, why earlier ones were dropped, peers, the start buffer; Details; and Try another stream when none starts
   import peer_card,vpn_hint,cache_tune
   kicker=' '.join(x for x in (str(request.get('title') or ''),('(%s)'%request['year']) if request.get('year') else '') if x);tag=''
   if os.name=='nt':      # board p2p-loader-01: "Severance · S1 E1"
    episode=str(request.get('media_type') or '')=='episode';kicker=str((request.get('show_title') if episode else '') or request.get('title') or '')
    if episode and request.get('season') not in (None,'') and request.get('episode') not in (None,''):tag='S%s E%s'%(request['season'],request['episode'])
   buffer_mb=0;windows=os.name=='nt'      # Windows: the card shows only what was measured; the phone counts with the engine's buffer setting
   try:buffer_mb=0 if windows else peer_card.engine_buffer_mb(__import__('xbmcaddon').Addon('plugin.video.elementum').getSetting)
   except Exception as _e:__import__('quiet').note('peer buffer size',_e)
   card=peer_card.Card(home.setProperty,home.clearProperty,lambda:(xbmc.getInfoLabel('Control.GetLabel(1)'),xbmc.getInfoLabel('Control.GetLabel(9)')),
                       lambda:{'vpn':vpn_hint.current(cache_tune.local_address,cache_tune.interfaces)['state'],'network':cache_tune.link_kind()},kicker=kicker,
                       buffer_mb=buffer_mb,need_of=(lambda c:needed(c)) if windows else None,tag=tag,engine_read=__import__('engine_progress').Reader(lambda:[__import__('elementum_engine').log_path(),__import__('xbmcvfs').translatePath('special://logpath/kodi.log')]))
   home.setProperty(peer_card.OWNER,'1')   # the service's torrent_card.Watcher stands down while this is set
  except Exception as _e:__import__('quiet').note('peer card start',_e)
  return card
 def quality_card_goes():      # the P2P card is on screen: the quality card under it goes (closing it is no cancel)
  if bar and selected.get('close_card') and not closed:
   closed.append(1)
   try:selected['close_card']()
   except Exception as _e:__import__('quiet').note('quality card close',_e)
 def card_goes():
  show('')
  try:
   if card:card.close()
   home.clearProperty('IOSTorrent.Owner')
  except Exception as _e:__import__('quiet').note('peer card end',_e)
 if os.name=='nt':      # board p2p-loader-01, screen 1: "Checking your VPN". Nobody is looked for or counted before the gate below has passed; its own questions open on top
  card=make_card()
  if card:card.vpn()
  show(t('Streaming from peers'));quality_card_goes()
 try:
  trace.mark('p2p','gate first',home);elementum_download._torrent_gate(stream=True);trace.mark('p2p','gate passed first',home)
 except Exception as _g:
  card_goes()
  if type(_g).__name__ in ('Canceled','Cancelled'):
   trace.mark('p2p','declined before anything was sent',home);__import__('own_play').person_cancelled();note('p2p: declined at the question; nothing was sent');return False
  raise
 if cancel and cancel():      # Back on the quality card while the VPN was checked or the engine opened
  trace.mark('p2p','cancelled before the engine wake',home);p2p_engine_rest.rest_if_idle(log=note);card_goes();return False
 try:
  trace.mark('p2p','engine wake',home);p2p_engine_rest.wake(log=note,confirmed=awake);trace.mark('p2p','engine awake',home)       # a paused engine (after an earlier video) starts again; the first start is Elementum's own
  try:
   candidates=selected.get('candidates') or [selected['candidate']]
   shared=debrid_account.shared_health()
   note('p2p order: '+' | '.join('%s %s seeders %.1f GB'%(str(c.get('quality') or '?'),c.get('seeders') or '?',float(c.get('size') or 0)/1e9) for c in p2p_rules.rank(candidates,health=shared)[:p2p_rules.MAX_TRIES]))
   note('p2p: %d sources, %d worth trying (%s)'%(len(candidates),len(p2p_rules.rank(candidates,health=shared)),' '.join('%s=%d'%kv for kv in p2p_rules.explain(candidates,shared).items())))   # owner log 772eee7e: it ended at once with no word on why
  except Exception as _e:__import__('quiet').note('p2p order line',_e)
  import p2p_streams
  try:
   import xbmcvfs;state_dir=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap')
  except Exception:state_dir=''
  folders=None
  try:
   import xbmcaddon,xbmcvfs
   folders=p2p_streams.engine_folders(xbmcaddon.Addon('plugin.video.elementum').getSetting,xbmcvfs.translatePath)
  except Exception as _e:__import__('quiet').note('engine folders',_e)
  since=time.time();owner={};current=[]
  def engine_rows(tries=1):    # the engine's list, or None when it does not answer (at a cold start it can take a moment)
   for n in range(tries):
    try:
     import peer_download
     return peer_download.Engine(elementum_download.ENGINE).torrents()
    except Exception:
     if n+1<tries:time.sleep(1.0)
  def halt(h,tries=1):    # this torrent stops loading and sharing; its files stay
   if state_dir and not p2p_streams.theirs(state_dir,h) and owner.get(h)!='held':__import__('p2p_race').set_halted(state_dir,h,True)
   for n in range(tries):
    if p2p_engine_rest.call('pause/%s'%h):return
    if n+1<tries:time.sleep(1.0)
  def resume_ours(h):      # only the stream's own, or one we stopped ourselves; never a person's paused download, and never on a stopped try
   if not awake():return
   p2p_engine_rest.wake(log=note,confirmed=lambda:True)      # the whole session may have been paused under the try (looked at the VPN just above)
   if owner.get(h) in ('ours','kept'):p2p_engine_rest.call('resume/%s'%h)
  def noted(c):    # before the engine adds it: whose will the torrent and its files be?
   import p2p_race
   h=str(c.get('torrent_hash') or '').lower()
   if h:home.setProperty('KodiIOS.P2PNoted.'+h,attempt.ident)      # an earlier try's removals leave it alone
   if aside and aside.take_back(c):resume_ours(h);return      # it lost the race and was only stopped: it goes on, as whoever's it was
   current.append(c)      # every version that is in the engine
   if not state_dir or not h:return
   rows=engine_rows(3)
   owner[h]=p2p_streams.claim(state_dir,h,rows,p2p_streams.marks(h,folders),since)
   if owner[h]=='theirs' and any(r['id']==h and r.get('code')==8 for r in rows or ()):
    if h in p2p_race.halted(state_dir) and not p2p_streams.theirs(state_dir,h):owner[h]='kept';resume_ours(h)      # our own earlier stop, not a download: it goes on; its files stay
    else:owner[h]='held'    # it was stopped before this stream started it
   if owner[h]!='ours':note('p2p: this torrent is not only the stream\'s (%s); its files stay'%owner[h])
  engine_down=[False]
  def ended(c):   # this torrent's stream is over, or its swarm is dropped: removed with its files only when they are the stream's own
   h=str(c.get('torrent_hash') or '').lower()
   if c in current:current.remove(c)
   if not state_dir or not h:return
   if home.getProperty('KodiIOS.P2PNoted.'+h) not in ('',attempt.ident):return      # a newer try is opening it: it is that try's now
   import p2p_files
   answered=True
   stays=owner.get(h) in ('kept','unsure') or (owner.get(h)=='ours' and h not in p2p_streams.notes(state_dir))    # note gone (elementum_download._record_download): it stops
   if owner.get(h)=='ours' and p2p_streams.ours(state_dir,h):
    row=next((r for r in engine_rows() or () if r['id']==h),None)
    stays=p2p_files.older_data(folders,h,p2p_streams.notes(state_dir).get(h),row)    # a file of the same name was there before, or it cannot be told: not the stream's
    if not stays:
     paths=p2p_files.files_of(folders[1],h,folders[0]) if folders and folders[0] else None      # read now: the engine deletes the .torrent that names them
     if paths and os.name=='nt':
      paths=paths+[os.path.join(folders[0],'.%s.parts'%h)];p2p_files.remember(state_dir,h,{'paths':paths,'after':time.time()})      # before the delete, in case Kodi closes now
     answered=p2p_engine_rest.forget(h,log=note)
     __import__('p2p_race').set_halted(state_dir,h,False)
     if paths and os.name=='nt':
      import threading
      after=time.time();p2p_files.remember(state_dir,h,{'paths':paths,'after':after})
      again=lambda h=h:p2p_streams.theirs(state_dir,h) or (h in p2p_streams.notes(state_dir) and h not in p2p_streams.cuts(state_dir))
      threading.Thread(target=p2p_files.finish,args=(state_dir,paths,folders[0],folders[1],h,after,again),name='p2p-leftover',daemon=True).start()
   if owner.get(h)=='held':halt(h)                                                   # stopped again, as it was
   elif stays and not p2p_streams.theirs(state_dir,h):halt(h,3 if owner.get(h)=='unsure' else 1)
   if answered and h not in p2p_streams.cuts(state_dir):p2p_streams.discard(state_dir,h)      # a cut stream's leftovers keep their note for the next start; so does a torrent the engine may still have (it would load on, and go to Drive as a download)
  def stop_loading(c):      # a version set aside: stopped, never a person's own download
   h=str(c.get('torrent_hash') or '').lower()
   if h and state_dir and owner.get(h)!='theirs' and not p2p_streams.theirs(state_dir,h):halt(h)
  if os.name=='nt':      # Windows: removing torrents while others load held the whole engine still, so a lost version waits until the picture is there (p2p_race.Aside)
   import p2p_race
   aside=p2p_race.Aside(stop_loading,ended,lambda c:home.getProperty('KodiIOS.P2PNoted.'+str(c.get('torrent_hash') or '').lower()) not in ('',attempt.ident))
  def gone(c):    # a swarm dropped while the next one is still to come
   aside.put(c) if aside else ended(c)
   # Owner iPhone 7 log 18efd33f: the engine went silent right after one swarm was dropped and the next was added within 10 ms (its log stops, the plugin's request to it timed out after 30 s).
   # A short pause, then the engine has to answer before the next swarm is added; if it does not the attempt ends with a plain message instead of waiting on it.
   time.sleep(0.5)
   if attempt.stopped() or not p2p_engine_rest.vpn_confirmed():return      # no resume without a VPN; the next try's question refuses anyway
   for _n in range(3):
    if p2p_engine_rest.wake(log=note,confirmed=lambda:True):engine_down[0]=False;break      # looked just above
    engine_down[0]=True
   trace.mark('p2p','engine after drop',home,answers=not engine_down[0])
  def needed(c):      # bytes the engine's own way loads before it starts this version, from its .torrent; None until that is there
   import p2p_files
   got=p2p_files.details(folders[1],str(c.get('torrent_hash') or '').lower(),pick=wanted_file) if folders else None
   return (got or {}).get('need')
  if os.name!='nt':card=make_card()
  home.setProperty('KodiIOS.P2PActive','%.3f'%time.time());home.setProperty('KodiIOS.P2PBeat','%.3f'%time.time())
  trace.mark('p2p','card ready',home,card=bool(card))
  _everyone=selected.get('candidates') or [selected['candidate']]
  if card:card.open(len(_everyone),0)
  show(t('Streaming from peers'))      # on screen before the looking below, with its Cancel: nothing could be cancelled until the first version was tried
  quality_card_goes()
  if cancel and cancel():raise source_contract.Outcome(source_contract.CANCELED)      # Back on the quality card while the engine woke: nobody is looked for
  try:    # a quick look at who is really in each swarm (UDP tracker scrape, about a second): the sources nobody was seen in go last and get a short wait (owner log 8b99f0e2)
   import swarm_scan
   _got=swarm_scan.scan(_everyone);_a,_d,_l=swarm_scan.apply(_everyone,_got)
   note('p2p scan: %d of %d swarms answered, %d with peers, %d with nobody seen%s'%(_a,len(_everyone),_l,_d,(' (best %s)'%str(max((c['live'] for c in _everyone if c.get('live')),default=(0,0)))) if _a else (' (trackers: %s)'%swarm_scan.report())))
   if card:card.counted(_everyone)
   if _d and _l:   # somebody is alive on the trackers: the first try starts now and the DHT is asked meanwhile (the queue is ranked again before each try); about 3 s sooner (iPhone 7 log 9457e17e)
    def _dht_later():
     try:
      _looked,_back=swarm_scan.rescue(_everyone);note('p2p dht: %d tracker-dead swarms asked of the DHT, %d have people (while the first try ran)'%(_looked,_back))
      if card:card.counted(_everyone)
     except Exception as _e2:__import__('quiet').note('p2p dht',_e2)
    __import__('threading').Thread(target=_dht_later,daemon=True).start()
   elif _d and not stop():
    _looked,_back=swarm_scan.rescue(_everyone);_d-=_back;_l+=_back
    note('p2p dht: %d tracker-dead swarms asked of the DHT, %d have people'%(_looked,_back))
    if card:card.counted(_everyone)
   trace.mark('p2p','swarms scanned',home,answered=_a,alive=_l,dead=_d)
  except Exception as _e:__import__('quiet').note('p2p scan',_e)
  def wanted_file(paths):      # the same choice the engine gets for its "Files:" question: it shows them without their common folder, sorted
   import file_pick
   if len(paths)==1:return 0
   shown=[p.replace('/',os.sep) for p in paths]
   while all(os.sep in s and s.split(os.sep)[0]==shown[0].split(os.sep)[0] for s in shown):shown=[s.split(os.sep,1)[1] for s in shown]
   order=sorted(range(len(paths)),key=lambda n:shown[n].encode('utf-8'))
   best=file_pick.best([shown[n] for n in order],request)
   return best if best is None or best<0 else order[best]
  films=[]
  def film_shut():return attempt.film_closed(lambda:p2p_stop.shut((lambda e:(e.getSetting,e.setSetting))(__import__('xbmcaddon').Addon('plugin.video.elementum')),log=note))
  def close_films():
   import p2p_direct
   while films:p2p_direct.end(films.pop(),home)
  def files(c,h,magnet,playback,outer,wait,tick):    # Windows: the film opens from its first pieces (p2p_direct); the torrent is added here only when the race has not done it
   import p2p_direct,p2p_files,peer_download,engine_net,xbmcaddon
   if not folders:raise p2p_direct.NotThisWay('the engine\'s folders are not known')
   engine=peer_download.Engine(elementum_download.ENGINE);held=[0]
   def allowed():      # in front of every add: not stopped, and the VPN looked at anew
    if not awake():raise source_contract.Outcome(source_contract.CANCELED if attempt.stopped() else source_contract.REFUSED)
   def add():allowed();engine.start(magnet,whole=False)
   def resume_it():allowed();resume_ours(h)      # never a person's paused download
   def report(elapsed,numbers):
    held[0]=elapsed
    if card:card.given(numbers)
    if tick:tick(elapsed)
   say=lambda text,**more:trace.mark('p2p',text,home,**more)
   seen=[0.0,False];monitor=xbmc.Monitor()
   def go_on():      # an engine the VPN watch or Stop has shut sends nothing more: no read waits for it
    if time.time()-seen[0]>2:seen[:]=[time.time(),engine_net.locked(xbmcaddon.Addon('plugin.video.elementum').getSetting)]
    return not (seen[1] or attempt.stopped() or monitor.abortRequested())
   try:
    import own_play
    episode=str(request.get('media_type') or '')=='episode'
    values=dict({k:request.get(k) for k in ('tmdb','imdb','season','episode','year')},type='episode' if episode else 'movie',title=(request.get('show_title') if episode else '') or request.get('title') or '')
    resume=own_play.remember(values,note,keep=False) if values.get('tmdb') else 0      # it goes on where it was left
    def grow(k,make):      # only a stream's own torrent: never a download a person asked for, nor files that were there before a stream
     mine=owner.get(h)=='ours' or (owner.get(h)=='kept' and h in p2p_streams.notes(state_dir))
     return bool(mine and folders[0] and k.get('path')) and p2p_files.reach(folders[0],k['path'],k['size'],make=make)
    known=p2p_direct.load_opening(lambda:next((r for r in engine.torrents() if r['id']==h),None),add,resume_it,lambda:p2p_files.details(folders[1],h,pick=wanted_file),elementum_download.ENGINE,
                                  p2p_rules.running(request),lambda:attempt.stopped() or bool(outer and outer()),wait if callable(wait) else lambda:wait,report,resume=resume,mark=say,
                                  grow=grow,on_disk=p2p_files.Present(folders[0]))
    if values.get('tmdb'):own_play.remember(values,note)      # Continue Watching follows it, from here on: a version that never loads leaves no entry
    kodi=xbmc.Player()
    film=p2p_direct.Film(elementum_download.ENGINE,known,go_on=go_on,playing=kodi.isPlaying,closing=film_shut,kodi_answers=p2p_direct.Pulse(p2p_direct.probe(lambda line:xbmc.executebuiltin(line),home.getProperty,monitor.abortRequested)),mark=say,seconds=p2p_rules.running(request))
    since_add=held[0]
    done=p2p_direct.play(playback,('files',h),film,home,lambda target:own_play.play_item(target,values),resume,outer,tick=(lambda elapsed:tick(since_add+elapsed)) if tick else None)
    films.append(film)
    __import__('p2p_skip').start(film,values['title'],dict(values,action='own_play'))      # the small card while a skip waits, and the wait for a piece that is missing
    return done
   except source_contract.Outcome:raise
   except Exception as error:      # NotThisWay, or something nobody thought of: the old way is still there
    if card:card.given(None)
    if not isinstance(error,p2p_direct.NotThisWay):__import__('quiet').note('p2p direct',error)
    allowed()      # the engine's own way may add it again
    raise error if isinstance(error,p2p_direct.NotThisWay) else p2p_direct.NotThisWay(type(error).__name__)
  def together(group,health=None,cancel=None,time_left=lambda:1e9,pack=None):    # Windows: p2p_race adds these to the engine side by side; -> (winner, the silent ones). pack: the one of them that is a season pack
   import p2p_race,direct_stream,peer_download,p2p_files
   if not folders or not state_dir:return None,[],False
   rows,links,known=[],{},p2p_race.packs(state_dir)
   still=p2p_race.quiet(state_dir)
   try:one_episode=str(request.get('media_type') or '')=='episode' and __import__('file_pick').best(['x'],request) is not None      # an episode the chooser can find by name
   except ImportError:one_episode=False      # not Windows
   for c in sorted(group,key=lambda c:str(c.get('torrent_hash') or '').lower() in still):      # ones that gave no details lately take a place only when no other is left
    if c is not pack and str(c.get('torrent_hash') or '').lower() in known:continue      # seen to be a pack before
    try:links[id(c)]=direct_stream.magnet_with_trackers(direct_stream.plan(c,request,health),c);rows.append(c)    # the same checks a try makes: the right title, a true hash
    except source_contract.Outcome:pass
   awake_rows=[c for c in rows if str(c.get('torrent_hash') or '').lower() not in still]
   if len(awake_rows)>=2:rows=awake_rows
   if len(rows)<2 and not any(c is pack for c in rows):return None,[],True
   if not p2p_engine_rest.wake(log=note,confirmed=awake):return None,[],False
   details={};first_pieces=__import__('p2p_direct');long=p2p_rules.running(request)
   def detail(c):
    h=str(c.get('torrent_hash') or '').lower()
    if not details.get(h):
     got=p2p_files.details(folders[1],h,pick=wanted_file if c is pack else None)
     if got and c is not pack and got.get('videos',0)>1 and one_episode:      # several videos: the episode's own file, or 'missing'
      got=p2p_files.details(folders[1],h,pick=wanted_file)
      if got and not got.get('missing'):got=dict(got,episode=True)
     details[h]=got
    return first_pieces.for_race(details[h],long) if first_pieces.wanted() else details[h]
   return p2p_race.run(rows,lambda c:links[id(c)],peer_download.Engine(elementum_download.ENGINE),noted,aside.put if aside else ended,detail,clear=aside.clear if aside else lambda:None,pack=lambda c:p2p_race.remember_pack(state_dir,c),cancel=cancel,time_left=time_left,mark=lambda text,**more:trace.mark('p2p',text,home,**more),
    beat=lambda:home.setProperty('KodiIOS.P2PBeat','%.3f'%time.time()),confirmed=awake,
    strong=pack,own=lambda c:owner.get(str(c.get('torrent_hash') or '').lower()) in ('ours','kept'),seconds=long,first_pieces=first_pieces.wanted(),there=p2p_files.Present(folders[0]),silent_one=lambda c:p2p_race.remember_quiet(state_dir,c),resume=lambda c:resume_ours(str(c.get('torrent_hash') or '').lower()),seen=(lambda people,waited:card.race(people,waited)) if card else (lambda people,waited:None),state=card.racing if card else (lambda now:None),lost=card.lost if card else (lambda c,code:None))
  def gate():
   if attempt.stopped():raise source_contract.Outcome(source_contract.CANCELED)
   elementum_download._torrent_gate(stream=True)
   if attempt.stopped():raise source_contract.Outcome(source_contract.CANCELED)
  try:
   done=p2p_rules.stream_best(_everyone,request,backup_playback.Playback(backup_playback.KodiPlayer()),home,gate,
                        health=debrid_account.shared_health(),cancel=stop,show=show,started=noted,dropped=gone,note=note,card=card,engine_ok=lambda:not engine_down[0],scan=__import__('swarm_scan'),engine_watch=p2p_engine_rest.gone_watch,together=together if os.name=='nt' else None,packs=__import__('p2p_race').packs(state_dir) if state_dir and os.name=='nt' else (),**({'files':files} if __import__('p2p_direct').wanted() else {}))
  except source_contract.Outcome as _o:
   trace.mark('p2p','stream_best raised',home,kind=getattr(_o,'kind','?'));raise
  except BaseException as _e:   # nothing else may end the attempt unseen (log 38a03872: the driver stopped after try 3 with no word)
   import traceback;trace.mark('p2p','stream_best crashed',home,error=type(_e).__name__,text=str(_e)[:100],where=' < '.join('%s:%d'%(f.name,f.lineno) for f in reversed(traceback.extract_tb(_e.__traceback__)[-4:])))
   try:      # nothing may go on loading behind an attempt that fell over
    if aside:aside.rows.clear()      # every one of them is still in `current`
    for c in list(current):ended(c)
    p2p_engine_rest.rest_if_idle(log=note)
   except Exception as _e2:__import__('quiet').note('p2p after a crash',_e2)
   raise
  trace.mark('p2p','stream_best returned',home,playing=bool(done))
  pictured=bool(done)
  import p2p_stop
  if card:card.close()
  home.clearProperty('IOSTorrent.Owner')
  chosen=done[0] if isinstance(done,tuple) and done and isinstance(done[0],dict) else None
  p2p_engine_rest.watch(xbmc,note,done=(lambda:(close_films(),ended(chosen))) if chosen else close_films,stopped=film_shut)     # the picture closing removes the streamed torrent (a stream is not a download) and rests the engine unless a download is going on
  return True
 except source_contract.Outcome as outcome:
  if not attempt.stopped():trace.mark('p2p','engine rest',home);p2p_engine_rest.rest_if_idle(log=note);trace.mark('p2p','engine rested',home)
  note('p2p: ended without playing (%s)'%getattr(outcome,'kind','?'))
  if getattr(outcome,'kind','')==source_contract.OFFLINE:
   # ISSUE-749 (owner log 79cee8fb, iPhone 7): after the app sat in the background the engine's own ports were dead ("Bad file descriptor", connection refused) and every try
   # said "no peers". The engine cannot be restarted inside the running app, so say what to do instead of "Peers did not answer".
   try:
    try:card.close()
    except Exception:pass
    show('')
    words=t('The download engine did not answer. Try again in a moment.') if os.name=='nt' else t('The download engine went to sleep while the app was in the background. Close the app completely and open it again, then try again.')      # on the PC the engine is restarted by itself
    __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Streaming from peers'),words)
   except Exception as _e:__import__('quiet').note('engine asleep card',_e)
   return False
  if getattr(outcome,'kind','') not in (source_contract.CANCELED,source_contract.REFUSED):
   # Every version failed: the card keeps what was tried and offers one action, Try another stream (owner, 2026-12-07; no "Try again", they already failed).
   try:
    if card and card.s['history']:
     note('p2p: none of the versions started (%s)'%', '.join('%s %d'%kv for kv in sorted(card.summary().items())))
     card.fail();show('')
     trace.mark('p2p','asking: try another stream?',home)
     _another=None
     if os.name=='nt':import peer_window;_another=peer_window.another()    # Windows: the app's own card
     if _another is None:_another=xbmcgui.Dialog().yesno(t('Streaming from peers'),t('None of the versions started.'),nolabel=t('Close'),yeslabel=t('Try another stream'))
     trace.mark('p2p','the person answered',home,another=bool(_another))
     if _another:
      note('p2p: the person chose Try another stream');return 'another'
    else:
     xbmcgui.Dialog().notification(t('No stream started'),t('Peers did not answer. Add a streaming service in Settings, or pick another version.'),xbmcgui.NOTIFICATION_WARNING,6000)
   except Exception as _e:__import__('quiet').note('no-stream card',_e)
  return False
 finally:
  card_goes()
  home.setProperty('KodiIOS.P2PActive','')
  home.setProperty('KodiIOS.P2PEnded','%.3f'%__import__('time').time())   # ui_probe.py closes a progress dialog that is still up a few seconds after this
  trace.mark('p2p','attempt over',home)
  if aside:      # taken out beside everything else: after the picture, or now when none came
   import p2p_race
   aside.later(p2p_race.AFTER_PICTURE if pictured else 0)


def dispatch(selected,auto=None,cancel=None):
 pf=broker();cancel=cancel_callback(cancel)
 if cancel():raise pf.Canceled('Source search canceled')
 if selected.get('p2p_auto'):return direct(selected,selected['request'],cancel)
 url=selected['url'];request=selected['request']
 if request['purpose']=='stream':
  if urllib.parse.urlsplit(url).scheme=='magnet' and direct_wanted():
   return direct(selected,request,cancel)
  import xbmc
  __import__('p2p_leave').first(xbmc)
  xbmc.Player().play(stream_url(url,request))
  return True
 if urllib.parse.urlsplit(url).scheme=='magnet':
  import elementum_cloud
  params={'uri':url}
  for field in ('season','episode'):
   if request.get(field) not in (None,''):params[field]=request[field]
  target='http://127.0.0.1:%d/download?'%__import__('elementum_engine').PORT+urllib.parse.urlencode(params)
  if elementum_cloud.route(target,quiet=auto is not None,request_id=(auto or {}).get('request_id'),gated=True):return True
  # Not consumed by debrid: the existing download follower owns the P2P gate and engine start.
  import elementum_download
  try:elementum_download.follow(target,route=lambda url:False,cancel=cancel)
  except elementum_download.Canceled:return True  # a declined prompt is handled, never another source
  except (OSError,RuntimeError):
   try:
    import xbmcgui
    __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Download'),t('Could not confirm the torrent download. Check Transfers before trying again.'))
   except Exception as _e:__import__('quiet').note('download confirm dialog',_e)
  return True
 return bool(pf.queue_download(selected['candidate'],url,request,auto=auto,cancel=cancel))


def deck_fallback(deck,exp,title,mode='download',auto=None,cancel=None,timeout=60):
 if not exp or exp.get('kind') not in ('movie','episode'):return None
 try:
  selected=_resolved(deck,exp,title,mode,auto,cancel,timeout)
  if selected is None:return None
  if selected.get('scan'):return True
  return True if dispatch(selected,auto,cancel) else None
 except broker().Canceled:
  return True
 except (ImportError,RuntimeError,OSError,ValueError,TimeoutError):return None


def expected_target(target):
 import source_match
 exp=source_match.expected('episode' if target.get('episode') is not None else 'season',
             [target.get('title') or ''],tmdb=str(target.get('tmdb') or ''),
             season=target.get('season'),episode=target.get('episode'))
 if not exp.get('titles'):exp=source_match.enrich(exp)
 return exp


def season_fallback(home,target,wanted,cancel=None,timeout=60):
 """No-dialog Elementum failures use the identical automatic picker/receipt path as successful searches."""
 ident=wanted['request_id'];key='KodiIOS.ProviderFallback.Done.'+ident
 if home.getProperty(key):return None
 import umbrella_picker,episode_watch
 deck=umbrella_picker.load();exp=expected_target(target)
 if not exp or exp.get('kind')!='episode':return None
 handled=deck_fallback(deck,exp,target.get('title') or '',auto=dict(wanted,_lane=wanted.get('_lane','')),cancel=cancel,timeout=timeout)
 if not handled:return None
 try:result=json.loads(home.getProperty(episode_watch.RESULT+wanted.get('_lane','')) or '{}')
 except ValueError:result={}
 return result if result.get('request_id')==ident else None


def download_follow(url,exp,follow,cancel=None,timeout=60):
 """Primary success remains untouched; a source-dialog fallback is not repeated after follow() returns."""
 import uuid,xbmcgui,elementum_download
 home=xbmcgui.Window(10000);ident=uuid.uuid4().hex;home.setProperty(MANUAL,ident)
 error=None;reached=None
 try:
  try:reached=follow(url)
  except elementum_download.Canceled:raise
  except (OSError,RuntimeError,ValueError,TimeoutError) as caught:error=caught
  if cancel and cancel():raise elementum_download.Canceled('Source search canceled')
  if home.getProperty('KodiIOS.ProviderFallback.Canceled.'+ident):
   raise elementum_download.Canceled('Source selection canceled')
  if home.getProperty('KodiIOS.ProviderFallback.Done.'+ident):return reached
  # A selected play/download redirect was already handled by the existing cloud route.
  if reached and urllib.parse.urlsplit(reached).path.rstrip('/') in ('/play','/download'):return reached
  if exp:
   import umbrella_picker
   try:deck=umbrella_picker.load()
   except (ImportError,OSError):deck=None      # the picker could not be loaded: the download goes on without the fallback instead of dying here
   handled=deck_fallback(deck,exp,(exp.get('titles') or [''])[0],cancel=cancel,timeout=timeout) if deck is not None else False
   if handled:return reached
  if error:raise error
  return reached
 finally:
  if home.getProperty(MANUAL)==ident:home.clearProperty(MANUAL)
  home.clearProperty('KodiIOS.ProviderFallback.Done.'+ident)
  home.clearProperty('KodiIOS.ProviderFallback.Canceled.'+ident)


def _from_peers(selected):
 """Windows: a picked torrent with no debrid service goes to the peers route (dispatch), never to the player as a link."""
 return os.name=='nt' and str(selected.get('url') or '').startswith('magnet:') and direct_wanted()


def umbrella_selection(meta,deck,exp):
 """A pre-window fallback returns an already-resolved URL via Umbrella's existing direct-play action."""
 try:
  selected=_resolved(deck,exp,(meta or {}).get('tvshowtitle') or (meta or {}).get('title') or '', 'stream')
  if selected and _from_peers(selected):
   dispatch(selected);return True,None
  return (True,stream_url(selected['url'],selected['request'])) if selected else (False,None)
 except broker().Canceled:return True,None
 except (ImportError,RuntimeError,OSError,ValueError,TimeoutError):return False,None


def umbrella_empty(owner,meta=None):
 """Called before Umbrella's no-results error, including its zero-premium-provider path."""
 if getattr(owner,'_kodi_provider_cancelled',False) or getattr(owner,'_kodi_provider_done',False) or getattr(owner,'url',None)=='close://':return False
 owner._kodi_provider_done=True
 data=dict(getattr(owner,'_kodi_provider_request',{}) or getattr(owner,'playback_request',{}) or {})
 raw=meta if meta is not None else getattr(owner,'meta',None)
 if isinstance(raw,str):
  try:raw=json.loads(raw)
  except ValueError:raw={}
 if isinstance(raw,dict):data.update({k:v for k,v in raw.items() if v is not None})
 import source_match,umbrella_picker
 exp=source_match.from_meta(data)
 if not exp:return False
 try:
  exp=source_match.enrich(exp);deck=umbrella_picker.load();umbrella_picker.share(data)
  selected=_resolved(deck,exp,data.get('tvshowtitle') or data.get('title') or '', 'stream',cancel=cancel_callback())
  if not selected:return False
  if _from_peers(selected):
   dispatch(selected,cancel=cancel_callback());return True
  # Use Umbrella's player metadata/resume plumbing, but never its provider-native Coco resolver.
  from resources.lib.modules import player
  player.Player().play_source(data.get('tvshowtitle') or data.get('title'),data.get('year'),data.get('season'),
      data.get('episode'),data.get('imdb'),data.get('tmdb'),data.get('tvdb'),stream_url(selected['url'],selected['request']),data)
  return True
 except broker().Canceled:
  owner._kodi_provider_cancelled=True
  return True
 except (ImportError,RuntimeError,OSError,ValueError,TimeoutError):return False


def install(path):
 """Conservatively add no-results/cancel hooks to an installed Umbrella Sources class; unknown versions stay intact."""
 from pathlib import Path
 path=Path(path)
 if not path.is_file():return False
 text=path.read_text(encoding='utf-8')
 if MARKER in text:return False
 try:tree=ast.parse(text)
 except SyntaxError:return False
 classes=[c for c in tree.body if isinstance(c,ast.ClassDef) and any(isinstance(n,ast.FunctionDef) and n.name=='errorForSources' for n in c.body)]
 if len(classes)!=1:return False
 methods={n.name:n for n in classes[0].body if isinstance(n,ast.FunctionDef)}
 if not {'play','errorForSources','sourceSelect','sourcesAutoPlay','getSources_dialog'}<=methods.keys():return False
 play=methods['play'];names={a.arg for a in play.args.args}
 if not {'title','year','imdb','tmdb','tvdb','season','episode','tvshowtitle','premiered','meta'}<=names:return False
 lines=text.splitlines(keepends=True);edits=[]
 def insert(node,body):
  line=lines[node.lineno-1];indent=line[:len(line)-len(line.lstrip())]
  edits.append((node.lineno-1,''.join(indent+t+'\n' for t in body),False))
 first=play.body[0]
 if isinstance(first,ast.Expr) and isinstance(first.value,ast.Constant) and isinstance(first.value.value,str):first=play.body[1]
 insert(first,["self._kodi_provider_cancelled = False","self._kodi_provider_done = False",
  "self._kodi_provider_request = dict(title=title, year=year, imdb=imdb, tmdb=tmdb, tvdb=tvdb, season=season, episode=episode, tvshowtitle=tvshowtitle, premiered=premiered)"])
 first=methods['errorForSources'].body[0]
 insert(first,["if _kodi_provider_fallback(self): return"])
 premium=[n for n in ast.walk(play) if isinstance(n,ast.If) and ast.unparse(n.test).replace(' ','')=='notself.prem_providers']
 for node in premium:insert(node.body[0],["if _kodi_provider_fallback(self): return"])
 for name in ('getSources_dialog','sourcesAutoPlay','sourcesFilter'):
  method=methods.get(name)
  if not method:continue
  for node in ast.walk(method):
   if not isinstance(node,ast.If):continue
   test=ast.unparse(node.test)
   if test in ('progressDialog.iscanceled()','cancelled'):
    if node.body[0].lineno==node.lineno:
     old=lines[node.lineno-1];indent=old[:len(old)-len(old.lstrip())];head,tail=old.split(':',1)
     edits.append((node.lineno-1,head+':\n'+indent+'\tself._kodi_provider_cancelled = True\n'+indent+'\t'+tail.strip()+'\n',True))
    else:insert(node.body[0],["self._kodi_provider_cancelled = True"])
 for at,addition,replace in sorted(edits,reverse=True):
  if replace:lines[at]=addition
  else:lines.insert(at,addition)
 helper='''\n\n# KODI-IOS-PROVIDER-FALLBACK\ndef _kodi_provider_fallback(owner):
 try:
  import sys, xbmcvfs
  lib=xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
  if lib not in sys.path:sys.path.insert(0,lib)
  import provider_fallback_hooks
  return provider_fallback_hooks.umbrella_empty(owner)
 except Exception:
  return False
'''
 new=''.join(lines)+helper
 try:compile(new,str(path),'exec')
 except SyntaxError:return False
 path.write_text(new,encoding='utf-8');return True
