"""Build a credential-free review bundle from pinned public add-on archives.
Runs in isolated CI with network access; never reads original Kodi/account state.
"""
import argparse,ast,concurrent.futures,hashlib,io,json,re,shutil,sys,time,urllib.error,urllib.request,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from import_runtime.safe_import import archive_files,validate_bundle,digest,ImportFailure
ROOT=Path(__file__).resolve().parents[1]
CORE_NATIVE={'script.module.pil','inputstream.adaptive'}

def deterministic_zip(files):
 data=io.BytesIO()
 with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,body in sorted(files.items()):
   i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.create_system=3;i.external_attr=0o100644<<16;i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,body)
 return data.getvalue()

def fetch(url,attempts=4,wait=time.sleep):
 """Download over HTTPS. Network errors (Kodi's mirror timing out or resetting the connection, a runner losing
 its network for a moment) are retried with growing pauses; HTTP errors such as 404 are not."""
 for attempt in range(attempts):
  try:
   request=urllib.request.Request(url,headers={'User-Agent':'Kodi-iOS-reviewed-import/1'})
   with urllib.request.urlopen(request,timeout=90) as r:
    if not r.geturl().startswith('https://'):raise RuntimeError('HTTPS redirect required')
    return r.read()
  except urllib.error.HTTPError:raise
  except (urllib.error.URLError,OSError):
   if attempt==attempts-1:raise
   wait(5*2**attempt)

def acquire(source,primary=None,get=None):
 """The archive of `source`, verified by its own pin (Git blob, sha256, or the publisher's mirror digest). When the upstream address fails, the kept copy
 (source_mirror, release third-party-sources-1) is used instead and must pass the same check; every verified download is kept for the next emergency."""
 import source_mirror as mirror
 primary=primary or fetch;get=get or fetch
 def check(data):
  if source.get('git_blob_sha'):
   actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest();assert actual==source['git_blob_sha'],'Public Git blob mismatch'
  elif source.get('sha256'):assert digest(data)==source['sha256'],'Published digest mismatch'
  else:
   # Kodi's official mirror publishes a digest beside each archive; a kept copy is checked against the table kept with it instead.
   html=primary(source['url']+'?mirrorlist').decode()
   flat=re.sub('<[^>]*>',' ',html)
   match=re.search(r'SHA256\s*([0-9a-f]{64})',flat,re.I)
   assert match and digest(data)==match[1].lower(),'Publisher mirror digest missing/mismatched'
 pinned=bool(source.get('git_blob_sha') or source.get('sha256'))
 def fresh(url):
  data=primary(url);check(data);return data
 try:data=fresh(source['url']);kept=False
 except Exception as upstream:
  print('source %s: upstream failed (%s: %s); trying the kept copy'%(source['id'],type(upstream).__name__,str(upstream)[:100]),flush=True)
  data=mirror.mirrored(source['url'],get,check if pinned else None);kept=True
 if not kept:mirror.keep(mirror.asset_name(source['url']),data)
 return data

def patch_listitem_tools(files,prefix):
 """ISSUE-239 (owner logs 1ae21097, a1729c16: "EXCEPTION: Window id does not exist" just after a page closed, from TMDb
 Helper's thread): its list-item monitor empties its list on the window it last saw, which was the page that just
 closed; the exception is caught, but Kodi logs it. The window is checked first. Skipped, not failed, if it changes."""
 tools=prefix+'resources/tmdbhelper/lib/monitor/listitemtools.py'
 if tools not in files:return None
 text=files[tools].decode();old='            _win = xbmcgui.Window(window_id or self.cur_window)  # Note get _win separate from _lst\n'
 if text.count(old)!=1:return None
 text=text.replace(old,"            if not xbmc.getCondVisibility('Window.IsVisible(%d)' % int(window_id or self.cur_window or 0)):\n"
                   "                return  # KODI-IOS: the window has closed\n"+old)
 if '\nimport xbmc\n' not in '\n'+text:text='import xbmc\n'+text
 files[tools]=text.encode()
 return 'TMDb Helper no longer touches a window that has just closed (no "Window id does not exist" in the log)'

def patch_helper(files,id):
 """Our changes to TMDb Helper's own files. A file whose text no longer fits stops the build: 6.22 came with Windows line endings and four of these would have been left out without a word."""
 changes=[];missed=[];prefix=id+'/'
 for name in files:
  if name.endswith(('.py','.xml','.po')):files[name]=files[name].replace(b'\r\n',b'\n')
 xmlpath=prefix+'addon.xml';root=ET.fromstring(files[xmlpath]);root.set('version',root.get('version')+'+ios.1')
 root.find('requires').append(ET.Element('import',{'addon':'plugin.video.kodi.ios.watch','version':'1.0.0'}))
 # Owner (build-136): every row and page waited 2-3 s on the phone while a fresh Python interpreter imported TMDb
 # Helper for each list. Kodi keeps one interpreter alive between calls when the plugin allows it.
 for source in root.iter('extension'):
  if source.get('point')=='xbmc.python.pluginsource':
   reuse=source.find('reuselanguageinvoker')
   if reuse is None:reuse=ET.SubElement(source,'reuselanguageinvoker')
   reuse.text='true';changes.append('Python interpreter reused between TMDb Helper lists (no 2-3 s start per row or page)')
 ET.indent(root);files[xmlpath]=ET.tostring(root,encoding='utf-8')+b'\n'
 player=prefix+'resources/tmdbhelper/lib/player/dialog/player.py';text=files[player].decode();tree=ast.parse(text)
 methods=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='get_player'];assert len(methods)==1
 n=methods[0];lines=text.splitlines(keepends=True);indent=' '*(n.col_offset+4)
 replacement=lines[n.lineno-1]+indent+'from ios_watch_dialog import choose_player\n'+indent+'selected = choose_player(self)\n'+indent+'return self.set_resolver(selected) if selected else None\n'
 lines[n.lineno-1:n.end_lineno]=[replacement];files[player]=''.join(lines).encode();changes.append('Movie/episode resolver always requests explicit native Kodi watch choice before selecting a backend')
 # Roadmap 1C.3 (owner logs: "GetDirectory - Error getting .../plugin.video.themoviedb.helper/resources/players/" twice on
 # every play): the add-on ships without that folder; an empty one (a note file) ends the failed reads.
 players_note=prefix+'resources/players/README.txt'
 if not any(name.startswith(prefix+'resources/players/') for name in files):
  files[players_note]=b'Kodi iOS: players are configured by the Kodi iOS watch add-on; this folder exists so TMDb Helper finds it.\n'
  changes.append('Empty resources/players folder (no failed directory reads on every play)')
 # Roadmap 1C.2: a copy already on the phone or Drive plays before TMDb Helper fetches details and builds players.
 router=prefix+'resources/tmdbhelper/lib/items/router.py'
 if router in files:
  text=files[router].decode()
  old='        play_player(handle=self.handle if self.handle != -1 else None, **self.params)';assert text.count(old)==1
  files[router]=text.replace(old,'        from ios_watch_dialog import fast_copy, play_over\n        try:\n            if fast_copy(self.handle if self.handle != -1 else None, self.params):\n                return\n    '+old+'\n        finally:\n            play_over()').encode()
  changes.append('A downloaded copy plays before TMDb Helper builds its player list (no 1-2 s details fetch)')
 # Roadmap 1C.4: the service asks (RunPlugin ... info=ios_warm) for the details of titles on screen, so TMDb Helper has
 # them cached when Play is tapped. Skipped, not failed, if a later TMDb Helper changes this method.
 if router in files:
  text=files[router].decode()
  old="        if self.params.get('info') == 'play':\n            return self.play_player()\n"
  if text.count(old)==1:
   files[router]=text.replace(old,"        if self.params.get('info') == 'ios_warm':\n            from ios_watch_dialog import warm_details\n            return warm_details(self.params)\n"+old).encode()
   changes.append('Details of titles on screen are fetched in the background (Play needs no network wait)')
  else:missed.append('background details (router.py)')
  # Roadmap 3.5: every list TMDb Helper builds is counted for the one-minute performance line.
  text=files[router].decode()
  old="        self.get_held_directory()\n"
  if text.count(old)==1:
   files[router]=text.replace(old,"        from ios_watch_dialog import count_run\n        count_run('tmdb')\n"+old).encode()
   changes.append('TMDb Helper list runs are counted for the one-minute performance line')
  else:missed.append('list counter (router.py)')
 # Owner log 29e3b520 (iPhone 16, build 1072): every play sat 2.0 s between TMDb Helper's "Resolving..." and our plugin
 # starting. PlayerReUpdateListing.run waits a fixed 2 s "for kodi to update container properly" before it checks the
 # folder path; our own_play never rewrites the container, so the wait is dead time.
 reupdate=prefix+'resources/tmdbhelper/lib/player/action/reupdate.py'
 if reupdate in files:
  text=files[reupdate].decode();old='        self.xbmc_monitor.waitForAbort(2)  # Wait a moment for kodi to update container properly\n'
  if text.count(old)==1:
   files[reupdate]=text.replace(old,'        # KODI-IOS: the fixed 2 s wait removed; the folder path is compared at once.\n').encode()
   changes.append('No fixed 2 s wait before every play (TMDb Helper re-update listing)')
  else:missed.append('2 s wait (reupdate.py)')
 # Desktop rig, 2026-12-28: a start without internet left Home's big picture and four rows empty for six hours after it was back, because the empty answers were kept like real ones.
 kept=prefix+'resources/tmdbhelper/lib/items/directories/lists_default.py'
 if kept in files:
  text=files[kept].decode();old='        return self.get_uncached_items(*args, **kwargs)\n'
  if text.count(old)==1:
   files[kept]=text.replace(old,'        found = self.get_uncached_items(*args, **kwargs)\n        return found if (found.get(\'items\') if isinstance(found, dict) else found) else None  # KODI-IOS: an empty answer (no internet) is never kept\n').encode()
   changes.append('A list that came back empty (no internet) is asked again, not kept for six hours')
  else:missed.append('empty lists (lists_default.py)')
 change=patch_listitem_tools(files,prefix)
 if change:changes.append(change)
 elif prefix+'resources/tmdbhelper/lib/monitor/listitemtools.py' in files:missed.append('closed window (listitemtools.py)')
 assert not missed,'TMDb Helper changed, look at patch_helper: '+', '.join(missed)
 item=prefix+'resources/tmdbhelper/lib/items/listitem.py';text=files[item].decode();old='        return BuildURL(self.path, **self.params).url';assert text.count(old)==1
 files[item]=text.replace(old,'        from ios_watch_routes import wrap_item\n        return wrap_item(self, BuildURL(self.path, **self.params).url)').encode();changes.append('TV show routes open watch/episode options; original metadata/art/context entries remain')
 return files,changes

def source_files(data,source):
 # Trakt 3.9.0 ships es_mx and es_MX translations with different bytes.
 # Follow Kodi's documented lowercase language layout; preserve the canonical translation.
 normalizations=[]
 if source['id']=='script.trakt':
  import copy
  output=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(data)) as zin,zipfile.ZipFile(output,'w') as zout:
   assert sum(i.file_size for i in zin.infolist())<=2_000_000_000,'Source archive exceeds limit'
   names=set(zin.namelist())
   for info in zin.infolist():
    name=info.filename;body=zin.read(info)
    match=re.fullmatch(r'(script\.trakt/resources/language/)(resource\.language\.[A-Za-z_]+)(/strings\.po)',name)
    if match and match[2]!=match[2].lower():
     canonical=match[1]+match[2].lower()+match[3]
     normalizations.append({'source_path':name,'canonical_path':canonical,'source_sha256':digest(body),'policy':'Prefer existing lowercase translation; otherwise rename language folder to lowercase'})
     if canonical in names:continue
     info=copy.copy(info);info.filename=canonical
    zout.writestr(info,body)
  data=output.getvalue()
 return archive_files(data,allow_identical_duplicates=True),normalizations

def clean_addon(data,source):
 original,normalizations=source_files(data,source);id=source['id'];files={};dropped=[]
 # Some publisher ZIPs have a versioned directory or macOS packaging metadata.
 roots=[]
 for name,b in original.items():
  if Path(name).name!='addon.xml' or len(Path(name).parts)>2:continue
  try:manifest=ET.fromstring(b)
  except ET.ParseError:continue
  if manifest.get('id')==id and manifest.get('version')==source['version']:roots.append(name[:-len('addon.xml')])
 assert len(roots)==1,'Expected one matching manifest root for '+id+': '+str(sorted({x.split('/')[0] for x in original}))
 archive_root=roots[0]
 for archive_name,b in original.items():
  if archive_name.split('/')[0]=='__MACOSX' or Path(archive_name).name=='.DS_Store':dropped.append(archive_name);continue
  assert archive_name.startswith(archive_root),'Unexpected archive sibling for '+id+': '+archive_name
  name=id+'/'+archive_name[len(archive_root):]
  parts=Path(name).parts
  if any(x.startswith('.') or x in {'__pycache__','tests','test'} for x in parts[1:]) or Path(name).suffix in {'.pyc','.pyo'}:
   dropped.append(name);continue
  if id=='skin.arctic.fuse.3' and Path(name).name=='script-skinvariables-generator-includes-.xml':
   dropped.append(name);continue
  assert not any(x in {'userdata','addon_data'} for x in parts),'Private state path in source archive'
  files[name]=b
 xml=ET.fromstring(files[id+'/addon.xml']);assert xml.get('id')==id and xml.get('version')==source['version'],'Source manifest/version mismatch'
 patches=[]
 if id=='plugin.video.themoviedb.helper':files,patches=patch_helper(files,id)
 for name,b in files.items():
  if name.endswith('.py'):ast.parse(b.decode('utf-8-sig'),feature_version=(3,11))
 version=ET.fromstring(files[id+'/addon.xml']).get('version')
 return deterministic_zip(files),version,{'id':id,'source_version':source['version'],'import_version':version,'source_url':source['url'],'source_sha256':digest(data),'sanitized_archive_sha256':None,'dropped_cache_test_files':len(dropped),'language_normalizations':normalizations,'patches':patches}

def select_drive_source(content,repo):
 prefix=next(iter(content)).split('/')[0]+'/'
 selected={}
 for f in repo['files']:
  # GitHub archives honor upstream export-ignore for tests and repository metadata.
  if f['path'].split('/')[0].startswith('.') or f['path'].startswith('tests/'):continue
  b=content[prefix+f['path']]
  assert len(b)==f['bytes'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==f['git_blob_sha'],'Drive payload blob mismatch'
  selected[repo['addon_id']+'/'+f['path']]=b
 return selected

def drive_archives(output):
 lock=json.loads((ROOT/'migration/google-drive/source-lock.json').read_text());results=[]
 for repo in lock['repositories']:
  raw=fetch('https://github.com/'+repo['repository']+'/archive/'+repo['commit']+'.zip')
  content=archive_files(raw);selected=select_drive_source(content,repo)
  results.append((repo['addon_id'],repo['version'],deterministic_zip(selected),{'id':repo['addon_id'],'source_commit':repo['commit'],'git_tree_payload_files_verified':len(selected),'repository_metadata_and_tests_excluded':True}))
 return results

def build(output,foundation_report):
 output=output.resolve();assert not output.exists(),'Fresh output required'
 assert not output.is_relative_to(ROOT),'Archives stay outside Git'
 output.mkdir(parents=True)
 plan=json.loads((ROOT/'migration/ios/addon-plan.json').read_text());jurial={s['id']:s for s in json.loads((ROOT/'migration/import-inputs/jurial-sources.json').read_text())}
 sources=[]
 for a in plan['addons']:
  id=a['id']
  if id.startswith(('xbmc.','kodi.')) or id in CORE_NATIVE or id in {'plugin.googledrive','script.module.clouddrive.common'} or (ROOT/'migration/import-overlays'/id).is_dir():continue
  if id=='plugin.video.themoviedb.helper':base=a['source_version_candidate'].split('+')[0]
  else:base=a['source_version_candidate']
  if id in jurial:sources.append(jurial[id])
  else:sources.append({'id':id,'version':base,'url':'https://mirrors.kodi.tv/addons/omega/'+id+'/'+id+'-'+base+'.zip','kind':'zip','origin':'Official Kodi Omega archive and published mirror checksum'})
 acquired=[];failures=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  pending={pool.submit(acquire,s):s for s in sources}
  for future in concurrent.futures.as_completed(pending):
   s=pending[future]
   try:acquired.append((s,future.result()))
   except Exception as e:failures.append({'id':s['id'],'url':s['url'],'error_type':type(e).__name__,'error':str(e)[:240]})
 if failures:
  (output/'acquisition-failures.json').write_text(json.dumps(failures,indent=2)+'\n');print(json.dumps({'acquisition_failures':failures}));raise RuntimeError('Source acquisition incomplete; no complete import artifact created')
 payload={};entries=[];provenance=[]
 def add(path,data,kind,**kw):payload[path]=data;entries.append({'path':path,'kind':kind,'bytes':len(data),'sha256':digest(data),**kw})
 for source,data in sorted(acquired,key=lambda x:x[0]['id']):
  try:archive,ver,receipt=clean_addon(data,source)
  except Exception as error:
   failure={'id':source['id'],'error_type':type(error).__name__,'error':str(error),'source_url':source['url']}
   (output/'source-layout-failure.json').write_text(json.dumps(failure,indent=2)+'\n');print(json.dumps(failure));raise
  receipt['sanitized_archive_sha256']=digest(archive);provenance.append(receipt)
  add('addons/'+source['id']+'-'+ver+'.zip',archive,'addon',addon_id=source['id'],version=ver)
 for id,ver,data,receipt in drive_archives(output):
  provenance.append(receipt);add('addons/'+id+'-'+ver+'.zip',data,'addon',addon_id=id,version=ver)
 for directory in sorted((ROOT/'migration/import-overlays').iterdir()):
  if not directory.is_dir():continue
  content={directory.name+'/'+p.relative_to(directory).as_posix():p.read_bytes() for p in directory.rglob('*') if p.is_file()};root=ET.fromstring(content[directory.name+'/addon.xml']);ver=root.get('version')
  add('addons/'+directory.name+'-'+ver+'.zip',deterministic_zip(content),'addon',addon_id=directory.name,version=ver)
 for p in sorted((ROOT/'migration/ios/userdata').rglob('*')):
  if p.is_file():add('configuration/userdata/'+p.relative_to(ROOT/'migration/ios/userdata').as_posix(),p.read_bytes(),'configuration')
 provided=json.loads(foundation_report.read_text());provided={id:{'version':values[0]['version'],'origin':'Verified official iOS foundation'} for id,values in provided['found'].items()}
 ids=[e['addon_id'] for e in entries if e['kind']=='addon']
 manifest={'schema':1,'addon_ids':ids,'files':entries,'provided_addons':provided,'primary_elementum_ios_engine_built':False,'owner_credentials_or_personal_media_added':False,'device_import_tested':False,'skin_activation':'Defer selecting Arctic Fuse until new addons have been enabled through Kodi; no direct addon SQLite edits'}
 for tool in [ROOT/'scripts/import_profile.py',ROOT/'scripts/import_runtime/__init__.py',ROOT/'scripts/import_runtime/safe_import.py']:
  rel=tool.relative_to(ROOT/'scripts').as_posix();add('tools/'+rel,tool.read_bytes(),'tool')
 add('INSTALL.md',(ROOT/'docs/iphone-import.md').read_bytes(),'documentation')
 payload['manifest.json']=json.dumps(manifest,indent=2).encode()+b'\n'
 bundle=output/'Kodi-iOS-Customized-Import.zip';bundle.write_bytes(deterministic_zip(payload));sha=digest(bundle.read_bytes())
 validate_bundle(bundle,sha)
 report={'filename':bundle.name,'sha256':sha,'bytes':bundle.stat().st_size,'addon_packages':len(ids),'addon_ids':ids,'configuration_files':sum(e['kind']=='configuration' for e in entries),'provided_dependencies':provided,'provenance':provenance,'integrity_and_closure_passed':True,'native_engine_included':False,'owner_credentials_included':False,'device_tested':False}
 (output/'import-review-report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in {'provenance','provided_dependencies'}}))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--foundation-report',type=Path,required=True);a=p.parse_args();build(a.output,a.foundation_report)
