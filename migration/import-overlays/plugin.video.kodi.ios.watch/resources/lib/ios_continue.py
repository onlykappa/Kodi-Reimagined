"""Continue Watching for the iPhone: what the owner started, movies and episodes together, newest first.

Playback on the phone goes through TMDb Helper and the "How would you like to watch?" chooser, so Kodi's
library usually never learns about it. The chooser records each title it plays here (record); the bootstrap
service updates the position while it plays and drops a title once it is finished (portrait.track_progress).
plugin://plugin.video.kodi.ios.watch/?action=continue&type=all|movie|episode lists them, merged with Kodi's own
in-progress library items (downloaded media), as a Kodi directory the skin shows as a row.
"""
try:from ios_words import t as _w
except ImportError:_w=lambda english:english   # loaded by itself (a test): English
import contextlib,json,os,threading,time
STORE='special://profile/addon_data/plugin.video.kodi.ios.watch/continue.json'
HELPER='plugin://plugin.video.themoviedb.helper/'
LIMIT=40
FINISHED=0.92
WAIT=10   # seconds a save waits for another one, then it is an error (OSError): the next one comes 10 s later

NO_LINK='KodiIOS.NoLink'   # Home: 'title@time', the title whose remembered link was just looked for in vain

def no_link(item_key,home=None,now=None):
 """The title has no remembered link: our own Play, which the same tap starts a second later, need not look again (0.18 s, laptop 2026-12-31)."""
 import time
 try:
  home=home or __import__('xbmcgui').Window(10000);home.setProperty(NO_LINK,'%s@%d'%(item_key,(now or time.time)()))
 except Exception:pass

def had_no_link(item_key,home=None,now=None,fresh=900):
 """Was that said of this very title for this tap? Believed once; the sheet may have stood open for a while."""
 import time
 try:
  home=home or __import__('xbmcgui').Window(10000);said,_,at=home.getProperty(NO_LINK).rpartition('@');home.clearProperty(NO_LINK)
  return bool(item_key) and said==item_key and 0<=(now or time.time)()-float(at)<fresh
 except Exception:return False

def key(entry):
 if entry.get('download_key'):return entry['download_key']
 return '%s:%s:%s:%s'%(entry['kind'],entry['tmdb_id'],number(entry.get('season')),number(entry.get('episode')))

def number(value):
 """A season's or an episode's number as the key has it: 0 (the specials) is a number, None is none."""
 return '' if value is None else str(value)

def _good(text):
 """What the file holds, or None when it is broken (an empty one is: nothing here ever saves one)."""
 try:data=json.loads(text or '')
 except Exception:return None   # not only ValueError: Kodi's Python 3.8 can raise a NameError for a cut text (json_errors.py), and the second copy was never read (laptop, 2026-12-31)
 return data if isinstance(data,dict) and isinstance(data.get('items',{}),dict) else None

def load(read):
 data=_good(read(STORE)) or {}
 data.setdefault('items',{});return data

def _file_lock():
 try:import file_lock
 except ImportError:   # the watch add-on's own Python: the shared files are the bootstrap add-on's
  import os,sys,xbmcvfs
  sys.path.append(os.path.join(xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap'),'resources','lib'))
  import file_lock
 return file_lock

class Files:
 """The one door to continue.json (files() hands out its read and write). Every page and the service are Pythons of their own in one process, so the lock is a file. A save is written
 beside the file and swapped; the last good one is kept beside it (.last) and read when the file is broken, so being killed in the middle of a save loses nothing."""
 def __init__(self,path):
  self.path=path;self.held=threading.local()

 @contextlib.contextmanager
 def alone(self):
  """Nobody else changes the file meanwhile. The same thread may come in again."""
  import os
  if getattr(self.held,'deep',0):
   yield;return
  os.makedirs(os.path.dirname(self.path),exist_ok=True)
  with _file_lock().mine(self.path+'.lock',WAIT):
   self.held.deep=1
   try:yield
   finally:self.held.deep=0

 def _text(self,path):
  for left in (4,3,2,1,0):
   try:
    with open(path,encoding='utf-8',errors='replace') as handle:return handle.read()
   except FileNotFoundError:return None
   except OSError:   # Windows, while another one swaps it. Before a change it must be known what is in it: an error then, never an empty one
    if left:time.sleep(.02)
    elif getattr(self.held,'deep',0):raise
  return None

 def read(self,location=STORE):
  text=self._text(self.path)
  if _good(text) is None:text=self._text(self.path+'.last')
  return text if _good(text) is not None else ''

 def write(self,location,text):
  import os
  with self.alone():
   swap=_file_lock().replace
   old=self._text(self.path)
   if old and _good(old) is None and _good(self._text(self.path+'.last')) is None:swap(self.path,self.path+'.broken')   # nothing good to go on from: kept to look at
   for name,sure in ((self.path,True),(self.path+'.last',False)):
    try:
     with open(name+'.new','w',encoding='utf-8') as handle:
      handle.write(text);handle.flush()
      if sure:os.fsync(handle.fileno())
     swap(name+'.new',name)
    except OSError:
     if sure:raise

def files(xbmcvfs):
 """(read, write) for every function here. Use these and no writer of your own: only they hold the lock."""
 door=Files(xbmcvfs.translatePath(STORE));return door.read,door.write

@contextlib.contextmanager
def changing(read,write):
 """`with changing(read,write) as data:` reads, lets you change and saves (only what changed) with nobody in between."""
 door=getattr(getattr(write,'__self__',None),'alone',None)
 with door() if door else contextlib.nullcontext():
  data=load(read);before=json.dumps(data,sort_keys=True)
  yield data
  if json.dumps(data,sort_keys=True)!=before:save(data,write)

def save(data,write):
 items=sorted(data['items'].items(),key=lambda kv:-kv[1].get('played',0))[:LIMIT]
 data['items']=dict(items);write(STORE,json.dumps(data,indent=1))

def player_key(player):
 """key() for the title TMDb Helper is about to play."""
 kind='movie' if getattr(player,'tmdb_type','')=='movie' else 'episode'
 entry={'kind':kind,'tmdb_id':str(getattr(player,'tmdb_id','') or '')}
 if kind=='episode':entry.update(season=number(getattr(player,'season','')),episode=number(getattr(player,'episode','')))
 return key(entry)

JUST=120   # seconds a title that has just stopped still speaks for the next episode (as next_episode.current_entry)

def saved_choice(read,item_key,now=time.time):
 """The player ('elementum', 'umbrella', 'local') and version picked last time for this title, or {}."""
 data=load(read);entry=data['items'].get(item_key)
 if entry is None:   # just finished: its player and version still serve the next episode
  last=data.get('just_stopped') or {};entry=last if item_key and last.get('key')==item_key and 0<=now()-float(last.get('at') or 0)<=JUST else {}
 return {k:entry[k] for k in ('player','version') if entry.get(k)}

def forget_choice(read,write,item_key):
 """Long press › Choose source: ask again next time (and remember the new pick)."""
 with changing(read,write) as data:
  entry=data['items'].get(item_key)
  if not entry:return False
  entry.pop('player',None);entry.pop('version',None);return True

def follow(read,write,item_key,now=time.time):
 """What plays now is this title (None: one that is not in the row)."""
 with changing(read,write) as data:
  data['current']=item_key;data['noted']=now()
  if item_key is None:del data['current']

def resume_of(read,item_key):
 """(position, total) saved for a title, or None when it has none: read before an open is stopped (continue_guard)."""
 entry=load(read)['items'].get(item_key)
 if not entry or not entry.get('position'):return None
 return (float(entry.get('position') or 0),float(entry.get('total') or 0))

def keep_resume(read,write,item_key,position,total):
 """Put a resume point back after something reset it, never lowering a later one: a stopped open must not turn 18 minutes into 0 (owner log, build 1065)."""
 with changing(read,write) as data:
  entry=data['items'].get(item_key)
  if not entry or float(entry.get('position') or 0)>=position:return False
  entry['position']=round(position)
  if total and not entry.get('total'):entry['total']=round(total)
  return True

def record(player,read,write,now=time.time,choice=None,preserve_player=False,where=''):
 """Called by the chooser when it hands a title to a player (choice: 'elementum', 'umbrella' or 'local'). The
 version picked last time is kept while the same player is used; the Choose a version page replaces it. `where`: the downloaded copy that plays (ios_remove finds its card by it)."""
 kind='movie' if getattr(player,'tmdb_type','')=='movie' else 'episode'
 details=player.details;info=getattr(details,'infolabels',{}) or {};art=getattr(details,'art',{}) or {}
 entry={'kind':kind,'tmdb_id':str(getattr(player,'tmdb_id','') or ''),'title':str(info.get('title') or ''),
        'tvshowtitle':str(info.get('tvshowtitle') or ''),'year':str(info.get('year') or ''),
        'art':{k:v for k,v in art.items() if k in ('poster','fanart','landscape','thumb','clearlogo','tvshow.poster','tvshow.fanart','tvshow.landscape','tvshow.clearlogo') and v}}
 if info.get('plot'):entry['plot']=str(info['plot'])[:2000]   # the Info card's description when Continue plays the title from its remembered link (no TMDb Helper then)
 if kind=='episode':entry.update(season=number(getattr(player,'season','')),episode=number(getattr(player,'episode','')))
 if where:entry['download_path']=str(where)
 if not entry['tmdb_id']:return None
 with changing(read,write) as data:_put(data,entry,choice,preserve_player,now)
 return key(entry)

def _put(data,entry,choice,preserve_player,now):
 old=data['items'].get(key(entry),{})
 entry.update(position=old.get('position',0),total=old.get('total',0),played=now())
 # A downloaded copy is a playback location, not a new provider choice. Keep Umbrella/Elementum for when that
 # copy is moved or removed; an explicit player selection still replaces the old choice/version.
 entry['player']=old.get('player') if preserve_player and old.get('player') in ('umbrella','elementum','own') else choice or old.get('player')
 if choice:entry['playback_source']=choice
 if old.get('version') and entry['player']==old.get('player'):entry['version']=old['version']
 if old.get('stream') and entry['player']==old.get('player'):entry['stream']=old['stream']
 if not entry.get('plot') and old.get('plot'):entry['plot']=old['plot']
 if not entry['art'] and old.get('art'):entry['art']=old['art']   # a play that could not fetch artwork keeps what an earlier one found
 if not entry['player']:del entry['player']
 data['items'][key(entry)]=entry;data['current']=key(entry);data['noted']=now()   # noted: when this title was named, for a film that never began (portrait.progress_tracker)

def record_downloaded_movie(params,path,position,total,read,write,now=time.time,art=None):
 """A downloaded movie is tracked even before cached artwork supplies a TMDb ID; never invent a provider ID."""
 import hashlib
 from ios_library import show_key
 with changing(read,write) as data:return _put_downloaded(data,params,path,position,total,now,art,show_key,hashlib)

def _put_downloaded(data,params,path,position,total,now,art,show_key,hashlib):
 title=params.get('title','');year=str(params.get('year') or '')
 candidates=[(k,e) for k,e in data['items'].items() if e.get('kind')=='movie' and show_key(e.get('title'))==show_key(title)
             and str(e.get('year') or '')==year]
 if candidates:item_key,old=max(candidates,key=lambda pair:pair[1].get('played',0))
 else:
  tmdb=str(params.get('tmdb_id') or '')
  old={'kind':'movie','tmdb_id':tmdb if tmdb.isdecimal() else ''}
  if not old['tmdb_id']:old['download_key']='downloaded:'+hashlib.sha256((show_key(title)+':'+year).encode()).hexdigest()[:24]
  item_key=key(old)
 entry=dict(old,title=title,year=year,download_path=path,position=position,total=total,played=now(),playback_source='local')
 if art:entry['art']={k:v for k,v in art.items() if k in ('poster','fanart','landscape','thumb','clearlogo') and v}
 data['items'][item_key]=entry;data['current']=item_key;data['noted']=now();return item_key

def update(read,write,position,total,now=time.time,stream=None,plot='',which=None,site=''):
 """Progress of the title the chooser last started (bootstrap service, while video plays). `stream` is the address the video is playing from when it is
 a remote link (never the phone's own proxy): kept for Umbrella titles so Continue can resume from it without asking Umbrella again (fast_stream).
 `site`: where a free film came from: some allow few requests, and their address does not say so (film_index.few_requests).
 `which`: the title it belongs to; without it the one noted last, which may already be the next one (portrait.progress_tracker)."""
 with changing(read,write) as data:
  entry=data['items'].get(which or data.get('current'))
  if not entry or total<=0:return None
  _moved(entry,position,total,now,stream,plot,site)
 return entry

def _moved(entry,position,total,now,stream,plot,site=''):
 entry.update(position=round(position),total=round(total),played=now())
 if plot and not entry.get('plot'):entry['plot']=str(plot)[:2000]
 if stream and entry.get('player') in ('umbrella','own') and str(stream).startswith(('http://','https://')) and not str(stream).startswith(('http://127.0.0.1','http://localhost')):
  if (entry.get('stream') or {}).get('url')!=stream:entry['stream']={'url':str(stream),'at':now()}   # when this link was first seen: it is the link's age that matters
  if site:entry['stream']['site']=str(site)

WATCHED_KEEP=2000

def watched_keys(entry):
 """What a finished title is known by in the Library: its Drive file id (item_id= in its play path) and its phone
 path. ISSUE-197: Free Up Space › Watched episodes had no watched set."""
 import urllib.parse
 out=[]
 for value in (entry.get('download_path'),entry.get('path'),entry.get('file')):
  value=str(value or '')
  if not value:continue
  query=urllib.parse.parse_qs(urllib.parse.urlsplit(value).query)
  for inner in query.get('path',[]):
   out+=[i for i in urllib.parse.parse_qs(urllib.parse.urlsplit(inner).query).get('item_id',[])]
  out+=query.get('item_id',[])
  if value.startswith('/'):out.append(value)
 return [k for k in dict.fromkeys(out) if k]

def stopped(read,write,now=time.time,which=None):
 """Playback ended: a finished title leaves the row and is remembered as watched (data['watched'], key -> time). `which` as in update: the next one, noted already, stays followed."""
 with changing(read,write) as data:return _ended(data,now,which)

def _ended(data,now,which=None):
 current=which or data.get('current');entry=data['items'].get(current)
 if data.get('current')==current:data.pop('current',None)
 if entry:data['just_stopped']=dict(entry,key=current,at=now())   # the next episode is looked up after this record left the row (next_episode.current_entry, saved_choice)
 if entry and entry.get('total') and entry['position']>=FINISHED*entry['total']:
  del data['items'][current]
  if entry.get('kind')=='episode':   # ISSUE-330: older unfinished episodes of this show stay off the row
   marks=data.setdefault('show_done',{})
   for i in show_ids(entry):marks[i]=now()
   if len(marks)>WATCHED_KEEP:data['show_done']=dict(sorted(marks.items(),key=lambda kv:-kv[1])[:WATCHED_KEEP])
  else:   # a finished film: an older place kept at Simkl does not bring it back (simkl_sync.ContinueStore.unknown)
   done=data.setdefault('done',{});done[current]=now()
   if len(done)>WATCHED_KEEP:data['done']=dict(sorted(done.items(),key=lambda kv:-kv[1])[:WATCHED_KEEP])
  watched=data.setdefault('watched',{})
  for k in watched_keys(entry):watched[k]=now()
  if len(watched)>WATCHED_KEEP:data['watched']=dict(sorted(watched.items(),key=lambda kv:-kv[1])[:WATCHED_KEEP])
 return entry

def watched_set(data):
 return set((data or {}).get('watched') or {})

# TMDb Helper hands unknown parameters on untouched; the watch menu (running inside its resolver) sees this one in
# sys.argv and plays the player and version picked last time instead of asking.
CONTINUE_FLAG='ios_continue=1'

def own_url(entry,season=None,episode=None):
 """Our own pipeline's link for a title (the watch plugin's own_play route; bootstrap resources/lib/own_play.py)."""
 from urllib.parse import urlencode
 query={'action':'own_play','type':'movie' if entry['kind']=='movie' else 'episode','tmdb':entry['tmdb_id'],'title':entry.get('tvshowtitle') or entry.get('title') or '','year':entry.get('year') or ''}
 if entry['kind']!='movie':query.update(season=season if season is not None else entry['season'],episode=episode if episode is not None else entry['episode'])
 return 'plugin://plugin.video.kodi.ios.watch/?'+urlencode(query)

def play_url(entry):
 if entry.get('download_key') and entry.get('download_path'):
  from ios_library import play_route
  from urllib.parse import parse_qsl,urlsplit,urlunsplit,urlencode
  route=play_route((entry['download_path'],entry['title'],entry.get('art',{}),
                   {'mediatype':entry['kind'],'year':entry.get('year',''),'resume':{'position':entry.get('position',0),'total':entry.get('total',0)}},False))
  parts=urlsplit(route);query=dict(parse_qsl(parts.query));query['ask']='0'
  return urlunsplit(parts._replace(query=urlencode(query)))
 if entry.get('player')=='own':return own_url(entry)
 if entry['kind']=='movie':return HELPER+'?info=play&tmdb_type=movie&tmdb_id='+entry['tmdb_id']+'&'+CONTINUE_FLAG
 return HELPER+'?info=play&tmdb_type=tv&tmdb_id=%s&season=%s&episode=%s&%s'%(entry['tmdb_id'],entry['season'],entry['episode'],CONTINUE_FLAG)

CHOOSE_FLAG='ios_choose=1'

def choose_url(entry):
 """The title's play link that always asks for the source (ios_watch_dialog.choosing)."""
 return play_url(entry).replace(CONTINUE_FLAG,CHOOSE_FLAG)

def entry_for(read,item_key):
 return load(read)['items'].get(item_key)

def choose_source_action(entry):
 from urllib.parse import quote
 return 'RunPlugin(plugin://plugin.video.kodi.ios.watch/?action=choose_source&key=%s)'%quote(key(entry),safe='')

HIDDEN_KEEP=400

def hide_key(entry):
 """What long press › Remove from Continue Watching remembers a title by: key() for the phone's own titles, the file
 for Kodi's library items (they have no TMDb id here)."""
 if entry.get('source')=='library' or not entry.get('tmdb_id') and not entry.get('download_key'):return 'file:'+str(entry.get('file') or '')
 return key(entry)

def hidden(data,entry):
 """Owner (2026-11-13): "remove from continue watching ... dont make it erase the progress ... if i watch it again it
 can show back up". A title is hidden while it has not been played since it was removed."""
 when=((data or {}).get('hidden') or {}).get(hide_key(entry))
 return when is not None and float(entry.get('played') or 0)<=float(when)

def hide(read,write,item_key,now=time.time):
 """Leave the row; the saved position, player and version stay (Resume still works from the title's own page)."""
 with changing(read,write) as data:
  marks=data.setdefault('hidden',{});marks[item_key]=now()
  if len(marks)>HIDDEN_KEEP:data['hidden']=dict(sorted(marks.items(),key=lambda kv:-kv[1])[:HIDDEN_KEEP])
 return True

LISTED='KodiIOS.ContinueListed'   # how many cards Home's own Continue Watching row was handed last: the Windows service lets the row in then (tab_rows.first_answer)
MISSING='KodiIOS.ContinueMissing'   # a PC: the cards of the last listing whose picture is not known here, for the Windows service (continue_art.py)
STAMP='KodiIOS.ContinueStamp'   # ISSUE-284: changed on every removal; part of every Continue Watching row's path


def clear_library_resume(item_key,rpc):
    """ISSUE-284: a library item's resume point in Kodi (file:<path> keys) is set back to 0, so Kodi's own in-progress lists
    leave it too. Returns True when one was cleared."""
    if not str(item_key).startswith('file:'):
        return False
    path=item_key[5:]
    if not path:
        return False
    flt={'field':'path','operator':'is','value':path}
    for kind,method,setter,ident in (('movies','VideoLibrary.GetMovies','VideoLibrary.SetMovieDetails','movieid'),
                                     ('episodes','VideoLibrary.GetEpisodes','VideoLibrary.SetEpisodeDetails','episodeid')):
        try:
            found=[i for i in (rpc(method,{'properties':['file']}).get(kind) or []) if i.get('file')==path]
        except Exception:
            found=[]
        for item in found:
            rpc(setter,{ident:item[ident],'resume':{'position':0,'total':0}})
            return True
    return False


def hide_action(entry):
 from urllib.parse import quote
 return 'RunPlugin(plugin://plugin.video.kodi.ios.watch/?action=continue_hide&key=%s)'%quote(hide_key(entry),safe='')

def show_ids(entry):
 """ISSUE-330: what an episode's show is known by: its TMDb id (the phone's own titles) and its name (Kodi's library
 items carry no TMDb id), so the same show matches whichever way it was played."""
 import re
 ids=[]
 if entry.get('tmdb_id'):ids.append('tmdb:%s'%entry['tmdb_id'])
 name=re.sub(r'[^0-9a-z]+','',str(entry.get('tvshowtitle') or '').casefold())
 if name:ids.append('name:'+name)
 return ids

def same_film(a,b):
 """By TMDb's number; by name and year where one of the two has none (a file, an old download)."""
 if a.get('tmdb_id') and b.get('tmdb_id'):return str(a['tmdb_id'])==str(b['tmdb_id'])
 name=lambda e:(''.join(c for c in str(e.get('title') or '').casefold() if c.isalnum()),str(e.get('year') or ''))
 return bool(name(a)[0]) and name(a)==name(b)

def entries(data,kind='all',library=()):
 """Started (position > 0) titles plus library in-progress items, newest first; removed ones left out until played again.
 ISSUE-330 (owner, build 486: "continue watching seems to go by per episode and it needs to go by per show and keep the
 most recent episode i watched"): one card per show, its most recently played episode; an episode played before the
 show's last finished one does not come back. A film is one card too, whether it was streamed, downloaded or stands in the Library: at its newest place (H09, 2026-12-30)."""
 rows=[dict(e,source='phone') for e in data['items'].values() if e.get('position',0)>0 and kind in ('all',e['kind'])]
 rows+=[e for e in library if kind in ('all',e['kind'])]
 rows=sorted([e for e in rows if e.get('kind')!='episode' or not hidden(data,e)],key=lambda e:-e.get('played',0))
 done=(data or {}).get('show_done') or {};seen=set();films=[];out=[]
 for e in rows:
  if e.get('kind')!='episode':
   if any(same_film(e,other) for other in films):continue
   films.append(e)
   if hidden(data,e):continue   # and its older twin stays away with it
  if e.get('kind')=='episode':
   ids=show_ids(e)
   if any(i in seen for i in ids):continue
   if any(float(e.get('played') or 0)<=float(done.get(i) or 0) for i in ids):continue
   seen.update(ids)
  out.append(e)
 return out

def library_items(rpc):
 """Kodi's own in-progress movies and episodes (downloaded media in the library)."""
 out=[];inprogress={'field':'inprogress','operator':'true','value':''}
 stamp=lambda text:time.mktime(time.strptime(text,'%Y-%m-%d %H:%M:%S')) if text else 0
 movies=rpc('VideoLibrary.GetMovies',{'filter':inprogress,'properties':['title','art','resume','lastplayed','file','year','uniqueid']}).get('movies',[])
 for m in movies:
  out.append({'kind':'movie','title':m['title'],'year':str(m.get('year') or ''),'art':m.get('art',{}),'position':m['resume']['position'],
              'total':m['resume']['total'],'played':stamp(m.get('lastplayed')),'file':m['file'],'source':'library','tmdb_id':str((m.get('uniqueid') or {}).get('tmdb') or '')})
 episodes=rpc('VideoLibrary.GetEpisodes',{'filter':inprogress,'properties':['title','showtitle','season','episode','art','resume','lastplayed','file']}).get('episodes',[])
 for ep in episodes:
  out.append({'kind':'episode','title':ep['title'],'tvshowtitle':ep['showtitle'],'season':str(ep['season']),'episode':str(ep['episode']),
              'art':ep.get('art',{}),'position':ep['resume']['position'],'total':ep['resume']['total'],'played':stamp(ep.get('lastplayed')),
              'file':ep['file'],'source':'library'})
 return out

def heal(entry,lookup):
 """Owner (build 252): Continue Watching cards recorded from Library playback had the file's name ("the maze
 runner", "phony") and no picture. A card missing art, or named in lower case, takes the Library's saved TMDb name and
 art (lookup(kind, title, year, tmdb_id) -> {'name', 'poster', 'fanart', ...}); nothing is fetched."""
 episode=entry.get('kind')=='episode'
 title=entry.get('tvshowtitle') if episode else entry.get('title')
 needs=not entry.get('art') or (title and title==title.lower())
 if not needs or not title:return entry
 found=lookup('tv' if episode else 'movie',title,'' if episode else entry.get('year',''),entry.get('tmdb_id','')) or {}
 if not found:return entry
 fixed=dict(entry)
 name=found.get('name') or ' '.join(w[:1].upper()+w[1:] for w in title.split(' '))
 if episode:fixed['tvshowtitle']=name
 else:fixed['title']=name
 if not entry.get('art'):
  pre='tvshow.' if episode else ''
  fixed['art']={pre+k:found[k] for k in ('poster','fanart','clearlogo') if found.get(k)}
 return fixed

def unfile(entry,parse):
 """A downloaded file's card named after the file ("Sintel.mp4", tests of 2026-12-28) gets the title and year that name holds; heal() then finds the picture by them."""
 import re
 field='tvshowtitle' if entry.get('kind')=='episode' and entry.get('tvshowtitle') else 'title'
 name=str(entry.get(field) or '')
 if not re.search(r'(?i)\.(mkv|mp4|m4v|avi|mov|webm|ts|m2ts|wmv)$',name):return entry
 found=parse(name)
 if not found.get('title'):return entry
 fixed=dict(entry);fixed[field]=found['title']
 if entry.get('kind')!='episode' and not entry.get('year') and found.get('year'):fixed['year']=found['year']
 return fixed

NET_FILLS=3   # artwork lookups over the network per listing; each is cached, so a card costs this once

def filler(xbmcvfs,fetch=None,missing=None,again=False):
 """heal() with the Library's saved art (drive-library-art.json), or a no-op when it cannot be read. A title with a TMDb id and no art (streamed through our own
 route, which has no Library entry) is looked up on TMDb, at most NET_FILLS per listing; the answer is cached, so the next listing is instant.
 missing (a list, a PC's listing): nothing is asked, and each card that would have been is put there. again: a name TMDb did not know before is asked once more."""
 try:
  import os,sys
  boot=xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
  if boot not in sys.path:sys.path.insert(0,boot)
  import drivelibrary as lib
  path=os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'),'drive-library-art.json')
  cache=lib.load_json(path,{})
 except Exception:return lambda entry:entry
 net={'left':NET_FILLS,'key':None};wanted=[]
 def online(kind,tmdb):
  """TMDb art by id when the cache has none; bounded and cached; {} when offline."""
  if tmdb and missing is not None:wanted.append(1);return {}
  if not tmdb or net['left']<=0:return {}
  try:
   if net['key'] is None:
    import source_match;net['key']=source_match.tmdb_key() or ''
   if not net['key']:return {}
   def get(url):
    import urllib.request
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KodiReimagined'}),timeout=3).read().decode('utf-8')
   net['left']-=1
   found=(lib.show_details if kind=='tv' else lib.movie_details)(tmdb,net['key'],cache,fetch or get) or {}
   if found:lib.save_json(path,cache)
   return found
  except Exception:return {}
 def by_name(kind,title,year):
  """A downloaded file with no TMDb id: looked up by its name as the Library does, cached, within the same few requests per listing."""
  if missing is not None:wanted.append(1);return {}
  if net['left']<=0:return {}
  try:
   if net['key'] is None:
    import source_match;net['key']=source_match.tmdb_key() or ''
   if not net['key']:return {}
   def get(url):
    import urllib.request
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KodiReimagined'}),timeout=3).read().decode('utf-8')
   net['left']-=1
   slot='%s:%s:%s'%(kind,title.lower(),year)
   if again and slot in cache and not cache[slot]:del cache[slot]
   found=lib.artwork(kind,title,year,net['key'],cache,fetch or get) or {}
   lib.save_json(path,cache)
   return found
  except Exception:return {}
 def lookup(kind,title,year,tmdb):
  found=dict(lib.artwork(kind,title,year,'',cache,None,cached_only=True) or {})
  if not found and kind=='movie':found=dict(lib.artwork(kind,title,'','',cache,None,cached_only=True) or {})
  if not found and not tmdb:found=dict(by_name(kind,title,year) or {})
  tmdb=found.get('tmdb_id') or tmdb
  cached=lib.show_details(tmdb,'',cache,None,cached_only=True) if kind=='tv' and tmdb else lib.movie_details(tmdb,'',cache,None,cached_only=True) if tmdb else {}
  found.update({k:v for k,v in (cached or online(kind,tmdb)).items() if v})
  return found
 if missing is None:return lambda entry:heal(unfile(entry,lib.parse),lookup)
 def known(entry):
  del wanted[:];fixed=heal(unfile(entry,lib.parse),lookup)
  if wanted:missing.append({k:entry.get(k) for k in ('kind','title','tvshowtitle','year','tmdb_id','art') if entry.get(k)})
  return fixed
 return known

SHOW_PAGE='plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=%s'

def under_name(entry):
 """'S1 E4 \u00b7 21m left', '1h 12m left'; without a known length the episode number or the year alone."""
 first='S%s E%s'%(entry.get('season') or 0,entry.get('episode') or 0) if entry.get('kind')=='episode' else ''
 try:left=int(-(-(float(entry.get('total') or 0)-float(entry.get('position') or 0))//60))
 except (TypeError,ValueError):left=0
 time=(_w('%dh %dm left')%divmod(left,60) if left>=60 else _w('%dm left')%left) if left>0 else ''
 return ' \u00b7 '.join(x for x in (first,time) if x) or str(entry.get('year') or '')

def directory(handle,kind):
 import xbmc,xbmcgui,xbmcplugin,xbmcvfs
 def rpc(method,params):
  try:return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}))).get('result',{})
  except ValueError:return {}
 data=load(files(xbmcvfs)[0])
 missing=[] if os.name=='nt' else None      # a PC: every card at once, the pictures it does not have come after them (continue_art.py). The phones ask here, as before
 fill=filler(xbmcvfs,missing=missing)
 warmed=shown=0
 for entry in entries(data,kind,library_items(rpc)):
  entry=fill(entry)
  if warmed<2 and entry.get('download_path'):   # the first two Continue Watching items start without a Drive wait (Drive copies only; Wi-Fi)
   try:
    import ios_library;ios_library.prefetch_copy(entry['download_path'],xbmcvfs);warmed+=1
   except Exception:pass
  episode=entry.get('kind')=='episode'
  # ISSUE-328 (rig: KeyError 'tvshowtitle' emptied the whole Continue Watching row): an entry missing a name still shows,
  # under whatever name it has, instead of stopping the row.
  entry.setdefault('title',entry.get('tvshowtitle') or '');entry.setdefault('tvshowtitle',entry['title'])
  if not entry['title']:continue
  li=xbmcgui.ListItem(label=entry['tvshowtitle'] if episode else entry['title'],offscreen=True)
  art=dict(entry.get('art',{}))
  for name in ('fanart','landscape','poster','clearlogo'):
   if episode and art.get('tvshow.'+name):art.setdefault(name,art['tvshow.'+name])
  li.setArt(art)
  tag=li.getVideoInfoTag();tag.setMediaType(entry['kind']);tag.setTitle(entry['title'])
  if episode:
   if str(entry.get('tmdb_id') or '').isdigit():li.setProperty('tvshow.tmdb_id',str(entry['tmdb_id']))   # the show's TMDb id: Details on this card opens the show page
   tag.setTvShowTitle(entry['tvshowtitle']);tag.setSeason(int(entry['season'] or 0));tag.setEpisode(int(entry['episode'] or 0))
  elif entry.get('year','').isdigit():tag.setYear(int(entry['year']))
  tag.setResumePoint(entry.get('position',0),entry.get('total',0))
  li.setProperty('subtitle','S%s, E%s'%(entry['season'],entry['episode']) if episode else entry.get('year',''))
  li.setProperty('KodiIOS.Left',under_name(entry))
  if entry.get('tmdb_id'):      # the name under the picture opens the show's or the film's own page (Windows Home)
   if episode:li.setProperty('KodiIOS.ShowPath',SHOW_PAGE%entry['tmdb_id'])
   else:tag.setUniqueIDs({'tmdb':str(entry['tmdb_id'])},'tmdb');li.setProperty('tmdb_id',str(entry['tmdb_id']));li.setProperty('tmdb_type','movie')
  li.setProperty('IsPlayable','true')
  # Long press: pick the player and version again (a tap reuses last time's).
  menu=[(_w('Choose source'),choose_source_action(entry))] if entry.get('source')=='phone' and entry.get('tmdb_id') else []
  li.addContextMenuItems(menu+[(_w('Remove from Continue Watching'),hide_action(entry))])
  xbmcplugin.addDirectoryItem(handle,entry.get('file') or play_url(entry),li,isFolder=False);shown+=1
 xbmcplugin.setContent(handle,'videos');xbmcplugin.setPluginCategory(handle,_w('Continue Watching'));xbmcplugin.endOfDirectory(handle)
 if kind=='all':
  xbmcgui.Window(10000).setProperty(LISTED,str(shown))
  if missing:xbmcgui.Window(10000).setProperty(MISSING,json.dumps(missing))
