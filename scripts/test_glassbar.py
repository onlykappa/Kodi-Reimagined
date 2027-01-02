import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib,importlib.util,io,json,re,sys,tempfile,unittest,zipfile
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('glassbar',shared_files.LIB/'glassbar.py')
glassbar=importlib.util.module_from_spec(spec);spec.loader.exec_module(glassbar)
sys.path.insert(0,str(ROOT/'scripts'))
import ios_portrait

class Lib:
 def __init__(self):self.calls=[];self.tap=-1
 def kodi_glassbar_show(self,v):self.calls.append(('show',v))
 def kodi_glassbar_select(self,i):self.calls.append(('select',i))
 def kodi_glassbar_take_tap(self):t,self.tap=self.tap,-1;return t

class ControllerTests(unittest.TestCase):
 def setUp(self):
  self.lib=Lib();self.active='home';self.dialog=False;self.portrait=True;self.props={};self.ran=[]
  def visible(cond):
   if cond=='System.HasActiveModalDialog':return self.dialog
   tab=self.active.split(':')[1] if ':' in self.active else ''
   window=self.active.split(':')[0]
   for part in cond.split(' | '):
    terms=part.split(' + ');ok=True
    for t in terms:
     if t.startswith('Window.IsActive('):ok&=t=='Window.IsActive(%s)'%window
     elif t.startswith('String.IsEmpty('):ok&=tab==''
     elif t.startswith('String.IsEqual('):ok&=t.endswith(','+tab+')') and tab!=''
     elif t.startswith('!Window.IsActive('):ok&=t!='!Window.IsActive(%s)'%window
    if ok:return True
   return False
  spec=importlib.util.spec_from_file_location('portrait',shared_files.LIB/'portrait.py')
  portrait=importlib.util.module_from_spec(spec);spec.loader.exec_module(portrait)
  self.actions=[portrait.tab_actions(t[0]) for t in portrait.TABS]
  self.tick,self.poll,self.close=glassbar.controller(self.lib,visible,lambda:self.portrait,self.ran.append,self.actions)
 def test_shows_on_tab_pages_in_portrait_and_marks_the_page(self):
  self.active='home:tv';self.tick()
  self.assertEqual(self.lib.calls,[('select',2),('show',1)])
  # No window property: the skin's own bar depends on the framework being there, not on the native bar's state.
  self.assertEqual(self.props,{})
 def test_hidden_for_dialogs_landscape_and_other_windows(self):
  self.tick();self.dialog=True;self.tick()
  self.assertEqual(self.lib.calls[-1],('show',0));self.assertEqual(self.props,{})
  self.dialog=False;self.portrait=False;self.lib.calls.clear();self.tick();self.assertEqual(self.lib.calls,[])
  self.portrait=True;self.active='videos';self.tick();self.assertEqual(self.lib.calls,[])
 def test_six_tab_layout_from_ids(self):
  # r10: a framework with kodi_glassbar_set_tabs gets the layout; select and taps count positions in it (Live between Movies and TV).
  class Six(Lib):
   def kodi_glassbar_set_tabs(self,csv):self.calls.append(('tabs',csv));return len(csv.split(b','))
  lib=Six();keys=['home','movies','live','tv','library','search'];ran=[];active=['home:tv']
  def visible(c):
   return c=='Window.IsActive(home) + String.IsEqual(Window(Home).Property(Portrait.Tab),tv)' and active[0]=='home:tv'
  acts=lambda k:[('','do(%s)'%k)]
  tick,poll,_=glassbar.controller(lib,visible,lambda:True,ran.append,acts,tabs=lambda:keys)
  tick();self.assertEqual(lib.calls,[('tabs',b'home,movies,live,tv,library,search'),('select',3),('show',1)])
  lib.tap=2;poll();lib.tap=4;poll();self.assertEqual(ran,['do(live)','do(library)'])
  keys[:]=['home','tv','library'];lib.calls.clear();tick()   # Movies, Live and Search switched off: three tabs
  self.assertEqual(lib.calls,[('tabs',b'home,tv,library'),('select',1)])
  active[0]='';lib.calls.clear();tick();self.assertEqual(lib.calls,[('show',0)])
 def test_back_to_the_plain_five_tells_the_bar(self):
  class Six(Lib):
   def kodi_glassbar_set_tabs(self,csv):self.calls.append(('tabs',csv));return len(csv.split(b','))
  lib=Six();keys=['home','movies','live','tv','library','search'];ran=[]
  tick,poll,_=glassbar.controller(lib,lambda c:c==glassbar.PAGES[2][0],lambda:True,ran.append,lambda k:[('','do(%s)'%k)],tabs=lambda:keys)
  tick();keys[:]=list(glassbar.KEYS);lib.calls.clear();tick()
  self.assertEqual(lib.calls[0],('tabs',','.join(glassbar.KEYS).encode()))
  lib.tap=3;poll();self.assertEqual(ran,['do(%s)'%glassbar.KEYS[3]])
 def test_older_framework_keeps_five_tabs(self):
  lib=Lib();ran=[];keys=['home','movies','live','tv','library','search']
  tick,poll,_=glassbar.controller(lib,lambda c:c==glassbar.PAGES[2][0],lambda:True,ran.append,lambda k:[('','do(%s)'%k)],tabs=lambda:keys)
  tick();self.assertEqual(lib.calls,[('select',2),('show',1)]);lib.tap=3;poll();self.assertEqual(ran,['do(library)'])
 def test_library_covers_both_download_hubs(self):
  self.active='1104';self.tick();self.assertIn(('select',3),self.lib.calls)
 def test_tap_runs_that_tab_once_and_not_the_current_page(self):
  self.tick();self.lib.tap=4;self.poll();self.poll()
  self.assertEqual(self.ran,['ReplaceWindow(1105)'])
  self.lib.tap=0;self.poll();self.assertEqual(self.ran,['ReplaceWindow(1105)'])
spec_s=importlib.util.spec_from_file_location('searchbar',shared_files.LIB/'searchbar.py')
searchbar=importlib.util.module_from_spec(spec_s);spec_s.loader.exec_module(searchbar)

class SearchLib:
 def __init__(self):self.calls=[]
 def kodi_search_show(self,v):self.calls.append(('show',v))
 def kodi_search_set(self,v):self.text=v
 def kodi_search_focus(self,v):self.focus=v

class SearchFieldTests(unittest.TestCase):
 def setUp(self):
  self.lib=SearchLib();self.page=True;self.dialog=False;self.portrait=True;self.props={};self.now=0.0;self.queue=[]
  visible=lambda c:self.dialog if c=='System.HasActiveModalDialog' else (self.page if c==searchbar.PAGE else False)
  take=lambda:self.queue.pop(0) if self.queue else (0,'')
  self.tick,self.poll,self.close=searchbar.controller(self.lib,take,visible,lambda:self.portrait,self.props.__setitem__,lambda:self.now)
  self.tick()
 def test_field_shows_only_on_the_search_page_in_portrait_without_dialogs(self):
  self.tick();self.tick();self.assertEqual(self.lib.calls,[('show',1)])
  self.dialog=True;self.tick();self.dialog=False;self.tick();self.page=False;self.tick()
  self.assertEqual(self.lib.calls,[('show',1),('show',0),('show',1),('show',0)])
  self.close();self.assertEqual(self.lib.calls[-1],('show',0))
 def test_results_follow_typing_once_it_pauses(self):
  self.queue=[(1,'scary')];self.poll();self.assertEqual(self.props,{})
  self.now=0.2;self.queue=[(1,'scary movie')];self.poll();self.now=0.5;self.poll();self.assertEqual(self.props,{})
  self.now=0.7;self.poll()
  self.assertEqual(self.props,{'Portrait.Search.Query':'scary movie','Portrait.Search.Path':'plugin://plugin.video.kodi.ios.watch/?action=search&query=scary%20movie'})   # board 12: All is grouped)
  self.now=2;self.poll();self.assertEqual(len(self.props),2)
 def test_search_key_lists_at_once_and_x_clears(self):
  self.queue=[(1|2,'alien & aliens')];self.poll()
  self.assertEqual(self.props['Portrait.Search.Path'],searchbar.GROUPED+'alien%20%26%20aliens')
  self.queue=[(1|4,'')];self.poll();self.assertEqual(self.props,{'Portrait.Search.Query':'','Portrait.Search.Path':''})
 def test_filter_pills_switch_between_movies_and_shows(self):
  kind={'v':''}
  visible=lambda c:c==searchbar.PAGE
  tick,poll,_=searchbar.controller(self.lib,lambda:(1|2,'alien'),visible,lambda:True,self.props.__setitem__,lambda:0,info=lambda l:kind['v'])
  tick();poll();self.assertIn('kodi.ios.watch/?action=search&query=alien',self.props['Portrait.Search.Path'])
  kind['v']='movie';tick();self.assertIn('tmdb_type=movie&query=alien',self.props['Portrait.Search.Path'])
  kind['v']='tv';tick();self.assertIn('tmdb_type=tv',self.props['Portrait.Search.Path'])
 def test_settings_context_focus_cancel_and_media_restore(self):
  class Context(SearchLib):
   def kodi_search_context(self,v):self.context=v
  lib=Context();props={};queue=[];active=['']
  tick,poll,_=searchbar.controller(lib,lambda:queue.pop(0) if queue else (0,''),lambda c:c==searchbar.PAGE,lambda:True,props.__setitem__,lambda:0,info=lambda l:active[0] if 'Settings.Search.Active' in l else '')
  tick();queue.append((3,'alien'));poll()
  active[0]='1';tick();self.assertEqual(lib.context,1);self.assertEqual(lib.focus,1)
  queue.append((3,'library'));poll();self.assertEqual(props['Settings.Search.Query'],'library')
  self.assertEqual(props['Portrait.Search.Query'],'alien')
  lib.focus=0;tick();self.assertEqual(lib.focus,0,'dragging must not summon the keyboard again')
  queue.append((4,''));poll();self.assertEqual(props['Settings.Search.Close'],'1')
  active[0]='';tick();self.assertEqual(lib.context,0);self.assertEqual(lib.text,b'alien')
  active[0]='1';tick();self.assertEqual(lib.text,b'','new Settings session starts empty')
 def test_settings_results_that_come_back_bring_their_word(self):
  class Context(SearchLib):
   def kodi_search_context(self,v):self.context=v
  lib=Context();lib.focus=0;props={};queue=[];home={'Settings.Search.Active':'1','Settings.Search.Query':'subtitle'}
  tick,poll,_=searchbar.controller(lib,lambda:queue.pop(0) if queue else (0,''),lambda c:False,lambda:True,props.__setitem__,lambda:0,info=lambda l:home.get(l[len('Window(Home).Property('):-1],''))
  tick();poll();self.assertEqual((lib.text,lib.focus,lib.calls,props),(b'subtitle',0,[('show',1)],{}))   # the word stands there, the keyboard stays down
  queue.append((3,'sub'));poll();self.assertEqual(props['Settings.Search.Query'],'sub')
 def test_hidden_field_does_not_consume_native_events(self):
  self.page=False;self.tick();self.queue.append((3,'hidden'));self.poll()
  self.assertEqual(self.props,{});self.assertEqual(len(self.queue),1)
 def test_search_page_layout(self):
  import xml.etree.ElementTree as ET
  spec=importlib.util.spec_from_file_location('portrait',shared_files.LIB/'portrait.py')
  portrait=importlib.util.module_from_spec(spec);spec.loader.exec_module(portrait)
  root=ET.fromstring(portrait.search_window('<window id="1105"/>'))
  panels={c.get('id'):c for c in root.iter('control') if c.get('type') in ('panel','list')}
  # Results grid: three posters a row, filled from the typed search, under the native band.
  results=panels['5200'];self.assertIn('Portrait.Search.Path',results.findtext('content'))
  self.assertGreater(int(results.findtext('top')),portrait.SEARCH_BAND)
  self.assertEqual(results.get('type'),'list');self.assertEqual(int(results.find('itemlayout').get('height')),210)   # board 12: rows, not a poster grid
  # Categories while the field is empty; the old Kodi field only on a phone without the native one.
  self.assertIn('String.IsEmpty(Window(Home).Property(Portrait.Search.Path))',panels['5100'].findtext('visible'))
  button=[c for c in root.iter('control') if c.get('id')=='5101'][0]
  self.assertTrue(any(g.findtext('visible')=='!'+portrait.SEARCH_NATIVE for g in root.iter('control') if button in list(g.iter('control'))))
 def test_framework_source_has_the_search_field(self):
  src=(ROOT/'migration/glassbar-ios/build-glassbar.sh').read_text()
  for name in ('void kodi_search_show(int','void kodi_search_focus(int','void kodi_search_set(const char','int kodi_search_take(char *buffer, int size)'):
   self.assertIn('__attribute__((visibility("default"))) '+name,src)
  for text in ('UIReturnKeySearch','UITextFieldViewModeWhileEditing','systemImageNamed:@"xmark"','constraintEqualToAnchor:window.safeAreaLayoutGuide.topAnchor constant:60'):self.assertIn(text,src)

class IpaTests(unittest.TestCase):
 def locks(self,tmp,bar_sha,exe_sha=''):
  bar=Path(tmp)/'bar.json';exe=Path(tmp)/'exe.json'
  bar.write_text(json.dumps({'framework_release':{'tag':'t','asset':'KodiGlassBar.framework.zip','sha256':bar_sha}}))
  exe.write_text(json.dumps({'executable_release':{'tag':'e','asset':'x.zip','sha256':exe_sha}}))
  old=(ios_portrait.GLASSBAR,ios_portrait.EXECUTABLE);ios_portrait.GLASSBAR,ios_portrait.EXECUTABLE=bar,exe
  self.addCleanup(lambda:setattr(ios_portrait,'GLASSBAR',old[0]) or setattr(ios_portrait,'EXECUTABLE',old[1]))
 def test_unpinned_pieces_are_skipped(self):
  with tempfile.TemporaryDirectory() as tmp:
   self.locks(tmp,'')
   self.assertEqual(ios_portrait.fetch(Path(tmp)/'out',get=lambda url:self.fail('no download expected')),[])
 def test_pinned_framework_is_verified(self):
  with tempfile.TemporaryDirectory() as tmp:
   data=b'framework';self.locks(tmp,ios_portrait.sha(data))
   self.assertEqual(ios_portrait.fetch(Path(tmp)/'out',get=lambda url:data),['KodiGlassBar'])
   self.locks(tmp,'0'*64)
   with self.assertRaises(AssertionError):ios_portrait.fetch(Path(tmp)/'out2',get=lambda url:data)
 def test_a_part_comes_from_this_repository_first_and_is_checked_all_the_same(self):
  with tempfile.TemporaryDirectory() as tmp:
   data=b'framework';self.locks(tmp,ios_portrait.sha(data));no=lambda url:self.fail('the public address was asked')
   self.assertEqual(ios_portrait.fetch(Path(tmp)/'out',get=no,own=lambda tag,asset:data),['KodiGlassBar'])
   with self.assertRaises(AssertionError):ios_portrait.fetch(Path(tmp)/'out2',get=no,own=lambda tag,asset:b'other')
   self.assertEqual(ios_portrait.fetch(Path(tmp)/'out3',get=lambda url:data,own=lambda tag,asset:None),['KodiGlassBar'])
 def test_this_repositorys_release_needs_a_token_and_shows_nothing(self):
  import os,subprocess
  from unittest import mock
  asked=[]
  def run(command,**kw):
   asked.append((command,kw));(Path(command[-1])/'a.zip').write_bytes(b'part');return subprocess.CompletedProcess(command,0)
  with mock.patch.dict(os.environ,{'GITHUB_REPOSITORY':'someone/builds','GH_TOKEN':''}):
   self.assertIsNone(ios_portrait.own_release('t','a.zip',run));self.assertEqual(asked,[])
  with mock.patch.dict(os.environ,{'GITHUB_REPOSITORY':'someone/builds','GH_TOKEN':'test-value'}):
   self.assertEqual(ios_portrait.own_release('t','a.zip',run),b'part')
   self.assertIsNone(ios_portrait.own_release('t','a.zip',lambda c,**k:subprocess.CompletedProcess(c,1)))
  command,kw=asked[0];self.assertNotIn('test-value',' '.join(command));self.assertEqual((kw['stdout'],kw['stderr']),(subprocess.DEVNULL,)*2)
 def test_executable_pin_checks_the_binary_inside_the_zip(self):
  with tempfile.TemporaryDirectory() as tmp:
   binary=b'fixture Kodi executable';buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:z.writestr('Kodi',binary)
   archive=buf.getvalue()
   self.locks(tmp,'',ios_portrait.sha(binary))
   self.assertEqual(ios_portrait.fetch(Path(tmp)/'out',get=lambda url:archive),['Kodi'])
   self.assertEqual((Path(tmp)/'out/Kodi').read_bytes(),binary)
   self.locks(tmp,'',ios_portrait.sha(archive))
   with self.assertRaisesRegex(AssertionError,'Portrait executable digest mismatch'):
    ios_portrait.fetch(Path(tmp)/'out2',get=lambda url:archive)
 def test_repository_pins_the_published_framework(self):
  lock=json.loads((ROOT/'migration/glassbar-ios/source-lock.json').read_text())['framework_release']
  self.assertEqual(len(lock['sha256']),64)
 def test_framework_unpacked_into_frameworks(self):
  with tempfile.TemporaryDirectory() as tmp:
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:z.writestr('KodiGlassBar.framework/KodiGlassBar',b'bin');z.writestr('KodiGlassBar.framework/Info.plist',b'x')
   archive=Path(tmp)/'bar.zip';archive.write_bytes(buf.getvalue());app=Path(tmp)/'Kodi.app';app.mkdir()
   info=ios_portrait.add_glassbar(app,archive)
   self.assertEqual(info['framework'],'Frameworks/KodiGlassBar.framework');self.assertTrue((app/info['framework']/'KodiGlassBar').is_file())
   with self.assertRaises(AssertionError):ios_portrait.add_glassbar(app,archive)
 def test_glass_bar_source_exports_the_functions_python_loads(self):
  src=(ROOT/'migration/glassbar-ios/build-glassbar.sh').read_text()
  for name in ('kodi_glassbar_show','kodi_glassbar_select','kodi_glassbar_take_tap'):self.assertIn('void '+name if name!='kodi_glassbar_take_tap' else 'int '+name,src)
  self.assertIn('NSClassFromString(@"UIGlassEffect")',src)
 def test_framework_source_takes_a_tab_layout(self):
  src=(ROOT/'migration/glassbar-ios/build-glassbar.sh').read_text()
  self.assertIn('__attribute__((visibility("default"))) int kodi_glassbar_set_tabs(const char *csv)',src)
  self.assertIn('{"home", "movies", "live", "sports", "tv", "library", "search"}',src)
  self.assertIn('static NSInteger layoutIds[7] = {0, 1, 4, 5, 6, -1, -1};',src)   # never set: the five r9 tabs
  self.assertNotIn('kCount',src);self.assertIn('# r10:',src)
 def test_every_list_in_the_bar_has_room_for_all_tabs(self):
  # r11 (2026-12-28): the bar's own list still had 6 places while seven were written, a memory overrun as the bar is made.
  import re
  src=(ROOT/'migration/glassbar-ios/build-glassbar.sh').read_text(encoding='utf-8')
  tabs=int(re.search(r'kAll = (\d+);',src).group(1))
  sizes=dict(re.findall(r'NSInteger (\w+)\[(\d+)\]',src))
  self.assertEqual(set(sizes),{'layoutIds','_ids','ids'})
  for name,size in sizes.items():self.assertGreaterEqual(int(size),tabs,name)
  for name in ('kIds','kTitles','kSymbols'):
   self.assertEqual(re.search(name+r'\[\] = \{(.*?)\};',src).group(1).count('"'),2*tabs,name)
 def test_skin_tab_bar_only_without_the_native_one(self):
  # Owner: two tab bars overlapped and swapped when switching quickly (the skin's showed whenever the native one hid).
  spec=importlib.util.spec_from_file_location('portrait',shared_files.LIB/'portrait.py')
  portrait=importlib.util.module_from_spec(spec);spec.loader.exec_module(portrait)
  self.assertIn('<visible>!Skin.HasSetting(Portrait.NativeTabBar)</visible>',portrait.tabbar('home'))
  self.assertNotIn('Portrait.GlassBar',portrait.tabbar('home'))
 def test_glass_bar_owns_the_strip_around_and_below_it(self):
  # r2: a tap that missed the capsule by a little (sides, home-indicator area, just above) opened the row behind.
  src=(ROOT/'migration/glassbar-ios/build-glassbar.sh').read_text()
  self.assertIn('- (BOOL)pointInside:(CGPoint)point withEvent:(UIEvent *)event {',src)
  self.assertIn('CGRectGetMinY([self convertRect:self.bounds toView:window]) - 12',src)
  self.assertIn('inWindow.y <= CGRectGetMaxY(window.bounds)',src)
 def test_airplay_source_exports_the_functions_python_loads(self):
  src=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
  for name in ('void kodi_airplay_show(int','void kodi_airplay_open(void','void kodi_airplay_play(const char','int kodi_airplay_state(void',
               'void kodi_airplay_close(void','void kodi_background_keep(int'):self.assertIn('__attribute__((visibility("default"))) '+name,src)
  # Silence mixed with other apps, only in the background, restarted after a call.
  for text in ('AVAudioSessionCategoryOptionMixWithOthers','UIApplicationDidEnterBackgroundNotification','AVAudioSessionInterruptionTypeEnded'):self.assertIn(text,src)
  # r4: Apple's player sits over Kodi and asks Kodi to rebuild its screen when it closes. r8: it follows the screen
  # (r4 pinned Kodi's orientation at open: landscape controls on a portrait screen once Kodi turned underneath).
  for text in ('UIModalPresentationOverFullScreen','- (BOOL)shouldAutorotate { return YES; }','UIInterfaceOrientationMaskAllButUpsideDown',
               'viewWillTransitionToSize:','NSSelectorFromString(@"applyRotatedScreen")'):self.assertIn(text,src)
class NativeOwnerTests(unittest.TestCase):
 """r22/r5: Kodi itself shows the bar as Home opens (Python starts 2-4.5 s later on the phone)."""
 PATCH=(ROOT/'migration/ios-portrait/kodi-21.3-portrait.patch').read_text()
 SRC=(ROOT/'migration/glassbar-ios/build-glassbar.sh').read_text()
 def native_block(self):
  start=self.PATCH.index('diff --git a/xbmc/application/Application.cpp');end=self.PATCH.index('diff --git',start+10)
  return self.PATCH[start:end]
 def test_handshake_follows_the_framework(self):
  class Owner(Lib):
   def __init__(self,v):super().__init__();self.v=v
   def kodi_glassbar_native_owner(self):return self.v
  self.assertTrue(glassbar.native_owner(Owner(1)));self.assertFalse(glassbar.native_owner(Owner(0)))
  self.assertFalse(glassbar.native_owner(Lib()),'r4 framework: the add-on drives the bar')
 def test_framework_exports_the_owner_flag(self):
  for name in ('void kodi_glassbar_set_native_owner(int owner)','int kodi_glassbar_native_owner(void)'):
   self.assertIn('__attribute__((visibility("default"))) '+name,self.SRC)
  self.assertIn('set_native_owner|native_owner',self.SRC)
 def test_kodi_loads_the_framework_and_claims_it_from_its_frame_loop(self):
  block=self.native_block()
  self.assertIn('dlsym(lib, "kodi_glassbar_set_tabs")',block)   # optional: an r9 framework keeps its five tabs
  for name in ('kodi_glassbar_set_native_owner','kodi_glassbar_show','kodi_glassbar_select','kodi_glassbar_take_tap'):
   self.assertIn('dlsym(lib, "%s")'%name,block);self.assertIn(name,self.SRC)
  self.assertIn('"KodiGlassBar.framework", "KodiGlassBar"',block);self.assertIn('CUtil::GetFrameworksPath()',block)
  self.assertIn('claim(1);',block)
  # In CApplication::Process after the messages are handled and the stop check, on Kodi's application thread.
  self.assertIn(' if (m_bStop) return; //we\'re done, everything has been unloaded\n\n+#if defined(TARGET_DARWIN_IOS)\n+  // Kodi-iOS r22',block)
  self.assertIn('+  KodiIOSGlassBarTick();',block)
 def test_native_rules_match_the_python_controller(self):
  block=self.native_block()
  # The same page conditions, in the same order (indices are the framework's tab indices).
  at=[block.index('"%s"'%condition) for condition,_ in glassbar.PAGES];self.assertEqual(at,sorted(at))
  for text in ('"System.HasActiveModalDialog"','g_SkinInfo->ID() == "skin.arctic.fuse.3"','gfx.GetHeight() > gfx.GetWidth()',
               'tapped != s_glassBar.page','"Skin.SetBool(Portrait.NativeTabBar)"','PostMsg(TMSG_EXECUTE_BUILT_IN, -1, -1, nullptr, builtin)'):
   self.assertIn(text,block)
  # Taps run the builtins of ios_tabs.tab_actions.
  spec_t=importlib.util.spec_from_file_location('ios_tabs',shared_files.LIB/'ios_tabs.py')
  tabs=importlib.util.module_from_spec(spec_t);spec_t.loader.exec_module(tabs)
  self.assertEqual([t[0] for t in tabs.TABS],['home','movies','tv','library','search'])
  # The Kodi executable's tab table is ios_tabs.PHONE_ALL, and its layout rule is ios_tabs.phone_shown.
  self.assertEqual(re.findall(r'\{"(\w+)", "',block.split('kGlassBarTabs[] = {')[1].split('};')[0]),[t[0] for t in tabs.PHONE_ALL])
  self.assertEqual(tabs.phone_shown(True,{'live'}),['home','movies','sports','tv','library','search'])
  self.assertEqual(tabs.phone_shown(True,set()),['home','movies','live','sports','tv','library','search'])
  self.assertIn('s_glassBar.knows("sports")',block);self.assertIn('kodi_glassbar_knows',self.SRC)
  self.assertEqual(tabs.shown(True,set()),['home','movies','live','tv','library','search'])
  self.assertEqual(tabs.shown(False,{'movies'}),['home','tv','library','search'])
  for text in ('"Skin.HasSetting(Portrait.HasLive)"','"Skin.HasSetting(Portrait.TabOff." + id + ")"','RunScript(service.kodi.ios.bootstrap,live)'):self.assertIn(text,block)
  for key,_,_ in tabs.PHONE_ALL:
   for condition,action in tabs.tab_actions(key):
    if action.startswith('SetProperty('):self.assertIn('std::string("SetProperty(Portrait.Tab,") +',block);self.assertIn('"%s"'%action.split(',')[1],block)
    elif action.startswith('SetFocus('):self.assertIn('"SetFocus(" + std::to_string(4000 + 10000 * hub) + ")"',block);self.assertIn(action,['SetFocus(%d)'%(4000+10000*i) for i in range(3)])
    elif action.startswith('RunScript('):self.assertIn(action,block)
    else:self.assertIn('"%s"'%action,block)
    if condition:self.assertIn('info.EvaluateBool("%s", context)'%condition,block)
 def test_locks_pin_the_parts_in_use(self):
  bar=json.loads((ROOT/'migration/glassbar-ios/source-lock.json').read_text())
  self.assertEqual(bar['framework_release']['tag'],'kodi-glassbar-r11')   # r11 the Sports tab; r9: open a link in Safari (kodi_open_url); r8 real iPhone notifications (kodi_notify_*); r7 the Files picker
  self.assertRegex(bar['framework_release']['sha256'],r'^[0-9a-f]{64}$')
  self.assertEqual(bar['previous']['tag'],'kodi-glassbar-r10')
  self.assertNotIn('build_status',bar)
  exe=json.loads((ROOT/'migration/ios-portrait/source-lock.json').read_text())
  self.assertEqual(exe['executable_release']['tag'],'kodi-ios-portrait-r47')   # r47 (the paused player rests while a film goes to a TV); r45 (a page that was closed leaves the screen; a film on an iPad stays as it is held); r43 (a season's own page opens at its top; iPads can turn once the package has pages for it); r41 (a jump never waits long for a nearly dead server: Stop froze the app); r40 (the Sports tab in the bar); r39 (episode lists hit-test only over their rows, ISSUE-768); r38 (landscape only when video decodes, ISSUE-618); r36: the seek slider drives the player labels, the buffer bar eases (ISSUE-462/464); r35 flick inertia on dialog pages
  self.assertEqual(exe['executable_release']['sha256'],'c63ed9e0670ef6a6cd072941e4777b07687a7c7f148b48cb01c31c43e3518756')
  self.assertEqual(exe['ipad_turn_sha256'],hashlib.sha256((ROOT/'migration/ios-portrait/ipad_turn.py').read_bytes()).hexdigest())
  self.assertEqual(exe['previous_executable_release']['tag'],'kodi-ios-portrait-r45')
  self.assertNotIn('build_status',exe)
  self.assertEqual(exe['previous_executable_release']['sha256'],'83aa5d0f3ccbb367741c2d2c042ae69d43cf8b98a1ec6a85b67f6837066345f4')
  workflow=(ROOT/'.github/workflows/glassbar-ios.yml').read_text()
  self.assertIn("d.get('build_tag') or d['framework_release']['tag']",workflow)

class LaunchTests(unittest.TestCase):
 """No logo -> "KODI 21.3 OMEGA" splash -> menus: a black launch screen and no Kodi splash."""
 def test_launch_picture_becomes_black_at_the_same_size(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=Path(tmp)/'Kodi.app';app.mkdir()
   import struct,zlib
   # An Xcode-compressed PNG: Apple's CgBI chunk before IHDR, then non-black pixels.
   def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
   logo=b'\x89PNG\r\n\x1a\n'+chunk(b'CgBI',b'\x50\x00\x20\x06')+chunk(b'IHDR',struct.pack('>IIBBBBB',1920,1080,8,6,0,0,0))+chunk(b'IDAT',b'x')+chunk(b'IEND',b'')
   (app/'applaunch_screen.png').write_bytes(logo)
   changed=ios_portrait.black_launch_screen(app)
   self.assertEqual([c['path'] for c in changed],['applaunch_screen.png'])
   data=(app/'applaunch_screen.png').read_bytes();self.assertEqual(ios_portrait.png_size(data),(1920,1080))
   width,height=ios_portrait.png_size(data)
   at=8;pixels=b''
   while at<len(data):
    length,kind=struct.unpack('>I4s',data[at:at+8])
    if kind==b'IDAT':pixels+=data[at+8:at+8+length]
    at+=12+length
   self.assertEqual(set(zlib.decompress(pixels)),{0});self.assertLess(len(data),40000)
   self.assertEqual(ios_portrait.black_launch_screen(Path(tmp)/'none'),[])
 def test_splash_off_for_new_and_existing_installs(self):
  import xml.etree.ElementTree as ET
  with tempfile.TemporaryDirectory() as tmp:
   system=Path(tmp)
   info=ios_portrait.disable_splash(system);root=ET.parse(system/'advancedsettings.xml').getroot()
   self.assertEqual((root.tag,root.findtext('splash')),('advancedsettings','false'))
   self.assertEqual(info['sha256'],ios_portrait.sha((system/'advancedsettings.xml').read_bytes()))
   (system/'advancedsettings.xml').write_text('<advancedsettings><loglevel>1</loglevel><splash>true</splash></advancedsettings>')
   ios_portrait.disable_splash(system);root=ET.parse(system/'advancedsettings.xml').getroot()
   self.assertEqual((root.findtext('loglevel'),root.findtext('splash')),('1','false'))
  # The bundle's system file is read before the profile's (pinned Kodi CAdvancedSettings::Load), so updates apply.
  src=(ROOT/'scripts/build_customized_ipa.py').read_text()
  self.assertIn('ios_portrait.disable_splash(system.parent)',src);self.assertIn("'/system/advancedsettings.xml'",src)

if __name__=='__main__':unittest.main()
