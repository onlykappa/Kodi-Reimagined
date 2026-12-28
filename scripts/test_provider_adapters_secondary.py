"""Secondary adapter contracts plus hash-checked upstream API fixtures (no real accounts/network/playback).

Set PROVIDER_FIXTURES to the pinned extraction parent used by scripts/provider_addons.py for upstream checks.
The class bodies are compiled directly from verified upstream ZIPs; scraper/resolver methods are not copied here.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast,hashlib,importlib.util,json,os,sys,tempfile,types,unittest,zipfile
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'))
from provider_adapters import prism,otaku

FIXTURES=Path(os.environ.get('PROVIDER_FIXTURES','/workspace/scratch/provider-fallback'))
MOVIE={'media_type':'movie','title':'Heat','year':1995,'imdb':'tt0113277','tmdb':'949','quality':'1080p'}
EPISODE={'media_type':'episode','title':'Episode two','show_title':'Example Show','year':2020,'imdb':'tt123','tmdb':'100','season':2,'episode':2,'quality':'1080p'}
NATIVE={'release_title':'Heat.1995.1080p.mkv','url':'https://media.example/heat.mkv','quality':'1080p','size':4,'direct':True,'debrid':''}

class Context:
 def __init__(self,modules=None):
  self.modules=modules or {};self.stopped=False;self.addon_id='fixture';self.addon_path='/fixture';self.profile='/private'
  self.import_module=mock.Mock(side_effect=lambda name:self.modules[name]);self.settings=mock.Mock()
 def check(self):
  if self.stopped:raise RuntimeError('cancelled')
 def cancelled(self):return self.stopped
 def remaining(self):return 7.25

def upstream_class(package,relative,name,namespace=None):
 """Read real code only after checking its official package digest against the repository's immutable lock."""
 lock=json.loads((ROOT/'migration/provider-fallback/source-lock.json').read_text())
 expected=next(p for p in lock['packages'] if p['id']==package)
 archive=FIXTURES/(package+'.zip')
 if not archive.is_file():raise unittest.SkipTest('Pinned upstream fixture ZIP is not staged: '+package)
 if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected['sha256']:raise AssertionError('Upstream fixture checksum differs')
 with zipfile.ZipFile(archive) as source:
  matches=[p for p in source.namelist() if p.endswith('/'+relative)]
  if len(matches)!=1:raise AssertionError('Upstream fixture path is ambiguous')
  tree=ast.parse(source.read(matches[0]).decode('utf-8-sig'))
 node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==name)
 globals_={'__name__':'upstream_fixture','BrowserBase':object,**(namespace or {})}
 exec(compile(ast.Module(body=[node],type_ignores=[]),matches[0],'exec'),globals_)
 return globals_[name]

class PrismContract(unittest.TestCase):
 def setup_search(self,result):
  globals_=types.SimpleNamespace(ADDON_ID='plugin.video.prism',abort_requested=lambda:False,cancel_playback=mock.Mock(),notification=mock.Mock())
  scraper=mock.Mock();scraper.get_sources.return_value=result;scraper.window=types.SimpleNamespace(silent=False)
  module=types.SimpleNamespace(Sources=mock.Mock(return_value=scraper))
  context=Context({'resources.lib.modules.globals':types.SimpleNamespace(g=globals_),'resources.lib.modules.getSources':module})
  return context,globals_,scraper,module
 def test_silent_search_cannot_start_cache_assist_and_serializes_native_sets(self):
  source={'type':'torrent','hash':'abc','release_title':'Heat.1995.1080p','quality':'1080p','size':2048,'info':{'HEVC'},'seeds':7}
  context,g,scraper,module=self.setup_search(([],[source],{}));original=g.cancel_playback
  def run():
   self.assertTrue(scraper.silent);self.assertTrue(scraper.window.silent);self.assertEqual(scraper.timeout,7.25)
   scraper._build_cache_assist();g.cancel_playback();g.notification('ignored');return [],[source],{}
  scraper.get_sources.side_effect=run
  with mock.patch.object(prism,'_providers') as providers:result=prism.search(MOVIE,context)
  providers.assert_called_once();self.assertIs(g.cancel_playback,original);original.assert_not_called()
  self.assertEqual(result[0]['size'],2);self.assertEqual(result[0]['seeders'],7);self.assertEqual(result[0]['resolver']['source']['info'],['HEVC'])
  scraper._send_provider_stop_event.assert_called_once();json.dumps(result)
 def test_resolver_explicitly_forbids_manual_selection_and_unwraps_tuple(self):
  resolver=mock.Mock();resolver.resolve_single_source.return_value=('https://media.example/movie.mkv','Heat')
  g=types.SimpleNamespace(ADDON_ID='plugin.video.prism',abort_requested=lambda:False)
  context=Context({'resources.lib.modules.globals':types.SimpleNamespace(g=g),'resources.lib.modules.resolver':types.SimpleNamespace(Resolver=lambda:resolver)})
  source={'type':'torrent'};meta=prism._metadata(EPISODE)
  self.assertEqual(prism.resolve({'resolver':{'source':source,'metadata':meta}},context),'https://media.example/movie.mkv')
  resolver.resolve_single_source.assert_called_once_with(source,meta,pack_select=False,silent=True,allow_manual_prompt=False)
 def test_the_apps_account_is_seen_past_prisms_own_settings_file_and_only_while_it_works(self):
  hot=types.SimpleNamespace(get_hot_setting=lambda key,default=None:{'alldebrid.enabled':'false','general.timeout':'30'}.get(key));original=hot.get_hot_setting
  context=Context({'resources.lib.modules.settings_hot_cache':hot})
  answers={'alldebrid.enabled':'true','alldebrid.apikey':'synthetic'}
  context.settings=types.SimpleNamespace(token='synthetic',keys={'alldebrid.apikey':None,'alldebrid.enabled':'enabled'},getSetting=answers.get)
  with prism._account(context):
   self.assertEqual([hot.get_hot_setting(k) for k in ('alldebrid.enabled','alldebrid.apikey','general.timeout')],['true','synthetic','30'])
  self.assertIs(hot.get_hot_setting,original)
  context.settings.token=''
  with prism._account(context):self.assertEqual(hot.get_hot_setting('alldebrid.enabled'),'false')
 def test_bundle_copy_preserves_existing_provider_files(self):
  with tempfile.TemporaryDirectory() as tmp:
   source=Path(tmp)/'source';target=Path(tmp)/'target';source.mkdir();target.mkdir()
   (source/'existing.py').write_text('new');(source/'new.py').write_text('new');(target/'existing.py').write_text('owner')
   prism._copy_missing(source,target,Context())
   self.assertEqual((target/'existing.py').read_text(),'owner');self.assertEqual((target/'new.py').read_text(),'new')
 def pack(self,tmp,installed,record='a4kScrapers.json'):
  source,user=Path(tmp)/'app',Path(tmp)/'user';meta={'name':'a4kScrapers','version':'2.99.199'}
  for root,text in ((source,'new'),(user,'old')):
   for folder in ('providers','providerModules'):
    (root/folder/'a4kScrapers').mkdir(parents=True);(root/folder/'a4kScrapers/one.py').write_text(text)
  (user/'providers/a4kScrapers/gone.py').write_text('old');(user/'providers/other').mkdir();(user/'providers/other/x.py').write_text('theirs')
  path=user/'providerMeta'/record;path.parent.mkdir(parents=True);path.write_text(json.dumps({'name':'a4kScrapers','version':installed}))
  return source,user,meta,path
 def read(self,user):return [(user/folder/'a4kScrapers/one.py').read_text() for folder in ('providers','providerModules')]
 def test_a_newer_pack_from_the_app_takes_the_place_of_the_older_one_as_a_whole(self):
  for record in ('a4kScrapers.json','a4kScrapers/meta.json'):      # seeded by the app, or installed through Prism itself
   with self.subTest(record=record),tempfile.TemporaryDirectory() as tmp:
    source,user,meta,path=self.pack(tmp,'2.99.130',record)
    self.assertTrue(prism._replace_older(source,user,meta,Context()));self.assertEqual(self.read(user),['new','new'])
    self.assertFalse((user/'providers/a4kScrapers/gone.py').exists());self.assertEqual((user/'providers/other/x.py').read_text(),'theirs')
    self.assertEqual(json.loads(path.read_text())['version'],'2.99.199');self.assertEqual([p.name for p in user.iterdir() if p.name.startswith('.')],[])
    self.assertFalse(prism._replace_older(source,user,meta,Context()))
 def test_the_same_or_a_newer_or_an_unreadable_pack_is_left_alone(self):
  for installed in ('2.99.199','2.100.1',''):
   with self.subTest(installed=installed),tempfile.TemporaryDirectory() as tmp:
    source,user,meta,_=self.pack(tmp,installed);self.assertFalse(prism._replace_older(source,user,meta,Context()));self.assertEqual(self.read(user),['old','old'])
 def test_a_swap_that_fails_half_way_brings_the_older_pack_back(self):
  with tempfile.TemporaryDirectory() as tmp:
   source,user,meta,path=self.pack(tmp,'2.99.130');real=os.replace
   def replace(a,b):
    if Path(a).name=='.app-new-providerModules':raise PermissionError('in use')
    return real(a,b)
   with mock.patch.object(prism.os,'replace',replace):self.assertFalse(prism._replace_older(source,user,meta,Context()))
   self.assertEqual(self.read(user),['old','old']);self.assertTrue((user/'providers/a4kScrapers/gone.py').exists());self.assertEqual(json.loads(path.read_text())['version'],'2.99.130')
   self.assertTrue(prism._replace_older(source,user,meta,Context()));self.assertEqual(self.read(user),['new','new'])
 def test_uncached_results_are_not_offered_and_cancel_is_not_an_empty_result(self):
  context,g,scraper,module=self.setup_search(([],[{'type':'torrent (uncached)'}],{}))
  with mock.patch.object(prism,'_providers'):self.assertEqual(prism.search(MOVIE,context),[])
  context.stopped=True
  with self.assertRaisesRegex(RuntimeError,'cancelled'):prism.search(MOVIE,context)

class OtakuContract(unittest.TestCase):
 def request(self):
  return dict(EPISODE,anime=True,anime_mapping={'verified':True,'mal_id':123,'absolute_episode':14,'tmdb':'100','season':2,'episode':2,'kitsu_id':12})
 def context(self,source=None):
  database=types.SimpleNamespace(get_mappings=mock.Mock(return_value={'mal_id':123,'themoviedb_id':'100','kitsu_id':12}))
  control=types.SimpleNamespace(getBool=lambda key:key=='provider.torrentio')
  scraper=mock.Mock();scraper.get_sources.return_value={'cached':[source] if source else [],'uncached':[dict(source or {},type='torrent (uncached)')]}
  module=types.SimpleNamespace(Sources=lambda:scraper)
  return Context({'resources.lib.ui.database':database,'resources.lib.ui.control':control,'resources.lib.pages.torrentio':module}),scraper,database
 def test_movies_and_unverified_or_mismatched_tmdb_coordinates_never_import_otaku(self):
  for request in (MOVIE,dict(self.request(),anime=False),dict(self.request(),season=3),dict(self.request(),tmdb='999')):
   with self.subTest(request=request):
    context=Context();self.assertEqual(otaku.search(request,context),[]);context.import_module.assert_not_called()
 def test_unmapped_ordinary_tv_never_performs_a_metadata_or_scraper_request(self):
  with mock.patch.object(otaku,'_mapping_rows',return_value=[]),mock.patch.object(otaku,'_tmdb_episode') as metadata:
   context=Context();self.assertEqual(otaku.search(EPISODE,context),[]);context.import_module.assert_not_called();metadata.assert_not_called()
 def test_matching_installed_mapping_passes_mal_absolute_episode_to_real_provider(self):
  source={'type':'torrent','cached':True,'quality':3,'release_title':'Example Show - 14.mkv','hash':'abc','debrid_provider':'Alldebrid','byte_size':1024**3,'seeders':4}
  context,scraper,database=self.context(source);result=otaku.search(self.request(),context)
  self.assertEqual(len(result),1);self.assertEqual(result[0]['quality'],'1080p');self.assertEqual(result[0]['size'],1)
  self.assertEqual(scraper.get_sources.call_args.args[1:3],(123,'14'));database.get_mappings.assert_called_once_with(123,'mal_id')
 def test_conflicting_installed_mapping_fails_closed(self):
  context,scraper,database=self.context();database.get_mappings.return_value={'mal_id':123,'themoviedb_id':'999','kitsu_id':12}
  self.assertEqual(otaku.search(self.request(),context),[]);scraper.get_sources.assert_not_called()
 def test_resolver_uses_validated_absolute_episode_without_manual_pack_selection(self):
  context,scraper,database=self.context();api=mock.Mock();api.resolve_single_magnet.return_value='https://media.example/episode.mkv'
  context.modules['resources.lib.debrid.all_debrid']=types.SimpleNamespace(AllDebrid=lambda:api)
  source={'type':'torrent','cached':True,'hash':'abc','debrid_provider':'Alldebrid','filename':'episode14.mkv'}
  self.assertEqual(otaku.resolve({'resolver':{'request':self.request(),'source':source}},context),'https://media.example/episode.mkv')
  api.resolve_single_magnet.assert_called_once_with('abc','magnet:?xt=urn:btih:abc','14',False,'episode14.mkv')

class Admission(unittest.TestCase):
 def test_prism_confirmed_cached_torrent_with_no_peers_survives_real_admission(self):
  import provider_fallback
  source={'type':'torrent','hash':'b'*40,'release_title':'Heat.1995.1080p.mkv','quality':'1080p','size':2048,'seeds':0,'debrid_provider':'all_debrid'}
  context,g,scraper,module=PrismContract().setup_search(([],[source],{}))
  with mock.patch.object(prism,'_providers'):candidate=prism.search(MOVIE,context)
  self.assertTrue(candidate[0]['cached']);self.assertEqual(len(provider_fallback.verified(candidate,MOVIE,'prism')),1)
 def test_otaku_cached_torrent_with_no_peers_survives_real_admission(self):
  import provider_fallback
  request=dict(OtakuContract().request(),season=1,episode=14)
  request['anime_mapping']=dict(request['anime_mapping'],season=1,episode=14)
  source={'type':'torrent','hash':'c'*40,'release_title':'Example.Show.S01E14.1080p.mkv','quality':3,'seeders':0,'cached':True,'debrid_provider':'Alldebrid'}
  context,scraper,database=OtakuContract().context(source)
  candidate=otaku.search(request,context)
  self.assertTrue(candidate[0]['cached']);self.assertEqual(len(provider_fallback.verified(candidate,request,'otaku')),1)

class AuthoritativeAdmission(unittest.TestCase):
 def candidate(self):
  request=OtakuContract().request()
  request['anime_mapping'].update(source='otaku-db+tmdb-episode+ani.zip',title='Canonical Anime',anime_season=1)
  source={'type':'torrent','hash':'c'*40,'release_title':'Canonical.Anime.-.014.1080p.mkv','quality':3,'seeders':0,'cached':True,'debrid_provider':'Alldebrid'}
  context,scraper,database=OtakuContract().context(source)
  return request,context,otaku.search(request,context)
 def test_canonical_mal_absolute_episode_survives_search_and_selected_native_resolver(self):
  import provider_fallback
  request,context,candidates=self.candidate()
  api=mock.Mock();api.resolve_single_magnet.return_value='https://media.example/verified.mkv'
  context.modules['resources.lib.debrid.all_debrid']=types.SimpleNamespace(AllDebrid=lambda:api)
  class Transport:
   def available(self,provider):return provider=='otaku'
   def search(self,provider,query,deadline,cancel):return candidates
   def resolve(self,provider,candidate,query,deadline,cancel):return otaku.resolve(candidate,context)
  transport=Transport()
  found=provider_fallback.search(EPISODE,transport=transport)
  self.assertEqual(len(found),1);self.assertEqual(found[0]['provider'],'otaku')
  self.assertEqual(provider_fallback.resolve(found[0],EPISODE,transport=transport),'https://media.example/verified.mkv')
  self.assertEqual(api.resolve_single_magnet.call_args.args[2],'14')
 def test_authoritative_mapping_cannot_change_original_tmdb_season_or_episode(self):
  import provider_fallback
  request,context,candidates=self.candidate()
  for key,value in [('tmdb','999'),('season',3),('episode',15)]:
   altered=json.loads(json.dumps(candidates))
   altered[0]['resolver']['request']['anime_mapping'][key]=value
   self.assertEqual(provider_fallback.verified(altered,EPISODE,'otaku'),[])
 def test_absolute_episode_mismatch_is_rejected(self):
  import provider_fallback
  request,context,candidates=self.candidate()
  candidates[0]['name']='Canonical.Anime.-.015.1080p.mkv'
  self.assertEqual(provider_fallback.verified(candidates,EPISODE,'otaku'),[])

class MappingDiscovery(unittest.TestCase):
 def row(self,**kwargs):return dict({'mal_id':123,'kitsu_id':12,'mal_title':'Example Show Season 2','themoviedb_id':100,'thetvdb_season':2,'thetvdb_part':1},**kwargs)
 def response(self,**kwargs):return {'mappings':{'mal_id':123},'episodes':{'14':dict({'episode':'14','tvdbId':555,'tmdbId':444,'seasonNumber':1,'episodeNumber':99},**kwargs)}}
 def discover(self,data,rows=None,episode=None):
  api=mock.Mock();api.get_anime_info.return_value=data
  context=Context({'resources.lib.indexers.anizip':types.SimpleNamespace(ANIZIPAPI=lambda:api)})
  with mock.patch.object(otaku,'_mapping_rows',return_value=rows if rows is not None else [self.row()]),mock.patch.object(otaku,'_tmdb_episode',return_value=episode or {'id':444,'external_ids':{'tvdb_id':555}}):
   result=otaku._discover(EPISODE,context)
  return result,api
 def test_exact_episode_ids_bridge_ordering_without_assuming_same_season_or_number(self):
  mapping,api=self.discover(self.response())
  self.assertEqual(mapping['absolute_episode'],14);self.assertEqual((mapping['season'],mapping['episode']),(2,2))
  self.assertEqual(mapping['source'],'otaku-db+tmdb-episode+ani.zip');api.get_anime_info.assert_called_once_with(123)
 def test_mismatched_episode_ids_or_mal_ids_and_ambiguous_episode_ids_fail_closed(self):
  for data in (self.response(tvdbId=999,tmdbId=444),self.response(tvdbId=555,tmdbId=888),self.response(tvdbId=999,tmdbId=888),dict(self.response(),mappings={'mal_id':999}),
               dict(self.response(),episodes={'14':{'episode':'14','tvdbId':555},'15':{'episode':'15','tvdbId':555}})):
   with self.subTest(data=data):self.assertIsNone(self.discover(data)[0])
 def test_request_without_supplied_anime_flag_or_mapping_discovers_then_calls_otaku(self):
  source={'type':'torrent','hash':'c'*40,'release_title':'Example.Show.S02E02.1080p.mkv','quality':3,'cached':True,'debrid_provider':'Alldebrid'}
  context,scraper,database=OtakuContract().context(source)
  mapping,_=self.discover(self.response())
  with mock.patch.object(otaku,'_discover',return_value=mapping):candidates=otaku.search(EPISODE,context)
  self.assertEqual(len(candidates),1);self.assertTrue(candidates[0]['resolver']['request']['anime'])
  self.assertEqual(scraper.get_sources.call_args.args[1:3],(123,'14'))

class RealUpstreamFixtures(unittest.TestCase):
 def test_prism_real_finalizer_miss_does_not_start_cache_assist_or_stop_playback(self):
  g=types.SimpleNamespace(ADDON_ID='plugin.video.prism',abort_requested=lambda:False,cancel_playback=mock.Mock(),notification=mock.Mock(),log=mock.Mock(),ADDON_NAME='Prism',get_language_string=lambda key:str(key))
  Sources=upstream_class('plugin.video.prism','resources/lib/modules/getSources.py','Sources',{'g':g,'monkey_requests':types.SimpleNamespace(allow_provider_requests=True)})
  scraper=Sources.__new__(Sources);scraper.window=types.SimpleNamespace(silent=False)
  scraper._is_playable_source=lambda:False;scraper.sources_information={'allTorrents':{},'torrentCacheSources':{},'hosterSources':{},'cloudFiles':[],'cached_hashes':set()};scraper.item_information=prism._metadata(MOVIE)
  scraper._send_provider_stop_event=mock.Mock();scraper.get_sources=scraper._finalise_results
  context=Context({'resources.lib.modules.globals':types.SimpleNamespace(g=g),'resources.lib.modules.getSources':types.SimpleNamespace(Sources=lambda meta:scraper)})
  with mock.patch.object(prism,'_providers'):self.assertEqual(prism.search(MOVIE,context),[])
  g.cancel_playback.assert_not_called();g.notification.assert_not_called()
 def test_prism_really_asks_the_function_the_account_hook_replaces(self):
  archive=FIXTURES/'plugin.video.prism.zip'
  if not archive.is_file():raise unittest.SkipTest('Pinned upstream fixture ZIP is not staged: plugin.video.prism')
  with zipfile.ZipFile(archive) as source:
   cache=source.read('plugin.video.prism/resources/lib/modules/settings_cache.py').decode();hot=source.read('plugin.video.prism/resources/lib/modules/settings_hot_cache.py').decode()
  self.assertIn('def get_hot_setting(setting_id',hot)
  read=cache[cache.rindex('    def get_setting(self'):];read=read[:read.index('    def get_float_setting')]
  self.assertLess(read.index('import get_hot_setting'),read.index('hot_value = get_hot_setting(setting_id)'))      # looked up at every call, so the hook is met
 def test_prism_real_selected_source_resolver_direct_api_without_dialogs(self):
  Resolver=upstream_class('plugin.video.prism','resources/lib/modules/resolver/__init__.py','Resolver')
  resolver=Resolver.__new__(Resolver)
  g=types.SimpleNamespace(ADDON_ID='plugin.video.prism')
  context=Context({'resources.lib.modules.globals':types.SimpleNamespace(g=g),'resources.lib.modules.resolver':types.SimpleNamespace(Resolver=lambda:resolver)})
  payload={'source':{'type':'direct','url':'https://media.example/movie.mp4','release_title':'Heat'},'metadata':prism._metadata(MOVIE)}
  self.assertEqual(prism.resolve({'resolver':payload},context),'https://media.example/movie.mp4')
 def test_otaku_real_get_sources_requires_installed_kitsu_mapping_and_returns_cached(self):
  request=OtakuContract().request();context,scraper,database=OtakuContract().context()
  source={'type':'torrent','cached':True,'quality':3,'hash':'hash','debrid_provider':'Alldebrid','release_title':'Example - 14'}
  Sources=upstream_class('plugin.video.otaku','resources/lib/pages/torrentio.py','Sources',{'database':database,'control':types.SimpleNamespace(log=lambda *a:None),'source_utils':types.SimpleNamespace(filter_kwargs=lambda hints:{})})
  real=Sources();real.process_torrentio_episodes=mock.Mock(return_value=[source]);real.append_cache_uncached_noduplicates=lambda:setattr(real,'cached',list(real.sources))
  context.modules['resources.lib.pages.torrentio']=types.SimpleNamespace(Sources=lambda:real)
  result=otaku.search(request,context)
  self.assertEqual(len(result),1);self.assertEqual(real.kitsu_id,12)
  real.process_torrentio_episodes.assert_called_once_with(123,'14',None,None)
if __name__=='__main__':unittest.main()
