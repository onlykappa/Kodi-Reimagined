import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import host_limits  # noqa: E402
import os,shutil
import json,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import zipfile
from build_customized_ipa import add_drive_direct,brand_skin,brand_portrait_skin,rekey_skin,require_native_skin_support,skin_dependencies,audit_skin_archive,set_skin_default,prune_unused_addons,prepare,patch_drive,DRIVE_PATCHES,DRIVE_COMMON,BOOT,ELEMENTUM,BURST,ELEMENTUM_PATCHES,ELEMENTUM_IOS,BURST_PATCHES
from test_import_profile import make_bundle
import shared_files
class EngineGuardTests(unittest.TestCase):
 """The patched Elementum start (ELEMENTUM_IOS) run with stand-ins for Kodi."""
 def env(self,tmp):
  import os,types
  notes=[]
  ns={'os':os,'time':__import__('time'),'threading':__import__('threading'),'binary_platform':{},
      'translatePath':lambda p:str(tmp/'Kodi.app/AppData/AppHome')+'/','get_addon_profile_dir':lambda:str(tmp/'profile'),
      'ADDON':types.SimpleNamespace(getSetting=lambda k:'',setSetting=lambda k,v:None),
      'log':types.SimpleNamespace(error=notes.append,info=notes.append),
      'xbmc':types.SimpleNamespace(executebuiltin=notes.append)}
  exec(ELEMENTUM_IOS.decode(),ns)
  (tmp/'Kodi.app/Frameworks/elementum.framework').mkdir(parents=True);(tmp/'Kodi.app/Frameworks/elementum.framework/elementum').write_bytes(b'x')
  (tmp/'profile').mkdir()
  return ns,notes
 def test_a_skipped_engine_starts_again_next_time(self):
  # Owner log: after two starts that never reached the engine, Elementum stayed off at every later start.
  with tempfile.TemporaryDirectory() as t:
   tmp=Path(t);ns,notes=self.env(tmp);marker=tmp/'profile/engine-starting'
   marker.write_text('2')
   self.assertEqual(ns['ios_engine'](),(False,False))
   self.assertFalse(marker.exists())
   self.assertTrue(any('not started' in str(n) for n in notes))
   framework,binary=ns['ios_engine']()
   self.assertTrue(Path(str(binary)).as_posix().endswith('elementum.framework/elementum'))
 def test_elementum_folders_follow_a_reinstalled_app(self):
  # (Moved from the bootstrap service, which did this a second time at every start.)
  with tempfile.TemporaryDirectory() as t:
   tmp=Path(t);ns,_=self.env(tmp)
   old='/private/var/mobile/Containers/Data/Application/3C035651-951A-4CE8-826D-3F157EF3E5AC/Documents/'
   new='/private/var/mobile/Containers/Data/Application/59AA78BE-C5DC-4512-9C33-1D2B3C4D5E6F/Documents/'
   settings={'download_path':old+'Elementum Downloads/','completed_movies_path':old+'Kodi Downloads/Movies/','torrents_path':'/somewhere/else/'}
   made=[]
   ns['ADDON'].getSetting=lambda k:settings.get(k,'');ns['ADDON'].setSetting=settings.__setitem__
   ns['translatePath']=lambda p:new+'Kodi/'
   ns['os'].makedirs,real=(lambda path,exist_ok=False:made.append(path)),ns['os'].makedirs
   try:ns['ios_follow_container']()
   finally:ns['os'].makedirs=real
   self.assertEqual(settings['download_path'],new+'Elementum Downloads/')
   self.assertEqual(settings['completed_movies_path'],new+'Kodi Downloads/Movies/')
   self.assertEqual(settings['torrents_path'],'/somewhere/else/')
 def test_one_failed_start_is_retried(self):
  with tempfile.TemporaryDirectory() as t:
   tmp=Path(t);ns,_=self.env(tmp);(tmp/'profile/engine-starting').write_text('1')
   self.assertTrue(str(ns['ios_engine']()[1]).endswith('elementum'))

class BundleTests(unittest.TestCase):
 def test_skin_keeps_existing_identity_references_credit_and_assets(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);skin=root/'skin.arctic.fuse.3';skin.mkdir()
   (skin/'addon.xml').write_text('<addon id="skin.arctic.fuse.3" name="Fuse" provider-name="Author"><extension><license>GPL</license></extension></addon>')
   (skin/'Home.xml').write_text('<content>skin.arctic.fuse.3</content>')
   (skin/'image.png').write_bytes(b'\x00skin.arctic.fuse.3\xff')
   result=rekey_skin(root);xml=ET.parse(result/'addon.xml').getroot()
   self.assertEqual((result.name,xml.get('id'),xml.get('provider-name'),xml.findtext('extension/license')),('skin.arctic.fuse.3','skin.arctic.fuse.3','Author','GPL'))
   self.assertIn('skin.arctic.fuse.3',(result/'Home.xml').read_text())
   self.assertEqual((result/'image.png').read_bytes(),b'\x00skin.arctic.fuse.3\xff')
 def test_existing_native_executable_supports_retained_id(self):
  import plistlib
  with tempfile.TemporaryDirectory() as t:
   app=Path(t);(app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'Kodi'}))
   (app/'Kodi').write_bytes(b'unsupported executable')
   with self.assertRaisesRegex(ValueError,'supported internal skin ID'):require_native_skin_support(app)
   (app/'Kodi').write_bytes(b'skin.arctic.fuse.3')
   require_native_skin_support(app)
 def test_final_archive_checks_new_skin_id_and_transitive_dependencies(self):
  import io
  skin='skin.arctic.fuse.3';base='Payload/Kodi.app/AppData/AppHome'
  def archive(optional=False,include=True,version='1.0'):
   buffer=io.BytesIO()
   with zipfile.ZipFile(buffer,'w') as z:
    z.writestr(base+'/system/addon-manifest.xml','<addons><addon>%s</addon><addon%s>script.example</addon></addons>'%(skin,' optional="true"' if optional else ''))
    z.writestr(base+'/addons/'+skin+'/addon.xml','<addon id="%s" version="1"><requires><import addon="script.example" version="1.0"/></requires></addon>'%skin)
    if include:z.writestr(base+'/addons/script.example/addon.xml','<addon id="script.example" version="%s"/>'%version)
   buffer.seek(0);return zipfile.ZipFile(buffer)
  with archive() as z:self.assertEqual(audit_skin_archive(z,base,skin),sorted([skin,'script.example']))
  for opts in ({'optional':True},{'include':False},{'version':'0.9'}):
   with archive(**opts) as z,self.assertRaises(ValueError):audit_skin_archive(z,base,skin)
 def test_skin_closure_checks_transitive_dependencies_and_versions(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t)
   def addon(id,requires=''):
    p=root/id;p.mkdir(exist_ok=True);(p/'addon.xml').write_text('<addon id="%s" version="1.0"><requires>%s</requires></addon>'%(id,requires))
   addon('skin.fixture','<import addon="script.one" version="1.0"/><import addon="missing.optional" optional="true"/>')
   addon('script.one','<import addon="script.two"/>');addon('script.two')
   self.assertEqual(skin_dependencies(root,'skin.fixture'),['script.one','script.two','skin.fixture'])
   (root/'script.two/addon.xml').unlink()
   with self.assertRaisesRegex(ValueError,'Missing skin dependency'):skin_dependencies(root,'skin.fixture')
   addon('script.two');addon('script.one','<import addon="script.two" version="2.0"/>')
   with self.assertRaisesRegex(ValueError,'too old'):skin_dependencies(root,'skin.fixture')
 def test_both_native_skin_defaults_are_patched_and_unexpected_input_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t)/'settings';root.mkdir()
   xml='<settings><setting id="lookandfeel.skin"><default>skin.estuary</default></setting>{}</settings>'
   for name in ('settings.xml','darwin_ios.xml'):
    (root/name).write_text(xml.format('<setting id="general.addonupdates"><default>0</default></setting>' if name=='settings.xml' else ''))
   receipt=set_skin_default(root.parent,'skin.arctic.fuse.3')
   self.assertEqual(len(receipt),2)
   for name in ('settings.xml','darwin_ios.xml'):self.assertEqual(ET.parse(root/name).findtext('.//default'),'skin.arctic.fuse.3')
   self.assertEqual(ET.parse(root/'settings.xml').findtext('.//setting[@id="general.addonupdates"]/default'),'1')
   with self.assertRaises(ValueError):set_skin_default(root.parent,'skin.arctic.fuse.3')
 def test_brand_updates_portrait_audit_without_losing_original_hash(self):
  import hashlib
  with tempfile.TemporaryDirectory() as t:
   skin=Path(t)/'skin.arctic.fuse.3';skin.mkdir();descriptor=skin/'addon.xml'
   descriptor.write_text('<addon id="skin.arctic.fuse.3" name="Arctic Fuse"/>')
   old=hashlib.sha256(descriptor.read_bytes()).hexdigest()
   receipt={'changed':[{'path':'addons/skin.arctic.fuse.3/addon.xml','before_sha256':'original','after_sha256':old}]}
   brand_portrait_skin(skin,receipt)
   self.assertEqual(receipt['changed'][0]['before_sha256'],'original')
   self.assertEqual(receipt['changed'][0]['after_sha256'],hashlib.sha256(descriptor.read_bytes()).hexdigest())
   receipt={'changed':[]};old=hashlib.sha256(descriptor.read_bytes()).hexdigest()
   brand_portrait_skin(skin,receipt)
   self.assertEqual(receipt['changed'][0]['before_sha256'],old)
   self.assertEqual(receipt['changed'][0]['after_sha256'],hashlib.sha256(descriptor.read_bytes()).hexdigest())
 def test_brand_preserves_identity_and_attribution(self):
  with tempfile.TemporaryDirectory() as t:
   skin=Path(t);descriptor=skin/'addon.xml'
   descriptor.write_text('<addon id="skin.arctic.fuse.3" name="Arctic Fuse" version="3.4.8" provider-name="Author"><extension point="xbmc.addon.metadata"><license>GPL-2.0</license><description>Credits</description></extension></addon>')
   brand_skin(skin);root=ET.parse(descriptor).getroot()
   self.assertEqual((root.get('id'),root.get('name'),root.get('version'),root.get('provider-name')),('skin.arctic.fuse.3','Kodi iOS Reimagined','3.4.8','Author'))
   self.assertEqual(root.findtext('./extension/license'),'GPL-2.0');self.assertEqual(root.findtext('./extension/description'),'Credits')
   descriptor.write_text('<addon id="skin.other" name="Other"/>')
   with self.assertRaises(ValueError):brand_skin(skin)
   self.assertEqual(ET.parse(descriptor).getroot().get('name'),'Other')
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.app=self.root/'original/Kodi.app';base=self.app/'AppData/AppHome';(base/'system').mkdir(parents=True);(base/'addons').mkdir();(base/'system/addon-manifest.xml').write_text('<addons><addon>xbmc.python</addon></addons>');self.bundle=self.root/'bundle.zip';self.sha=make_bundle(self.bundle)
  # The stand-in app has none of the add-ons the repairs are for, and a real one without them stops (addon_repairs.py, test_addon_repairs.py).
  repairs=mock.patch('addon_repairs.run',return_value=[]);repairs.start();self.addCleanup(repairs.stop)
 def tearDown(self):self.tmp.cleanup()
 def test_airplay_local_network_purpose_is_in_the_staged_app_only(self):
  import plistlib
  original={'CFBundleIdentifier':'org.fixture.kodi','NSBonjourServices':['_fixture._tcp'],'UIBackgroundModes':['fetch']}
  (self.app/'Info.plist').write_bytes(plistlib.dumps(original))
  app,_=prepare(self.app,self.bundle,self.sha,self.root/'work')
  info=plistlib.loads((app/'Info.plist').read_bytes())
  self.assertEqual(info['NSLocalNetworkUsageDescription'],'Kodi streams the video from this iPhone to your TV over Wi-Fi.')
  self.assertIn('subtitles match',info['NSSpeechRecognitionUsageDescription'])   # ISSUE-347
  self.assertEqual(info['CFBundleIdentifier'],original['CFBundleIdentifier'])
  self.assertEqual(info['NSBonjourServices'][:1],original['NSBonjourServices'])   # the upstream type first, ours added after
  for name in ('_airplay._tcp','_googlecast._tcp'):self.assertIn(name,info['NSBonjourServices'])
  self.assertEqual(len(info['NSBonjourServices']),len(set(info['NSBonjourServices'])))
  self.assertEqual(info['UIBackgroundModes'],['fetch','audio'])
  self.assertEqual(plistlib.loads((self.app/'Info.plist').read_bytes()),original)
 def test_drive_requests_get_timeout_and_certifi_context(self):
  base=self.root/'addons'/DRIVE_COMMON
  for name,before,_ in DRIVE_PATCHES:
   path=base/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((path.read_bytes() if path.exists() else b'x\n')+before)
  from unittest.mock import patch
  with patch('drive_direct_patch.replacements',return_value=[]):receipt=patch_drive(self.root/'addons')
  self.assertEqual(len(receipt),len({n for n,_,_ in DRIVE_PATCHES}))
  for name,_,after in DRIVE_PATCHES:self.assertIn(after,(base/name).read_bytes())
  with patch('drive_direct_patch.replacements',return_value=[]),self.assertRaises(AssertionError):patch_drive(self.root/'addons')
 def test_the_phones_own_google_sign_in_is_added_with_a_client_only_when_one_is_given(self):
  folder=self.root/'addons'/DRIVE_COMMON/'clouddrive/common/remote';folder.mkdir(parents=True)
  receipt=add_drive_direct(self.root/'addons')
  self.assertEqual((folder/'google_direct.py').read_bytes(),(shared_files.LIB/'google_direct.py').read_bytes());self.assertFalse((folder/'google_direct.json').exists());self.assertEqual(len(receipt),1)
  with self.assertRaises(AssertionError):add_drive_direct(self.root/'addons')   # never silently over an existing file
  (folder/'google_direct.py').unlink()
  receipt=add_drive_direct(self.root/'addons','id.apps.example\r\n',' s3cret\n')
  self.assertEqual(json.loads((folder/'google_direct.json').read_text()),{'client_id':'id.apps.example','client_secret':'s3cret'})
  self.assertNotIn('s3cret',json.dumps(receipt));self.assertEqual(len(receipt),2)
  self.assertEqual(add_drive_direct(self.root/'nothing'),[])   # no Drive add-on in this build
 # Roadmap 1E.2
 def test_unused_binary_addons_are_pruned_and_needed_ones_kept(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t)/'addons'
   def make(name,requires=()):
    (root/name).mkdir(parents=True);(root/name/'x.dylib').write_bytes(b'x')
    imports=''.join('<import addon="%s"%s/>'%(r,' optional="true"' if o else '') for r,o in requires)
    (root/name/'addon.xml').write_text('<addon id="%s"><requires>%s</requires></addon>'%(name,imports))
   for name in ('pvr.hts','audiodecoder.openmpt','game.libretro.2048','visualization.goom','screensaver.rsxs.flux','vfs.sftp','audioencoder.lame','imagedecoder.raw','inputstream.rtmp',
                'kodi.binary.instance.pvr','kodi.binary.global.main','inputstream.adaptive','inputstream.ffmpegdirect','imagedecoder.heif','peripheral.joystick','game.controller.default',
                'vfs.rar','vfs.libarchive','screensaver.xbmc.builtin.black','screensaver.xbmc.builtin.dim','audioencoder.kodi.builtin.aac','plugin.googledrive','skin.estuary'):make(name)
   manifest=Path(t)/'addon-manifest.xml'
   manifest.write_text('<addons><addon>kodi.binary.instance.pvr</addon><addon>screensaver.xbmc.builtin.dim</addon><addon optional="true">pvr.hts</addon></addons>')
   removed=prune_unused_addons(root,manifest)
   self.assertEqual(set(removed),{'pvr.hts','audiodecoder.openmpt','game.libretro.2048','visualization.goom','screensaver.rsxs.flux','vfs.sftp','audioencoder.lame','imagedecoder.raw','inputstream.rtmp'})
   left={d.name for d in root.iterdir()}
   for keep in ('kodi.binary.instance.pvr','kodi.binary.global.main','inputstream.adaptive','inputstream.ffmpegdirect','imagedecoder.heif','peripheral.joystick','game.controller.default',
                'vfs.rar','vfs.libarchive','plugin.googledrive','skin.estuary')+('screensaver.xbmc.builtin.black','screensaver.xbmc.builtin.dim','audioencoder.kodi.builtin.aac'):
    self.assertIn(keep,left)
   self.assertFalse(left&set(removed))
 def test_pruning_refuses_an_addon_something_requires(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t)/'addons'
   for name,xml in (('pvr.hts','<addon id="pvr.hts"/>'),('plugin.needs','<addon id="plugin.needs"><requires><import addon="pvr.hts"/></requires></addon>')):
    (root/name).mkdir(parents=True);(root/name/'addon.xml').write_text(xml)
   with self.assertRaises(AssertionError):prune_unused_addons(root)
   self.assertTrue((root/'pvr.hts').exists())   # nothing was deleted before the check passed
   (root/'plugin.needs/addon.xml').write_text('<addon id="plugin.needs"><requires><import addon="pvr.hts" optional="true"/></requires></addon>')
   self.assertEqual(prune_unused_addons(root),['pvr.hts'])
   manifest=Path(t)/'m.xml';manifest.write_text('<addons><addon>pvr.demo</addon></addons>')
   (root/'pvr.demo').mkdir();(root/'pvr.demo/addon.xml').write_text('<addon id="pvr.demo"/>')
   with self.assertRaises(AssertionError):prune_unused_addons(root,manifest)
 def test_drive_unused_services_stop_but_existing_exports_and_sources_survive(self):
  old,new=next((o,n) for name,o,n in DRIVE_PATCHES if name.endswith('service/utils.py'))
  source=b"class ServiceUtil(object):\n    @staticmethod\n    def run(services):\n"+old+b"        return [s.name for s in services]\n"
  from types import SimpleNamespace
  with tempfile.TemporaryDirectory() as root:
   def names(setting='',export=False):
    settings={'ios_extra_services':setting,'port_directory_listing':'8587'}
    ns={'KodiUtils':SimpleNamespace(get_addon_setting=lambda k:settings.get(k,''),translate_path=lambda p:str(Path(root)/p.rsplit('/',1)[-1]))}
    exec(source.replace(old,new).decode(),ns)
    services=[SimpleNamespace(name=n,export_manager=SimpleNamespace(get_exports=lambda:{'saved':{}} if export else {})) for n in ('download','source','export','player')]
    return ns['ServiceUtil'].run(services)
   self.assertEqual(names(),['download'])
   self.assertEqual(names('true'),['download','source','export','player'])
   self.assertEqual(names(export=True),['download','export'])
   (Path(root)/'sources.xml').write_text('<source>http://127.0.0.1:8587/source/</source>')
   self.assertEqual(names(),['download','source','player'])
 @staticmethod
 def exec_ns(code):
  ns={};exec(code.decode(),ns);return ns
 def test_packaged_sources_manifest_seed_and_original_preserved(self):
  app,receipt=prepare(self.app,self.bundle,self.sha,self.root/'work');base=app/'AppData/AppHome';xml=ET.parse(base/'system/addon-manifest.xml').getroot()
  self.assertEqual(xml.find("addon[.='fixture.addon']").get('optional'),'true');self.assertIsNone(xml.find("addon[.='"+BOOT+"']").get('optional'))
  self.assertTrue((base/'addons'/BOOT/'service.py').is_file());self.assertTrue((base/'addons'/BOOT/'recover.py').is_file());self.assertEqual((base/'addons'/BOOT/'provider-starter.json').read_bytes(),(shared_files.BOOT/'provider-starter.json').read_bytes());self.assertTrue((base/'addons/fixture.addon/resources/settings.xml').is_file())
  seed=json.loads((base/'addons'/BOOT/'seed/seed-manifest.json').read_text());self.assertEqual(seed['addons'],['fixture.addon']);self.assertEqual(len(seed['files']),3)
  self.assertFalse((self.app/'AppData/AppHome/addons/fixture.addon').exists());self.assertEqual(len(ET.parse(self.app/'AppData/AppHome/system/addon-manifest.xml').getroot()),1)
  # Kodi's splash off for every install: special://xbmc/system/advancedsettings.xml, read before the profile's file.
  self.assertEqual(ET.parse(base/'system/advancedsettings.xml').getroot().findtext('splash'),'false')
  self.assertEqual(ET.parse(base/'system/advancedsettings.xml').getroot().findtext('playlisttimeout'),'0')
  self.assertEqual(ET.parse(base/'system/advancedsettings.xml').getroot().findtext('network/curllowspeedtime'),'8')   # a stalled loopback read no longer holds a stop for 26 s (build 634 logs)
  self.assertEqual(receipt['splash']['path'],'advancedsettings.xml');self.assertFalse((self.app/'AppData/AppHome/system/advancedsettings.xml').exists())
 def elementum_inputs(self):
  inputs=self.root/'elementum';inputs.mkdir();files={}
  for name,old,_ in ELEMENTUM_PATCHES:files[name]=files.get(name,b'')+b'# x\n'+old+b'\n'
  with zipfile.ZipFile(inputs/'client.zip','w') as z:
   z.writestr(ELEMENTUM+'/addon.xml','<addon id="plugin.video.elementum" version="0.1.114"><requires><import addon="script.module.kodi-six"/><import addon="repository.elementumorg" optional="true"/></requires></addon>')
   z.writestr(ELEMENTUM+'/resources/site-packages/platform_detect/libraries/linux_x64/test.so','elf')
   for name,data in files.items():z.writestr(ELEMENTUM+'/'+name,data)
  with zipfile.ZipFile(inputs/'framework.zip','w') as z:z.writestr('elementum.framework/elementum',b'\xcf\xfa\xed\xfe'+b'\0'*60);z.writestr('elementum.framework/Info.plist','<plist/>')
  (inputs/'frameworks').mkdir()
  with zipfile.ZipFile(inputs/'frameworks/KodiAirPlay.framework.zip','w') as z:z.writestr('KodiAirPlay.framework/KodiAirPlay',b'\xcf\xfa\xed\xfe'+b'\0'*60);z.writestr('KodiAirPlay.framework/Info.plist','<plist/>')
  for id in ['script.module.kodi-six','script.module.future']:
   d=inputs/'modules'/id;d.mkdir(parents=True);(d/'addon.xml').write_text('<addon id="'+id+'" version="1"><requires><import addon="xbmc.python"/></requires></addon>')
  with zipfile.ZipFile(inputs/'burst.zip','w') as z:
   z.writestr(BURST+'/addon.xml','<addon id="'+BURST+'" version="0.0.99"><requires><import addon="plugin.video.elementum" optional="true"/><import addon="script.module.kodi-six"/><import addon="script.module.future"/></requires></addon>')
   z.writestr(BURST+'/burst/providers/providers.json','{}')
   z.writestr(BURST+'/burst/burst.py',b''.join(b'# x\n'+old for _,old,_ in BURST_PATCHES))
  for mode,id in [('app','script.module.resolveurl'),('profile','script.module.cocoscrapers')]:
   (inputs/('extras-'+mode)).mkdir()
   with zipfile.ZipFile(inputs/('extras-'+mode)/(id+'.zip'),'w') as z:z.writestr(id+'/addon.xml','<addon id="'+id+'" version="1"><requires><import addon="xbmc.python"/></requires></addon>');z.writestr(id+'/lib/m.py','x=1')
  return inputs
 def test_the_phone_app_carries_no_torrent_engine(self):
  # Sir, 2026-12-27 (Version 1.5): no P2P on the phones. The pinned modules, app extras and native frameworks still go in; the engine, its add-on and Burst do not.
  app,receipt=prepare(self.app,self.bundle,self.sha,self.root/'work',self.elementum_inputs());base=app/'AppData/AppHome'
  self.assertFalse((app/'Frameworks/elementum.framework').exists());self.assertFalse((base/'addons'/ELEMENTUM).exists());self.assertFalse((base/'addons'/BURST).exists())
  self.assertIsNone(receipt['elementum']);self.assertEqual(receipt['pinned_inputs']['frameworks'],['Frameworks/KodiAirPlay.framework'])
  self.assertTrue((app/'Frameworks/KodiAirPlay.framework/KodiAirPlay').is_file())
  self.assertTrue((base/'addons'/BOOT/'resources/lib/deck_picker.py').is_file());self.assertTrue((base/'addons'/BOOT/'resources/skins/Default/720p/DeckSourceSelect.xml').is_file())
  self.assertNotIn('plugin.video.elementum',(base/'addons'/BOOT/'addon.xml').read_text(encoding='utf-8'))
  order=json.loads((base/'addons'/BOOT/'seed/seed-manifest.json').read_text())['addons']
  self.assertNotIn(ELEMENTUM,order);self.assertNotIn(BURST,order)
  self.assertTrue((base/'addons/script.module.resolveurl/lib/m.py').is_file());self.assertIn('script.module.resolveurl',order)
  self.assertTrue((base/'addons'/BOOT/'payload/script.module.cocoscrapers/lib/m.py').is_file());self.assertNotIn('script.module.cocoscrapers',order)
  self.assertEqual(receipt['profile_addons'],['script.module.cocoscrapers'])
 def test_the_build_stops_when_a_pinned_part_is_missing(self):
  """2026-12-29: no engine is fetched any more, and the build then left AirPlay, YouTube and the modules out without a word."""
  import build_customized_ipa as b
  there=['Payload/Kodi.app/Frameworks/KodiAirPlay.framework/KodiAirPlay']+['Payload/Kodi.app/AppData/AppHome/addons/%s/addon.xml'%i for i in ('plugin.video.youtube','script.module.resolveurl','script.module.kodi-six')]
  b.require_phone_parts(there)
  for gone in there:
   with self.assertRaises(ValueError):b.require_phone_parts([n for n in there if n!=gone])
  self.assertNotIn("a.elementum/'framework.zip'",Path(b.__file__).read_text(encoding='utf-8'))
 def test_corrupt_input_rejected_before_any_copy(self):
  with self.assertRaises(Exception):prepare(self.app,self.bundle,'bad',self.root/'work')
  self.assertFalse((self.root/'work').exists())
 def test_overlapping_source_and_work_rejected(self):
  with self.assertRaises(AssertionError):prepare(self.app,self.bundle,self.sha,self.app/'nested')
class NoEngineInTheApp(unittest.TestCase):
 def test_the_build_stops_when_the_engine_or_one_of_its_add_ons_is_inside(self):
  from build_customized_ipa import require_no_engine
  base='Payload/Kodi.app/AppData/AppHome/addons/'
  require_no_engine([base+'service.kodi.ios.bootstrap/addon.xml',base+'service.kodi.ios.bootstrap/resources/lib/elementum_engine.py','Payload/Kodi.app/Frameworks/KodiAirPlay.framework/KodiAirPlay'])
  for name in (base+'plugin.video.elementum/addon.xml',base+'script.elementum.burst/addon.xml',base+'repository.elementumorg/addon.xml',
               base+'service.kodi.ios.bootstrap/payload/script.elementum.burst/addon.xml','Payload/Kodi.app/Frameworks/elementum.framework/elementum'):
   with self.assertRaises(ValueError):require_no_engine([name])

class BytecodeTests(unittest.TestCase):
 @unittest.skipIf(host_limits.PC and not (os.environ.get('KODI_IOS_PYTHON311') or shutil.which('python3.11')),'no Python 3.11 on this PC; runs on GitHub')
 def test_bundle_python_precompiled_for_311(self):
  # Owner crash report (build 142): iOS killed Kodi for CPU; Python recompiled read-only bundle sources on every run.
  import build_customized_ipa as b,importlib.util as iu,marshal,sys
  with tempfile.TemporaryDirectory() as tmp:
   app=Path(tmp)/'Kodi.app';std=app/'Frameworks/lib/python3.11';add=app/'AppData/AppHome/addons/plugin.x'
   for d,names in ((std,('os.py','json/decoder.py')),(add,('default.py','resources/lib/a.py'))):
    for n in names:(d/n).parent.mkdir(parents=True,exist_ok=True);(d/n).write_text('VALUE=%r\n'%n)
   (add/'py2.py').write_text('print "python 2"\n')
   info=b.precompile(app)
   self.assertEqual((info['tag'],info['added'],info['sources']),('cpython-311',4,5))
   self.assertEqual(info['optimize'],1)
   for required in b.standard_library_caches():self.assertTrue((app/required).is_file(),required)
   pyc=std/'__pycache__/os.cpython-311.opt-1.pyc';data=pyc.read_bytes()
   # PEP 552 flags: bit 0 hash-based, bit 1 check source. 0b01 = never compared with the source.
   self.assertEqual(int.from_bytes(data[4:8],'little'),0b01)
   self.assertFalse((add/'__pycache__/py2.cpython-311.opt-1.pyc').exists())
   # Prove the phone's optimization mode reads the packaged unchecked cache. If it
   # instead recompiles the changed source, this subprocess raises. -B forbids a
   # writable-profile cache from accidentally making the fixture pass.
   source=add/'default.py';source.write_text('raise RuntimeError("cache was ignored")\n')
   import subprocess
   code='import importlib.util; s=importlib.util.spec_from_file_location("fixture",%r); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.VALUE)'%str(source)
   loaded=subprocess.run([b.python311(),'-I','-O','-B','-c',code],capture_output=True,text=True)
   self.assertEqual(loaded.returncode,0,loaded.stderr)
   self.assertEqual(loaded.stdout.strip(),'default.py')
   if sys.implementation.cache_tag=='cpython-311':
    self.assertEqual(marshal.loads(data[16:]).co_filename.replace(os.sep,'/'),'Kodi.app/Frameworks/lib/python3.11/os.py')
 def test_build_requires_python311(self):
  import build_customized_ipa as b,os
  from unittest import mock
  with mock.patch.dict(os.environ,{'KODI_IOS_PYTHON311':'/nonexistent/python'}):
   with self.assertRaises(Exception):b.python311()
if __name__=='__main__':unittest.main()
