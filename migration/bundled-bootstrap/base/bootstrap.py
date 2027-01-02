"""Transactional profile seed; no addon database edits or native executable launches."""
import hashlib,json,os,re,shutil,time,xml.etree.ElementTree as ET
from pathlib import Path,PurePosixPath
ID='service.kodi.ios.bootstrap'
FUSE_ID='skin.arctic.fuse.3'
FUSE_NAME='Kodi iOS Reimagined'
def sha(b):return hashlib.sha256(b).hexdigest()
def checked_name(name):
 p=PurePosixPath(name)
 if p.is_absolute() or '..' in p.parts or '\\' in name or p.as_posix()!=name:raise ValueError('Unsafe seed path')
 return name

def is_settings(name):return name.startswith('addon_data/') and name.endswith('/settings.xml')
def parsed(data):
 try:return ET.fromstring(data)
 except ET.ParseError:return None

def read_settings(path,tries=11,pause=0.2):
 """An add-on's settings file, which Kodi empties and writes again when a setting is saved: an empty or half-written one is read again for 2 s.
 The first set-up stopped on one (Android rig, run 52627625476). -> its bytes and its content, None when it stays unreadable."""
 data=b''
 for left in reversed(range(tries)):
  try:data=Path(path).read_bytes()
  except FileNotFoundError:data=b''
  root=parsed(data)
  if root is not None or not left:return data,root
  time.sleep(pause)

def note(text):
 try:import xbmc;xbmc.log('Kodi iOS startup: '+text,xbmc.LOGWARNING)
 except ImportError:pass

def write_whole(path,text):
 """Never half a file, also when the app is closed at that moment."""
 import file_lock      # here, not above: the packer loads this file by itself
 temp=path.with_name(path.name+'.tmp');temp.write_text(text);file_lock.replace(str(temp),str(path))      # tried again for a moment while something reads the old one

def tree_digest(root):
 parts=[]
 for path in sorted(root.rglob('*')):
  if path.is_symlink():raise ValueError('Skin source symlink refused')
  if path.is_file():parts.append(path.relative_to(root).as_posix()+' '+sha(path.read_bytes()))
 return sha(('\n'.join(parts)).encode())

def copy_verified(source,destination,workers=4):
  """Copy a skin tree and return its tree_digest, computed from the bytes that were written (one read per file).
  Files are copied by a few threads (reads, hashing and writes release the GIL) so the iPhone 7's 3,600-file copy is not one file at a time; the digest keeps the sorted order."""
  from concurrent.futures import ThreadPoolExecutor
  source=Path(source);destination=Path(destination);files=[]
  destination.mkdir(parents=True)
  for path in sorted(source.rglob('*')):
   if path.is_symlink():raise ValueError('Skin source symlink refused')
   target=destination/path.relative_to(source)
   if path.is_dir():target.mkdir(parents=True,exist_ok=True)
   elif path.is_file():
    target.parent.mkdir(parents=True,exist_ok=True);files.append((path,target))
  def one(item):
   path,target=item;data=path.read_bytes();target.write_bytes(data);shutil.copystat(path,target)
   return path.relative_to(source).as_posix()+' '+sha(data)
  with ThreadPoolExecutor(max_workers=workers) as pool:parts=list(pool.map(one,files))
  return sha(('\n'.join(parts)).encode())

def brand_writable_skin(home):
 """Update only the name in the writable Fuse descriptor, including on completed profiles."""
 import uuid
 home=Path(home);skin=home/'addons'/FUSE_ID;path=skin/'addon.xml'
 if not skin.exists():return False
 if skin.is_symlink() or path.is_symlink() or (home/'addons').is_symlink():raise ValueError('Writable skin symlink refused')
 data=path.read_bytes();root=ET.fromstring(data)
 if root.tag!='addon' or root.get('id')!=FUSE_ID:raise ValueError('Unexpected writable skin descriptor')
 if root.get('name')==FUSE_NAME:return False
 # Change only the attribute's value: preserve comments, credits, version and formatting.
 opening=re.search(br'<addon\s[^>]*>',data)
 if not opening:raise ValueError('Writable skin opening tag missing')
 match=re.search(br'''\sname\s*=\s*(["'])(.*?)\1''',opening.group(),re.DOTALL)
 if not match:raise ValueError('Writable skin name missing')
 start=opening.start()+match.start(2);end=opening.start()+match.end(2)
 updated=data[:start]+FUSE_NAME.encode('utf-8')+data[end:]
 verified=ET.fromstring(updated)
 if verified.get('id')!=FUSE_ID or verified.get('name')!=FUSE_NAME:raise ValueError('Writable skin branding failed')
 temp=path.with_name('.ios-brand-'+uuid.uuid4().hex)
 try:
  temp.write_bytes(updated);os.chmod(temp,path.stat().st_mode & 0o777);os.replace(temp,path)
 finally:
  if temp.exists():temp.unlink()
 return True

def _verified_stamp(home,source,item):
 return home/'addons'/('.ios-verified-'+item['id']),'%s|%s'%(Path(source).resolve(),item['tree_sha256'])

def source_verified(home,source,item):
 """True when this exact packaged skin (its place inside the installed app and its expected digest) was already hashed on an earlier start. The app's files cannot change between starts
 (a new install lands in a new folder, so the key changes and the skin is hashed once more); build 1086 on an iPhone 7 spent about 5 s of every start re-hashing 92 MB (log d47c2a7d, ISSUE-701)."""
 try:
  stamp,key=_verified_stamp(home,source,item);return stamp.read_text()==key
 except OSError:return False

def mark_source_verified(home,source,item):
 try:
  stamp,key=_verified_stamp(home,source,item);stamp.write_text(key)
 except OSError:pass

def packaged_reader(source):
 """read(path) -> bytes of one file of the packaged skin. Android has its own (android_skin.py)."""
 return lambda name:(Path(source)/name).read_bytes()

def own_files(source,destination,item):
 """The files of ours that only the package has, for a skin that is kept (skin_extras.py), and the line that names their folder to Kodi, which looks at its add-ons right after this
 (stage_skins' refresh). What goes wrong here costs these pages, never the start."""
 import time,skin_extras
 began=time.monotonic()
 try:done=skin_extras.bring(packaged_reader(source),destination,item.get('own_files'))
 except Exception as error:return 'reused; our own files NOT brought up to date (%s: %s), again at the next start'%(type(error).__name__,error)
 said='reused' if done is None else 'reused; our own files: %s, in %.1f s'%(', '.join('%d %s'%(n,what) for what,n in done.items()),time.monotonic()-began)
 if destination.name==FUSE_ID and (destination/'tablet/Home.xml').is_file():
  try:
   import tablet,tablet_turn      # two small files. portrait is large and stays off this way (service.py, _Late) but for the one start that has something to write
   if not tablet_turn.named(destination) and tablet.here(True):
    import portrait
    if portrait.add_sideways(destination/'addon.xml'):said+='; the sideways pages are named to Kodi'
  except Exception as error:said+='; the sideways pages NOT named to Kodi (%s: %s)'%(type(error).__name__,error)
 return said

def stage_skins(seed,home,descriptors,refresh,log=None):
 import uuid,time
 report={}
 for item in descriptors:
  id=item['id']
  if not (id.startswith('skin.') or id==FUSE_ID) or '/' in id or '..' in id:raise ValueError('Invalid mutable skin ID')
  source=seed.parent.parent/id
  if (home/'addons'/id).exists() and not source_verified(home,source,item):
   if tree_digest(source)!=item['tree_sha256']:raise ValueError('Packaged skin source hash mismatch')   # a fresh copy is verified while it is copied, below
   mark_source_verified(home,source,item)
 for item in descriptors:
  id=item['id'];source=seed.parent.parent/id;destination=home/'addons'/id
  if destination.is_symlink() or any(x.is_symlink() for x in destination.parents):raise ValueError('Writable skin symlink refused')
  if destination.exists():
   xml=ET.parse(destination/'addon.xml').getroot()
   if xml.get('id')!=id or xml.get('version')!=item['version']:raise ValueError('Existing writable skin version conflicts')
   report[id]=own_files(source,destination,item);continue # Preserve owner edits/generated files; no overwrite of an existing skin.
  destination.parent.mkdir(parents=True,exist_ok=True);temporary=destination.parent/('.ios-skin-'+uuid.uuid4().hex)
  began=time.monotonic()
  try:
   # One pass: each source file is read once, hashed and written from the same bytes, so the copy is exactly what was verified (the old way read the whole skin three times:
   # hash the source, copy it, hash the copy; about 92 MB in 3,600 files, a large part of the 28 s first-open "initialize" step on the iPhone 7, build 933).
   if copy_verified(source,temporary)!=item['tree_sha256']:raise ValueError('Packaged skin source hash mismatch')
   os.replace(temporary,destination);report[id]='copied in %.1f s'%(time.monotonic()-began)
   mark_source_verified(home,source,item)
  finally:
   if temporary.exists():shutil.rmtree(temporary)


 if log is None:
  try:import xbmc;log=lambda text:xbmc.log(text,xbmc.LOGINFO)
  except ImportError:log=None
 if log and report:log('Kodi iOS startup: skin files: '+', '.join('%s %s'%(k,v) for k,v in report.items()))   # 'copied and verified' below is logged on every start, even when nothing was copied (owner log 7447d6e3)
 if descriptors:
  if refresh is None:raise ValueError('Kodi rescan callback required for writable skins')
  refresh([home/'addons'/item['id'] for item in descriptors])

def restore(profile,api,preserve_skin=False):
 state=profile/'addon_data'/ID;record=json.loads((state/'journal.json').read_text())
 for item in reversed(record['files']):
  dest=profile/checked_name(item['path'])
  if item['existed']:
   data=(state/'backup'/item['path']).read_bytes()
   if sha(data)!=item['backup_sha256']:raise ValueError('Recovery backup integrity mismatch')
   if is_settings(item['path']) and parsed(data) is None:
    # It was already empty or damaged before the set-up: put back, it would stop every retry. What is readable now stays; the backup keeps the old one.
    if dest.exists() and read_settings(dest)[1] is None:dest.unlink()
    note('unreadable settings file not put back: '+item['path']);continue
   dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  elif dest.exists():dest.unlink()
 errors=[]
 for key,value in record.get('gui',{}).items():
  if api('Settings.SetSettingValue',{'setting':key,'value':value}).get('result') is not True:errors.append(key)
 for item in reversed(record.get('enabled',[])):
  if api('Addons.SetAddonEnabled',{'addonid':item,'enabled':False}).get('result')!='OK':errors.append(item)
 if not preserve_skin and api('Settings.SetSettingValue',{'setting':'lookandfeel.skin','value':'skin.estuary'}).get('result') is not True:errors.append('skin.estuary')
 if errors:
  (state/'status.json').write_text(json.dumps({'status':'RECOVERY INCOMPLETE','failed_api_requests':errors,'phone_verified':False}));raise RuntimeError('Recovery API requests failed')
 (state/'status.json').write_text(json.dumps({'status':'RESTORED','phone_verified':False}))
 return 'RESTORED'

def install_players(root,profile,has_addon):
 """TMDb Helper players for add-ons the owner installs on the phone themselves (Umbrella is not bundled).
 Copied only once that add-on exists, and never over a player file the owner already has."""
 installed=[]
 for path in sorted((Path(root)/'resources/players').glob('*.json')):
  dest=Path(profile)/'addon_data/plugin.video.themoviedb.helper/players'/path.name
  if dest.exists() or not has_addon(json.loads(path.read_text())['plugin']):continue
  dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(path.read_bytes());installed.append(path.name)
 return installed

def install_payload(root,home):
 """Copy add-ons shipped in payload/ into the writable add-ons folder: Umbrella loads its scraper module only from
 special://home/addons. Never over a copy that is already there (the owner may have updated it from its repository)."""
 payload=Path(root)/'payload';copied=[]
 for source in sorted(payload.iterdir()) if payload.is_dir() else []:
  dest=Path(home)/'addons'/source.name
  if dest.exists() or not (source/'addon.xml').is_file():continue
  temp=dest.with_name(dest.name+'.ios-seed-tmp')
  if temp.exists():shutil.rmtree(temp)
  shutil.copytree(source,temp);os.replace(temp,dest);copied.append(source.name)
 return copied

def media_folders(root):
 """Documents/Kodi Downloads/{Movies,TV Shows}, visible in the Files app; created on first use."""
 root=Path(root);folders={'movies':root/'Movies','shows':root/'TV Shows'}
 for folder in folders.values():folder.mkdir(parents=True,exist_ok=True)
 return {name:str(folder)+'/' for name,folder in folders.items()}

def elementum_library(folders,get_setting,set_setting):
 """Elementum writes what plays to files and asks afterwards: after a finished video "delete the files?",
 after a stopped one "keep downloading?" and "delete?". Kept videos are filed into Movies and TV Shows; deleted
 ones leave nothing behind. Only when the owner has not chosen completed-download folders."""
 if get_setting('completed_movies_path') or get_setting('completed_shows_path'):return False
 set_setting('download_storage','0');set_setting('completed_move','true')
 for name in ('keep_downloading','keep_files_playing','keep_files_finished'):set_setting(name,'1')
 set_setting('completed_movies_path',folders['movies']);set_setting('completed_shows_path',folders['shows'])
 return True

def elementum_prompts(debrid_signed_in,get_setting,set_setting):
 """Elementum's own questions after a play stops ("Delete torrent '...'?", "keep downloading?"). With a debrid service signed in
 the app streams from it and answers them itself: stop downloading, keep (never delete) the files. Only without one (P2P is then
 the way to watch) does Elementum ask. Returns True when a setting changed. P2P *downloads* are a later feature: this is where
 their questions will come back on purpose."""
 want=('2','0','0') if debrid_signed_in else ('1','1','1');changed=False
 for name,value in zip(('keep_downloading','keep_files_playing','keep_files_finished'),want):
  if str(get_setting(name))!=value:set_setting(name,value);changed=True
 return changed

def umbrella_streaming_only(folders,get_setting,set_setting):
 """Umbrella only streams. Undo the download folders an earlier test build pointed it at; owner settings stay."""
 if get_setting('movie.download.path')!=folders['movies'] or get_setting('tv.download.path')!=folders['shows']:return False
 set_setting('downloads','false');set_setting('movie.download.path','');set_setting('tv.download.path','')
 return True

# Elementum's folder settings follow a reinstalled app's new data folder in Elementum itself (ios_follow_container in
# scripts/build_customized_ipa.py, run before its engine starts); this service did the same a second time.

def elementum_defaults(downloads,get_setting,set_setting):
 """Elementum asks for a download folder before its first stream; use one the Files app can see. iOS can move the
 app's data folder on reinstall, so a folder set here earlier is followed to the current path; the owner's own choice stays."""
 current=get_setting('download_path').rstrip('/')
 if current==str(downloads).rstrip('/'):Path(downloads).mkdir(parents=True,exist_ok=True);return None  # a new data folder starts empty
 if current and not current.endswith('/Documents/Elementum Downloads'):return None
 Path(downloads).mkdir(parents=True,exist_ok=True);set_setting('download_path',str(downloads).rstrip('/')+'/');return str(downloads)

def elementum_ports(get_setting,set_setting):
 """The engine's HTTP port 65220 and its JSON-RPC port 65221 lie in the range iOS gives to outgoing connections, and an outgoing socket held 65220 at three launches in a row
 (ISSUE-567). A phone that saved Elementum's old defaults gets the new ones; a port the owner chose themselves stays. Returns the settings changed."""
 import elementum_engine
 changed=[]
 for key,old,new in (('remote_port',str(elementum_engine.OLD_PORT),str(elementum_engine.PORT)),('local_port',str(elementum_engine.OLD_PORT+1),str(elementum_engine.PORT+1))):
  if str(get_setting(key)).strip() in ('',old):set_setting(key,new);changed.append(key)
 return changed

DEAD_PROVIDERS=('use_1337x','use_bt4g')
def burst_providers(marker,get_setting,set_setting):
 """Roadmap B.10: in all ten owner searches (logs to build 232) 1337x and BT4G returned 0 results (their sites block
 the phone) and each cost ~2.4 s of the search. Turned off once per phone (marker), so turning one back on stays."""
 marker=Path(marker)
 if marker.exists():return []
 off=[k for k in DEAD_PROVIDERS if str(get_setting(k)).lower()!='false']
 for k in off:set_setting(k,'false')
 marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text('1\n')
 return off

# Board 07 (owner, 2026-11-12): the long-press menu keeps Play, Details, Mark as Watched, Add to favourites, Download
# and the item's own actions. TMDb Helper's own entries the owner removed, by its settings.
# 6.22 put its Trakt and TMDb options under one new setting and added "Play random": off once as well, also where the others already were.
TMDB_CONTEXT_NEW=('contextmenu_sync_options','contextmenu_play_random')
TMDB_CONTEXT_OFF=('contextmenu_related_lists','contextmenu_refresh_details','contextmenu_modify_artwork','contextmenu_make_node')+TMDB_CONTEXT_NEW   # Browse lists, Refresh details, Modify artwork, Add node
def tmdbhelper_context(marker,get_setting,set_setting):
 """Turns the entries above off once per phone (marker), so one the owner turns back on in TMDb Helper stays."""
 marker=Path(marker);done=marker.read_text().strip() if marker.exists() else ''
 if done=='2':return []
 off=[k for k in (TMDB_CONTEXT_NEW if done else TMDB_CONTEXT_OFF) if str(get_setting(k)).lower()!='false']
 for k in off:set_setting(k,'false')
 marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text('2\n')
 return off

TRAKT_USES=(('sync_provider_watched','sync_source_watched'),('sync_provider_watchlist','sync_source_watchlist'),('sync_provider_collection','sync_source_collection'))
def tmdbhelper_trakt(marker,get_setting,set_setting):
 """TMDb Helper 6.22 moved Trakt to an add-on of its own. That add-on takes the saved sign-in over by itself, but nothing says any more that Trakt is the service in use: its rows
 stayed empty and asked over Home for a service to be chosen. Someone signed in before gets the same choice once; a choice already made there stays. Returns the settings written."""
 marker=Path(marker)
 if marker.exists() or not str(get_setting('trakt_token') or '').strip():return []
 chosen=[new for new,old in TRAKT_USES if str(get_setting(old) or 'Trakt').strip().lower()=='trakt']
 if str(get_setting('trakt_scrobbling') or 'true').lower()!='false':chosen.append('sync_provider_scrobbling')
 chosen=[k for k in chosen if not str(get_setting(k) or '').strip()]
 for k in chosen:set_setting(k,'trakt')
 marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text('1\n')
 return chosen
TRAKT_LATER='TMDbHelper.SyncProviderSetup.Later'   # Window(Home), TMDb Helper's own "ask me later": a row without a service never opens its question over Home

UPLOAD_CAP_KB=1024
def elementum_upload_cap(get_setting,set_setting):
 """Build 185 (build-184 log: Drive uploads of a conversion stalled for 120 s at a time): a seeding torrent with no
 upload limit can fill the phone's upload. Elementum's limit (max_upload_rate, KB/s) goes to 1 MB/s while it is still
 unlimited (0); a value the owner chose stays. Returns True when it was set."""
 current=str(get_setting('max_upload_rate') or '').strip()
 if current not in ('','0'):return False
 set_setting('max_upload_rate',str(UPLOAD_CAP_KB));return True

STREAM_BUFFER_MB='12'
def elementum_stream_buffer(get_setting,set_setting):
 """Owner log 092b390f (iPhone 16, no VPN): a streamed swarm with two peers ramped 46 kB/s -> 2.5 MB/s and the picture waited 36 s for Elementum's 20 MB start buffer plus 4 MB end buffer
 (`BufferSize: 20971520`). At 1080p that is about 20 s of video, more than a start needs; 12 MB starts sooner and the engine keeps filling ahead while it plays. Only the untouched default (20 or unset)
 is changed; a value the owner chose stays. Returns True when it was set."""
 current=str(get_setting('buffer_size') or '').strip()
 if current not in ('','20'):return False
 set_setting('buffer_size',STREAM_BUFFER_MB);return True

def elementum_pc_buffer(get_setting,set_setting):
 """PC (Sir, 2026-12-25: "grab first peer, begin playing and then build the rest as it plays"): the engine waits for the smallest start it takes (1 MB at each end, which it
 rounds up to whole pieces) before the picture, then fills ahead while it plays. With 4 MB it waited for five whole pieces (21 to 34 MB). The engine's download text over the
 paused picture is off (Sir). Only untouched values change (the engine's 20, 4 and overlay on, our earlier 12 and 4). -> True when something was set."""
 changed=False
 for key,want,untouched in (('buffer_size','1',('','20','12','4')),('end_buffer_size','1',('','4')),('enable_overlay_status','false',('','true'))):
  if str(get_setting(key) or '').strip() in untouched:set_setting(key,want);changed=True
 return changed

def elementum_idle_library(library,marker,get_setting,set_setting):
 """The engine checks its own library after every start and asks Kodi to scan even when nothing is in it; Kodi then loads every row of
 Home again, and a show opened just then waits behind them. Its syncing is off while its library holds nothing, and on again (only if
 we turned it off) once something is added. -> True when the setting changed."""
 library,marker=Path(library),Path(marker)
 used=library.is_dir() and next(library.rglob('*.strm'),None) is not None
 now=str(get_setting('library_sync_enabled') or '').strip().lower()
 if not used and now!='false':
  marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text('1');set_setting('library_sync_enabled','false');return True
 if used and marker.exists():
  marker.unlink()
  if now=='false':set_setting('library_sync_enabled','true');return True
 return False

ENGINE_RETRY_FIRST='min_reconnect_time=5\npeer_connect_timeout=7\nmax_failcount=6\n'      # ours as first written: replaced, a person's own file is not
# close_redundant_connections: until the engine has chosen its file it wants nothing, and libtorrent then dropped everyone who only sends (PC 2026-12-26)
ENGINE_RETRY_SECOND=ENGINE_RETRY_FIRST+'close_redundant_connections=false\n'
# The engine ran only 3 torrents at once and paused the rest of a race (libtorrent active_downloads; Elementum lifts it for memory storage only)
ENGINE_RETRY=ENGINE_RETRY_SECOND+'active_downloads=10\nactive_seeds=10\n'

def elementum_pc_retry(profile):
 """PC (2026-12-25): the engine tried a person again only after a minute (libtorrent min_reconnect_time, 60 s), so the second sender joined at about 60 s in three runs.
 The engine reads this file of its own; it is written only when missing or empty, so a person's own file stays. Retry numbers only: never an interface, proxy or DHT key.
 profile: Elementum's addon_data folder. -> True when written."""
 path=Path(profile)/'libtorrent.config'
 if path.exists() and path.read_bytes().replace(b'\r\n',b'\n').strip() not in (b'',ENGINE_RETRY_FIRST.strip().encode('ascii'),ENGINE_RETRY_SECOND.strip().encode('ascii')):return False
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_bytes(ENGINE_RETRY.encode('ascii'))
 return True

def embuary_service_off(profile):
 """Roadmap 1E.3: set script.embuary.helper's own `service` switch to false in the profile (Kodi reads it at the next
 start). Other settings in the file are kept. True once the file says false."""
 path=Path(profile)/'addon_data/script.embuary.helper/settings.xml'
 if path.exists():
  root=ET.fromstring(path.read_bytes())
  if root.tag!='settings':raise ValueError('Unexpected Embuary Helper settings file')
 else:
  root=ET.Element('settings',{'version':'2'})
 node=next((s for s in root.findall('setting') if s.get('id')=='service'),None)
 if node is None:node=ET.SubElement(root,'setting',{'id':'service'})
 node.attrib.pop('default',None);node.text='false'
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_name(path.name+'.tmp');tmp.write_bytes(b'<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'+ET.tostring(root,encoding='utf-8'));os.replace(tmp,path)
 return True

def umbrella_update_check_off(profile):
 """Umbrella checks its own repository for updates at every start (`general.checkAddonUpdates`). Set it false in its settings file, only when that file exists
 (a phone without Umbrella is left alone). Other settings are kept. True once the file says false."""
 path=Path(profile)/'addon_data/plugin.video.umbrella/settings.xml'
 if not path.exists():return False
 root=ET.fromstring(path.read_bytes())
 if root.tag!='settings':raise ValueError('Unexpected Umbrella settings file')
 node=next((x for x in root.findall('setting') if x.get('id')=='general.checkAddonUpdates'),None)
 if node is None:node=ET.SubElement(root,'setting',{'id':'general.checkAddonUpdates'})
 node.attrib.pop('default',None);node.text='false'
 tmp=path.with_name(path.name+'.tmp');tmp.write_bytes(b'<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'+ET.tostring(root,encoding='utf-8'));os.replace(tmp,path)
 return True

def phone_housekeeping(profile,elementum_setting=None,api=None):
 """Once per phone (owner's logs, ISSUE-070): errors Kodi logged at every start, each harmless but each costing time.
 - sources.xml and a home row from the Deck point at special://profile/media/... folders that do not exist here:
   create them (empty), so the row loads without "GetDirectory - Error getting ...".
 - TMDb Helper looks for players in addon_data/.../reconfigured_players: create it.
 - Elementum's UPnP / NAT-PMP / local service discovery fail on a phone ("no router found", "Can't assign requested
   address") and keep the radio busy: off.
 - Elementum's DHT (peer discovery) is off: AllDebrid does the torrenting, so this phone has no reason to announce itself (2026-11-23).
 - Elementum always shows its version list and waits for an answer (downloads asked nothing).
 - Kodi's Bonjour announcing is refused by iOS for this app (CFNetServiceRegister -72008): off.
 - Kodi's version check service (desktop release notices): off.
 Done once (marker), so a setting the owner turns back on stays on. Returns what was done."""
 profile=Path(profile);marker=profile/'addon_data'/ID/'housekeeping.json'
 try:done=set(json.loads(marker.read_text()).get('done',[]))
 except (OSError,ValueError,AttributeError):done=set()
 now=[]
 sources=profile/'sources.xml'
 if 'media_folders' not in done:
  try:
   for path in re.findall(r'<path[^>]*>\s*special://profile/(media/[^<]+?)/?\s*</path>',sources.read_text(encoding='utf-8')):
    folder=profile/path
    if '..' not in Path(path).parts and not folder.exists():folder.mkdir(parents=True,exist_ok=True)
  except OSError:pass
  now.append('media_folders')
 if 'tmdbhelper_players' not in done:
  (profile/'addon_data/plugin.video.themoviedb.helper/reconfigured_players').mkdir(parents=True,exist_ok=True);now.append('tmdbhelper_players')
 if 'elementum_network' not in done and elementum_setting:
  get,put=elementum_setting
  for key in ('disable_upnp','disable_natpmp','disable_lsd'):
   if get(key)!='true':put(key,'true')
  now.append('elementum_network')
 # Owner, 2026-12-06 (build 1069, iPhone 7 log): with no debrid service Kodi streams the torrent itself, and Elementum waited 60 s for the magnet's metadata and gave up
# ("Expired timeout for resolving magnet link"). The 2026-11-23 setting (DHT off, ISSUE-455) left a bare magnet with no way to find a single peer. DHT is switched back on, once;
# a setting the owner turns off again stays off. (Upload announcing is the price of peer-to-peer; the P2P VPN prompt is the protection, and debrid plays never touch it.)
 if 'elementum_dht_on' not in done and elementum_setting:
  get,put=elementum_setting
  if get('disable_dht')!='false':put('disable_dht','false')
  now.append('elementum_dht_on')
 # Owner (build-122): Download › episodes closed without the quality page. Elementum skips its version list when it
 # remembers an earlier pick for the title (use_cache_selection), when a torrent on the phone already holds the
 # episode (smart_episode_choose), and answers its own "use that one?" question Yes after 5 s (autoyes). Now it
 # always shows the Choose a version page and waits for an answer. Continue Watching keeps its own saved pick.
 if 'elementum_always_ask' not in done and elementum_setting:
  get,put=elementum_setting
  for key in ('use_cache_selection','smart_episode_choose','autoyes_enabled','silent_stream_start'):
   if get(key)!='false':put(key,'false')
  now.append('elementum_always_ask')
 # Kodi's version check service tells desktop users about new Kodi releases; on this sideloaded app it only adds a
 # Python service at every start (performance pass).
 if 'versioncheck' not in done and api:
  api('Addons.SetAddonEnabled',{'addonid':'service.xbmc.versioncheck','enabled':False});now.append('versioncheck')
 # Roadmap 1E.3: Embuary Helper's service (a fanart grabber, a widget-refresh timer and a player monitor that asks Kodi
 # for the audio tracks on every play) feeds properties that no part of the portrait skin or Arctic Fuse reads
 # (EmbuaryBackground*, EmbuaryWidgetUpdate, VideoPlayer.AudioCodec.N); its own switch turns the loop and monitor off.
 # Next start; a switch the owner turns back on stays on.
 if 'embuary_service' not in done:
  try:
   if embuary_service_off(profile):now.append('embuary_service')
  except (OSError,ValueError,ET.ParseError):pass
 if 'zeroconf' not in done and api:
  if 'error' not in api('Settings.SetSettingValue',{'setting':'services.zeroconf','value':False}):now.append('zeroconf')
 # Owner crash report (build 142, cpu_resource_fatal): iOS killed Kodi in the background for 91% CPU over 53 s; 7 of 12
 # samples were Kodi's WS-Discovery listener (Windows network/SMB discovery) spinning in the kernel. Nothing here
 # uses SMB; switching the setting off stops the listener at once.
 if 'wsdiscovery' not in done and api:
  if 'error' not in api('Settings.SetSettingValue',{'setting':'services.wsdiscovery','value':False}):now.append('wsdiscovery')
 # Owner, 2026-11-26 (source resilience): add-ons stay as they are. The owner's build 722 log shows eight add-ons updated from repositories, and Umbrella also
 # checks its own repository at every start; either could swap a known-good copy for an upstream one. Kodi is set to "notify, do not install" (Settings > Add-ons >
 # Updates changes it) and Umbrella's own check goes off. Once each; a choice the owner makes later stays.
 if 'addon_updates' not in done and api:
  if 'error' not in api('Settings.SetSettingValue',{'setting':'general.addonupdates','value':1}):now.append('addon_updates')
 if 'umbrella_update_check' not in done:
  try:
   if umbrella_update_check_off(profile):now.append('umbrella_update_check')
  except (OSError,ValueError,ET.ParseError):pass
 if now:
  marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text(json.dumps({'done':sorted(done|set(now))})+'\n')
 return now

def ensure_enabled(seed,profile,api):
 """After an app update: switch on bundled add-ons that are still off, such as dependencies a newer build added.
 Only for a completed setup, so a recovered (Estuary) profile stays as the owner left it."""
 state=Path(profile)/'addon_data'/ID;status=state/'status.json'
 if not status.exists() or json.loads(status.read_text()).get('status')!='COMPLETE':return []
 manifest=json.loads((Path(seed)/'seed-manifest.json').read_text());enabled=[]
 for addon in manifest['addons']:
  details=api('Addons.GetAddonDetails',{'addonid':addon,'properties':['enabled']})
  if 'error' in details or details['result']['addon']['enabled']:continue
  if api('Addons.SetAddonEnabled',{'addonid':addon,'enabled':True}).get('result')=='OK':enabled.append(addon)
 journal=state/'journal.json'
 if enabled and journal.exists():
  # Recovery disables what setup enabled; include these so it stays a full undo.
  record=json.loads(journal.read_text());record['enabled']=record.get('enabled',[])+[a for a in enabled if a not in record.get('enabled',[])];journal.write_text(json.dumps(record,indent=2))
 return enabled

def retry_initialization(profile,api):
 import uuid
 state=Path(profile)/'addon_data'/ID
 if (state/'journal.json').exists():
  try:json.loads((state/'journal.json').read_text())
  except ValueError:note('the last set-up was cut off while it wrote its own journal; starting anew')      # nothing readable says what to put back; it stays in the history
  else:restore(Path(profile),api,preserve_skin=True)
 archive=state.with_name(ID+'.history-'+uuid.uuid4().hex);archive.mkdir()
 for name in ('status.json','journal.json','backup'):
  if (state/name).exists():os.replace(state/name,archive/name)
 return archive


def initialize(seed,profile,api,fail_after=None,verify_skin=None,home=None,refresh=None):
 seed=Path(seed);profile=Path(profile)
 if '/.var/app/tv.kodi.Kodi' in str(profile.resolve()) or profile.is_symlink():raise ValueError('Original Deck/symlink refused')
 manifest=json.loads((seed/'seed-manifest.json').read_text());state=profile/'addon_data'/ID;status=state/'status.json'
 if status.exists():
  previous=json.loads(status.read_text())
  if previous['status']=='COMPLETE':
   # A completed legacy profile still needs the new writable product skin. Do not
   # replay its profile seed or touch its account and library configuration.
   product=[item for item in manifest.get('mutable_skins',[]) if item['id']==FUSE_ID]
   if product:stage_skins(seed,Path(home) if home is not None else profile.parent,product,refresh)
   return 'COMPLETE'
  if previous['status']=='FAILED; RECOVERED TO ESTUARY' and previous.get('seed')!=manifest['version']:
   import uuid
   # Retain old journals/backups/failure evidence before a revised, explicitly approved setup retry.
   archive=state.with_name(ID+'.history-'+uuid.uuid4().hex);archive.mkdir()
   for name in ('status.json','journal.json','backup'):
    if (state/name).exists():os.replace(state/name,archive/name)
  else:return previous['status']
 # Validate every input and all API availability before the first profile write.
 bodies={}
 for entry in manifest['files']:
  name=checked_name(entry['path']);data=(seed/name).read_bytes()
  if sha(data)!=entry['sha256']:raise ValueError('Seed hash mismatch')
  dest=profile/name
  if dest.is_symlink() or any(p.is_symlink() for p in dest.parents):raise ValueError('Profile symlink refused')
  bodies[name]=data
 states={}
 for addon in manifest['addons']:
  r=api('Addons.GetAddonDetails',{'addonid':addon,'properties':['enabled','version']})
  if 'error' in r:raise ValueError('Bundled add-on not registered: '+addon)
  states[addon]=r['result']['addon']['enabled']
 state.mkdir(parents=True,exist_ok=True);journal={'files':[],'enabled':[],'gui':{}}
 for name,data in bodies.items():
  if name=='guisettings.xml':continue
  dest=profile/name;entry={'path':name,'existed':dest.exists()}
  if dest.exists():
   original=read_settings(dest)[0] if is_settings(name) else dest.read_bytes();backup=state/'backup'/name;backup.parent.mkdir(parents=True,exist_ok=True);backup.write_bytes(original);entry['backup_sha256']=sha(original)
  journal['files'].append(entry)
 def save():
  write_whole(state/'journal.json',json.dumps(journal,indent=2));write_whole(status,json.dumps({'status':'IN PROGRESS','seed':manifest['version'],'phone_verified':False}))
 save()
 try:
  stage_skins(seed,Path(home) if home is not None else profile.parent,manifest.get('mutable_skins',[]),refresh)
  for name,data in bodies.items():
   if name=='guisettings.xml':continue
   dest=profile/name
   old=None
   if is_settings(name) and dest.exists():
    found,old=read_settings(dest)
    if old is None:
     if found:
      kept=state/'damaged'/(name+'.'+sha(found)[:12]);kept.parent.mkdir(parents=True,exist_ok=True);kept.write_bytes(found)
     # What it held when the set-up began is the next best; our own values only without that.
     backup=state/'backup'/name;old=parsed(backup.read_bytes()) if backup.exists() else None
     note('settings file %s, %s: %s'%('damaged' if found else 'empty','its earlier copy is used' if old is not None else 'our own values are used',name))
   if old is not None:
    incoming=ET.fromstring(data);mapping={e.get('id'):e for e in old.findall('setting')}
    for entry in incoming.findall('setting'):
     if entry.get('id') in mapping:
      if name=='addon_data/'+FUSE_ID+'/settings.xml':continue
      old.remove(mapping[entry.get('id')])
     old.append(entry)
    data=ET.tostring(old,encoding='utf-8')
   dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_name(dest.name+'.ios-seed-tmp');temp.write_bytes(data);os.replace(temp,dest)
   if fail_after=='files':raise RuntimeError('Injected setup failure')
  for addon,enabled in states.items():
   if enabled:continue
   # Persist intent before API mutation so recovery can undo an interrupted request.
   journal['enabled'].append(addon);save()
   if api('Addons.SetAddonEnabled',{'addonid':addon,'enabled':True}).get('result')!='OK':raise RuntimeError('Enable failed: '+addon)
  # Load the selected GUI preferences using Kodi's live API; never overwrite live guisettings.xml.
  gui=ET.fromstring(bodies['guisettings.xml'])
  for setting in gui.findall('setting'):
   key=setting.get('id')
   if key in {'lookandfeel.skin','input.enablemouse'}:continue # Hidden on iOS; native touch uses the platform input path.
   current=api('Settings.GetSettingValue',{'setting':key})
   if 'error' in current:raise RuntimeError('Unknown GUI setting: '+key)
   old=current['result']['value'];journal['gui'][key]=old;save();raw=setting.text or '';value=(raw.lower()=='true') if isinstance(old,bool) else int(raw) if isinstance(old,int) else raw
   if api('Settings.SetSettingValue',{'setting':key,'value':value}).get('result') is not True:raise RuntimeError('GUI preference failed: '+key)
  selected=api('Settings.GetSettingValue',{'setting':'lookandfeel.skin'})
  if 'error' in selected:raise RuntimeError('Cannot read selected skin')
  if selected['result']['value']!='skin.arctic.fuse.3':
   if api('Settings.SetSettingValue',{'setting':'lookandfeel.skin','value':'skin.arctic.fuse.3'}).get('result') is not True:raise RuntimeError('Skin activation failed')
  if verify_skin is not None and not verify_skin():raise RuntimeError('Fuse did not load or its confirmation was declined')
  write_whole(status,json.dumps({'status':'COMPLETE','seed':manifest['version'],'phone_verified':False}))
  return 'COMPLETE'
 except BaseException:
  restore(profile,api,preserve_skin=True);status.write_text(json.dumps({'status':'FAILED; RECOVERED TO ESTUARY','seed':manifest['version'],'phone_verified':False}));raise
