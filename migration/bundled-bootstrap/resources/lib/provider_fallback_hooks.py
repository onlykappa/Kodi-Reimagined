"""Fallback behind existing source searches; keep the same picker/ranking and resolve by source origin.

Only verified movie/episode identities enter the broker. A user cancellation never starts another provider.
No provider-native result is given to Umbrella's Coco resolver or to an Elementum source-list index.
"""
import ast,json,os,sys,time,urllib.parse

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
  if mode=='stream' and not auto and direct_wanted():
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
  import debrid_pick
  return not debrid_pick.usable()      # no service signed in, or every signed-in one is unavailable
 except Exception:return False


def direct(selected,request,cancel=None):
 """Step 18: stream the chosen torrent from peers with the bundled Elementum engine. True when playing; False when declined, canceled or no peers."""
 import xbmcgui,elementum_download,backup_playback,p2p_rules,debrid_account,source_contract,flow_trace as trace
 home=xbmcgui.Window(10000);bar=[]
 trace.begin('p2p',home,candidates=len(selected.get('candidates') or [selected.get('candidate')]))
 def show(text,percent=0):
  """Kodi's own progress dialog, in the skin's style, with its Cancel button: "Streaming from peers" / "Waiting for peers · 80 s". Closed when done."""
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
    if dialog is None:dialog=xbmcgui.DialogProgress();dialog.create('Streaming from peers',text)
    bar.append(dialog);trace.mark('p2p','progress dialog created',home)
   bar[0].update(percent or 0,text)
  except Exception as _e:__import__('quiet').note('peer progress dialog',_e)
 said=[]
 def stop():
  outside=bool(cancel and cancel());button=bool(bar and bar[0].iscanceled())
  if (outside or button) and not said:said.append(1);trace.mark('p2p','stop requested',home,reason='outside cancel' if outside else 'the dialog Cancel button')
  return outside or button     # its Cancel button ends the wait and never moves on to another swarm
 import p2p_engine_rest,xbmc
 note=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)
 # Sir, 2026-12-23: "the app MUST check what others will see BEFORE any stream is ever sent". The torrent question (and the VPN check behind it) comes first: no engine wake, no tracker
 # scan, no DHT question until it has passed. A decline sends nothing at all. (Before this, the wake and the scans ran first and the question was asked inside stream_best.)
 try:
  trace.mark('p2p','gate first',home);elementum_download._torrent_gate(stream=True);trace.mark('p2p','gate passed first',home)
 except Exception as _g:
  if type(_g).__name__ in ('Canceled','Cancelled'):
   trace.mark('p2p','declined before anything was sent',home);note('p2p: declined at the question; nothing was sent');return False
  raise
 try:
  trace.mark('p2p','engine wake',home);p2p_engine_rest.wake(log=note);trace.mark('p2p','engine awake',home)       # a paused engine (after an earlier video) starts again; the first start is Elementum's own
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
  def noted(c):
   if state_dir:p2p_streams.note(state_dir,c.get('torrent_hash'))
  engine_down=[False]
  def gone(c):
   p2p_engine_rest.forget(c.get('torrent_hash'),log=note)
   if state_dir:p2p_streams.discard(state_dir,c.get('torrent_hash'))
   # Owner iPhone 7 log 18efd33f: the engine went silent right after one swarm was dropped and the next was added within 10 ms (its log stops, the plugin's request to it timed out after 30 s).
   # A short pause, then the engine has to answer before the next swarm is added; if it does not the attempt ends with a plain message instead of waiting on it.
   time.sleep(0.5)
   for _n in range(3):
    if p2p_engine_rest.call('resume',log=note):engine_down[0]=False;break
    engine_down[0]=True
   trace.mark('p2p','engine after drop',home,answers=not engine_down[0])
  card=None
  try:   # the fuller card (ISSUE-699): which version, why earlier ones were dropped, peers, the start buffer; Details; and Try another stream when none starts
   import peer_card,vpn_hint,cache_tune
   kicker=' '.join(x for x in (str(request.get('title') or ''),('(%s)'%request['year']) if request.get('year') else '') if x)
   card=peer_card.Card(home.setProperty,home.clearProperty,lambda:(xbmc.getInfoLabel('Control.GetLabel(1)'),xbmc.getInfoLabel('Control.GetLabel(9)')),
                       lambda:{'vpn':vpn_hint.current(cache_tune.local_address,cache_tune.interfaces)['state'],'network':cache_tune.link_kind()},kicker=kicker,
                       engine_read=__import__('engine_progress').Reader(lambda:[__import__('elementum_engine').log_path(),__import__('xbmcvfs').translatePath('special://logpath/kodi.log')]))
   home.setProperty(peer_card.OWNER,'1')   # the service's torrent_card.Watcher stands down while this is set
  except Exception as _e:__import__('quiet').note('peer card start',_e)
  home.setProperty('KodiIOS.P2PActive','%.3f'%time.time());home.setProperty('KodiIOS.P2PBeat','%.3f'%time.time())
  trace.mark('p2p','card ready',home,card=bool(card))
  _everyone=selected.get('candidates') or [selected['candidate']]
  try:    # a quick look at who is really in each swarm (UDP tracker scrape, about a second): the sources nobody was seen in go last and get a short wait (owner log 8b99f0e2)
   import swarm_scan
   _got=swarm_scan.scan(_everyone);_a,_d,_l=swarm_scan.apply(_everyone,_got)
   note('p2p scan: %d of %d swarms answered, %d with peers, %d with nobody seen%s'%(_a,len(_everyone),_l,_d,(' (best %s)'%str(max((c['live'] for c in _everyone if c.get('live')),default=(0,0)))) if _a else (' (trackers: %s)'%swarm_scan.report())))
   if _d and _l:   # somebody is alive on the trackers: the first try starts now and the DHT is asked meanwhile (the queue is ranked again before each try); about 3 s sooner (iPhone 7 log 9457e17e)
    def _dht_later():
     try:
      _looked,_back=swarm_scan.rescue(_everyone);note('p2p dht: %d tracker-dead swarms asked of the DHT, %d have people (while the first try ran)'%(_looked,_back))
     except Exception as _e2:__import__('quiet').note('p2p dht',_e2)
    __import__('threading').Thread(target=_dht_later,daemon=True).start()
   elif _d:
    _looked,_back=swarm_scan.rescue(_everyone);_d-=_back;_l+=_back
    note('p2p dht: %d tracker-dead swarms asked of the DHT, %d have people'%(_looked,_back))
   trace.mark('p2p','swarms scanned',home,answered=_a,alive=_l,dead=_d)
  except Exception as _e:__import__('quiet').note('p2p scan',_e)
  try:
   done=p2p_rules.stream_best(_everyone,request,backup_playback.Playback(backup_playback.KodiPlayer()),home,lambda:elementum_download._torrent_gate(stream=True),
                        health=debrid_account.shared_health(),cancel=stop,show=show,started=noted,dropped=gone,note=note,card=card,engine_ok=lambda:not engine_down[0],scan=__import__('swarm_scan'))
  except source_contract.Outcome as _o:
   trace.mark('p2p','stream_best raised',home,kind=getattr(_o,'kind','?'));raise
  except BaseException as _e:   # nothing else may end the attempt unseen (log 38a03872: the driver stopped after try 3 with no word)
   import traceback;trace.mark('p2p','stream_best crashed',home,error=type(_e).__name__,text=str(_e)[:100],where=' < '.join('%s:%d'%(f.name,f.lineno) for f in reversed(traceback.extract_tb(_e.__traceback__)[-4:])));raise
  trace.mark('p2p','stream_best returned',home,playing=bool(done))
  if card:card.close()
  home.clearProperty('IOSTorrent.Owner')
  chosen=done[0] if isinstance(done,tuple) and done and isinstance(done[0],dict) else None
  p2p_engine_rest.watch(xbmc,note,done=(lambda:gone(chosen)) if chosen else None)     # the picture closing pauses the engine again and removes the streamed torrent: a stream is not a download
  return True
 except source_contract.Outcome as outcome:
  trace.mark('p2p','engine rest',home);p2p_engine_rest.rest(log=note);trace.mark('p2p','engine rested',home)
  note('p2p: ended without playing (%s)'%getattr(outcome,'kind','?'))
  if getattr(outcome,'kind','')==source_contract.OFFLINE:
   # ISSUE-749 (owner log 79cee8fb, iPhone 7): after the app sat in the background the engine's own ports were dead ("Bad file descriptor", connection refused) and every try
   # said "no peers". The engine cannot be restarted inside the running app, so say what to do instead of "Peers did not answer".
   try:
    try:card.close()
    except Exception:pass
    show('')
    __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok('Streaming from peers','The download engine went to sleep while the app was in the background. Close the app completely and open it again, then try again.')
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
     if _another is None:_another=xbmcgui.Dialog().yesno('Streaming from peers','None of the versions started.',nolabel='Close',yeslabel='Try another stream')
     trace.mark('p2p','the person answered',home,another=bool(_another))
     if _another:
      note('p2p: the person chose Try another stream');return 'another'
    else:
     xbmcgui.Dialog().notification('No stream started','Peers did not answer. Add a streaming service in Settings, or pick another version.',xbmcgui.NOTIFICATION_WARNING,6000)
   except Exception as _e:__import__('quiet').note('no-stream card',_e)
  return False
 finally:
  show('')
  try:
   if card:card.close()
   home.clearProperty('IOSTorrent.Owner')
  except Exception as _e:__import__('quiet').note('peer card end',_e)
  home.setProperty('KodiIOS.P2PActive','')
  home.setProperty('KodiIOS.P2PEnded','%.3f'%__import__('time').time())   # ui_probe.py closes a progress dialog that is still up a few seconds after this
  trace.mark('p2p','attempt over',home)


def dispatch(selected,auto=None,cancel=None):
 pf=broker();cancel=cancel_callback(cancel)
 if cancel():raise pf.Canceled('Source search canceled')
 if selected.get('p2p_auto'):return direct(selected,selected['request'],cancel)
 url=selected['url'];request=selected['request']
 if request['purpose']=='stream':
  if urllib.parse.urlsplit(url).scheme=='magnet' and direct_wanted():
   return direct(selected,request,cancel)
  import xbmc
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
    __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok('Download','Could not confirm the torrent download. Check Transfers before trying again.')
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


def umbrella_selection(meta,deck,exp):
 """A pre-window fallback returns an already-resolved URL via Umbrella's existing direct-play action."""
 try:
  selected=_resolved(deck,exp,(meta or {}).get('tvshowtitle') or (meta or {}).get('title') or '', 'stream')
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
