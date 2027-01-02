"""Apple's AirPlay button over Kodi, from Kodi.app/Frameworks/KodiAirPlay.framework (migration/airplay-ios)."""
import json,os,re,threading,time
import diagnostics
# Full-screen video or music only: on Fuse's menus the top-right corner holds the clock and the gear.
PLAYING='Player.HasMedia + [Window.IsActive(fullscreenvideo) | Window.IsActive(visualisation)]'

def startup_budget(lib):
 """New frameworks own one absolute startup deadline; older installed frameworks keep their existing limit."""
 try:
  seconds=int(lib.kodi_airplay_startup_budget())
  if 60<=seconds<=180:return seconds+5  # let native failure diagnostics arrive before controller cancellation
 except (AttributeError,TypeError,ValueError):pass
 return 60

def library_path(xbmc_home):
 """special://xbmc lies inside Kodi.app; the framework sits in Kodi.app/Frameworks."""
 app=str(xbmc_home).rstrip('/')
 while app and not app.endswith('.app') and os.path.dirname(app)!=app:app=os.path.dirname(app)
 path=os.path.join(app,'Frameworks','KodiAirPlay.framework','KodiAirPlay')
 return path if app.endswith('.app') and os.path.isfile(path) else None

def load(path):
 import ctypes
 lib=ctypes.CDLL(path);lib.kodi_airplay_show.argtypes=[ctypes.c_int];lib.kodi_airplay_show.restype=None
 lib.kodi_airplay_open.argtypes=[];lib.kodi_airplay_open.restype=None
 if hasattr(lib,'kodi_airplay_play'):lib.kodi_airplay_play.argtypes=[ctypes.c_char_p,ctypes.c_char_p];lib.kodi_airplay_play.restype=None
 # r3: whether Apple's player could open the stream (0 idle/loading, 1 playing, -1 failed), closing it, and keeping
 # Kodi awake in the background (background.py).
 if hasattr(lib,'kodi_airplay_state'):lib.kodi_airplay_state.argtypes=[];lib.kodi_airplay_state.restype=ctypes.c_int
 if hasattr(lib,'kodi_airplay_close'):lib.kodi_airplay_close.argtypes=[];lib.kodi_airplay_close.restype=None
 # r5: MKV/AVI/WebM/TS converted on the phone for AirPlay; why it could not play, for the screen.
 if hasattr(lib,'kodi_airplay_message'):lib.kodi_airplay_message.argtypes=[ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_message.restype=ctypes.c_int
 # r6: what the AirPlay stream did (requests, CODECS, Apple's player events), for kodi.log.
 if hasattr(lib,'kodi_airplay_log'):lib.kodi_airplay_log.argtypes=[ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_log.restype=ctypes.c_int
 # r34: non-draining network evidence (the service and a script both read it), and the app's Settings link.
 if hasattr(lib,'kodi_airplay_health'):lib.kodi_airplay_health.argtypes=[ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_health.restype=ctypes.c_int
 if hasattr(lib,'kodi_airplay_network'):lib.kodi_airplay_network.argtypes=[ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_network.restype=ctypes.c_int
 if hasattr(lib,'kodi_airplay_settings'):lib.kodi_airplay_settings.argtypes=[];lib.kodi_airplay_settings.restype=None
 if hasattr(lib,'kodi_airplay_active'):lib.kodi_airplay_active.argtypes=[];lib.kodi_airplay_active.restype=ctypes.c_int
 # r10: the subtitles burned into the picture a TV gets converted (Kodi's current choice, set before playing).
 if hasattr(lib,'kodi_airplay_subtitles'):lib.kodi_airplay_subtitles.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_char_p];lib.kodi_airplay_subtitles.restype=None
 # r39: where Kodi was, so the TV starts there (set before playing).
 if hasattr(lib,'kodi_airplay_start_at'):lib.kodi_airplay_start_at.argtypes=[ctypes.c_double];lib.kodi_airplay_start_at.restype=None
 # r40: the phone's server for a TV's own player (Roku, Chromecast, DLNA); blocks while the source opens.
 if hasattr(lib,'kodi_airplay_serve'):lib.kodi_airplay_serve.argtypes=[ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_serve.restype=ctypes.c_int
 if hasattr(lib,'kodi_airplay_serve_segmented'):   # r41: a Roku's own player gets the movie remuxed in 6-s segments
  lib.kodi_airplay_serve_segmented.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_serve_segmented.restype=ctypes.c_int
 if hasattr(lib,'kodi_airplay_serve_copy'):
  lib.kodi_airplay_serve_copy.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int];lib.kodi_airplay_serve_copy.restype=ctypes.c_int
 if hasattr(lib,'kodi_background_keep'):lib.kodi_background_keep.argtypes=[ctypes.c_int];lib.kodi_background_keep.restype=None
 if hasattr(lib,'kodi_background_state'):lib.kodi_background_state.argtypes=[];lib.kodi_background_state.restype=ctypes.c_int
 return lib

def converts(lib):
 """r5 frameworks convert MKV, AVI, WebM and MPEG-TS for AirPlay on the phone."""
 return hasattr(lib,'kodi_airplay_message')

_libraries={}
_libraries_lock=threading.Lock()

def cached_load(path):
 """The service's polling callbacks share one loaded handle; a missing framework keeps the legacy fallback."""
 if not path:return None
 with _libraries_lock:
  if path not in _libraries:
   try:_libraries[path]=load(path)
   except OSError:_libraries[path]=None
  return _libraries[path]

def message(lib):
 """The framework's reason AirPlay could not play the last stream ('' when none or an older framework)."""
 if not converts(lib):return ''
 import ctypes
 buffer=ctypes.create_string_buffer(400)
 lib.kodi_airplay_message(buffer,400)
 return buffer.value.decode('utf-8','replace')

SUB_EXTENSIONS=('.srt','.ass','.ssa','.vtt','.sup','.idx')
# Where the app's own menu (first) and subtitle add-ons leave the file Kodi loads.
SUB_DIRS=('special://profile/addon_data/service.kodi.ios.bootstrap/subtitles','special://temp/a4ksubtitles','special://profile/addon_data/service.subtitles.a4ksubtitles/temp',
          'special://temp/subtitles','special://temp')
def recent_subtitle_files(translate,listdir,mtime,folders=SUB_DIRS):
 """[(path, mtime)] of subtitle files in SUB_DIRS (translate: xbmcvfs.translatePath)."""
 found=[]
 for folder in folders:
  try:
   root=translate(folder)
   entries=listdir(root)
   for entry in entries:
    # VobSub's IDX is the selectable index; its SUB data must remain beside it.
    stem,extension=os.path.splitext(entry)
    if extension.lower()=='.idx' and stem+('.SUB' if extension=='.IDX' else '.sub') not in entries:continue
    if os.path.splitext(entry)[1].lower() in SUB_EXTENSIONS:
     path=os.path.join(root,entry);found.append((path,mtime(path)))
  except Exception:continue
 return found

def files_beside(video,listdir,mtime):
 """[(path, mtime)] of subtitle files beside a film that lies on the phone; [] for a link."""
 folder=os.path.dirname(video or '')
 if not folder or '://' in video:return []
 return recent_subtitle_files(lambda _:folder,listdir,mtime,('beside',))

def send_subtitles(lib,xbmc,xbmcvfs,now=None):
 """r10: hands the subtitle Kodi shows to the framework before kodi_airplay_play: a track inside the film by its number there, a file as a copy the TV can
 read. Returns {'kind','sent','why'} (send_log's words), or None with an older framework. A picture track goes too: the framework draws it into the picture
 it converts for a TV's own AirPlay; an Apple TV gets the film as it is and shows none."""
 if not hasattr(lib,'kodi_airplay_subtitles'):return None
 import json,tv_subtitle
 def ask(method,**params):return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}))).get('result')
 props={};video='';delay=0.0
 try:
  players=[p['playerid'] for p in ask('Player.GetActivePlayers') or [] if p.get('type')=='video']
  if players:props=ask('Player.GetProperties',playerid=players[0],properties=['subtitleenabled','currentsubtitle','subtitles']) or {}
 except Exception:props={}
 choice=tv_subtitle.chosen(props)
 if choice['kind']=='download':
  try:video=xbmc.Player().getPlayingFile()
  except Exception:video=''
  try:delay=tv_subtitle.delay_of(xbmc.getInfoLabel('Player.SubtitleDelay'))
  except Exception:delay=0.0
 files=recent_subtitle_files(xbmcvfs.translatePath,os.listdir,os.path.getmtime)+files_beside(video,os.listdir,os.path.getmtime) if choice['kind']=='download' else []
 folder=xbmcvfs.translatePath('special://temp/tv')
 ordinal,path,why=tv_subtitle.hand_over(choice,files,video,folder,delay)
 if why=='no_file':   # Subtitles > More > Add from a file: it lies where the person put it
  try:
   import tracks,track_menu
   more=[(p,os.path.getmtime(p)) for p in track_menu.subtitle_files(tracks.file_roots(xbmc,xbmcvfs))]
   ordinal,path,why=tv_subtitle.hand_over(choice,more,video,folder,delay)
  except Exception:pass
 # Kodi can report names/ISO 639-2 while VobSub uses ISO 639-1. Let Kodi's complete language table normalize it.
 language=choice['language'] if ordinal!=-1 else ''
 try:
  aliases=[language] if len(language) in (2,3) else []
  for fmt in (xbmc.ISO_639_2,xbmc.ISO_639_1):
   normalized=xbmc.convertLanguage(language,fmt) if language else ''
   if normalized and normalized not in aliases:aliases.append(normalized)
  if aliases:language='|'.join(aliases)[:15]
 except (AttributeError,TypeError,ValueError):pass
 lib.kodi_airplay_subtitles(ordinal,path.encode('utf-8'),language.encode('utf-8'))
 return {'kind':choice['kind'],'sent':ordinal!=-1,'why':why}

def log_lines(lib,size=16384,rounds=8):
 """The framework's AirPlay log lines since the last call (r6; [] with an older framework). Each call drains them."""
 if not hasattr(lib,'kodi_airplay_log'):return []
 import ctypes
 lines=[]
 for _ in range(rounds):
  buffer=ctypes.create_string_buffer(size)
  if lib.kodi_airplay_log(buffer,size)<=0:break
  lines+=[line for line in buffer.value.decode('utf-8','replace').split('\n') if line]
 return lines

# Owner (build 185 log: "airplay stops out of nowhere"): the TV's first read of the movie took 12 s and the next ones
# 19 s while an AllDebrid copy went up to Drive, so Apple's player timed out. While AirPlay plays (this window property
# holds the time it was last seen working), the copies, the uploads and the conversion wait (build 193: they slow down instead).
BUSY='KodiIOS.AirPlay'   # build 193: work slows down while it is set (slowdown.py); it no longer waits
BUSY_FOR=90   # seconds after its last log line; Apple's player logs its requests and a heartbeat while it plays
LISTENING='KodiIOS.AirPlay.Listening'
TV_REQUEST='KodiIOS.AirPlay.TVRequest'
STARTED='KodiIOS.AirPlay.Started'

def network(lib,window,now=None):
 """r34 is authoritative; r33 falls back to shared log evidence, including when the service drained it."""
 now=time.time() if now is None else now
 try:started=float(window.getProperty(STARTED))
 except (TypeError,ValueError):started=0
 if hasattr(lib,'kodi_airplay_network'):
  import ctypes
  buffer=ctypes.create_string_buffer(1024)
  lib.kodi_airplay_network(buffer,len(buffer))
  try:
   net=json.loads(buffer.value.decode('utf-8'))
   if not isinstance(net,dict):return None
   if net.get('expected') and started:net['start_age_s']=max(net.get('start_age_s',-1),now-started)
   return net
  except (ValueError,UnicodeError):return None
 try:begun=float(window.getProperty(LISTENING))
 except (TypeError,ValueError):begun=0
 return {'expected':bool(begun or started),'start_age_s':now-started if started else -1,'listen_age_s':now-begun if begun else -1,
         'tv_requests':int(bool(window.getProperty(TV_REQUEST))),'legacy':True}

def log_text(line):
 """Keep only the streaming server's authority and public route; never a token or source URL."""
 def stream(match):
  from urllib.parse import urlsplit
  try:
   p=urlsplit(match.group(0));route=p.path.rsplit('/',1)[-1]
   if route in ('prepared.mp4','prepared.m3u8','prepared-media.m3u8','master.m3u8') and p.port:
    return '%s:%d/[token]/%s'%(p.hostname,p.port,route)
  except ValueError:pass
  return '[URL redacted]'
 return diagnostics.redact(re.sub(r'https?://[^\s\"\']+',stream,str(line)))
# The film goes to a TV: Kodi's own paused player stops reading ahead from the same server (Kodi r47, migration/ios-portrait/read_hold.py; Sir's log 13cfa992, 2027-01-01). It is asked
# for again and again and ends by itself HOLD_FOR seconds after the last time, so a script that is gone holds nothing. iPhone and iPad only: no other Kodi has the command.
HOLD_FOR=20;HOLD_AGAIN=5;_HELD=[None]
def hold(clock=time.monotonic):
 try:
  import xbmc
  if _HELD[0] is not None and 0<=clock()-_HELD[0]<HOLD_AGAIN:return
  if not xbmc.getCondVisibility('System.Platform.IOS + Player.Paused'):return   # a person who plays on the phone as well reads as always
  xbmc.executebuiltin('ReimaginedReadHold(%d)'%HOLD_FOR);_HELD[0]=clock()
 except Exception:pass
def hold_over():
 _HELD[0]=None
 try:
  import xbmc
  if xbmc.getCondVisibility('System.Platform.IOS'):xbmc.executebuiltin('ReimaginedReadHold(0)')
 except Exception:pass
def on_the_tv(lib):
 """Apple's player has a film for the TV, also while it still opens."""
 try:return bool(lib.kodi_airplay_active())
 except Exception:return False
ENDED=('player: closed','player: stopped')
def cast_ended():
 hold_over()
 try:
  import cast_cache;cast_cache.SEEK.disarm()   # a TV seek no longer starts the fill (the cast is over)
 except Exception:pass
 try:
  import remote_media;remote_media.cast_over()
 except Exception:pass
 try:
  import xbmcgui;xbmcgui.Window(10000).setProperty(PLAY_ARGS,'')   # nothing to start again once the cast is over
 except Exception:pass
PLAY_ARGS='KodiIOS.AirPlayPlayArgs'   # what kodi_airplay_play was given (in memory only, never logged: the source can hold a private address)
def remember_play(window,source,title):
 import json,time
 window.setProperty(LAST_AT,'')
 window.setProperty(PLAY_ARGS,json.dumps({'source':source,'title':title or '','press':'%.3f'%time.time()}))
LAST_AT='KodiIOS.AirPlayLastAt'   # where the TV was, kept while it plays: a player that failed closes "at 0.0 s" (owner log 734b1dea) and Kodi's paused film then stayed where the send had begun
def note_place(window,player):
 try:
  if player.get('active') and player.get('external') and float(player.get('position') or 0)>=5:window.setProperty(LAST_AT,'%.1f'%float(player['position']))
 except (TypeError,ValueError):pass
def let_go(lib,window):
 """The TV is not getting going and the person has been told: Apple's player closed and the phone's server stopped, so the TV does not keep loading (Sir, 2026-12-28: it did for 45 s,
 until the next press). Kodi's paused film moves to where the TV was (the "closed at" line, activity)."""
 try:lib.kodi_airplay_close()
 except Exception:pass
 clear_busy(window);clear_serve(window);settle(window)
def press(window):
 """Which press of Play on TV is running (airplay_recover.py counts its tries per press); None when nothing is."""
 import json
 try:return json.loads(window.getProperty(PLAY_ARGS) or '{}').get('press')
 except ValueError:return None
def restart(lib,window,position,now=None,log=lambda text:None):
 """Starts the same stream again on the TV from `position` (a stalled cast, airplay_recover.py): Apple's player closed, the start moved to where the TV was, the stream
 played again. False when there is nothing to play again. The route the owner chose stays; the native side opens its list again only if no device is chosen."""
 import json,time
 try:args=json.loads(window.getProperty(PLAY_ARGS) or '{}')
 except ValueError:args={}
 if not args.get('source') or not hasattr(lib,'kodi_airplay_play'):return False
 mark_busy(window,time.time() if now is None else now)   # busy, not 'starting': the Drive read-ahead hold of a start is not wanted here
 try:
  lib.kodi_airplay_close()
  if hasattr(lib,'kodi_airplay_start_at'):lib.kodi_airplay_start_at(float(position))
  lib.kodi_airplay_play(args['source'].encode('utf-8'),args.get('title','').encode('utf-8'))
 except Exception as error:
  log('airplay recover: restart failed (%s)'%type(error).__name__);return False
 return True
def settle(window):
 """A cast that has ended or been given up (the TV never played, a restart failed): nothing about it may still read as going on. Owner log 2026-12-20 (build 1371): after a failed restart the
 timeline printed "stage opening, native canceled" for another minute, because the restart's busy mark lasts 90 s and the stage was never cleared."""
 hold_over()
 for name in (BUSY,STARTING,'KodiIOS.AirPlay.Stage','KodiIOS.AirPlay.Card','KodiIOS.AirPlay.Pressed','KodiIOS.TV.Starting'):
  try:window.clearProperty(name)
  except Exception:pass
def mark_busy(window,now):window.setProperty(BUSY,'%.0f'%now)
def clear_busy(window):window.setProperty(BUSY,'')
# Roadmap 1G.3: Play on TV has paused Kodi and is starting. Kodi's file cache keeps reading ahead of a paused video
# (up to its memory size, at up to ten times the bitrate), which competes with the converter for the same source.
# The app's Drive proxy holds Kodi's own requests while this mark is fresh. A mark older than STARTING_FOR is ignored.
STARTING='KodiIOS.AirPlay.Starting';STARTING_FOR=60
def mark_starting(window,now):window.setProperty(STARTING,'%.0f'%now)
def clear_starting(window):window.setProperty(STARTING,'')
def starting(window,now=None):
 now=time.time() if now is None else now
 try:return 0<=now-float(window.getProperty(STARTING) or 0)<STARTING_FOR
 except (TypeError,ValueError):return False
SERVE='KodiIOS.TvServe'   # build 211: set when Play on TV hands a Roku, Chromecast or DLNA TV the phone's link
def mark_serve(window,now):window.setProperty(SERVE,'%.0f'%now)
def clear_serve(window):window.setProperty(SERVE,'')
def serve_busy(window,now):
 try:return now-float(window.getProperty(SERVE) or 0)<BUSY_FOR
 except (TypeError,ValueError):return False
def busy(window,now):
 try:return now-float(window.getProperty(BUSY) or 0)<BUSY_FOR
 except (TypeError,ValueError):return False

def playback_active(lib,window=None,now=None):
 """Native ownership survives lock/background and does not depend on log-flush timing or download preferences."""
 # Build 211 (log 1430bbc1, Roku via Media Assistant): a TV fed by the phone's server (Roku, Chromecast, DLNA) is
 # not Apple's player, so kodi_airplay_active() was 0 and the background ran at full speed beside it ("slowdown: full
 # speed" at 16:55:46; the TV's first 3.7 KB took 7.8 s). The server's own request lines keep the busy mark (relay).
 now=time.time() if now is None else now
 serving=serve_busy(window,now) if window is not None else False
 if hasattr(lib,'kodi_airplay_active'):return bool(lib.kodi_airplay_active()) or serving
 return (busy(window,now) if window is not None else False) or serving
# Build 193 (build-192 log, 13:10-13:30): the converter writes its own 'prepare: …' lines to the same log; they counted as
# AirPlay playing and held every worker for 90 s ("Paused while a video plays" with nothing playing). Only the AirPlay
# server's and Apple's player's lines count now.
CONVERTER=('prepare:',)
def airplay_lines(lines):return [l for l in lines or () if not str(l).lstrip().startswith(CONVERTER)]
def activity(lines,window,now):
 """relay's keep: a line from Apple's player or the AirPlay server keeps AirPlay marked busy; closed / stopped ends
 it. A slow read of the movie by the TV slows the background work further (slowdown.note_served)."""
 lines=airplay_lines(lines)
 if not lines:return
 if any(l.startswith('start result 3:') for l in lines):  # r33 found an HLS source; no phone server is needed
  window.clearProperty(STARTED);window.clearProperty(LISTENING)
 if any(l.startswith(('prepared:','master:','server: listening')) for l in lines) and not window.getProperty(LISTENING):
  window.setProperty(LISTENING,str(now))
 if any(l.startswith('client:') and any(t in l.lower() for t in ('mfi_airplay_device','apple tv','appletv')) for l in lines):
  window.setProperty(TV_REQUEST,str(now))
 try:
  import slowdown;slowdown.note_served(lines,now)
 except Exception:pass
 try:
  import cast_cache;cast_cache.DIAG.feed(lines);cast_cache.SEEK.feed(lines)   # the 30 s line of the cast diagnostics (no URL, id or token); a TV seek starts the fill there
 except Exception:pass
 if any(end in line for line in lines for end in ENDED) and not any('start:' in line for line in lines):clear_busy(window);clear_serve(window);window.setProperty('KodiIOS.CastCushion','');cast_ended()
 else:
  mark_busy(window,now)
  # A TV fed by the phone's server keeps its mark while it asks for the video (its GET lines).
  if serve_busy(window,now) and any(l.startswith(('GET ','HEAD ')) for l in lines):mark_serve(window,now)
 at=closed_at(lines)
 if at is not None:
  if at<5:
   try:at=float(window.getProperty(LAST_AT) or at)
   except (TypeError,ValueError):pass
  window.setProperty(LAST_AT,'');return_to_original(at,window)

RETURN_FILE='KodiIOS.AirPlayReturnFile'
def _file_fingerprint(player):
 import hashlib
 try:
  path=player.getPlayingFile()
  return hashlib.sha256(path.encode('utf-8')).hexdigest() if path else ''
 except Exception:return ''

def remember_kodi(window,player):
 """Remember only a digest, so a late native close cannot seek a different Kodi video."""
 value=_file_fingerprint(player)
 window.setProperty(RETURN_FILE,value)

def return_to_original(at,window,player=None,log=None):
 expected=window.getProperty(RETURN_FILE)
 if not expected:return False
 window.clearProperty(RETURN_FILE)
 try:
  if player is None:
   import xbmc
   player=xbmc.Player()
  if _file_fingerprint(player)!=expected:return False
  return back_to_kodi(at,player,log)
 except Exception:return False

def closed_at(lines):
 """r39: the position Apple's player had when it closed ("player: closed at 246.9 s"), or None."""
 found=None
 for line in lines or ():
  m=re.search(r'player: closed at ([\d.]+) s',line)
  if m:found=float(m.group(1))
 return found

def back_to_kodi(at,player=None,log=None):
 """r39 (owner, build 202: "if i stop airplay it restarts the movie"): Kodi's paused video moves to where the TV
 was. Nothing under 5 s (a start that never played) and nothing when Kodi has no video open."""
 if at<5:return False
 try:
  if player is None or log is None:
   import xbmc
   player=player or xbmc.Player();log=log or (lambda m:xbmc.log(m,xbmc.LOGINFO))
  if not player.isPlayingVideo():return False
  player.seekTime(at)
  log('Kodi iOS Play on TV: Kodi continues at %.1f s, where the TV was'%at)
  return True
 except Exception:return False

SLOW_SOURCE='KodiIOS.AirPlaySlowSource'
SLOW_TEXT='This stream reaches the phone slower than the movie plays. Give it time, or play a Google Drive copy or a smaller version on the TV.'
def slow_source(lines,window,now,io_limit_ms=12000):
 """E18 (ISSUE-186, owner: "took a long time to load then audio was all messed up"): True once per AirPlay session when
 the source is too slow for the movie: KodiAirPlay r52's "slow source, not the codec", or two video segments whose
 source reads took longer than io_limit_ms (a segment is about 6 s of film). The count lives on Window(home)."""
 import re
 seen=0
 for line in lines or ():
  text=str(line)
  if 'slow source, not the codec' in text:seen+=2
  m=re.search(r'copy: video segment \d+ in \d+ ms, source I/O (\d+) ms',text)
  if m and int(m.group(1))>io_limit_ms:seen+=1
 if not seen:return False
 try:
  state=json.loads(window.getProperty(SLOW_SOURCE) or '{}')
 except ValueError:state={}
 if now-float(state.get('at') or 0)>3600:state={'at':now,'count':0,'told':False}   # a new session after an hour
 state['count']=int(state.get('count') or 0)+seen
 tell=state['count']>=2 and not state.get('told')
 if tell:state['told']=True
 window.setProperty(SLOW_SOURCE,json.dumps(state))
 return tell

def relay(lib,write,wait,every=5,keep=None):
 """Writes the framework's AirPlay log into kodi.log every few seconds until wait(seconds) reports Kodi is closing.
 keep(lines): also hands them on (library_tools.note_airplay keeps the last Play on TV for the AirPlay check)."""
 if not hasattr(lib,'kodi_airplay_log'):return
 while True:
  lines=[log_text(line) for line in log_lines(lib)]
  for line in lines:write('Kodi iOS AirPlay: '+line)
  if lines and keep:
   try:keep(lines)
   except Exception:pass
  if on_the_tv(lib):hold()
  if wait(every):break

def watch(lib,playing,wait):
 """Shows the button while playing() is true, until wait(seconds) reports Kodi is closing."""
 shown=None
 while True:
  now=bool(playing())
  if now!=shown:lib.kodi_airplay_show(int(now));shown=now
  if wait(0.5):break
 if shown:lib.kodi_airplay_show(0)


def health(lib):
 """Safe native player snapshot; absent on older frameworks."""
 if lib is None or not hasattr(lib,'kodi_airplay_health'):return {}
 import ctypes
 buffer=ctypes.create_string_buffer(4096);lib.kodi_airplay_health(buffer,len(buffer))
 try:return json.loads(buffer.value.decode('utf-8'))
 except (ValueError,UnicodeError):return {}
