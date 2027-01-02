import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.BOOT
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
accounts=load('accounts',BOOT/'resources/lib/accounts.py')
portrait=load('portrait_s',BOOT/'resources/lib/portrait.py')
page=load('accounts_page',BOOT/'accounts_page.py')
SVC={s['key']:s for s in accounts.SERVICES}
def reader(values):return lambda key:values.get(key,'')

class AccountStatus(unittest.TestCase):
 def test_missing_addon_offers_install(self):
  s=accounts.status(SVC['trakt'],False,reader({}))
  self.assertEqual((s['signed'],s['button'],s['action']),(False,'Install','InstallAddon(script.trakt)'))
 def test_single_login_shows_user(self):
  s=accounts.status(SVC['trakt'],True,reader({'user':'kappa','authorization':'{"token":1}'}))
  self.assertTrue(s['signed']);self.assertEqual(s['text'],'kappa');self.assertEqual(s['action'],'RunScript(service.kodi.ios.bootstrap,trakt_page)')   # just who is signed in (owner, 2026-12-04)
 def test_signed_out_starts_the_addon_sign_in(self):
  s=accounts.status(SVC['trakt'],True,reader({}))
  self.assertEqual((s['signed'],s['button'],s['action']),(False,'Sign in','RunScript(script.trakt,action=auth_info)'))
 def test_elementum_umbrella_and_tmdb_have_no_row_any_more(self):
  for gone in ('elementum','umbrella','tmdb'):self.assertNotIn(gone,SVC)
  self.assertEqual([x['key'] for x in accounts.SERVICES],['alldebrid','torbox','drive','trakt','premiumize','simkl'])
 def test_only_signed_in_streaming_services_are_listed(self):
  def lay(*signed):
   states=[{'signed':k in signed,'text':'','button':'' if k in signed else 'Sign in','action':''} for k in ('alldebrid','torbox','drive','trakt')];return accounts.layout(states,[])
  none,one,two=lay(),lay('alldebrid'),lay('alldebrid','torbox')
  self.assertEqual((none['stream.add'],none['pos.add']),('true','only'));self.assertEqual(none['stream.note'],'')      # the Accounts row says it now (debrid.line, Version 1.1)
  # Version 1.1 (docs/design/debrid-services-mockups.html): the Streaming group is ONE Debrid services row whatever is signed in; the per-service rows and pills are gone from this page
  self.assertEqual((one['pos.add'],one['stream.add']),('only','true'));self.assertNotIn('pos.acct.1',one);self.assertEqual(one['stream.note.ok'],'');self.assertEqual(one['stream.note'],'');self.assertEqual(one['acct.1.pill'],'')
  self.assertEqual((two['pos.add'],two['stream.add']),('only','true'));self.assertEqual(two['stream.note.ok'],'');self.assertEqual((two['acct.1.pill'],two['acct.2.pill']),('',''))
 def test_playlists_are_listed_under_your_sources_with_add_a_playlist_last(self):
  states=[{'signed':False,'text':'','button':'','action':''}]*4
  one=accounts.layout(states,[{'name':'My IPTV','channels':1204}])
  self.assertEqual((one['src.1.name'],one['src.1.sub'],one['pos.src.1'],one['pos.srcadd']),('My IPTV','1,204 channels','first','last'))
  self.assertEqual(accounts.layout(states,[])['pos.srcadd'],'only');self.assertNotIn('src.4.name',accounts.layout(states,[{'name':'x'}]*5))
 def test_drive_uses_saved_accounts(self):
  self.assertEqual(accounts.status(SVC['drive'],True,reader({}),[{'name':'me@gmail.com'}])['text'],'me@gmail.com')
  out=accounts.status(SVC['drive'],True,reader({}),[])
  self.assertEqual((out['signed'],out['action']),(False,accounts.DRIVE))
 def test_summary_initials_and_properties(self):
  states=[accounts.status(s,s['key']!='trakt' or True,reader({'user':'k','authorization':'t'}),own=lambda k:False) for s in accounts.SERVICES]
  self.assertEqual(accounts.summary(states),'1 of 5 services signed in')
  self.assertEqual(accounts.initials('Master user'),'MU');self.assertEqual(accounts.initials(''),'?')
  props=accounts.properties(states,'Kodi')
  self.assertEqual(props['acct.4.signed'],'true');self.assertEqual(props['acct.1.button'],'Sign in');self.assertEqual(props['initials'],'K')
 def test_every_service_has_an_icon_tint_and_actions(self):
  for s in accounts.SERVICES:
   self.assertTrue(s['icon'].endswith('.png') and len(s['tint'])==8 and s['sign_in'] and s['manage'],s['key'])

class SettingsPages(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();skin=Path(cls.tmp.name)/'skin.arctic.fuse.3';(skin/'1080i').mkdir(parents=True)
  (skin/'addon.xml').write_text('<addon id="skin.arctic.fuse.3"><extension point="xbmc.gui.skin"><res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" /></extension></addon>')
  for name,data in {'Font.xml':'<fonts><fontset id="Default" /></fonts>','Includes.xml':'<includes />',
                    'Settings.xml':'<window id="10004"><onload>RunScript(script.skinvariables)</onload><controls /></window>',
                    'SettingsCategory.xml':'<window><controls /></window>','DialogAddonSettings.xml':'<window><controls /></window>'}.items():(skin/'1080i'/name).write_text(data)
  profile=Path(cls.tmp.name)/'profile';profile.mkdir()
  cls.files=portrait.build(skin,profile);cls.skin=skin
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def read(self,name):return ET.parse(self.skin/'portrait'/name).getroot()
 def clicks(self,root,id):
  button=[c for c in root.iter('control') if c.get('id')==str(id)][0];return [o.text for o in button.findall('onclick')]

 def test_settings_is_handmade_and_keeps_fuse_window(self):
  root=self.read('Settings.xml')
  self.assertEqual(root.get('id'),'10004');self.assertIn('RunScript(script.skinvariables)',[o.text for o in root.findall('onload')])
  self.assertNotIn('landscape window',ET.tostring(root,encoding='unicode'))
 def test_every_kodi_category_is_a_row(self):
  root=self.read('Settings.xml')
  for id,action in ((9111,'RunScript(service.kodi.ios.bootstrap,skin_settings_page)'),(9112,'RunScript(service.kodi.ios.bootstrap,section_page,interface)'),(9114,'RunScript(service.kodi.ios.bootstrap,section_page,player)'),
                    (9115,'RunScript(service.kodi.ios.bootstrap,section_page,media)'),
                    (9131,'RunScript(service.kodi.ios.bootstrap,section_page,system)'),(9132,'RunScript(service.kodi.ios.bootstrap,section_page,services)'),(9133,'RunScript(service.kodi.ios.bootstrap,profiles_page)'),
                    (9141,'ActivateWindow(addonbrowser)'),(9102,'RunScript(service.kodi.ios.bootstrap,addon_updates)')):
   self.assertEqual(self.clicks(root,id),[action])
 def test_no_pvr_or_games_rows(self):
  # Owner (2026-11-12): the app ships without PVR clients and game cores, so Settings has no page for them.
  root=self.read('Settings.xml')
  for id in (9121,9122):self.assertFalse([c for c in root.iter('control') if c.get('id')==str(id)])
 def test_profile_card_opens_accounts_script_that_exists(self):
  action=self.clicks(self.read('Settings.xml'),9101)[0]
  self.assertEqual(action,'RunScript(service.kodi.ios.bootstrap,accounts_page)')
  self.assertTrue((BOOT/'accounts_page.py').is_file())
 def test_streaming_is_on_the_reimagined_card_not_in_customisation(self):
  """Owner 2026-12-13: "move streaming out of customisation". Version 1.1 then put it on the Reimagined settings page, so the Settings home has no second Streaming row."""
  root=self.read('Settings.xml')
  # Version 1.1: Streaming moved onto the Reimagined settings page (reimagined_settings.GROUPS); the Settings home's 9119 row is that page's card, so the old own-row click is gone
  self.assertEqual(self.clicks(root,9119)[0].split(',')[1],'reimagined')
  self.assertEqual(self.clicks(root,9702),['SetProperty(Settings.Page,streaming,10004)','SetFocus(9601)'])
  self.assertFalse([c for c in root.iter('control') if c.get('id')=='9415'])
  self.assertTrue([c for c in root.iter('onclick') if c.text=='SetProperty(Settings.Page,streaming,10004)'])
  src=(BOOT/'resources/lib/settings_page.py').read_text()
  self.assertIn("(ON_STREAM,'SetProperty(Settings.Page,reimagined,%s)'%WINDOW)",src)   # back returns to Reimagined settings, where the row is
  self.assertIn("9601,9702,'Streaming'",src)                                           # and to that row
 def test_customisation_page_uses_fuse_actions(self):
  root=self.read('Settings.xml')
  self.assertEqual(self.clicks(root,9113),['SetProperty(Settings.Page,custom,10004)','SetFocus(9401)','RunScript(service.kodi.ios.bootstrap,customise_counts)','RunScript(service.kodi.ios.bootstrap,tabs_sync)'])
  self.assertEqual(self.clicks(root,9401),['SetProperty(Settings.Page,tabs,10004)','SetFocus(9551)','SetFocus(9591)'])   # 9591: the first switch of the variant without Live
  self.assertEqual(self.clicks(root,9412),['SetProperty(Settings.Page,info,10004)','SetFocus(9561)'])
  self.assertEqual(self.clicks(root,9421),['RunScript(service.kodi.ios.bootstrap,skin_settings_page)'])
  self.assertEqual(self.clicks(root,9411),['SetProperty(Settings.Page,osd,10004)','SetFocus(9531)'])
  self.assertEqual(self.clicks(root,9414),['SetProperty(Settings.Page,badges,10004)','SetFocus(9501)'])
 def test_back_button_leaves_customisation_first(self):
  root=self.read('Settings.xml');button=[c for c in root.iter('control') if c.get('id')=='9001'][0]
  actions=[(o.get('condition'),o.text) for o in button.findall('onclick')]
  self.assertEqual(actions[-1][1],'Action(Back)');self.assertTrue(actions[0][1].startswith('ClearProperty(Settings.Page'))
 def test_library_page_has_movie_tv_and_status_only(self):
  # ISSUE-329 (owner, 2026-11-15): Scan iPhone files, Refresh Library, Check Drive for problems and Download problems went.
  root=self.read('Settings.xml');settings=portrait.settings_page
  self.assertNotIn('SetProperty(Settings.Page,library,10004)',[c.text for c in root.find(".//control[@id='9390']").iter('onclick')])      # board mobile-11: no Library row
  self.assertEqual(self.clicks(root,9453),['RunScript(service.kodi.ios.bootstrap,library_manager,movie)'])
  self.assertEqual(self.clicks(root,9454),['RunScript(service.kodi.ios.bootstrap,library_manager,tv)'])
  for gone in ('9451','9452','9458','9459'):self.assertIsNone(root.find(".//control[@id='%s']"%gone),gone)
  library=root.find(".//control[@id='9320']")
  self.assertEqual(library.findtext('visible'),settings.ON_LIBRARY)
  text=' '.join(n.text or '' for n in library.iter('label'))
  for gone in ('Scan iPhone files','Refresh Library','Check Drive for problems','Download problems','size and checksum match Drive'):
   self.assertNotIn(gone,text)
  self.assertIn('Library status',text)
  self.assertIn('folders made available to the app',text)
 def test_library_back_and_header_navigation_return_to_visible_controls(self):
  root=self.read('Settings.xml');settings=portrait.settings_page
  back=root.find(".//control[@id='9001']")
  actions=[(o.get('condition'),o.text) for o in back.findall('onclick')]
  self.assertIn((settings.ON_LIBRARY,'SetProperty(Settings.Page,reimagined,10004)'),actions)      # back from Library lands on Reimagined settings
  self.assertIn((settings.ON_LIBRARY,'SetFocus(9709)'),actions)
  self.assertIn((settings.ON_REIMAGINED,'ClearProperty(Settings.Page,10004)'),actions)
  self.assertIn((settings.ON_REIMAGINED,'SetFocus(9119)'),actions)
  self.assertIn((settings.ON_LIBRARY,'9453'),[(o.get('condition'),o.text) for o in back.findall('ondown')])
  first=root.find(".//control[@id='9453']")
  self.assertEqual(first.findtext('onup'),'9001')
  self.assertEqual(first.findtext('ondown'),'9454')
  self.assertIn((settings.ON_LIBRARY,'SetFocus(9453)'),[(o.get('condition'),o.text) for o in root.findall('onload')])
 def test_native_addon_settings_expose_the_same_scan_and_refresh_actions(self):
  root=ET.parse(BOOT/'resources/settings.xml').getroot();library=root.find(".//category[@id='library']")
  self.assertIsNotNone(library)
  actions={n.get('id'):n.findtext('data') for n in library.iter('setting') if n.get('type')=='action'}
  self.assertEqual(actions,{'library_scan':'RunScript(service.kodi.ios.bootstrap,library_scan)',
                            'library_refresh':'RunPlugin(plugin://plugin.video.kodi.ios.watch/?action=library_refresh&all=1)'})
  follow=library.find(".//setting[@id='follow_episodes']")
  self.assertEqual(follow.get('type'),'boolean');self.assertEqual(follow.findtext('default'),'true')
  self.assertIn('when Kodi opens',follow.findtext('help'))
  dispatch=load('settings_scan_dispatch',BOOT/'default.py')
  script,argv=dispatch.target(['service.kodi.ios.bootstrap','library_scan'])
  self.assertEqual(Path(script),BOOT/'library_scan.py');self.assertEqual(argv,[script])
 def test_navigation_skips_the_hidden_updates_banner(self):
  root=self.read('Settings.xml');card=[c for c in root.iter('control') if c.get('id')=='9101'][0]
  downs=[(o.get('condition'),o.text) for o in card.findall('ondown') if not 9800<int(o.text)<9900]   # the setup card's rows are tested in test_setup_items.py
  self.assertEqual([t for _,t in downs],['9102','9119']);self.assertTrue('![' in downs[1][0])
  ids=[c.get('id') for c in root.iter('control') if c.get('id')];self.assertEqual(len(ids),len(set(ids)))
 def back_top(self,root):
  return int([g for g in root.iter('control') if g.get('type')=='group' and any(c.get('id')=='9001' for c in g)][0].findtext('top'))
 def test_search_field_and_header_clear_the_status_bar(self):
  root=self.read('Settings.xml')
  self.assertEqual(self.clicks(root,9100),['RunScript(service.kodi.ios.bootstrap,settings_search)'])
  card=[c for c in root.iter('control') if c.get('id')=='9101'][0];self.assertEqual(card.findtext('onup'),'9100')
  top=self.back_top(root);self.assertGreaterEqual(top,70)
  lists={c.get('id'):int(c.findtext('top')) for c in root.iter('control') if c.get('id') in ('9300','9310')}
  self.assertTrue(all(t>=top+108+40 for t in lists.values()),lists)
  self.assertEqual(self.back_top(self.read('IOSAccounts.xml')),36)   # other pages keep their header
 def test_accounts_page_matches_the_script(self):
  root=self.read('IOSAccounts.xml');ids={c.get('id') for c in root.iter('control')}
  rows={str(page.ROW_BASE+n) for n in range(1,len(accounts.SERVICES)+1)}|{str(page.LINK_BASE+1+i) for i in range(len(accounts.LINKS))}
  self.assertTrue(rows|{'9001','9300'}<=ids)
  xml=(self.skin/'portrait/IOSAccounts.xml').read_text()
  for key in ('acct.1.name','acct.4.text','acct.3.signed','summary','initials'):self.assertIn(key,xml)
 def test_textures_are_written(self):
  for name in ('group.png','tile84.png','tile100.png','avatar.png','avatar_s.png'):
   self.assertTrue((self.skin/'extras/portrait'/name).read_bytes().startswith(b'\x89PNG'))

 def test_kodi_setting_pages_have_every_template(self):
  # GUIDialogSettingsBase copies these: categories 10 -> 3, settings 7/8/9/12/13/14/15/11 -> 5, title 2, help 6.
  for name,kind in (('SettingsCategory.xml','togglebutton'),('DialogAddonSettings.xml','togglebutton')):   # board v1.5/mobile-23 screen 3: the open section is a chip with a look of its own, so its template is a toggle button
   root=self.read(name);types={c.get('id'):c.get('type') for c in root.iter('control') if c.get('id')}
   self.assertEqual({k:types.get(k) for k in ('2','3','5','6','7','8','9','10','11','12','13','14','15')},
    {'2':'label','3':'grouplist','5':'grouplist','6':'label','7':'button','8':'radiobutton','9':'spincontrolex','10':kind,
     '11':'image','12':'edit','13':'sliderex','14':'label','15':'colorbutton'},name)
  sheet={c.get('id') for c in self.read('DialogAddonSettings.xml').iter('control')}
  self.assertTrue({'28','29','20','30'}<=sheet)   # OK, Cancel, and the two Fuse keeps hidden
  level=[c for c in self.read('SettingsCategory.xml').iter('control') if c.get('id')=='20'][0]
  self.assertEqual(level.findtext('onclick'),'settingslevelchange')
 def test_conditions_use_kodi_brackets(self):
  # Kodi groups boolean expressions with [ ]; '!(' fails to parse (found in the desktop Kodi rig).
  for name in ('Settings.xml','IOSAccounts.xml','SettingsCategory.xml','DialogAddonSettings.xml'):
   xml=(self.skin/'portrait'/name).read_text();self.assertNotIn('!(',xml,name)
  # Negating a compound condition needs the brackets, or '!' binds to the first term only (profile glyph bug).
  self.assertIn('<visible>![!String.IsEmpty(System.ProfileThumb) + !String.Contains(System.ProfileThumb,DefaultUser)]</visible>',
                (self.skin/'portrait/Settings.xml').read_text())

class BackKey(unittest.TestCase):
 """A phone's Back key in Settings does what the arrow does (2026-12-31). It runs here by Kodi 21.3's own rules (GUIWindow.cpp OnAction and OnMove, GUIAction.cpp): a control that only has commands runs them
 and Back still goes on to the list around it and to the window, which leaves Settings; Back is handled only when a number names a button that can take the focus."""
 PAGES={'custom':'','reimagined':'','library':'reimagined','streaming':'reimagined','badges':'custom','osd':'custom','tabs':'custom','info':'custom','views':'custom'}
 LISTS={'':9300,'custom':9310,'library':9320,'reimagined':9390,'badges':9330,'osd':9340,'tabs':9350,'info':9360,'views':9370,'streaming':9380}
 ROWS={'custom':9113,'reimagined':9119,'library':9709,'streaming':9702,'badges':9414,'osd':9411,'tabs':9401,'info':9412,'views':9413}
 @classmethod
 def setUpClass(cls):
  cls.before=portrait.ON_PC;cls.made={}
  try:
   for pc in (False,True):portrait.ON_PC=pc;cls.made[pc]=portrait.settings_page.settings_window(portrait,'<window id="10004"><controls /></window>')
  finally:portrait.ON_PC=cls.before
  cls.root=ET.fromstring(cls.made[False]);cls.by={c.get('id'):c for c in cls.root.iter('control') if c.get('id')}
 def true(self,cond,page):
  """The few conditions these commands have: the page's name, not, and, or."""
  if not cond:return True
  cond=cond.strip()
  for sign,how in ((' | ',any),(' + ',all)):
   if sign in cond:return how(self.true(c,page) for c in cond.split(sign))
  if cond.startswith('!'):return not self.true(cond[1:],page)
  cond=cond.strip('[]');name='Window(10004).Property(Settings.Page)'
  if cond=='String.IsEmpty(%s)'%name:return page==''
  self.assertTrue(cond.startswith('String.IsEqual(%s,'%name),cond);return cond[:-1].split(',')[1]==page
 def run_actions(self,control,tag,page):
  """All conditions first, then the commands -> (page, focus, left Settings)."""
  todo=[o.text for o in control.findall(tag) if not o.text.isdigit() and self.true(o.get('condition'),page)];focus=None;left=0
  for a in todo:
   if a.startswith('ClearProperty(Settings.Page'):page=''
   elif a.startswith('SetProperty(Settings.Page,'):page=a.split(',')[1]
   elif a.startswith('SetFocus('):focus=int(a[9:-1])
   elif a=='Action(Back)':left+=1
   else:self.assertTrue(a.startswith('RunScript('),a)
  return page,focus,left
 def key(self,focused,page):
  """Back with `focused` having the focus -> (page, focus, left Settings, how often commands ran)."""
  ran=0
  for node in (focused,):      # a list or a group never answers Back (CGUIControlGroup::OnAction): seen in Kodi 2026-12-31, when the page's lists had it and the key still left Settings
   if node.get('id'):      # without a number Kodi does not find it
    if any(not o.text.isdigit() for o in node.findall('onback')):page,_,_=self.run_actions(node,'onback',page);ran+=1
    to=[o.text for o in node.findall('onback') if o.text.isdigit() and self.true(o.get('condition'),page)]
    if to:
     page,focus,left=self.run_actions(self.by[to[0]],'onfocus',page);return page,focus,left,ran+1
  return page,None,1,ran
 def test_key_and_arrow_go_the_same_one_page_up(self):
  arrow=self.by['9001'];self.assertEqual(set(self.PAGES),{o.get('condition').split(',')[-1].rstrip(')') for o in arrow.findall('onclick') if o.text.startswith('SetFocus(')})
  for page,above in self.PAGES.items():
   want=(above,self.ROWS[page],0)
   self.assertEqual(self.run_actions(arrow,'onclick',page),want,page)      # a tap on the arrow: its commands only, none of them is Back
   rows=[c for c in self.by[str(self.LISTS[page])].iter('control') if c.get('type') in ('button','togglebutton','radiobutton')]
   self.assertTrue(rows,page)
   for focused in rows+[arrow]:self.assertEqual(self.key(focused,page),want+(1,),(page,focused.get('id')))      # once, wherever the focus is
 def test_the_first_page_leaves_settings(self):
  kinds={c.get('type') for i in self.LISTS.values() for c in self.by[str(i)].iter('control')};self.assertLessEqual(kinds,{'group','grouplist','image','label','textbox','button','togglebutton','radiobutton'})      # another kind that takes the focus needs the key too
  for page in ('custom','reimagined'):
   for row in self.by['9300'].iter('control'):
    if row.get('type')=='button':self.assertEqual(self.key(row,page)[2:],(0,1),row.get('id'))      # the row that opened the page may still have the focus
  self.assertEqual(self.run_actions(self.by['9001'],'onclick',''),('',None,1))      # the arrow: Back itself, which then finds nothing of ours either
  for focused in [c for c in self.by['9300'].iter('control') if c.get('type')=='button']+[self.by['9001']]:self.assertEqual(self.key(focused,''),('',None,1,0),focused.get('id'))
 def test_two_presses_at_once_stay_in_settings(self):
  """A phone that stutters: the second Back comes before the hidden button has done its work. One page up, the arrow has the focus, Settings stays."""
  button=self.by['9003'];self.assertEqual([(o.get('condition'),o.text) for o in button.findall('onback') if o.text.isdigit()],[(None,'9001')]);self.assertIsNone(self.by['9001'].find('visible'))
  for page,above in self.PAGES.items():self.assertEqual(self.key(button,page),(above,None,0,2),page)
 def test_kodi_counts_it_as_handled_and_nothing_else_reaches_the_button(self):
  button=self.by['9003']
  for c in self.root.iter('control'):
   if c is not button:self.assertFalse([o.text for o in c.findall('onback') if not o.text.isdigit()],c.get('id'))      # commands alone would run twice and then leave Settings
  self.assertEqual(button.find('animation').text,'Focus');self.assertIsNone(button.find('visible'));self.assertFalse(button.findall('onclick'))
  self.assertNotIn('Action(Back)',[o.text for tag in ('onfocus','onback') for o in button.iter(tag)])      # that would call itself
  self.assertFalse([o for tag in ('onup','ondown','onleft','onright') for o in self.root.iter(tag) if o.text=='9003'])
 def test_windows_page_is_as_it_was(self):
  import re
  pc=self.made[True];self.assertNotIn('onback',pc);self.assertNotIn('9003',pc)
  phone=re.sub(r'<onback[^>]*>9003</onback>','',self.made[False]);phone=re.sub(r'<control type="button" id="9003">.*?</control>','',phone,flags=re.S)
  self.assertEqual(phone,pc)      # the phones' page is the PC's and these parts, nothing else

class BuildNumber(unittest.TestCase):
 """Owner: the build number beside Kodi's version at the bottom of Settings."""
 def test_footer_and_reader(self):
  import tempfile,importlib.util
  spec=importlib.util.spec_from_file_location('updates_bn',BOOT/'resources/lib/updates.py');up=importlib.util.module_from_spec(spec);spec.loader.exec_module(up)
  with tempfile.TemporaryDirectory() as d:
   self.assertEqual(up.installed_build(d),'')
   Path(d,'build.json').write_text('{"build": 157, "commit": "abc"}');self.assertEqual(up.installed_build(d),'157')
  source=(BOOT/'resources/lib/settings_page.py').read_text()
  self.assertIn("$INFO[Window(Home).Property(KodiIOS.Build), (build ,)]",source)
  self.assertIn("window.setProperty('KodiIOS.Build',updates.installed_build(root))",(BOOT/'service.py').read_text())

if __name__=='__main__':unittest.main()
