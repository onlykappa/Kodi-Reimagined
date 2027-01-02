"""Library › Movies / TV Shows: the videos in Google Drive › Kodi Downloads (where kept Elementum downloads are
uploaded, driveupload.py) together with Kodi's own library.

The owner keeps downloads in the cloud, not on the phone, and wants them in Library rather than behind the gear
menu's Google Drive browser (2026-11-02). The watch add-on lists them (plugin://plugin.video.kodi.ios.watch/
?action=library&type=movie|tv); playing one goes through the Google Drive add-on, which streams from Drive.

Names come from Elementum's release folders, so titles, years and SxxEyy are read from them; posters and
backgrounds are looked up on TMDb once per title (TMDb Helper's API key, read from its add-on at run time) and kept.
"""
try:  # the page add-on loads this file without the shared lib on its path
 from file_lock import replace as atomic_replace
except ImportError:
 from os import replace as atomic_replace
import json,os,re,tempfile,time,urllib.parse
API='https://www.googleapis.com/drive/v3/files'
FOLDER='application/vnd.google-apps.folder'
VIDEO=('.mkv','.mp4','.m4v','.avi','.mov','.webm','.ts','.m2ts','.mts','.wmv','.mpg','.mpeg')
TOP='Kodi Downloads'
SECTION={'movie':'Movies','tv':'TV Shows'}
TMDB='https://api.themoviedb.org/3'
IMAGE='https://image.tmdb.org/t/p/'
LISTING_TTL=300
# Words that end a title in a release name (quality, source, codec, language...).
STOP=re.compile(r'\b(2160p|1080p|720p|576p|480p|4k|uhd|hdr\d*|dv|dovi|web[ .-]?dl|webrip|web|blu[ .-]?ray|bdrip|brrip|bdremux|remux|'
                r'hdtv|dvdrip|dvd|x26[45]|h[ .]?26[45]|hevc|avc|aac\d?|ac3|eac3|dts|ddp?\d|atmos|truehd|10bit|proper|repack|'
                r'extended|unrated|imax|multi|dual|complete|season|s\d{1,2}(?:e\d{1,3})?)\b',re.I)

def _escape(text):return str(text).replace('\\','\\\\').replace("'","\\'")

def children(drive,folder_id):
 """Everything directly in a Drive folder: [{id, name, mimeType, size}]."""
 out=[];token=None
 while True:
  query={'q':"'%s' in parents and trashed=false"%_escape(folder_id),'fields':'nextPageToken,files(id,name,mimeType,size,md5Checksum)',
         'pageSize':'1000','spaces':'drive'}
  if token:query['pageToken']=token
  status,_,body=drive.call('GET',API+'?'+urllib.parse.urlencode(query))
  if status!=200:raise RuntimeError('Drive listing: HTTP %s'%status)
  data=json.loads(body);out+=data.get('files',[]);token=data.get('nextPageToken')
  if not token:return out

def find_folders(drive,parts,strict=False):
 """All matching branches. Drive permits duplicate names, including folders made by older upload retries."""
 parents=['root']
 for name in parts:
  found=[]
  for parent in parents:
   token=None
   while True:
    query={'q':"name='%s' and mimeType='%s' and '%s' in parents and trashed=false"%(_escape(name),FOLDER,parent),
           'fields':'nextPageToken,files(id)','pageSize':'1000','spaces':'drive'}
    if token:query['pageToken']=token
    status,_,body=drive.call('GET',API+'?'+urllib.parse.urlencode(query))
    if status!=200:
     if strict:raise RuntimeError('Drive download check: HTTP %s'%status)
     return []
    data=json.loads(body);found.extend(item['id'] for item in data.get('files',[]));token=data.get('nextPageToken')
    if not token:break
  parents=list(dict.fromkeys(found))
  if not parents:break
 return parents

def find_folder(drive,parts,strict=False):
 """First matching folder, or None, for older callers. Library discovery uses all matching branches."""
 found=find_folders(drive,parts,strict)
 return found[0] if found else None

# An AI Upscale copy beside its original ('Name [AI 4K UHD].mp4', upscale_queue.copy_name) is never a video of its own:
# the Library, the scans and the preparation queue skip it; playback picks it for the original (upscale_queue.choose).
AI_COPY=re.compile(r' \[AI (?:720p|1080p|1440p|4K UHD)\]\.mp4$')
def is_video(name):return os.path.splitext(str(name))[1].lower() in VIDEO and not AI_COPY.search(str(name))

def videos(drive,folder_id,depth=3):
 """Video files in a folder and its subfolders (Elementum keeps each release in its own folder)."""
 out=[]
 for item in children(drive,folder_id):
  if item.get('mimeType')==FOLDER:
   if depth>0:out+=videos(drive,item['id'],depth-1)
  elif is_video(item.get('name')) and not str(item.get('name')).lower().startswith('sample'):out.append(item)
 return out

def parse(name):
 """Title, year, season and episode from a release or file name."""
 base=os.path.splitext(str(name))[0] if is_video(name) else str(name)
 text=re.sub(r'[._]+',' ',base)
 text=re.sub(r'\[[^\]]*\]','',text).strip()
 # PC 2026-12-19 (a P2P download's row read "www UIndex org - The Office US · S2 E1"): a leading site tag is not the title
 text=re.sub(r'^(?:www\s+)?[a-z0-9-]+\s+(?:com|org|net|to|io|me|cc|tv|ws|se|mx|nz|co|is|info|xyz|lol)\s*[-–]+\s*','',text,flags=re.I).strip() or text
 text=re.sub(r'^[\s\-–]+','',text) or text      # '[ www.site.com ] - Movie' leaves the dash behind
 found={'title':'','year':'','season':'','episode':''}
 m=re.search(r'\bS(\d{1,2})[ .-]?E(\d{1,3})\b',text,re.I) or re.search(r'\b(\d{1,2})x(\d{2,3})\b',text)
 if m:found.update(season=str(int(m.group(1))),episode=str(int(m.group(2))))
 y=None
 for match in re.finditer(r'\(?\b(19[2-9]\d|20[0-4]\d)\b\)?',text):
  if match.start()>0:y=match;break
 if y:found['year']=y.group(1)
 cut=len(text)
 for mark in (y,m,STOP.search(text)):
  if mark and mark.start()>0:cut=min(cut,mark.start())
 title=re.sub(r'[\s\-–(]+$','',text[:cut]).strip()
 found['title']=re.sub(r'\s{2,}',' ',title) or text.strip()
 return found

def show_key(title):
 """Same show or movie name ignoring case, punctuation and year: 'Lanterns' and 'Lanterns (2026)' match
 (the Library's merge rule, ios_library.show_key, applied to a parsed title)."""
 return re.sub(r'[^0-9a-z]+','',str(parse(title)['title'] if title else '').casefold())

def media_key(name,folder=''):
 """('episode', show, season, episode) or ('movie', title, year) for duplicate checks, or None if unknown.
 Bare episode names (S01E02.mkv) take the show from their folder."""
 info=parse(name)
 if info['season'] and info['episode']:
  title=info['title']
  if not title or title.casefold() in ('episode','season') or re.match(r'^(?:s\d+[ ._-]*e\d+|\d+x\d+)',title,re.I):
   title='' if re.match(r'(?i)^(?:season|s)[ ._-]*\d+\b',str(folder)) else folder   # "Season 1" names no show
  key=show_key(title)
  return ('episode',key,int(info['season']),int(info['episode'])) if key else None
 key=re.sub(r'[^0-9a-z]+','',info['title'].casefold())
 return ('movie',key,info['year']) if key else None

QUALITY=re.compile(r'(?i)\b(?:(2160|1440|1080|720|576|480)p|(4k|uhd))\b')
def quality(name):
 """Vertical resolution named in a release (4K/UHD = 2160), 0 when it does not say."""
 m=QUALITY.search(str(name))
 return 0 if not m else (2160 if m.group(2) else int(m.group(1)))

def show_folder(drive,parts):
 """Upload folder for an episode: the existing Drive › Kodi Downloads › TV Shows folder of the same show if there is
 one ('Lanterns (2026)' goes into 'Lanterns'), so one show never gets two folders. Other paths are unchanged."""
 parts=list(parts)
 if len(parts)!=3 or parts[1]!='TV Shows':return parts
 want=show_key(parts[2])
 try:
  for parent in find_folders(drive,parts[:2]):
   names=[item.get('name','') for item in children(drive,parent) if item.get('mimeType')==FOLDER]
   if parts[2] in names:return parts
   for name in names:
    if want and show_key(name)==want:return parts[:2]+[name]
 except Exception:return parts
 return parts

def media_year(name,folder=''):
 """The year a release or its folder names ('' if neither does)."""
 return parse(name)['year'] or (parse(folder)['year'] if folder else '')

def same_year(a,b):
 """Two years that do not contradict each other: 'The Office (2001)' and 'The Office (2005)' are different shows,
 while 'Lanterns' and 'Lanterns (2026)' may be the same one."""
 return not a or not b or a==b

def same_media(name,folder,remote):
 """Drive videos that are the same episode or movie as `name` (another release; exact byte copies are handled by
 the checksum rule), best first."""
 key=media_key(name,folder);year=media_year(name,folder)
 if key is None:return []
 found=[item for item in remote if media_key(item.get('name',''),item.get('folderName',''))==key
        and same_year(year,media_year(item.get('name',''),item.get('folderName','')))]
 return sorted(found,key=lambda item:(-quality(item.get('name','')),-int(item.get('size') or 0)))

def better_on_drive(path,remote):
 """The Drive copy that makes uploading `path` pointless: same episode/movie at equal or higher resolution."""
 name=os.path.basename(path);folder=os.path.basename(os.path.dirname(path))
 for item in same_media(name,folder,remote):
  if quality(item.get('name',''))>=quality(name):return item
 return None

def trash(drive,item_id):
 """Moves a Drive file or folder to Drive's Trash (restorable there for 30 days); never a permanent delete."""
 status,_,_=drive.call('PATCH',API+'/'+urllib.parse.quote(str(item_id),safe='')+'?fields=id,trashed',
                       json.dumps({'trashed':True}).encode(),{'Content-Type':'application/json'})
 if status!=200:raise RuntimeError('Drive trash: HTTP %s'%status)

def trash_if_empty(drive,folder_id,folder_name):
 """A show or release folder left empty by a removed duplicate goes too; Kodi Downloads' own folders never do."""
 if not folder_id or folder_name in ('',TOP,'Movies','TV Shows'):return False
 if children(drive,folder_id):return False
 trash(drive,folder_id);return True

def trash_worse(drive,name,folder,remote,kept_id):
 """After `name` is confirmed on Drive (as kept_id): lower-resolution copies of the same episode/movie go to Drive's
 Trash, and their folder if it is left empty. Returns the folders they were in."""
 gone=[]
 for item in same_media(name,folder,remote):
  if item.get('id')==kept_id or quality(item.get('name',''))>=quality(name):continue
  try:trash(drive,item['id'])
  except Exception:continue
  gone.append(item.get('folderName') or TOP)
  try:trash_if_empty(drive,item.get('folderId'),item.get('folderName',''))
  except Exception:pass
 return gone

def display_title(name):
 """A release or file name as people read it: 'Lanterns · S1 E1', 'Inception (2010)'. Plain text is kept."""
 info=parse(name)
 title=info['title'] or str(name)
 if title.isupper() and len(title)>4:title=title.title()   # INCEPTION -> Inception (short ones may be acronyms)
 if info['season'] and info['episode']:return '%s · S%s E%s'%(title,info['season'],info['episode'])
 return '%s (%s)'%(title,info['year']) if info['year'] else title

def play_url(driveid,item_id):
 """Plays one Drive file through the Google Drive add-on (it streams from Drive)."""
 return 'plugin://plugin.googledrive/?'+urllib.parse.urlencode({'action':'play','content_type':'video','driveid':driveid,
                                                               'item_driveid':driveid,'item_id':item_id})

def direct_url(path,state_dir,port,ours=False):
 """Roadmap 1A.2 (owner log 396d5d67: 2.2-2.5 s in the watch add-on, then ~1 s in the Google Drive add-on before
 Kodi started reading): the Drive add-on's play step only asks Drive for the file's name and answers with its local
 stream address. Build that address from the saved Library listing instead (no Drive request): None when the file,
 its name or the add-on's port is unknown, so the caller keeps the add-on's play link."""
 parts=urllib.parse.urlsplit(str(path or ''))
 q=urllib.parse.parse_qs(parts.query)
 if parts.scheme!='plugin' or parts.netloc!='plugin.googledrive' or q.get('action')!=['play']:return None
 item=(q.get('item_id') or [''])[0];driveid=(q.get('driveid') or [''])[0];item_drive=(q.get('item_driveid') or [driveid])[0]
 if not (item and driveid and str(port or '').isdigit()):return None
 name=None
 for slot in (load_json(os.path.join(state_dir,'drive-library.json'),{}) or {}).values():
  for entry in (slot or {}).get('entries') or []:
   if isinstance(entry,dict) and entry.get('id')==item and entry.get('name'):name=entry['name'];break
  if name:break
 if not name:return None
 if ours:   # roadmap 1A.1: the app's own Drive proxy (drive_proxy.py)
  return 'http://127.0.0.1:%d/drive/%s/%s'%(int(port),urllib.parse.quote(item,safe=''),urllib.parse.quote(name))
 return 'http://127.0.0.1:%d/download/%s/%s/%s/%s'%(int(port),urllib.parse.quote(driveid,safe=''),urllib.parse.quote(item_drive,safe=''),
                                                    urllib.parse.quote(item,safe=''),urllib.parse.quote(name))

def movies(files):
 """One entry per file in Movies, newest name first not assumed: sorted by title."""
 out=[]
 for item in files:
  info=parse(item['name'])
  if not info['title'] or info['season']:continue
  out.append(dict(info,id=item['id'],name=item['name'],size=int(item.get('size') or 0)))
 return sorted(out,key=lambda e:(e['title'].lower(),e['year']))

def shows(folders,top=None):
 """Show folders and episodes uploaded directly into TV Shows (single-file torrents have no show folder)."""
 out=[]
 loose=set()
 for item in folders:
  info=parse(item['name'])
  if item.get('mimeType')!=FOLDER:
   if top and is_video(item['name']) and info['season'] and int(item.get('size') or 0)>0:
    identity=(info['title'].casefold(),info['year'])
    if identity not in loose:
     loose.add(identity);out.append({'title':info['title'],'year':info['year'],'id':top,'name':info['title'],'loose':True})
   continue
  out.append({'title':info['title'] or item['name'],'year':info['year'],'id':item['id'],'name':item['name']})
 return sorted(out,key=lambda e:e['title'].lower())

def episodes(files,show_title=''):
 """Episodes of one show, in season/episode order."""
 out=[]
 for item in files:
  info=parse(item['name'])
  out.append(dict(info,id=item['id'],name=item['name'],show=show_title,size=int(item.get('size') or 0)))
 key=lambda e:(int(e['season'] or 0),int(e['episode'] or 0),e['name'].lower())
 return sorted(out,key=key)

# --- TMDb artwork (cached) ---------------------------------------------------------------------------------------
def tmdb_key(helper_path):
 """TMDb Helper's API key, read from its add-on folder (resources/tmdbhelper/lib/api/api_keys/tmdb.py)."""
 try:
  with open(os.path.join(helper_path,'resources','tmdbhelper','lib','api','api_keys','tmdb.py'),encoding='utf-8') as f:
   found=re.search(r"API_KEY\s*=\s*['\"]([0-9a-f]{20,})['\"]",f.read())
  return found.group(1) if found else ''
 except OSError:return ''

def words():
 """reimagined_words, the word list and the chosen language (this file is also loaded straight from disk)."""
 import sys
 folder=os.path.dirname(os.path.abspath(__file__))
 if folder not in sys.path:sys.path.append(folder)
 import reimagined_words
 return reimagined_words

def image_languages():
 code=words().tmdb_language()[:2]
 return code+',en,null' if code else 'en,null'

def artwork(kind,title,year,key,cache,get,cached_only=False):
 """{'poster','fanart','tmdb_id','plot'} for a title (kind 'movie' or 'tv'); cache is a dict kept between calls."""
 slot='%s:%s:%s'%(kind,title.lower(),year)
 if slot in cache:
  hit=cache[slot]
  # ISSUE-197 (owner, build 347: Naruto Shippūden card with no poster): remember_show records a downloaded show by its
  # TMDb id alone ({'tmdb_id'}), so this hit had no poster and the show was never looked up. Fill it from the id.
  if kind!='movie' and isinstance(hit,dict) and hit.get('tmdb_id') and not hit.get('poster'):
   details=show_details(hit['tmdb_id'],key,cache,get,cached_only=cached_only)
   if details.get('poster') or details.get('fanart'):
    hit=dict(hit,poster=details.get('poster',''),fanart=details.get('fanart',''),plot=hit.get('plot') or details.get('plot',''),
             name=hit.get('name') or details.get('name',''),rating=hit.get('rating') or details.get('rating',0))
    cache[slot]=hit
  return hit
 if cached_only or not key or not title:return {}
 found={}
 if key and title:
  query={'api_key':key,'query':title}
  if year:query['year' if kind=='movie' else 'first_air_date_year']=year
  try:
   results=words().tmdb(get,TMDB+'/search/%s?'%('movie' if kind=='movie' else 'tv')+urllib.parse.urlencode(query)).get('results') or []
  except Exception:results=None
  if results is None:return {}   # not cached: try again next time
  if results:
   r=results[0]
   found={'tmdb_id':str(r.get('id') or ''),'name':r.get('title') or r.get('name') or '','plot':r.get('overview') or '','rating':r.get('vote_average') or 0,
          'poster':IMAGE+'w500'+r['poster_path'] if r.get('poster_path') else '',
          'fanart':IMAGE+'w1280'+r['backdrop_path'] if r.get('backdrop_path') else ''}
 cache[slot]=found
 return found

def remember_show(state_dir,titles,tmdb_id):
 """Roadmap 2.2 (owner, build 229: "downloading shows individually creates that mess in the library"): a download
 knows its show's TMDb id, but the Library looked the show up by its folder name (from a release file, e.g. 'phony')
 and could land on another show, or none. Record the id under every name the show's folder can have; the page fills
 the poster, plot and episode details from it (show_details, season). Returns True when the cache changed."""
 tmdb_id=str(tmdb_id or '').strip()
 if not tmdb_id.isdigit():return False
 path=os.path.join(state_dir,'drive-library-art.json');cache=load_json(path,{});changed=False
 for title in {str(t).strip() for t in titles if t and str(t).strip()}:
  # 'Naruto Shippūden' and 'Naruto Shippuden' (a folder made without the macron) are the same show (ISSUE-197).
  import unicodedata
  plain=lambda t:''.join(c for c in unicodedata.normalize('NFKD',t) if not unicodedata.combining(c))
  for name in {title,parse(title)['title'],plain(title),plain(parse(title)['title'])}:
   slot='tv:%s:'%name.lower()
   if str((cache.get(slot) or {}).get('tmdb_id') or '')!=tmdb_id:cache[slot]={'tmdb_id':tmdb_id};changed=True
 if changed:save_json(path,cache)
 return changed

def season(tmdb_id,number,key,cache,get,cached_only=False):
 """{episode number (text): {'title','plot','thumb','runtime','aired'}} for one season of a TMDb show, cached.
 Owner (build 146): downloaded shows opened a bare page (no episode names, stills or plots)."""
 slot='season:%s:%s'%(tmdb_id,number)
 if slot in cache:return cache[slot]
 if cached_only or not key or not tmdb_id:return {}
 try:data=words().tmdb(get,TMDB+'/tv/%s/season/%d?'%(urllib.parse.quote(str(tmdb_id),safe=''),int(number))+urllib.parse.urlencode({'api_key':key}))
 except Exception:return {}   # not cached: try again next time
 found={}
 for ep in data.get('episodes') or []:
  n=ep.get('episode_number')
  if n is None:continue
  found[str(n)]={'title':ep.get('name') or '','plot':ep.get('overview') or '',
                 'thumb':IMAGE+'w780'+ep['still_path'] if ep.get('still_path') else '',
                 'runtime':int(ep.get('runtime') or 0),'aired':ep.get('air_date') or ''}
 cache[slot]=found
 return found

def season_counts(tmdb_id,key,cache,get,cached_only=False):
 """{season number: episode count} of a TMDb show (specials left out), cached as 'counts:ID'. Absolute-numbered packs
 ("Naruto Shippuden Episode 045") need them: season 2 episode 13 of Naruto Shippuden is absolute 45 (season 1 has 32)."""
 slot='counts:%s'%tmdb_id
 if slot in cache:return {int(k):int(v) for k,v in cache[slot].items()}
 if cached_only or not key or not tmdb_id:return {}
 try:data=json.loads(get(TMDB+'/tv/%s?'%urllib.parse.quote(str(tmdb_id),safe='')+urllib.parse.urlencode({'api_key':key})))
 except Exception:return {}
 counts={int(x['season_number']):int(x.get('episode_count') or 0) for x in data.get('seasons') or [] if int(x.get('season_number') or 0)>0}
 if counts:cache[slot]={str(k):v for k,v in counts.items()}
 return counts

def absolute_offset(counts,season):
 """How many episodes come before this season (None when a season before it is unknown)."""
 season=int(season or 0)
 if season<=1:return 0
 if any(n not in counts for n in range(1,season)):return None
 return sum(counts[n] for n in range(1,season))

def show_details(tmdb_id,key,cache,get,cached_only=False):
 """Full show metadata for the downloaded seasons header; only the visible-page worker fetches it."""
 slot='show:%s'%tmdb_id
 if slot in cache:return cache[slot]
 if cached_only or not key or not tmdb_id:return {}
 query=urllib.parse.urlencode({'api_key':key,'append_to_response':'images','include_image_language':image_languages()})
 try:data=words().tmdb(get,TMDB+'/tv/%s?'%urllib.parse.quote(str(tmdb_id),safe='')+query)
 except Exception:return {}
 if not data.get('id'):return {}
 logos=(data.get('images') or {}).get('logos') or []
 logos=sorted((logo for logo in logos if logo.get('file_path')),key=lambda logo:(logo.get('iso_639_1')!=words().tmdb_language()[:2],logo.get('iso_639_1')!='en',-float(logo.get('vote_average') or 0)))
 found={'name':data.get('name') or '','plot':data.get('overview') or '', 'genres':[g['name'] for g in data.get('genres') or [] if g.get('name')],
        'rating':data.get('vote_average') or 0,'year':str(data.get('first_air_date') or '')[:4],'spoken':data.get('original_language') or '',   # audio_language
        'clearlogo':IMAGE+'original'+logos[0]['file_path'] if logos else ''}
 if data.get('poster_path'):found['poster']=IMAGE+'w500'+data['poster_path']
 if data.get('backdrop_path'):found['fanart']=IMAGE+'w1280'+data['backdrop_path']
 cache[slot]=found;return found

def movie_details(tmdb_id,key,cache,get,cached_only=False):
 """{'name','plot','poster','fanart','clearlogo','year'} of a TMDb film by its id, cached as 'film:ID' (show_details' twin; a streamed film has an id and no Library entry)."""
 slot='film:%s'%tmdb_id
 if slot in cache:return cache[slot]
 if cached_only or not key or not tmdb_id:return {}
 query=urllib.parse.urlencode({'api_key':key,'append_to_response':'images','include_image_language':image_languages()})
 try:data=words().tmdb(get,TMDB+'/movie/%s?'%urllib.parse.quote(str(tmdb_id),safe='')+query)
 except Exception:return {}
 if not data.get('id'):return {}
 logos=(data.get('images') or {}).get('logos') or []
 logos=sorted((logo for logo in logos if logo.get('file_path')),key=lambda logo:(logo.get('iso_639_1')!=words().tmdb_language()[:2],logo.get('iso_639_1')!='en',-float(logo.get('vote_average') or 0)))
 found={'name':data.get('title') or '','plot':data.get('overview') or '','year':str(data.get('release_date') or '')[:4],
        'genres':[g['name'] for g in data.get('genres') or [] if g.get('name')],'rating':data.get('vote_average') or 0,'spoken':data.get('original_language') or '',
        'clearlogo':IMAGE+'original'+logos[0]['file_path'] if logos else ''}
 if data.get('poster_path'):found['poster']=IMAGE+'w500'+data['poster_path']
 if data.get('backdrop_path'):found['fanart']=IMAGE+'w1280'+data['backdrop_path']
 cache[slot]=found;return found

# --- Kodi side -----------------------------------------------------------------------------------------------------
def load_json(path,default):
 try:
  with open(path,encoding='utf-8') as f:return json.load(f)
 except (OSError,ValueError):return default

def save_json(path,data):
 # Listings and the visible-page watcher can save concurrently; each writer owns its temporary file.
 folder=os.path.dirname(path);os.makedirs(folder,exist_ok=True)
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=folder,delete=False) as f:
  temp=f.name
  try:json.dump(data,f)
  except Exception:
   os.unlink(temp);raise
 try:atomic_replace(temp,path)
 finally:
  if os.path.exists(temp):os.unlink(temp)

LAST_ACCOUNT=[None];LAST_NAME=['']

def no_account(folder):
 """True only when the Drive add-on certainly holds no account: its small store is not there or empty. Loading its whole package to learn that kept an empty Library page waiting
 (HOME PC, 2026-12-31). Anything unclear is a no: the add-on itself is asked then."""
 try:
  import sqlite3
  from pathlib import Path
  if any(os.path.exists(os.path.join(folder,name)) for name in ('accounts.cfg','accounts.db-wal')):return False      # an older version's file, or something is being written
  store=os.path.join(folder,'accounts.db')
  if not os.path.exists(store):return os.path.isabs(folder)
  held=sqlite3.connect(Path(store).as_uri()+'?mode=ro',uri=True,timeout=1)
  try:return held.execute('select count(*) from store').fetchone()[0]==0
  finally:held.close()
 except Exception:return False

def client():
 """(Drive, driveid) with the Google Drive add-on's first account, or (None, None) when it is not signed in."""
 import sys,xbmcaddon,xbmcvfs
 drive_addon=xbmcaddon.Addon('plugin.googledrive');folder=xbmcvfs.translatePath(drive_addon.getAddonInfo('profile'))
 if no_account(folder):return None,None
 sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
 import driveupload
 import pinned_addons;pinned_addons.use_clouddrive(xbmcaddon,xbmcvfs)   # ISSUE-270: the app's patched copy
 from clouddrive.common.account import AccountManager
 from clouddrive.common.remote.request import tls_context
 accounts=AccountManager(folder)
 import drive_target;accounts.get_accounts=drive_target.ordered(accounts.get_accounts)   # the downloads account first (drive_target.py)
 found=accounts.get_accounts()
 if not found:return None,None
 account=next(iter(found.values()));LAST_ACCOUNT[0]=next(iter(found));LAST_NAME[0]=drive_target.name_of(account)   # the downloads account's id (drive_storage keys its saved figures by it)
 drives=account.get('drives') or []
 driveid=(drives[0].get('id') if drives else None) or account.get('id')
 send=driveupload.sender(tls_context(),timeout=8)
 def refresh(refresh_token):
  from urllib.error import HTTPError as direct_error
  status=401
  try:
   from clouddrive.common.remote import google_direct
   if google_direct.owns(refresh_token):
    try:
     answer=google_direct.refresh(refresh_token);status=200
    except direct_error as error:status=error.code
  except ImportError:pass
  import xbmcgui
  home=xbmcgui.Window(10000)
  if status==200:home.clearProperty('KodiIOS.DriveSignedOut');return answer
  if status in (400,401):home.setProperty('KodiIOS.DriveSignedOut',__import__('accounts').token_mark(refresh_token))
  raise driveupload.refresh_error(status)
 return driveupload.Drive(driveupload.token_source(accounts.get_accounts,accounts.save_account,refresh),send),driveid

def listing(kind,state_dir,folder=None,now=time.time,strict=False,fresh=False,stale_ok=False):
 """Drive entries for the Library page (cached LISTING_TTL seconds): movies, shows, or one show's episodes.
 stale_ok: return the saved list whatever its age (build 192, owner: "pressing movies under library takes a few
 seconds"; each open after 5 minutes, or after any upload, listed Drive live while Kodi showed its progress box). The
 service keeps the saved lists fresh (refresh_stale), so the page opens at once."""
 cache_path=os.path.join(state_dir,'drive-library.json');cache=load_json(cache_path,{})
 slot='%s:%s'%(kind,folder or '')
 hit=cache.get(slot)
 if not fresh and hit and (stale_ok or now()-hit.get('time',0)<LISTING_TTL):return hit['entries'],hit['driveid']
 drive,driveid=client()
 if not drive:return [],None
 if folder:entries=episodes(videos(drive,folder))
 else:
  entries=[]
  for top in find_folders(drive,[TOP,SECTION[kind]],strict=strict):
   if kind=='movie':entries+=movies(videos(drive,top))
   else:entries+=shows(children(drive,top),top)
  entries.sort(key=lambda entry:(entry['title'].casefold(),entry['year']))
 cache[slot]={'time':now(),'entries':entries,'driveid':driveid};save_json(cache_path,cache)
 return entries,driveid

def refresh_stale(state_dir,now=time.time,ttl=LISTING_TTL):
 """Build 192: the service's part of stale_ok: every saved list older than ttl (or marked stale by
 driveupload.invalidate_library) is listed again; movies and shows are always kept. Returns the slots refreshed."""
 cache=load_json(os.path.join(state_dir,'drive-library.json'),{})
 slots=set(cache)|{'movie:','tv:'}
 done=[]
 for slot in sorted(slots):
  hit=cache.get(slot) or {}
  if now()-hit.get('time',0)<ttl:continue
  kind,folder=slot.split(':',1)
  listing(kind,state_dir,folder or None,now=now,strict=True,fresh=True);done.append(slot)
 try:   # the storage card's "used of total": asked in the background, at most every ten minutes (drive_storage.py)
  import drive_storage
  held=drive_storage.held(state_dir)
  if not held or now()-float(held.get('time') or 0)>=drive_storage.TTL:
   drive,_=client()
   if drive and LAST_ACCOUNT[0]:drive_storage.refresh(state_dir,drive,LAST_ACCOUNT[0],now=now(),name=LAST_NAME[0])
 except Exception:pass
 return done

def completed_copy(kind,title,year,season,episode,state_dir,cached_only=False):
 """Match a kept download by title/year or show/episode, without art lookups or source scraping. Local phone
 matching and this Drive check share the same strict title rule. A Drive error propagates to stop silent redownload.
 cached_only (roadmap 2.8): the saved listings only, no Drive request, for taps that must not wait."""
 from ios_downloaded import has_title,has_episode
 tries=(False,) if cached_only else (False,True)
 if kind=='movie':
  for fresh in tries:
   entries,driveid=listing('movie',state_dir,strict=True,fresh=fresh)
   matches=[e for e in entries if has_title(e.get('title',''),title) and (not year or str(e.get('year'))==str(year)) and int(e.get('size') or 0)>0]
   if matches or not driveid:break
 else:
  for fresh in tries:
   shows,driveid=listing('tv',state_dir,strict=True,fresh=fresh)
   shows=[s for s in shows if has_title(s.get('title',''),title)]
   if shows or not driveid:break
  matches=[]
  for show in shows:
   for fresh in tries:
    entries,driveid=listing('tv',state_dir,show['id'],strict=True,fresh=fresh)
    found=[e for e in entries if has_episode(e.get('name',''),season,episode) and int(e.get('size') or 0)>0
           and (not show.get('loose') or has_title(e.get('title',''),title))]
    if found or not driveid:break
   matches+=found
 if not matches or not driveid:return None
 item=max(matches,key=lambda e:int(e.get('size') or 0))
 return play_url(driveid,item['id'])
