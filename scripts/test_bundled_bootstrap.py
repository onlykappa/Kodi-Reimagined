import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import host_limits  # noqa: E402
import hashlib,importlib.util,json,tempfile,unittest,unittest.mock,xml.etree.ElementTree as ET
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
_sys.path.append(str(shared_files.LIB))      # file_lock, as in the app
spec=importlib.util.spec_from_file_location('bundled_bootstrap',shared_files.LIB/'bootstrap.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class BootstrapTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name);self.seed=self.base/'seed';self.profile=self.base/'phone/userdata';self.seed.mkdir();self.profile.mkdir(parents=True);self.calls=[];self.values={'locale.language':'original','input.enablemouse':False,'lookandfeel.skin':'skin.estuary'}
  files={'guisettings.xml':b'<settings><setting id="locale.language">resource.language.en_gb</setting><setting id="input.enablemouse">true</setting></settings>','addon_data/skin/settings.xml':b'<settings><setting id="layout">custom</setting></settings>','playlists/video/test.xsp':b'<smartplaylist/>'}
  entries=[]
  for name,body in files.items():
   p=self.seed/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body);entries.append({'path':name,'sha256':hashlib.sha256(body).hexdigest()})
  (self.seed/'seed-manifest.json').write_text(json.dumps({'version':'1','files':entries,'addons':['dep','skin']}))
 def tearDown(self):self.temp.cleanup()
 def test_existing_skin_name_changes_without_touching_credits_or_generated_files(self):
  home=self.base/'phone';skin=home/'addons'/m.FUSE_ID;skin.mkdir(parents=True)
  descriptor=skin/'addon.xml';original=b'''<?xml version="1.0"?><addon id="skin.arctic.fuse.3" provider-name="Original author" name='Arctic Fuse' version="3.4.8"><!-- keep credit --><extension><license>GPL</license></extension></addon>'''
  descriptor.write_bytes(original);generated=skin/'generated.xml';generated.write_text('owner generated content')
  self.assertTrue(m.brand_writable_skin(home))
  self.assertEqual(descriptor.read_bytes(),original.replace(b"name='Arctic Fuse'",b"name='Kodi iOS Reimagined'"))
  self.assertEqual(generated.read_text(),'owner generated content')
  self.assertFalse(m.brand_writable_skin(home))
 def test_skin_name_update_rejects_unrelated_or_symlinked_descriptor(self):
  home=self.base/'phone';skin=home/'addons'/m.FUSE_ID;skin.mkdir(parents=True)
  descriptor=skin/'addon.xml';descriptor.write_text('<addon id="skin.other" name="Other"/>')
  with self.assertRaises(ValueError):m.brand_writable_skin(home)
  self.assertIn('skin.other',descriptor.read_text());descriptor.unlink()
  if host_limits.NO_SYMLINKS:self.skipTest(host_limits.LINKS_REASON)      # the links could not be made: said after everything else was checked
  target=self.base/'external.xml';target.write_text('<addon id="skin.arctic.fuse.3" name="Original"/>');descriptor.symlink_to(target)
  with self.assertRaises(ValueError):m.brand_writable_skin(home)
  self.assertIn('Original',target.read_text())
 def test_absent_writable_skin_needs_no_update(self):
  self.assertFalse(m.brand_writable_skin(self.base/'fresh'))
 def api(self,method,params):
  self.calls.append((method,params))
  if method=='Addons.GetAddonDetails':return {'result':{'addon':{'enabled':False,'version':'1'}}}
  if method=='Addons.SetAddonEnabled':return {'result':'OK'}
  if method=='Settings.GetSettingValue':return {'result':{'value':self.values[params['setting']]}}
  self.values[params['setting']]=params['value'];return {'result':True}
 def test_first_setup_and_second_launch_preserves_owner_changes(self):
  self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE');p=self.profile/'playlists/video/test.xsp';p.write_bytes(b'owner edit');self.calls=[]
  self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE');self.assertEqual(p.read_bytes(),b'owner edit');self.assertEqual(self.calls,[])
 def test_hash_failure_writes_nothing(self):
  (self.seed/'guisettings.xml').write_text('corrupt')
  with self.assertRaises(ValueError):m.initialize(self.seed,self.profile,self.api)
  self.assertEqual(list(self.profile.iterdir()),[])
 def test_missing_addon_writes_nothing(self):
  with self.assertRaises(ValueError):m.initialize(self.seed,self.profile,lambda *a:{'error':{}})
  self.assertEqual(list(self.profile.iterdir()),[])
 def test_partial_failure_restores_old_files(self):
  p=self.profile/'playlists/video/test.xsp';p.parent.mkdir(parents=True);p.write_bytes(b'original')
  with self.assertRaises(RuntimeError):m.initialize(self.seed,self.profile,self.api,fail_after='files')
  self.assertEqual(p.read_bytes(),b'original');self.assertFalse((self.profile/'addon_data/skin/settings.xml').exists())
 def test_explicit_recovery_restores_private_settings_and_gui(self):
  p=self.profile/'addon_data/skin/settings.xml';p.parent.mkdir(parents=True);old=b'<settings><setting id="private.account">synthetic private state</setting></settings>';p.write_bytes(old)
  m.initialize(self.seed,self.profile,self.api);self.assertIn(b'synthetic private state',p.read_bytes());m.restore(self.profile,self.api);self.assertEqual(p.read_bytes(),old);self.assertEqual(self.values['locale.language'],'original');self.assertFalse(self.values['input.enablemouse'])
 def test_never_overwrites_live_core_settings_file(self):
  p=self.profile/'guisettings.xml';p.write_bytes(b'live core settings');m.initialize(self.seed,self.profile,self.api);self.assertEqual(p.read_bytes(),b'live core settings');self.assertEqual(self.values['lookandfeel.skin'],'skin.arctic.fuse.3')
 def test_native_default_does_not_request_a_skin_change(self):
  self.values['lookandfeel.skin']='skin.arctic.fuse.3'
  self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE')
  self.assertFalse(any(method=='Settings.SetSettingValue' and params.get('setting')=='lookandfeel.skin' for method,params in self.calls))
 def test_migrated_skin_preferences_are_not_overwritten_by_defaults(self):
  name='addon_data/'+m.FUSE_ID+'/settings.xml';incoming=b'<settings><setting id="layout">default</setting><setting id="new">yes</setting></settings>'
  source=self.seed/name;source.parent.mkdir(parents=True);source.write_bytes(incoming)
  manifest=json.loads((self.seed/'seed-manifest.json').read_text());manifest['files'].append({'path':name,'sha256':m.sha(incoming)});(self.seed/'seed-manifest.json').write_text(json.dumps(manifest))
  existing=self.profile/name;existing.parent.mkdir(parents=True);existing.write_text('<settings><setting id="layout">personal</setting></settings>')
  m.initialize(self.seed,self.profile,self.api)
  values={x.get('id'):x.text for x in ET.parse(existing).getroot().findall('setting')}
  self.assertEqual(values,{'layout':'personal','new':'yes'})
 def test_api_failure_is_not_marked_complete(self):
  def fail(method,params):return {'error':{}} if method=='Settings.SetSettingValue' else self.api(method,params)
  with self.assertRaises(RuntimeError):m.initialize(self.seed,self.profile,fail)
  s=json.loads((self.profile/'addon_data'/m.ID/'status.json').read_text());self.assertNotEqual(s['status'],'COMPLETE')
 @unittest.skipIf(host_limits.NO_SYMLINKS,host_limits.LINKS_REASON)
 def test_symlink_target_refused(self):
  (self.profile/'playlists').symlink_to(self.base,target_is_directory=True)
  with self.assertRaises(ValueError):m.initialize(self.seed,self.profile,self.api)
 def test_skin_rejection_does_not_leave_false_complete_marker(self):
  with self.assertRaises(RuntimeError):m.initialize(self.seed,self.profile,self.api,verify_skin=lambda:False)
  s=json.loads((self.profile/'addon_data'/m.ID/'status.json').read_text());self.assertNotEqual(s['status'],'COMPLETE');self.assertEqual(self.values['lookandfeel.skin'],'skin.arctic.fuse.3')
 def mutable_fixture(self):
  import shutil
  addonroot=self.base/'bundled/addons';seed=addonroot/m.ID/'seed';shutil.copytree(self.seed,seed)
  skin=addonroot/'skin.fixture';(skin/'1080i').mkdir(parents=True);(skin/'addon.xml').write_text('<addon id="skin.fixture" version="1.0.0"/>');(skin/'1080i/generated.xml').write_bytes(b'original source')
  manifest=json.loads((seed/'seed-manifest.json').read_text());manifest['mutable_skins']=[{'id':'skin.fixture','version':'1.0.0','tree_sha256':m.tree_digest(skin)}];(seed/'seed-manifest.json').write_text(json.dumps(manifest));return seed,skin
 def test_writable_skin_copy_preserves_bundle_and_refreshes_before_activation(self):
  seed,skin=self.mutable_fixture();paths=[];home=self.base/'phone'
  self.assertEqual(m.initialize(seed,self.profile,self.api,home=home,refresh=lambda p:paths.extend(p)),'COMPLETE')
  dest=home/'addons/skin.fixture';self.assertEqual(paths,[dest]);(dest/'1080i/generated.xml').write_bytes(b'phone generated')
  self.assertEqual((skin/'1080i/generated.xml').read_bytes(),b'original source')
  self.assertEqual(m.initialize(seed,self.profile,self.api,home=home,refresh=lambda p:None),'COMPLETE');self.assertEqual((dest/'1080i/generated.xml').read_bytes(),b'phone generated')
 def test_completed_legacy_profile_gets_new_writable_skin_without_replaying_seed(self):
  import shutil
  seed,fixture=self.mutable_fixture();product=fixture.parent/m.FUSE_ID;fixture.rename(product)
  (product/'addon.xml').write_text('<addon id="%s" version="1.0.0"/>'%m.FUSE_ID)
  manifest=json.loads((seed/'seed-manifest.json').read_text());manifest['mutable_skins']=[{'id':m.FUSE_ID,'version':'1.0.0','tree_sha256':m.tree_digest(product)}];(seed/'seed-manifest.json').write_text(json.dumps(manifest))
  state=self.profile/'addon_data'/m.ID;state.mkdir(parents=True);(state/'status.json').write_text('{"status":"COMPLETE"}')
  existing=self.profile/'playlists/video/test.xsp';existing.parent.mkdir(parents=True);existing.write_text('personal library')
  paths=[];home=self.base/'phone';self.assertEqual(m.initialize(seed,self.profile,self.api,home=home,refresh=lambda p:paths.extend(p)),'COMPLETE')
  self.assertEqual(paths,[home/'addons'/m.FUSE_ID]);self.assertEqual(existing.read_text(),'personal library');self.assertEqual(self.calls,[])
 def test_existing_skin_version_conflict_preserved(self):
  seed,skin=self.mutable_fixture();home=self.base/'phone';dest=home/'addons/skin.fixture';dest.mkdir(parents=True);xml=b'<addon id="skin.fixture" version="2.0.0"/>';(dest/'addon.xml').write_bytes(xml)
  with self.assertRaises(ValueError):m.initialize(seed,self.profile,self.api,home=home,refresh=lambda p:None)
  self.assertEqual((dest/'addon.xml').read_bytes(),xml)
 def test_corrupt_skin_source_not_copied(self):
  seed,skin=self.mutable_fixture();(skin/'1080i/generated.xml').write_bytes(b'changed')
  with self.assertRaises(ValueError):m.initialize(seed,self.profile,self.api,home=self.base/'phone',refresh=lambda p:None)
  self.assertFalse((self.base/'phone/addons/skin.fixture').exists())
 def test_failed_rescan_does_not_activate_skin_or_mark_complete(self):
  seed,skin=self.mutable_fixture()
  def fail(paths):raise RuntimeError('Kodi path mismatch')
  with self.assertRaises(RuntimeError):m.initialize(seed,self.profile,self.api,home=self.base/'phone',refresh=fail)
  self.assertNotEqual(self.values['lookandfeel.skin'],'skin.arctic.fuse.3');s=json.loads((self.profile/'addon_data'/m.ID/'status.json').read_text());self.assertNotEqual(s['status'],'COMPLETE')
 def test_ios_hidden_mouse_setting_does_not_abort_setup(self):
  def ios_api(method,params):
   if method=='Settings.GetSettingValue' and params['setting']=='input.enablemouse':return {'error':{'code':-32602}}
   return self.api(method,params)
  self.assertEqual(m.initialize(self.seed,self.profile,ios_api),'COMPLETE')
 def test_new_seed_retries_prior_recovered_failure_once_and_preserves_history(self):
  state=self.profile/'addon_data'/m.ID;state.mkdir(parents=True);(state/'status.json').write_text('{"status":"FAILED; RECOVERED TO ESTUARY"}')
  manifest=json.loads((self.seed/'seed-manifest.json').read_text());manifest['version']='2-touch-r1';(self.seed/'seed-manifest.json').write_text(json.dumps(manifest))
  self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE');self.assertTrue(list(state.parent.glob(m.ID+'.history-*')))
 def test_explicit_retry_archives_only_setup_records_and_preserves_app_data(self):
  state=self.profile/'addon_data'/m.ID;state.mkdir(parents=True,exist_ok=True)
  (state/'status.json').write_text('{"status":"FAILED; RECOVERED TO ESTUARY"}')
  (state/'alldebrid.token').write_text('synthetic-not-a-real-key')
  (state/'debrid-drive.json').write_text('{"jobs":[]}')
  archive=m.retry_initialization(self.profile,self.api)
  self.assertTrue((archive/'status.json').exists())
  self.assertEqual((state/'alldebrid.token').read_text(),'synthetic-not-a-real-key')
  self.assertEqual((state/'debrid-drive.json').read_text(),'{"jobs":[]}')
  self.assertFalse((state/'status.json').exists())
 # An add-on's settings file that Kodi is writing at that moment is empty or cut off (first set-up of the Android rig, run 52627625476).
 GOOD=b'<settings><setting id="private.account">synthetic private state</setting></settings>'
 def meets(self,at_start,at_merge,slept=None):
  """A first set-up whose file holds at_start when it begins and at_merge when it is merged. -> the file, what the log was told."""
  p=self.profile/'addon_data/skin/settings.xml';p.parent.mkdir(parents=True,exist_ok=True);notes=[]
  if at_start is not None:p.write_bytes(at_start)
  def staged(*a,**k):
   if at_merge is not None:p.write_bytes(at_merge)
  with unittest.mock.patch.object(m,'stage_skins',staged),unittest.mock.patch.object(m,'note',notes.append),unittest.mock.patch.object(m.time,'sleep',slept or (lambda s:None)):
   self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE')
  for text in notes:self.assertNotIn('synthetic',text)
  return p,notes
 def ids(self,p):return {x.get('id') for x in ET.parse(p).getroot().findall('setting')}
 def ours(self):return {x.get('id') for x in ET.fromstring((self.seed/'addon_data/skin/settings.xml').read_bytes()).findall('setting')}
 def test_an_empty_settings_file_does_not_stop_the_first_setup(self):
  p,notes=self.meets(None,b'')
  self.assertEqual(self.ids(p),self.ours());self.assertEqual(len(notes),1);self.assertIn('addon_data/skin/settings.xml',notes[0]);self.assertIn('empty',notes[0])
 def test_a_file_being_written_is_read_again_and_kept(self):
  for part in (b'',self.GOOD[:30]):
   with self.subTest(part):
    waits=[]
    def slept(seconds):
     waits.append(seconds)
     if len(waits)==3:(self.profile/'addon_data/skin/settings.xml').write_bytes(self.GOOD)
    p,notes=self.meets(None,part,slept)
    self.assertEqual(self.ids(p),self.ours()|{'private.account'});self.assertEqual((len(waits),notes),(3,[]))
    self.tearDown();self.setUp()
 def test_an_unreadable_file_falls_back_on_what_it_held_at_the_start(self):
  p,notes=self.meets(self.GOOD,b'')
  self.assertEqual(self.ids(p),self.ours()|{'private.account'});self.assertIn('earlier copy',notes[0])
 def test_a_damaged_file_with_content_is_kept_as_a_copy(self):
  damaged=self.GOOD[:-12];p,notes=self.meets(damaged,None)
  self.assertEqual(self.ids(p),self.ours());self.assertIn('damaged',notes[0])
  copies=[x for x in (self.profile/'addon_data'/m.ID/'damaged').rglob('*') if x.is_file()]
  self.assertEqual([x.read_bytes() for x in copies],[damaged])
 def test_a_good_file_is_read_once_without_waiting(self):
  waits=[];p,notes=self.meets(self.GOOD,None,waits.append)
  self.assertEqual(self.ids(p),self.ours()|{'private.account'});self.assertEqual((waits,notes),([],[]))
 def test_retry_never_puts_an_unreadable_file_back(self):
  p=self.profile/'addon_data/skin/settings.xml';state=self.profile/'addon_data'/m.ID;p.parent.mkdir(parents=True)
  for old in (b'',self.GOOD[:30]):
   for now,left in ((b'',None),(self.GOOD,self.GOOD)):
    with self.subTest(old=old,now=now),unittest.mock.patch.object(m.time,'sleep'):
     # what the first set-up of an older build left: the unreadable file saved as the backup
     backup=state/'backup/addon_data/skin/settings.xml';backup.parent.mkdir(parents=True,exist_ok=True);backup.write_bytes(old);p.write_bytes(now)
     (state/'journal.json').write_text(json.dumps({'files':[{'path':'addon_data/skin/settings.xml','existed':True,'backup_sha256':m.sha(old)}]}))
     (state/'status.json').write_text(json.dumps({'status':'IN PROGRESS','seed':'1'}))
     history=m.retry_initialization(self.profile,self.api)
     self.assertEqual(p.read_bytes() if p.exists() else None,left)
     self.assertEqual((history/'backup/addon_data/skin/settings.xml').read_bytes(),old)
     self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE');self.assertLessEqual(self.ours(),self.ids(p))
     (state/'status.json').unlink();m.shutil.rmtree(state/'backup',ignore_errors=True)
 def test_retry_after_a_setup_cut_off_in_its_own_files(self):
  state=self.profile/'addon_data'/m.ID;state.mkdir(parents=True)
  for name in ('journal.json','status.json'):(state/name).write_text('')
  with self.assertRaises(ValueError):m.initialize(self.seed,self.profile,self.api)       # the set-up asks; the person taps Retry
  m.retry_initialization(self.profile,self.api);self.assertEqual(m.initialize(self.seed,self.profile,self.api),'COMPLETE')
  self.assertEqual([x.name for x in state.glob('*.tmp')],[])

class BurstProviders(unittest.TestCase):
 def test_dead_providers_off_once_and_a_later_choice_stays(self):
  settings={'use_1337x':'true','use_bt4g':'true','use_knaben':'true','use_torrentio':'true'}
  with tempfile.TemporaryDirectory() as tmp:
   marker=Path(tmp)/'x/burst-providers-r1'
   self.assertEqual(m.burst_providers(marker,settings.get,settings.__setitem__),['use_1337x','use_bt4g'])
   self.assertEqual((settings['use_1337x'],settings['use_bt4g'],settings['use_knaben'],settings['use_torrentio']),('false','false','true','true'))
   settings['use_1337x']='true'   # the owner turns one back on
   self.assertEqual(m.burst_providers(marker,settings.get,settings.__setitem__),[])
   self.assertEqual(settings['use_1337x'],'true')

if __name__=='__main__':unittest.main()
