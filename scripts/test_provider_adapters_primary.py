"""Headless POV contracts plus actual entrypoints loaded from immutable official ZIP fixtures.

Set KODI_PROVIDER_INPUTS to the flat verified provider ZIP directory and KODI_REQUIRE_PROVIDER_FIXTURES=1
to make absence an error. Fixture source stays outside Git; no scraping implementation is vendored here.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast,concurrent.futures,contextlib,dataclasses,enum,hashlib,html,importlib.util,json,os,re,sys,threading,time,types,typing,unicodedata,unittest,zipfile
from pathlib import Path
from string import printable
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1];LIB=ROOT/'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0,str(LIB))
from provider_adapters import pov
FIXTURES=Path(os.environ.get('KODI_PROVIDER_INPUTS') or os.environ.get('KODI_PROVIDER_FIXTURES') or str(ROOT.parent/'scratch/provider-fallback/addons'))
REQUEST={'media_type':'episode','title':'Pilot','show_title':'Lanterns','year':'2026','imdb':'tt1234567','tmdb':'99','tvdb':'88','season':0,'episode':1,'aliases':['The Lanterns'],'purpose':'stream'}

class Cache:
 def __init__(self,values=None):self.values=dict(values or {});self.writes=[]
 def get(self,key,*args,**kwargs):return self.values.get(key)
 def set(self,key,value,*args,**kwargs):self.writes.append(key);self.values[key]=value

class Context:
 def __init__(self,modules=None,settings=None,session=None):
  self.modules=modules or {};self.settings=types.SimpleNamespace(getSetting=lambda key:(settings or {}).get(key,''))
  self.session=session;self.stopped=False;self.checks=0
 def import_module(self,name):return self.modules[name]
 def remaining(self):return 20
 def cancelled(self):return self.stopped
 def check(self):
  self.checks+=1
  if self.stopped:raise TimeoutError('Fixture cancelled')

def fixture_source(addon,relative):
 archive=next((folder/(addon+'.zip') for folder in (FIXTURES,FIXTURES.parent) if (folder/(addon+'.zip')).exists()),None)
 if archive is None:
  if os.environ.get('KODI_REQUIRE_PROVIDER_FIXTURES')=='1':raise AssertionError('Pinned provider fixture missing: '+addon)
  raise unittest.SkipTest('Pinned official provider ZIP fixtures not supplied')
 lock=json.loads((ROOT/'migration/provider-fallback/source-lock.json').read_text())
 metadata=next(spec for spec in lock['packages'] if spec['id']==addon)
 assert hashlib.sha256(archive.read_bytes()).hexdigest()==metadata['sha256']
 with zipfile.ZipFile(archive) as zipped:return zipped.read(addon+'/'+relative).decode('utf-8-sig')

def upstream(addon,relative,environment=None,names=None):
 source=fixture_source(addon,relative);tree=ast.parse(source)
 if names is None:tree.body=[node for node in tree.body if not isinstance(node,(ast.Import,ast.ImportFrom))]
 else:tree.body=[node for node in tree.body if (isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names)
                 or (isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id in names for target in node.targets))]
 name='fixture_'+addon.replace('.','_')+'_'+relative.replace('/','_').replace('.','_')
 module=types.ModuleType(name);sys.modules[name]=module
 module.__dict__.update(vars(typing));module.__dict__.update(environment or {})
 exec(compile(ast.fix_missing_locations(tree),relative,'exec'),module.__dict__)
 return module

class Contracts(unittest.TestCase):
 def test_pov_passes_original_title_ids_aliases_and_special_coordinates(self):
  seen=[]
  class Provider:
   hasEpisodes=True
   def sources(self,data,hosts):
    seen.append((data,hosts));return [dict(name='Lanterns.S00E01.1080p.mkv',quality='1080p',size=1.5,seeders=8,hash='a'*40,url='magnet:?xt=urn:btih:'+'a'*40)]
  ctx=Context({'pov':types.SimpleNamespace(sources=lambda:[('fixture',Provider)])})
  found=pov.search(REQUEST,ctx)
  self.assertEqual((seen[0][0]['tvshowtitle'],seen[0][0]['season'],seen[0][0]['episode']),('Lanterns','0','1'))
  self.assertEqual(seen[0][0]['aliases'],[{'title':'The Lanterns','country':''}]);self.assertEqual(seen[0][1],{})
  self.assertEqual(found[0]['size'],1.5);self.assertEqual(found[0]['resolver']['native']['provider'],'fixture');json.dumps(found)
 def test_pov_pack_parser_receives_its_native_shared_request_first(self):
  calls=[]
  class Provider:
   hasEpisodes=True;pack_capable=True
   def sources(self,*args):calls.append('sources');return []
   def sources_packs(self,*args):calls.append('packs');return []
  pov.search(dict(REQUEST,purpose='packs'),Context({'pov':types.SimpleNamespace(sources=lambda:[('fixture',Provider)])}))
  self.assertEqual(calls,['sources','packs'])
 def test_pov_discovery_never_imports_the_player_or_debrid_resolver(self):
  ctx=Context({'pov':types.SimpleNamespace(sources=lambda:[])})
  self.assertEqual(pov.search(REQUEST,ctx),[]);self.assertEqual(set(ctx.modules),{'pov'})
 def test_pov_resolve_only_selected_candidate_and_preserve_native_meta(self):
  chosen=[]
  class Source:
   def __init__(self,native,meta):chosen.append((native,meta))
   def resolve_sources(self):return 'https://fixture.invalid/selected.mkv'
  ctx=Context({'modules.debrid':types.SimpleNamespace(debrid_enabled=lambda:['alldebrid'],Source=Source)})
  candidate={'resolver':{'native':dict(url='magnet:?xt=urn:btih:'+'a'*40,hash='a'*40,scrape_provider='external'), 'request':REQUEST}}
  self.assertEqual(pov.resolve(candidate,ctx),'https://fixture.invalid/selected.mkv')
  self.assertEqual(chosen[0][0]['debrid'],'alldebrid');self.assertEqual(chosen[0][1]['season'],'0')
 def test_pov_no_native_account_returns_the_existing_torrent_pipeline_locator(self):
  magnet='magnet:?xt=urn:btih:'+'a'*40
  ctx=Context({'modules.debrid':types.SimpleNamespace(debrid_enabled=lambda:[])})
  self.assertEqual(pov.resolve({'resolver':{'native':{'url':magnet}}},ctx),magnet)
 def test_pov_deadline_interrupts_before_provider_discovery(self):
  ctx=Context();ctx.stopped=True
  with self.assertRaises(TimeoutError):pov.search(REQUEST,ctx)

class OfficialPOV(unittest.TestCase):
 def test_real_torrentio_provider_parses_fixture_and_filters_other_titles(self):
  log=types.SimpleNamespace(error=lambda *a,**k:None,log=lambda *a,**k:None,LOGERROR=4)
  clean=upstream('plugin.video.pov','lib/pov/modules/cleantitle.py',dict(re=re,html=html,log_utils=log))
  utils=upstream('plugin.video.pov','lib/pov/modules/source_utils.py',dict(re=re,unicodedata=unicodedata,Future=concurrent.futures.Future,
    printable=printable,thread=threading.Thread,cleantitle=clean,log_utils=log,homeWindow=lambda:types.SimpleNamespace(getProperty=lambda key:''),
    jsloads=json.loads,setSetting=lambda *a:None,getSetting=lambda *a,**k:'false',Undesirables=object))
  seen=[]
  class Session:
   def request(self,method,url,**kwargs):
    seen.append(url)
    return types.SimpleNamespace(text=json.dumps({'streams':[{'infoHash':'a'*40,'title':'Lanterns.S00E01.1080p.WEB.mkv\n👤 12 💾 1.50 GB'},
                                                           {'infoHash':'b'*40,'title':'Other.Show.S00E01.1080p.mkv\n👤 4 💾 2 GB'}]}))
  client=types.SimpleNamespace(randomagent=lambda:'Fixture',session=Session())
  native=upstream('plugin.video.pov','lib/pov/torrentio.py',dict(re=re,Lock=threading.Lock,jsloads=json.loads,client=client,source_utils=utils))
  native.source.clear_all()
  ctx=Context({'pov':types.SimpleNamespace(sources=lambda:[('torrentio',native.source)])})
  found=pov.search(REQUEST,ctx)
  self.assertEqual(len(found),1);self.assertEqual(found[0]['torrent_hash'],'a'*40)
  self.assertEqual((found[0]['quality'],found[0]['size'],found[0]['seeders']),('1080p',1.5,12))
  self.assertEqual(seen,['https://torrentio.strem.fun/stream/series/tt1234567:0:1.json'])
 def test_real_selected_source_resolver_receives_exact_special_episode(self):
  calls=[]
  class API:
   defaults_to_cloud=False
   def parse_magnet_pack(self,*args):return [{'torrent_id':'fixture','filename':'Lanterns.S00E01.1080p.mkv','size':10,'link':'chosen'},
                                           {'torrent_id':'fixture','filename':'Lanterns.S00E02.1080p.mkv','size':20,'link':'wrong'}]
   def unrestrict_link(self,key):calls.append(key);return 'https://fixture.invalid/'+key+'.mkv'
  parsed=__import__('urllib.parse',fromlist=['unquote'])
  functions=upstream('plugin.video.pov','resources/lib/modules/source_utils.py',
    dict(re=re,unicodedata=unicodedata,printable=printable,unescape=html.unescape,unquote=parsed.unquote,
         kodi_utils=types.SimpleNamespace(supported_media=lambda:'.mkv|.mp4')),
    names={'SEAS_EP_REGEX','seas_ep_filter','clean_title','strip_non_ascii_and_unprintable','extras_filter','supported_video_extensions'})
  log=types.SimpleNamespace(local_string=lambda *a:'',get_setting=lambda *a:'',show_busy_dialog=lambda:None,hide_busy_dialog=lambda:None,confirm_dialog=lambda *a:False,select_dialog=lambda *a:None,logger=lambda *a:None)
  settings=types.SimpleNamespace(store_resolved_torrent_to_cloud=lambda *a:False,store_resolved_usenet_to_cloud=lambda *a:False)
  native=upstream('plugin.video.pov','resources/lib/modules/debrid.py',dict(kodi_utils=log,settings=settings,metadata=types.SimpleNamespace(get_title=lambda meta:meta['title']),
    default_external_scrapers=('external',),default_internal_scrapers=(),import_debrid=lambda name:API(),Thread=threading.Thread,json=json),names={'Source'})
  candidate={'resolver':{'native':{'url':'magnet:?xt=urn:btih:'+'a'*40,'hash':'a'*40,'scrape_provider':'external'},'request':REQUEST}}
  with patch.dict(sys.modules,{'modules.source_utils':functions}):
   result=pov.resolve(candidate,Context({'modules.debrid':types.SimpleNamespace(Source=native.Source,debrid_enabled=lambda:['alldebrid'])}))
  self.assertEqual(result,'https://fixture.invalid/chosen.mkv');self.assertEqual(calls,['chosen'])

if __name__=='__main__':unittest.main()
