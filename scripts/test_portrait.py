import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,plistlib,re,sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('portrait',shared_files.LIB/'portrait.py')
portrait=importlib.util.module_from_spec(spec);spec.loader.exec_module(portrait)
sys.path.insert(0,str(ROOT/'scripts'))
import ios_portrait

ADDON='''<addon id="skin.arctic.fuse.3" version="3.4.8"><extension point="xbmc.gui.skin">
        <res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />
</extension></addon>'''
FONT='<fonts><fontset id="Default"><include>Font_Default</include></fontset></fonts>'
HOME='<window><onload>RunScript(script.skinvariables)</onload><controls><control type="group" id="98400"><description>frame</description></control></controls></window>'
HUB='<window type="window" id="1101"><controls /></window>'
DIALOG='<window><controls><control type="label" id="1" /><control type="group" id="98400" /></controls></window>'
SETTINGS='<window><controls><control type="list" id="3" /><control type="image" id="98400" /></controls></window>'

class PortraitTests(unittest.TestCase):
 DRAWN=''      # the texture store of the first build: the other tests look their pictures up as a phone does, instead of drawing all of them again (67 builds took over 20 minutes)
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();base=Path(self.tmp.name)
  self.skin=base/'skin.arctic.fuse.3';(self.skin/'1080i').mkdir(parents=True)
  (self.skin/'addon.xml').write_text(ADDON)
  for name,data in {'Font.xml':FONT,'Home.xml':HOME,'Custom_1101_Hub.xml':HUB,'DialogNumeric.xml':DIALOG,'Settings.xml':SETTINGS,'SkinSettings.xml':SETTINGS,'Includes.xml':'<includes />'}.items():
   (self.skin/'1080i'/name).write_text(data)
  self.profile=base/'profile';nodes=self.profile/'addon_data/script.skinvariables/nodes/skin.arctic.fuse.3'
  nodes.mkdir(parents=True)
  (nodes/'skinvariables-shortcut-homewidgets.json').write_text(json.dumps([
   {'label':'Popular','path':'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=movie','target':'videos'},
   {'label':'Sports','path':'RunScript(script.loop.sportshub)','target':''},
   {'label':'Umbrella','path':'plugin://plugin.video.umbrella','target':'videos'},
   {'label':'Library','path':'videodb://movies/titles/','target':'videos'}]))
  store=self.skin/portrait.TEXTURE_CACHE;fresh=self._testMethodName=='test_the_build_ships_the_texture_cache_for_this_code'      # that one checks a real drawing
  if not fresh:self.stored(self.skin)
  self.files=portrait.build(self.skin,self.profile)
  if fresh:self.drawn=len(portrait._TEX['new'])
  if not PortraitTests.DRAWN:PortraitTests.DRAWN=store.read_text(encoding='utf-8')
 def stored(self,skin):
  store=Path(skin)/portrait.TEXTURE_CACHE
  if PortraitTests.DRAWN:store.parent.mkdir(parents=True,exist_ok=True);store.write_text(PortraitTests.DRAWN,encoding='utf-8')
 def tearDown(self):self.tmp.cleanup()
 def read(self,rel):return ET.parse(self.skin/rel).getroot()

 def test_the_build_ships_the_texture_cache_for_this_code(self):
  # Option 4: the phone looks textures up instead of drawing them (iPhone 7, 24 s). The cache is made by the same code that ships.
  data=json.loads((self.skin/portrait.TEXTURE_CACHE).read_text());self.assertEqual(data['rev'],portrait.texture_rev())
  self.assertGreaterEqual(len(data['items']),100);self.assertEqual(self.drawn,len(data['items']))      # all of them drawn now, none looked up
  self.assertEqual(portrait.texture_cache_start(self.skin),len(data['items']))
  again=portrait.portrait_files(self.skin,self.profile);self.assertEqual(portrait._TEX['new'],{})
  self.assertEqual({k:v for k,v in again.items() if k.startswith('extras/portrait/') and k.endswith('.png')},{k:v for k,v in self.files.items() if k.startswith('extras/portrait/') and k.endswith('.png')})
 def test_card_without_art_shows_its_title(self):
  for progress in (False,True):
   card=ET.fromstring(portrait.card_item(False,progress))
   labels=[c for c in card.iter('control') if c.get('type')=='label' and (c.findtext('visible') or '')==portrait.CARD_NO_ART]
   self.assertEqual(len(labels),1)
   self.assertEqual(labels[0].findtext('label'),'$INFO[ListItem.Label]')
   for key in ('landscape','fanart','thumb'):self.assertIn('String.IsEmpty(ListItem.Art(%s))'%key,portrait.CARD_NO_ART)
 def test_every_xml_parses(self):
  for rel in self.files:
   if rel.endswith('.xml'):ET.parse(self.skin/rel)
 def test_resolutions_added_once_and_landscape_default_kept(self):
  data=(self.skin/'addon.xml').read_text()
  self.assertEqual(data.count('folder="portrait"'),2);self.assertIn('default="true" folder="1080i"',data)
  self.assertFalse(portrait.add_resolutions(self.skin/'addon.xml'))
 def test_square_pixels_in_iphone_safe_area(self):
  # 402 x (874-62-34) pt
  self.assertAlmostEqual(portrait.WIDTH/portrait.HEIGHT,402/778,places=3)
 def test_rows_only_for_lists_of_titles(self):
  home=(self.skin/'portrait/Home.xml').read_text()
  # TMDb Helper rows sit in Includes.xml (cached route or live path, ios_cache); other rows keep their path in Home.
  self.assertIn('info=popular',(self.skin/'portrait/Includes.xml').read_text());self.assertIn('videodb://movies/titles/',home)
  self.assertNotIn('sportshub',home);self.assertNotIn('plugin://plugin.video.umbrella<',home)
 def test_hub_keeps_fuse_onloads_window_id_and_has_tab_bar(self):
  home=self.read('portrait/Home.xml');self.assertEqual(home.findtext('onload'),'RunScript(script.skinvariables)')
  hub=self.read('portrait/Custom_1101_Hub.xml');self.assertEqual(hub.get('id'),'1101')
  # Movies and TV forward to their group in Home, so they keep their rows loaded between tab switches.
  self.assertEqual([o.text for o in hub.findall('onload')][-2:],['SetProperty(Portrait.Tab,tv,home)','ReplaceWindow(Home)'])
  ids=[c.get('id') for c in home.iter('control') if c.get('id')]
  self.assertEqual(len(ids),len(set(ids)),'control ids repeat across hubs')
  for offset in (0,10000,20000):
   self.assertTrue({str(n+offset) for n in (4000,4001,4002,5000,9200,9450,9206,9207)}<=set(ids))
 def test_hub_groups_switch_by_tab_property(self):
  home=self.read('portrait/Home.xml')
  for gid,tab in (('3900',''),('13900','movies'),('23900','tv')):
   group=home.find(".//control[@id='%s']"%gid);cond=group.findtext('visible')
   self.assertIn('Portrait.Tab',cond);self.assertTrue(cond.endswith(tab+')') if tab else cond.startswith('String.IsEmpty'))
   # each hub's rows and tab bar live inside its own group
   self.assertIsNotNone(group.find(".//control[@id='%d']"%(int(gid)+1101)))
  movies_tab=home.find(".//control[@id='19451']")
  # Movies is already loaded (the preloader): its tab only shows it.
  self.assertEqual([o.text for o in movies_tab.findall('onclick')],['SetProperty(Portrait.Tab,movies,home)','ReplaceWindow(Home)','SetFocus(14000)'])
 def test_last_row_clears_the_tab_bar(self):
  home=self.read('portrait/Home.xml');page=home.find(".//control[@id='5000']")
  self.assertEqual(page.findtext('height'),str(portrait.HEIGHT))
  self.assertGreaterEqual(int(list(page)[-1].findtext('height')),300)
 def test_select_dialog_has_kodi_control_ids(self):
  ids={c.get('id') for c in self.read('portrait/DialogSelect.xml').iter('control')}
  self.assertTrue({'1','2','3','5','6','7','8'}<=ids)
 def test_video_info_has_play_button(self):
  ids={c.get('id') for c in self.read('portrait/DialogVideoInfo.xml').iter('control')}
  self.assertIn('8',ids);self.assertIn('4',ids)
 def test_landscape_windows_are_shrunk_without_the_safe_area_frame(self):
  root=self.read('portrait/SkinSettings.xml');ids=[c.get('id') for c in root.iter('control')]
  self.assertNotIn('98400',ids);self.assertIn('3',ids)
  zoom=root.find('controls/control/animation')
  self.assertEqual(zoom.get('effect'),'zoom');self.assertEqual(zoom.get('start'),'0,0,1920,1080')
  # Full windows get a background; dialogs stay transparent over the window below.
  self.assertEqual(root.find('controls/control').get('type'),'image')
  self.assertEqual(self.read('portrait/DialogNumeric.xml').find('controls/control').get('type'),'group')
 def test_landscape_header_overlay_is_empty_in_portrait(self):
  self.assertEqual(len(list(self.read('portrait/Custom_1182_Dialog_Topmenu_Overlay.xml').iter('control'))),0)
 def test_includes_chain_to_fuse_and_define_variables(self):
  root=self.read('portrait/Includes.xml')
  self.assertEqual(root.find('include').get('file'),'../1080i/Includes.xml')
  self.assertTrue({'Portrait_Hero_Art','Portrait_Show_Art','Portrait_Select_Art'}<={v.get('name') for v in root.iter('variable')})
 def test_fonts_added_to_every_fontset(self):
  names={f.findtext('name') for f in self.read('portrait/Font.xml').iter('font')}
  self.assertIn('p_title',names)
 def test_the_score_font_keeps_its_own_file_and_ships_with_the_page(self):
  # Live Now's scores (owner, 2026-11-21): Barlow Condensed ExtraBold, drawn from its own file even where every other style is the phone's SF.
  fonts=portrait.fonts(FONT,'SF-UI.ttf')
  score=[f for f in ET.fromstring(fonts).iter('font') if f.findtext('name')=='p_score']
  self.assertTrue(score);self.assertTrue(all(f.findtext('filename')==portrait.SCORE_FONT and f.find('style') is None for f in score))
  other=[f for f in ET.fromstring(fonts).iter('font') if f.findtext('name')=='p_title']
  self.assertTrue(all(f.findtext('filename')=='SF-UI.ttf' for f in other))
  files=portrait.portrait_files(self.skin,self.profile)
  self.assertTrue(files['fonts/'+portrait.SCORE_FONT].startswith(b'\x00\x01\x00\x00'))   # a TrueType file, kept in the repository as base64 text (score_font.py)
  self.assertTrue(files['extras/portrait/football.png'].startswith(b'\x89PNG'))              # drawn by portrait.football(): the repository takes no images
  self.assertTrue((shared_files.BOOT/'resources/fonts/OFL-BarlowCondensed.md').is_file())   # its licence travels with it
 def test_refresh_is_idempotent_and_follows_widget_changes(self):
  self.assertEqual(portrait.refresh(self.skin,self.profile),[])
  nodes=self.profile/'addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/skinvariables-shortcut-homewidgets.json'
  nodes.write_text(json.dumps([{'label':'New row','path':'plugin://x/?a=1','target':'videos'}]))
  self.assertEqual(portrait.refresh(self.skin,self.profile),['portrait/Home.xml','portrait/Includes.xml','1080i/Includes_Portrait.xml'])
 def test_old_writable_copy_gets_the_portrait_layout(self):
  # A phone that ran an earlier build keeps a Fuse copy without the portrait folder or resolution.
  import shutil;shutil.rmtree(self.skin/'portrait');(self.skin/'addon.xml').write_text(ADDON)
  self.assertTrue(portrait.missing(self.skin))
  portrait.build(self.skin,self.profile)
  self.assertFalse(portrait.missing(self.skin));self.assertTrue((self.skin/'portrait/Home.xml').is_file())
 def test_a_start_changes_nothing_after_the_build(self):
  # Build 88: navigation framed the new video controls, the portrait refresh rewrote them, and each start
  # reloaded the skin four times. Navigation then portrait, as the bootstrap runs them, must settle at once.
  nav=importlib.util.spec_from_file_location('nav2',shared_files.LIB/'navigation.py');n=importlib.util.module_from_spec(nav);nav.loader.exec_module(n)
  skin=Path(self.tmp.name)/'fresh'/'skin.arctic.fuse.3';(skin/'1080i').mkdir(parents=True);(skin/'addon.xml').write_text(ADDON)
  plain='<?xml version="1.0" encoding="UTF-8"?>\n<window>\n<controls>\n<control type="label" id="1"><label>x</label></control>\n</controls>\n</window>\n'
  for name in ('Home.xml','VideoOSD.xml','DialogSeekBar.xml','Settings.xml','Includes.xml','Font.xml'):
   (skin/'1080i'/name).write_text(FONT if name=='Font.xml' else '<includes />' if name=='Includes.xml' else plain)
  self.stored(skin);n.patch_skin(skin);portrait.build(skin,self.profile)
  for _ in range(2):self.assertEqual(n.patch_skin(skin),[]);self.assertEqual(portrait.refresh(skin,self.profile),[])
 def test_deck_page_for_portrait(self):
  page=self.read('portrait/DeckSourceSelect.xml');ids={c.get('id') for c in page.iter('control')}
  self.assertTrue({'32500','32501','32503'}<=ids)  # what deck_picker.py drives
  xml=(self.skin/'portrait/DeckSourceSelect.xml').read_text()
  for prop in ('deck.poster','deck.fanart','deck.title','deck.meta','deck.plot','deck.quality_label','deck.count_label','ListItem.Property(badge)'):self.assertIn(prop,xml)
 def test_player_controls_replace_fuse_osd(self):
  (self.skin/'1080i/DialogSeekBar.xml').write_text('<?xml version="1.0"?>\n<window>\n<controls/></window>')
  files=portrait.portrait_files(self.skin,self.profile)
  osd=ET.fromstring(files['1080i/VideoOSD.xml']);ids={c.get('id') for c in osd.iter('control')}
  # close, Play on TV, back 10 / play-pause / forward 10, speed / audio / subtitles, seek, Info, Continue Watching
  self.assertTrue({'7101','7102','7111','7112','7113','7121','7122','7123','7131','7141','7142','7201'}<=ids)
  clicks=[o.text for o in osd.iter('onclick')]
  for action in ['PlayerControl(Stop)','RunScript(service.kodi.ios.bootstrap,cast)','Seek(-10)','PlayerControl(Play)','Seek(10)',
                 'RunScript(service.kodi.ios.bootstrap,speed)','RunScript(service.kodi.ios.bootstrap,tracks,audio)','RunScript(service.kodi.ios.bootstrap,tracks,subtitles)','ActivateWindow(1193)']:self.assertIn(action,clicks)
  self.assertNotIn('volume',files['1080i/VideoOSD.xml'].decode().lower())
  self.assertIn('$NUMBER[10]',files['1080i/VideoOSD.xml'].decode())  # a bare 10 is a Kodi string id
  # r4: Fuse's seek bar is replaced by a window that never shows (the owner wants only the controls' bar); Kodi's
  # progress control 401 stays.
  seek=ET.fromstring(files['1080i/DialogSeekBar.xml']);self.assertEqual(seek.find('visible').text,'false')
  self.assertEqual([c.get('id') for c in seek.iter('control') if c.get('id')],['401'])
  # Pinned to the left/centre/right, never a fixed x beyond Fuse's 16:9 width (Kodi loads the seek bar upright).
  for root in (seek,osd):
   for c in root.iter('control'):
    x=c.find('left')
    if x is not None and x.text.isdigit():self.assertLess(int(x.text)+int((c.find('width').text if c.find('width') is not None and c.find('width').text.isdigit() else 0)),1920,ET.tostring(c)[:200])
  self.assertTrue(files['extras/portrait/airplay.png'].startswith(b'\x89PNG'))
  nav=importlib.util.spec_from_file_location('nav',shared_files.LIB/'navigation.py');n=importlib.util.module_from_spec(nav);nav.loader.exec_module(n)
  self.assertEqual(n.patch_osd(files['1080i/VideoOSD.xml'],'VideoOSD.xml'),files['1080i/VideoOSD.xml'])
 def test_landscape_video_text_clear_of_the_dynamic_island(self):
  # Build 191 (owner): over landscape video the title, "4K • 1 hr 37 mins", plot and "Ends at" (Fuse's info overlay)
  # and the back chevron sat under the camera island. The island can be on either side: SAFE from both edges.
  SAFE=portrait.player_osd.SAFE;self.assertGreaterEqual(SAFE,140)
  fuse=('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog" id="1152"><visible>$EXP[Exp_OSD_QuickInfo]</visible><controls>'
        '<control type="group"><include content="OSD_Progress_Details_Extended"><param name="align">bottom</param></include>'
        '<control type="grouplist"><left>40</left><bottom>40</bottom><control type="label"><left>40</left><label>$INFO[VideoPlayer.Title]</label></control></control></control>'
        '</controls></window>\n')
  skin=Path(self.tmp.name)/'video'/'skin.arctic.fuse.3';(skin/'1080i').mkdir(parents=True);(skin/'addon.xml').write_text(ADDON)
  for name,data in {'Font.xml':FONT,'Includes.xml':'<includes />','Home.xml':'<window><controls /></window>','VideoOSD.xml':'<window><controls /></window>'}.items():(skin/'1080i'/name).write_text(data)
  for name in portrait.player_osd.INSET:(skin/'1080i'/name).write_text(fuse)
  nav=importlib.util.spec_from_file_location('nav3',shared_files.LIB/'navigation.py');n=importlib.util.module_from_spec(nav);nav.loader.exec_module(n)
  self.stored(skin);n.patch_skin(skin);portrait.build(skin,self.profile)
  for _ in range(2):self.assertEqual(n.patch_skin(skin),[]);self.assertEqual(portrait.refresh(skin,self.profile),[])
  for name in portrait.player_osd.INSET:
   self.assertIn(name,portrait.OWN_1080I);self.assertFalse((skin/'portrait'/name).exists(),name)
   root=ET.parse(skin/'1080i'/name).getroot();top=list(root.find('controls'))
   inset=top[0];self.assertEqual((inset.findtext('left'),inset.findtext('right')),(str(SAFE),str(SAFE)),name)
   # Everything Fuse drew is inside the inset; only the safe-area frame (black bars outside the screen) is not.
   # A phone's Skip intro stands beside it (not on a PC): a clear area for the tap, the button SAFE from its edge by itself, and a note in the middle.
   skip={c.get('id'):c for c in top[1:] if c.get('id') in ('71660','71620','7164')}
   if skip:self.assertEqual((name,set(skip)),('VideoFullScreen.xml',{'71660','71620','7164'}));self.assertGreaterEqual(int(skip['71620'].findtext('right')),SAFE);self.assertTrue(skip['7164'].findtext('centerleft'))
   self.assertEqual([c.get('id') for c in top[1:] if c.get('id') not in skip],['98400'],name);self.assertEqual(len(list(inset.iter('include'))),1,name)
   self.assertEqual(root.findtext('visible'),'$EXP[Exp_OSD_QuickInfo]')
  # Our controls: each piece pinned left or right stays SAFE from that edge; the right-hand group keeps SAFE inside.
  osd=ET.parse(skin/'1080i/VideoOSD.xml').getroot()
  def pinned(node):
   if any(node.find(k) is not None for k in ('left','right','centerleft')):yield node
   else:
    for child in node.findall('control'):yield from pinned(child)
  checked=0
  for c in [p for top in osd.find('controls').findall('control') for p in pinned(top)]:
   if c.find('centerleft') is not None:continue
   if c.get('type')=='image' and any(t in (c.findtext('texture') or '') for t in ('white.png','fade_')):continue   # shades over the video
   if c.get('type')=='image' and 'EB18181C' in ET.tostring(c).decode():continue   # the Continue Watching sheet runs edge to edge on purpose
   if c.get('id')=='7100':continue   # ISSUE-279: the clear tap-to-hide area under the controls (nothing drawn or read)
   if c.findtext('right')=='0' and c.findtext('width'):
    w=int(c.findtext('width'))
    for d in c.iter('control'):
     if d is not c and (d.findtext('left') or '').isdigit():self.assertLessEqual(int(d.findtext('left'))+int(d.findtext('width')),w-SAFE,ET.tostring(d)[:160]);checked+=1
    continue
   for edge in ('left','right'):
    v=c.findtext(edge)
    if v is not None and v.lstrip('-').isdigit():self.assertGreaterEqual(int(v),SAFE,(edge,ET.tostring(c)[:160]));checked+=1
  self.assertGreater(checked,10)
 def test_buttons_run_pages_by_addon_id(self):
  # "Script invoked without an addon" (ISSUE-071): every RunScript of the setup add-on in the generated files names
  # the add-on and a page default.py knows, and that page exists.
  import re
  spec=importlib.util.spec_from_file_location('boot_default',shared_files.BOOT/'default.py');d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
  text=''.join(v.decode('utf-8','replace') for k,v in portrait.portrait_files(self.skin,self.profile).items() if k.endswith('.xml'))
  pages=set(re.findall(r'RunScript\(service\.kodi\.ios\.bootstrap,([a-z_]+)',text));self.assertTrue({'notifications','cast','speed'}<=pages,pages)
  for page in pages:
   self.assertIn(page,d.PAGES);self.assertTrue((shared_files.BOOT/(page+'.py')).is_file(),page)
  self.assertNotIn('RunScript(special://xbmc/addons/service.kodi.ios.bootstrap/',text)
  path,argv=d.target(['default.py','download','kind=season','season=2']);self.assertTrue(path.endswith('download.py'));self.assertEqual(argv[1:],['kind=season','season=2'])
  path,argv=d.target(['default.py']);self.assertTrue(path.endswith('recover.py'))
 def test_episode_page_keeps_the_season_selector(self):
  # ISSUE-334 (owner, build 502): tapping a season opened its episodes page without the season row. Option A (2026-11-28): the row is now one "Season ⌄" link that opens season_menu.
  xml=portrait.portrait_files(self.skin,self.profile)['portrait/MyVideoNav.xml'].decode()
  root=ET.fromstring(xml);link=root.find(".//control[@id='9900']//control[@id='9005']")
  self.assertIsNotNone(link)
  clicks=link.findall('onclick');self.assertEqual(len(clicks),3)
  self.assertEqual([c.text for c in clicks],['RunScript(service.kodi.ios.bootstrap,season_menu,mode=%s)'%m for m in ('seasons','tmdb','library')])   # the script reads the page itself (an infolabel in a skin action came back empty)
  self.assertIsNone(root.find(".//control[@id='48']")); self.assertIsNone(root.find(".//control[@id='47']")); self.assertIsNone(root.find(".//control[@id='49']"))   # no season pills any more
  chips=root.find(".//control[@id='50']")   # owner 2026-12-12: the seasons container draws the season chips again (the dropdown stays on an episodes page)
  self.assertEqual(chips.findtext('height'),'124');self.assertEqual(chips.findtext('visible'),'Container.Content(seasons)')
  self.assertIn('season',ET.tostring(chips,encoding='unicode'))
  variable=re.search(r'<variable name="Portrait_Season_Chips_Path">(.*?)</variable>',portrait.VARIABLES.replace('&amp;','&')).group(1)
  self.assertIn('info=seasons&tmdb_type=tv&tmdb_id=$INFO[Container(52).ListItem.Property(tvshow.tmdb_id)]',variable)
  self.assertIn('condition="!String.IsEmpty(Container(52).ListItem.Property(tvshow.tmdb_id))"',variable)   # no id, no request (build 615 log)
  self.assertIn('Container.Content(seasons) + Integer.IsGreater(Container(50).NumItems,1)',xml)   # one season: no selector row
  self.assertIsNone(root.find(".//control[@id='9006']"))   # no pinned season control (owner, 2026-11-28): the link beside Episodes is the one place
 def test_no_infolabel_markup_inside_conditions(self):
  # ISSUE-333 (owner log 218a6000, "Misplaced [" / "Error parsing boolean expression"): Kodi cannot parse $INFO[...]
  # inside a condition; a bare infolabel is compared instead (GUIInfoManager: string bools translate param 2).
  import re
  bad=[]
  for name,data in portrait.portrait_files(self.skin,self.profile).items():
   if not name.endswith('.xml'):continue
   text=data.decode('utf-8','replace')
   for cond in re.findall(r'<visible[^>]*>(.*?)</visible>',text,re.S)+re.findall(r'condition="([^"]*)"',text):
    if '$INFO[' in cond or '$VAR[' in cond or '$ESCINFO[' in cond:bad.append((name,cond[:160]))
  self.assertEqual(bad,[])
 def test_fuse_splash_never_shows(self):
  files=portrait.portrait_files(self.skin,self.profile);splash=ET.fromstring(files['portrait/Custom_1198_Dialog_Startup.xml'])
  self.assertEqual((splash.get('id'),splash.get('type'),splash.find('visible').text),('1198','dialog','false'))
 def test_start_skips_an_unchanged_refresh(self):
  first=portrait.refresh_if_needed(self.skin,self.profile)
  self.assertEqual(portrait.refresh_if_needed(self.skin,self.profile),[])
  calls=[];real=portrait.refresh
  try:
   portrait.refresh=lambda skin,profile:calls.append(1) or []
   self.assertEqual(portrait.refresh_if_needed(self.skin,self.profile),[]);self.assertEqual(calls,[])
   # Writing our own 1080i files is not a change; a Fuse file or the widget list is.
   (self.skin/'1080i/VideoOSD.xml').write_text('<window />');portrait.refresh_if_needed(self.skin,self.profile);self.assertEqual(calls,[])
   home=self.skin/'1080i/Home.xml';home.write_text(home.read_text()+' ');portrait.refresh_if_needed(self.skin,self.profile);self.assertEqual(calls,[1])
  finally:portrait.refresh=real
 def test_our_screen_shape_in_addon_xml_does_not_draw_the_pages_again(self):
  # Android, 2027-01-01: an update put the package's addon.xml back; the start wrote the shape after it had noted the inputs, and the next start drew every page again (49.6 s, 0 files).
  class X:
   LOGINFO=1;LOGWARNING=2;LOGERROR=3
   def log(self,m,level=0):pass
   def getCondVisibility(self,c):return False
   def getInfoLabel(self,k):return ''
   def executeJSONRPC(self,r):return '{}'
  portrait.build(self.skin,self.profile);addon=self.skin/'addon.xml';own=addon.read_text(encoding='utf-8');ran=[]
  addon.write_text(own.replace('aspect="%s"'%portrait.RES[0][0],'aspect="9:19.5"'),encoding='utf-8');self.assertNotEqual(addon.read_text(encoding='utf-8'),own)
  self.assertIn('addon.xml',portrait.refresh_skin(X(),ran.append,self.skin,self.profile));self.assertEqual(addon.read_text(encoding='utf-8'),own)
  with mock.patch.object(portrait,'refresh',lambda *_:self.fail('the pages are drawn again')):
   self.assertEqual(list(portrait.refresh_skin(X(),ran.append,self.skin,self.profile)),[])
  setup=shared_files.find('service.py')
  self.assertIn("invoke('UpdateLocalAddons');portrait.note_inputs(skin,profile)",setup.read_text(encoding='utf-8'))      # a tablet's set-up
 def test_own_1080i_files_are_not_inputs(self):
  # Build-132 start: a rebuild and full reload ~9 s after Home showed. Every 1080i file the refresh writes must stay out
  # of the fingerprint, or a later rewrite of it (navigation's start-up patching) would rebuild at every start.
  own={k.split('/',1)[1] for k in portrait.portrait_files(self.skin,self.profile) if k.startswith('1080i/')}
  self.assertTrue(own<=portrait.OWN_1080I,own-portrait.OWN_1080I)
  portrait.refresh_if_needed(self.skin,self.profile)
  for name in own:(self.skin/'1080i'/name).write_text('<window>patched</window>')
  self.assertEqual(portrait.refresh_if_needed(self.skin,self.profile),[])
 def test_reload_only_for_what_kodi_already_read(self):
  self.assertFalse(portrait.needs_reload(['portrait/MyVideoNav.xml','portrait/IOSLibraryFiles.xml']))
  # Build 319: a changed custom window (the Library tab's Custom_1103_Hub) kept its old layout until the next start.
  self.assertTrue(portrait.needs_reload(['portrait/Custom_1103_Hub.xml']))
  self.assertTrue(portrait.needs_reload(['portrait/Custom_1105_Search.xml','portrait/MyVideoNav.xml']))
  for path in ('portrait/Font.xml','portrait/Includes.xml','portrait/Home.xml','portrait/DialogBusy.xml','extras/portrait/glass.png','addon.xml'):
   self.assertTrue(portrait.needs_reload(['portrait/MyVideoNav.xml',path]),path)
  self.assertTrue(portrait.needs_reload(['portrait/Custom_1105_Search.xml'],lambda c:c=='Window.IsVisible(Custom_1105_Search.xml)'))
 def test_refresh_skin_skips_the_reload_for_unopened_windows(self):
  class X:
   LOGINFO=1;LOGWARNING=2;LOGERROR=3
   def __init__(self):self.logs=[]
   def log(self,m,level=0):self.logs.append(m)
   def getCondVisibility(self,c):return False
   def getInfoLabel(self,k):return {'System.ScreenHeight':'1920','System.ScreenWidth':'1080'}.get(k,'')
   def executeJSONRPC(self,r):return '{}'
  portrait.build(self.skin,self.profile);ran=[];xbmc=X()
  real=portrait.refresh_if_needed
  try:
   portrait.refresh_if_needed=lambda skin,profile:['portrait/IOSLibraryFiles.xml']
   portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile);self.assertNotIn('ReloadSkin()',ran)
   self.assertIn('no reload needed',xbmc.logs[-1])
   portrait.refresh_if_needed=lambda skin,profile:['portrait/Font.xml','portrait/Custom_1105_Search.xml']
   portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile);self.assertIn('ReloadSkin()',ran)
  finally:portrait.refresh_if_needed=real
 def test_the_log_says_skin_reloaded_only_when_it_was(self):
  # Sir's iPhone, build 1388: "skin reloaded" in the log while the reload still waited for Home, and it never came.
  class X:
   LOGINFO=1;LOGWARNING=2;LOGERROR=3
   def __init__(self,home,wide=False):self.logs=[];self.home=home;self.wide=wide
   def log(self,m,level=0):self.logs.append(m)
   def getCondVisibility(self,c):return c=='Window.IsActive(home)' and self.home
   def getInfoLabel(self,k):return {'System.ScreenHeight':'1080' if self.wide else '1920','System.ScreenWidth':'1920' if self.wide else '1080'}.get(k,'')
   def executeJSONRPC(self,r):return '{}'
  portrait.build(self.skin,self.profile)
  with mock.patch.object(portrait,'refresh_if_needed',lambda skin,profile:['portrait/Font.xml']):
   for xbmc,closing,done in ((X(True),False,True),(X(False),True,False),(X(True,wide=True),False,False)):
    ran=[];seen=[]
    def wait(seconds):seen.append(any('skin reloaded' in line for line in xbmc.logs));return closing
    portrait.refresh_skin(xbmc,lambda c:(ran.append(c),seen.append(any('skin reloaded' in line for line in xbmc.logs))),self.skin,self.profile,wait)
    self.assertEqual('ReloadSkin()' in ran,done);self.assertEqual(any('skin reloaded' in line for line in xbmc.logs),done);self.assertFalse(any(seen))
    self.assertEqual(any('the skin reload waits for Home' in line for line in xbmc.logs),not xbmc.wide)
 def test_the_first_launch_of_an_update_reloads_the_skin_once(self):
  # ISSUE-612 (owner, build 1009): pages opened after an update showed the OLD layout because files were rewritten with no reload.
  class X:
   LOGINFO=1;LOGWARNING=2;LOGERROR=3
   def __init__(self):self.logs=[]
   def log(self,m,level=0):self.logs.append(m)
   def getCondVisibility(self,c):return False
   def getInfoLabel(self,k):return {'System.ScreenHeight':'1920','System.ScreenWidth':'1080'}.get(k,'')
   def executeJSONRPC(self,r):return '{}'
  portrait.build(self.skin,self.profile);ran=[];xbmc=X()
  real=portrait.refresh_if_needed
  try:
   portrait.refresh_if_needed=lambda skin,profile:['portrait/IOSAccounts.xml']   # an unopened page: the old rule would not reload
   portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile);self.assertNotIn('ReloadSkin()',ran)   # no earlier marker: not an update launch
   marker=Path(self.profile)/portrait.INPUTS;marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text('{"inputs":"old"}\n')
   portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile);self.assertIn('ReloadSkin()',ran)
   ran.clear();portrait.refresh_if_needed=lambda skin,profile:[]   # nothing rewritten: no reload
   portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile);self.assertNotIn('ReloadSkin()',ran)
  finally:portrait.refresh_if_needed=real
 def test_an_updated_phone_loses_the_two_retired_rows_at_its_next_start(self):
  """Set up already, same navigation revision, so set-up never runs update_nodes again (Mobile lead, 2026-12-31): the start itself takes the rows and draws Home once."""
  import navigation,shared_files
  class X:
   LOGINFO=1;LOGWARNING=2;LOGERROR=3
   def __init__(self):self.logs=[]
   def log(self,m,level=0):self.logs.append(m)
   def getCondVisibility(self,c):return False
   def getInfoLabel(self,k):return {'System.ScreenHeight':'1920','System.ScreenWidth':'1080'}.get(k,'')
   def executeJSONRPC(self,r):return '{}'
  shipped=json.loads((shared_files.ROOT/'migration/ios/userdata'/portrait.NODES.format('homewidgets')).read_text(encoding='utf-8'));at=[r['label'] for r in shipped].index('Local library')
  gone=lambda label,n,target:{'label':label,'path':'videodb://movies/titles/','icon':'special://profile/media/local_media_root_0%d/'%n,'target':target}
  older=shipped[:at]+[gone('Live Sports',6,''),gone('Local library',7,'videos'),gone('Elementum-SSD',8,'videos')]+shipped[at+1:]
  path=self.profile/portrait.NODES.format('homewidgets');rows=lambda:(self.skin/'portrait/Home.xml').read_text(encoding='utf-8').count('videodb://movies/titles/')
  labels=lambda:[r['label'] for r in json.loads(path.read_text(encoding='utf-8'))]
  def older_phone(items):
   rank=lambda r:2 if r['path'].lower().startswith(navigation.LOCAL) else 1 if any(a in r['path'].lower() for a in navigation.ACCOUNT) else 0
   path.write_text(json.dumps(sorted(items,key=rank)));portrait.refresh(self.skin,self.profile)
   marker=self.profile/portrait.INPUTS;marker.parent.mkdir(parents=True,exist_ok=True);marker.write_text(json.dumps({'inputs':portrait.fingerprint(self.skin,self.profile)}))
  called=[];real=navigation.update_nodes
  older_phone(older);three=rows();self.assertIn('Live Sports',labels())
  try:
   navigation.update_nodes=lambda *a:called.append(1)
   ran=[];xbmc=X();changed=portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile)
   self.assertNotIn('Live Sports',labels());self.assertNotIn('Elementum-SSD',labels());self.assertIn('Local library',labels())
   self.assertIn('portrait/Home.xml',changed);self.assertLess(rows(),three);self.assertIn(portrait.HERE.split('?')[1]+'&amp;stamp=$INFO[Window(Home).Property(KodiIOS.HereStamp)]</content>',(self.skin/'portrait/Home.xml').read_text(encoding='utf-8'));self.assertEqual(ran.count('ReloadSkin()'),1);self.assertEqual(called,[])
   ran.clear();self.assertEqual(list(portrait.refresh_skin(xbmc,ran.append,self.skin,self.profile)),[]);self.assertNotIn('ReloadSkin()',ran)      # the next start: nothing to do
  finally:navigation.update_nodes=real
  own=[dict(r,label='Films') if r['label']=='Local library' else r for r in older]
  older_phone(own);kept,before=path.read_bytes(),rows();ran=[]
  self.assertEqual(list(portrait.refresh_skin(X(),ran.append,self.skin,self.profile)),[]);self.assertEqual((path.read_bytes(),rows()),(kept,before));self.assertNotIn('ReloadSkin()',ran)
 def test_san_francisco_from_the_phone_when_present(self):
  with tempfile.TemporaryDirectory() as tmp:
   sys_font=Path(tmp)/'SFUI.ttf';sys_font.write_bytes(b'font');skin=Path(tmp)/'skin'
   self.assertEqual(portrait.system_font(skin,(str(Path(tmp)/'missing.ttf'),str(sys_font))),'SF-UI.ttf')
   self.assertEqual((skin/'fonts/SF-UI.ttf').read_bytes(),b'font')
   self.assertIsNone(portrait.system_font(skin,(str(Path(tmp)/'missing.ttf'),)))
  root=ET.fromstring(portrait.fonts('<fonts><fontset id="Default"/></fonts>','SF-UI.ttf'))
  fonts={f.findtext('name'):(f.findtext('filename'),f.findtext('style')) for f in root.iter('font')}
  self.assertEqual(fonts['p_large'],('SF-UI.ttf','bold'))
  # Heavier than build-132: primary labels bold too; secondary grey text stays regular.
  self.assertEqual(fonts['p_body'],('SF-UI.ttf','bold'));self.assertEqual(fonts['p_sub'],('SF-UI.ttf',None));self.assertEqual(fonts['p_cap'],('SF-UI.ttf',None))
  for name in ('p_title','p_h2','p_h3','p_tab','p_btn','p_tile','p_foot_b'):self.assertEqual(fonts[name][1],'bold',name)
  for filename in ('Inter-Medium.ttf','Inter-SemiBold.ttf','Inter-Black.ttf','Inter-ExtraBold.ttf'):self.assertTrue(portrait.sf_bold('x',filename),filename)
  self.assertFalse(portrait.sf_bold('x','Inter-Regular.ttf'));self.assertFalse(portrait.sf_bold('x','Inter-Light.ttf'))
  root=ET.fromstring(portrait.fonts('<fonts><fontset id="Default"/></fonts>'))
  self.assertTrue(all(f.findtext('filename').startswith('Inter') for f in root.iter('font') if not f.findtext('name').startswith('p_score')))   # the score font is its own file
 def test_textures_are_png(self):
  for name,data in portrait.textures().items():self.assertTrue(data.startswith(b'\x89PNG'),name)

 def test_tab_bar_order_and_no_drive(self):
  self.assertEqual([t[1] for t in portrait.TABS],['Home','Movies','TV','Library','Search'])
  home=(self.skin/'portrait/Home.xml').read_text();self.assertNotIn('googledrive',home.split('tab bar')[1])
 def test_continue_watching_leads_each_hub(self):
  root=self.read('portrait/Home.xml')
  includes=(self.skin/'portrait/Includes.xml').read_text()
  for offset,kind,tab in ((0,'all','home'),(20000,'episode','tv'),(10000,'movie','movies')):
   first=root.find(".//control[@id='%d']"%(5001+offset))
   content=first.findtext('content')
   # The preloader: every hub's rows hold their real path and load when Home opens.
   self.assertEqual(content,portrait.CONTINUE+kind+portrait.CONTINUE_STAMP)   # ISSUE-284: the removal stamp reloads the row
   self.assertNotIn('Portrait_Row_%s_0'%tab,includes)
 def test_preloader_loads_every_hub_at_once(self):
  # Owner (build-135): back to the preloader: no row or hero waits for a flag or a timer.
  root=self.read('portrait/Home.xml');includes=(self.skin/'portrait/Includes.xml').read_text()
  import re
  self.assertNotIn('Portrait_Row_',includes);self.assertIsNone(re.search(r'Portrait_Hero_(home|movies|tv)"',includes))
  self.assertNotIn('Portrait.Load.',ET.tostring(root,encoding='unicode'))
  self.assertFalse([o.text for o in root.findall('onload') if 'AlarmClock(portrait' in (o.text or '')])
 def test_fuse_home_onloads_no_longer_run_scripts(self):
  root=self.read('portrait/Home.xml')
  for o in root.findall('onload'):
   self.assertNotIn('skinvariables-splash.json',o.text or '');self.assertNotIn('Action_RatingsMonitor',o.text or '')
  startup=self.read('portrait/Startup.xml');texts=[(o.get('condition'),o.text) for o in startup.findall('onload')]
  self.assertEqual(texts[1],('Skin.HasSetting(Portrait.FuseStartupDone)','ReplaceWindow(Home)'))
 def test_old_in_progress_rows_are_replaced(self):
  self.assertTrue(portrait.in_progress({'label':'In Progress Movies','path':'special://profile/playlists/video/In Progress Movies.xsp'}))
  self.assertFalse(portrait.in_progress({'label':'Popular','path':'plugin://x/?info=popular'}))
 def test_library_and_search_pages(self):
  lib=(self.skin/'portrait/Custom_1103_Hub.xml').read_text()
  self.assertIn('plugin://plugin.video.kodi.ios.watch/?action=library&amp;type=movie',lib);self.assertIn('plugin://plugin.video.kodi.ios.watch/?action=library&amp;type=tv',lib)  # owner: Home keeps the poster grid
  search=self.read('portrait/Custom_1105_Search.xml')
  self.assertIsNone(search.find('onload[.="RunScript(script.skinvariables)"]'))
  self.assertEqual(len(search.findall(".//control[@id='5100']/content/item")),len(portrait.CATEGORIES))
  self.assertIn('ActivateWindow(Videos,plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=tv&with_id=True&with_genres=18&sort_by=popularity.desc,return)',[o.text for o in search.iter('onclick')])
 def test_context_menu_has_kodi_ids_and_fixed_layout(self):
  root=self.read('portrait/DialogContextMenu.xml');ids={c.get('id') for c in root.iter('control')}
  self.assertTrue({'996','1000'}<=ids)
  # No 999: Kodi would shrink it to the menu and move the dialog to the pressed item (off screen near the bottom).
  self.assertNotIn('999',ids);self.assertEqual(root.find('controls/control').findtext('height'),str(portrait.HEIGHT))
  # A long menu hides the card; icons hide once the menu would scroll (they are a fixed layer beside it).
  xml=(self.skin/'portrait/DialogContextMenu.xml').read_text();self.assertIn('Control.IsVisible(1010)',xml);self.assertIn('!Control.IsVisible(1016)',xml)
  self.assertIn('Portrait_Ctx_Icon_0',(self.skin/'portrait/Includes.xml').read_text())
 def test_movie_and_show_folders_use_the_grid(self):
  self.assertIn('<views>50,51,52,53,54,55</views>',(self.skin/'portrait/MyVideoNav.xml').read_text())   # 54 and 55: inside an outside add-on (test_addon_folder_page.py)

 def test_variables_defined_when_kodi_reads_1080i_includes(self):
  # Owner log, build 142: the includes came from 1080i (screen still landscape at skin load) and every portrait $VAR
  # was undefined, so no Home row showed. The landscape Includes.xml now pulls the same variables in.
  portrait.refresh(self.skin,self.profile)
  land=(self.skin/'1080i/Includes.xml').read_text()
  self.assertEqual(land.count(portrait.LANDSCAPE_HOOK),1)
  names={v.get('name') for v in ET.fromstring((self.skin/'1080i/Includes_Portrait.xml').read_bytes()).iter('variable')}
  for needed in ('Portrait_Hero_Art','Portrait_Card_Art'):self.assertIn(needed,names)
  self.assertTrue(any(n.startswith('Portrait_Cache_Row_') for n in names))
  self.assertEqual(portrait.refresh(self.skin,self.profile),[])


class TextureCache(unittest.TestCase):
 """The 128 textures are drawn in pure Python (24 s of the iPhone 7's first start); the build ships them and the phone only looks them up."""
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.skin=Path(self.tmp.name)
  portrait.texture_cache_start(self.skin)
 def tearDown(self):
  portrait.texture_cache_start(self.skin);self.tmp.cleanup()
 def test_a_cached_picture_is_the_picture_that_was_drawn(self):
  pixel=lambda x,y:(x*7%256,y*5%256,9,255)
  drawn=portrait.png(20,12,pixel);portrait.texture_cache_save(self.skin)
  self.assertEqual(portrait.texture_cache_start(self.skin),1)
  self.assertEqual(portrait.png(20,12,pixel),drawn);self.assertEqual(portrait._TEX['new'],{})
 def test_the_same_look_twice_in_one_run_keeps_its_turn(self):
  flat=lambda x,y:(1,2,3,255)
  one=portrait.png(4,4,flat);two=portrait.png(4,4,flat);portrait.texture_cache_save(self.skin)
  portrait.texture_cache_start(self.skin);self.assertEqual((portrait.png(4,4,flat),portrait.png(4,4,flat)),(one,two));self.assertEqual(len(portrait._TEX['items']),2)
 def test_a_changed_picture_is_drawn_not_taken_from_the_cache(self):
  portrait.png(8,8,lambda x,y:(255,0,0,255));portrait.texture_cache_save(self.skin);portrait.texture_cache_start(self.skin)
  blue=portrait.png(8,8,lambda x,y:(0,0,255,255));self.assertEqual(blue,portrait._draw_png(8,8,lambda x,y:(0,0,255,255)))
 def test_a_cache_made_by_other_code_is_ignored(self):
  portrait.png(8,8,lambda x,y:(255,0,0,255));portrait.texture_cache_save(self.skin)
  path=self.skin/portrait.TEXTURE_CACHE;data=json.loads(path.read_text());data['rev']='another build';path.write_text(json.dumps(data))
  self.assertEqual(portrait.texture_cache_start(self.skin),0)
 def test_a_damaged_cache_is_ignored(self):
  (self.skin/portrait.TEXTURE_CACHE).parent.mkdir(parents=True,exist_ok=True);(self.skin/portrait.TEXTURE_CACHE).write_text('{not json')
  self.assertEqual(portrait.texture_cache_start(self.skin),0)
 def updated(self,packed=None):
  """A phone after an update: its own skin holds the store of the older build, the installed app the new one (packed changes that text). Returns the picture as drawn."""
  pixel=lambda x,y:(x*3%256,y*9%256,7,255);app=self.skin/'app'
  drawn=portrait.png(16,10,pixel);portrait.texture_cache_save(app);new=app/portrait.TEXTURE_CACHE;data=json.loads(new.read_text())
  own=self.skin/portrait.TEXTURE_CACHE;own.parent.mkdir(parents=True,exist_ok=True);own.write_text(json.dumps({'rev':'older build','items':{k:'AAAA' for k in data['items']}}))
  if packed:new.write_text(packed(data))
  patcher=mock.patch.object(portrait,'packed_skin',lambda:app);patcher.start();self.addCleanup(patcher.stop)
  return pixel,drawn
 def test_after_an_update_the_pictures_come_from_the_installed_app(self):
  pixel,drawn=self.updated();self.assertEqual(portrait.texture_cache_start(self.skin),1)
  with mock.patch.object(portrait,'_draw_png',side_effect=AssertionError('drawn again')):self.assertEqual(portrait.png(16,10,pixel),drawn)
 def test_a_bad_store_in_the_app_never_stops_the_drawing(self):
  for name,packed in {'other code':lambda d:json.dumps({**d,'rev':'foreign'}),'half':lambda d:json.dumps(d)[:60],'a list':lambda d:'[]','no items':lambda d:json.dumps({'rev':d['rev']}),
    'items a list':lambda d:json.dumps({**d,'items':[1]}),'damaged picture':lambda d:json.dumps({**d,'items':{k:v[:20] for k,v in d['items'].items()}}),'not text':lambda d:json.dumps({**d,'items':{k:5 for k in d['items']}})}.items():
   with self.subTest(name):
    pixel,drawn=self.updated(packed);portrait.texture_cache_start(self.skin);self.assertEqual(portrait.png(16,10,pixel),drawn)
 def test_without_a_packed_skin_all_stays_as_it_was(self):
  pixel,drawn=self.updated()
  for gone in (lambda:self.skin/'nowhere',lambda:Path('x').parents[9]):
   with mock.patch.object(portrait,'packed_skin',gone):self.assertEqual(portrait.texture_cache_start(self.skin),0);self.assertEqual(portrait.png(16,10,pixel),drawn)
 def test_the_store_fits_the_finished_app_not_the_source(self):
  import build_customized_ipa as packer
  lib=self.skin/'lib';lib.mkdir();(lib/'portrait.py').write_text('x=1\n');(lib/'person_page.py').write_text('put in by the packer\n')
  portrait.png(8,8,lambda x,y:(255,0,0,255));portrait.texture_cache_save(self.skin)
  with self.assertRaises(AssertionError):packer.require_own_pictures(self.skin,lib)      # as up to beta 1397
  portrait.texture_cache_save(self.skin,lib);packer.require_own_pictures(self.skin,lib)
  (lib/'person_page.py').write_text('changed afterwards\n')
  with self.assertRaises(AssertionError):packer.require_own_pictures(self.skin,lib)
 def test_the_packed_skin_lies_beside_the_add_on_that_runs(self):
  with mock.patch.object(portrait,'__file__',str(self.skin/'addons/service.kodi.ios.bootstrap/resources/lib/portrait.py')):
   self.assertEqual(portrait.packed_skin(),self.skin.resolve()/'addons/skin.arctic.fuse.3')

class ServiceTests(unittest.TestCase):
 def test_focused_item_published_only_on_home_and_hubs(self):
  labels={'Container.ListItem.Label':'Show','Container.ListItem.Art(landscape)':'art.jpg','Container.ListItem.Property(subtitle)':'S1, E2'}
  state={'hub':True};seen={}
  tick=portrait.focused_item_publisher(lambda k:labels.get(k,''),lambda c:state['hub'] if 'Window' in c else False,seen.__setitem__)
  tick();self.assertEqual(seen,{'Title':'Show','Art':'art.jpg','Sub':'S1, E2'})
  seen.clear();state['hub']=False;labels['Container.ListItem.Label']='Other';tick();self.assertEqual(seen,{})
 def test_focused_item_details_asked_only_when_focus_moves(self):
  # Performance pass: the six detail labels were asked every half second on Home.
  asked=[];labels={'System.CurrentControlId':'5002','Container.ListItem.Label':'Show'}
  def info(k):asked.append(k);return labels.get(k,'')
  tick=portrait.focused_item_publisher(info,lambda c:'Window' in c,lambda k,v:None)
  tick();first=len(asked);tick();tick()
  self.assertEqual(len(asked)-first,4)  # two cheap labels per idle tick
  labels['Container.ListItem.Label']='Next';tick();self.assertGreater(len(asked)-first,6)
 def test_progress_saved_and_stop_reported(self):
  calls=[];clock=iter(range(0,1000,11))
  class Player:
   playing=True
   def isPlayingVideo(self):return self.playing
   def getTime(self):return 600
   def getTotalTime(self):return 1200
  class Store:
   def update(self,read,write,position,total,stream=None):calls.append(('update',position,total))
   def stopped(self,read,write):calls.append(('stopped',))
  player=Player();tick=portrait.progress_tracker(player,Store(),None,None,lambda:next(clock))
  tick();player.playing=False;tick()
  self.assertEqual(calls,[('update',600,1200),('update',600,1200),('stopped',)])

class WatchTests(unittest.TestCase):
 def test_turning_the_phone_never_reloads_the_skin(self):
  # Every turn used to reload the skin, rebuilding Home and all its rows at each video start and stop.
  L,P=(2622,1206),(1206,2622);seq=iter([P,L,L,L,P,P,P,L,L]);calls=[];ticks=[]
  sizes={'wh':P}
  def info(label):return str(sizes['wh'][0] if label=='System.ScreenWidth' else sizes['wh'][1])
  def wait(t):
   nxt=next(seq,None)
   if nxt is None:return True
   sizes['wh']=nxt;return False
  portrait.watch(info,calls.append,wait,lambda:'skin.arctic.fuse.3',tick=lambda:ticks.append(1))
  self.assertEqual(calls,[]);self.assertEqual(len(ticks),9)
 def test_playback_windows_have_no_portrait_copy(self):
  with tempfile.TemporaryDirectory() as tmp:
   skin=Path(tmp);(skin/'portrait').mkdir();(skin/'portrait/DialogSeekBar.xml').write_text('<window />')
   changed=portrait.write(skin,{})
   self.assertEqual(changed,['portrait/DialogSeekBar.xml']);self.assertFalse((skin/'portrait/DialogSeekBar.xml').exists())

class IpaTests(unittest.TestCase):
 def test_info_plist_launches_portrait_and_keeps_landscape_for_video(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=Path(tmp);(app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'Kodi','UISupportedInterfaceOrientations':['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight'],
    'UISupportedInterfaceOrientations~ipad':['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}))
   ios_portrait.allow_portrait(app);ios_portrait.allow_portrait(app)
   info=plistlib.loads((app/'Info.plist').read_bytes())
   self.assertEqual(info['UISupportedInterfaceOrientations'],
    ['UIInterfaceOrientationPortrait','UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight'])
   self.assertEqual(info['UISupportedInterfaceOrientations~ipad'],info['UISupportedInterfaceOrientations']+['UIInterfaceOrientationPortraitUpsideDown'])      # an iPad with no upright in its list cannot show our upright-only Kodi
   self.assertEqual(info['UIInterfaceOrientation'],'UIInterfaceOrientationPortrait')
   self.assertEqual(info['UIUserInterfaceStyle'],'Dark')
 def test_native_patch_targets_pinned_files(self):
  patch=(ROOT/'migration/ios-portrait/kodi-21.3-portrait.patch').read_text()
  for name in ['XBMCController.mm','WinSystemIOS.h','IOSEAGLView.mm','GUIControlGroupList.cpp','Info.plist.in','GUIWindow.cpp']:self.assertIn(name,patch)
  # Touch scrolling: flick speed in pixels like the positions (momentum), pan distance in skin units like the point.
  self.assertIn('velocity.x *= screenScale;',patch);self.assertIn('if (action.GetID() == ACTION_GESTURE_PAN)',patch)
  # A page (group list) takes momentum and the vertical drags that start on a row; the screen size heals itself.
  for text in ['GUIBaseContainer.cpp','ACTION_GESTURE_NOTIFY)\n+  { // Kodi-iOS','parent->GetControlType() == GUICONTROL_GROUPLIST','- (void)healScreenSize','auto frame = self.bounds;']:self.assertIn(text,patch)
  # Menus portrait only; landscape only while video plays (and turned to on play, back on stop).
  self.assertIn('return UIInterfaceOrientationMaskPortrait;',patch);self.assertIn('s_videoLandscape)\n+    return UIInterfaceOrientationMaskLandscape;',patch)
  # Video turns landscape once its stream is open (OnAVStart), back on stop, retried by a timer until it takes.
  for text in ['msg == "OnAVStart"','setVideoLandscape:NO','scheduledTimerWithTimeInterval:0.5','requestGeometryUpdateWithPreferences']:self.assertIn(text,patch)
  self.assertIn('+\t<string>UIInterfaceOrientationPortrait</string>',patch)
  self.assertIn('return UIInterfaceOrientationMaskPortrait;',patch);self.assertIn('ResetInternalScreenSize',patch)
  # Upstream drew a taller-than-wide framebuffer as a sideways landscape viewport.
  self.assertIn('-    if(framebufferHeight > framebufferWidth) {',patch)
  # r19: taps right of the portrait width reached no view in landscape (play/pause, CC, AirPlay): the window sends
  # unclaimed points to the GL view, and a tap that still reached no view is handed to Kodi from sendEvent:.
  for text in ['- (UIView*)hitTest:(CGPoint)point withEvent:(UIEvent*)event','return gl;','@implementation UIApplication (KodiTouchRescue)',
               'method_exchangeImplementations(original, rescue);','- (void)rescueTouches:(UIEvent*)event','"handed to Kodi"']:self.assertIn(text,patch)
  # r20: a drag starts with the finger's movement so far; one across a row of posters (also the hero's list, inside a
  # plain group) goes to the page list, which follows the finger and keeps its momentum.
  for text in ['bool OnTouchGestureStart(float x, float y, float movedX, float movedY);','sendEvent(ACTION_GESTURE_BEGIN, x, y, movedX, movedY);',
               '[sender translationInView:m_glView]','CGUIControl* CGUIBaseContainer::CrossScroller() const',
               'if (m_gestureDecided && GestureAcross(event.m_offsetX, event.m_offsetY) && CrossScroller())\n+      return EVENT_RESULT_UNHANDLED;',
               'static_cast<CGUIControlGroupList*>(parent)->GetOrientation() != m_orientation']:self.assertIn(text,patch)
  # r20: back on screen after a full-screen presentation (Apple's AirPlay player), Kodi rebuilds its screen.
  for text in ['s_viewCovered = YES; // Kodi-iOS r20','if (s_viewCovered && m_glView && [m_glView isXBMCAlive])','rebuilding the screen");\n+    [self applyRotatedScreen];']:self.assertIn(text,patch)
  lock=json.loads((ROOT/'migration/ios-portrait/source-lock.json').read_text())
  self.assertEqual(lock['commit'],'a3a448d26b8d560a65655dab2cd122994dc4e146')
 def test_swap_executable_checks_libraries(self):
  loads={b'official':['/usr/lib/libz.1.dylib','@rpath/KodiAirPlay.framework/KodiAirPlay'],
         b'system':['/usr/lib/libz.1.dylib','/System/Library/Frameworks/Metal.framework/Metal'],
         b'shipped':['@rpath/KodiGlassBar.framework/KodiGlassBar','@executable_path/Frameworks/libshairplay.0.dylib'],b'missing':['@rpath/Nope.framework/Nope']}
  real=ios_portrait.macho
  ios_portrait.macho=lambda data:{'dylib_loads':[{'name':n,'weak':False} for n in loads[data]]}
  try:
   for build,ok in [(b'system',True),(b'shipped',True),(b'missing',False)]:
    with tempfile.TemporaryDirectory() as tmp:
     app=Path(tmp)/'Kodi.app';(app/'Frameworks/KodiGlassBar.framework').mkdir(parents=True)
     (app/'Frameworks/KodiGlassBar.framework/KodiGlassBar').write_bytes(b'x');(app/'Frameworks/libshairplay.0.dylib').write_bytes(b'x')
     (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable':'Kodi'}));(app/'Kodi').write_bytes(b'official')
     exe=Path(tmp)/'new';exe.write_bytes(build)
     if ok:
      info=ios_portrait.swap_executable(app,exe);self.assertEqual((app/'Kodi').read_bytes(),build)
      self.assertIn('/usr/lib/libz.1.dylib' if build==b'shipped' else '@rpath/KodiAirPlay.framework/KodiAirPlay',info['dylibs_dropped'])
     else:
      with self.assertRaises(AssertionError):ios_portrait.swap_executable(app,exe)
      self.assertEqual((app/'Kodi').read_bytes(),b'official')
  finally:ios_portrait.macho=real
class ResolutionChoice(unittest.TestCase):
 """Owner (build 154): circles drawn as ovals and the Activity sheet running off the bottom. Kodi picks the skin
 resolution whose aspect *label* is closest to the screen (Kodi 21.3 xbmc/addons/Skin.cpp closestRes,
 RESOLUTION_INFO::DisplayRatio), so the label must state the canvas's true ratio."""
 @staticmethod
 def kodi_choice(entries,screen_ratio):
  ratio=lambda a:float(a.split(':')[0])/float(a.split(':')[1])
  return min(entries,key=lambda e:abs(ratio(e[0])-screen_ratio))
 def test_16_pro_safe_area_gets_the_1080_by_2090_canvas(self):
  self.assertEqual(self.kodi_choice(portrait.RES,402/778)[1:],(1080,2090))
  self.assertEqual(self.kodi_choice([('9:19.5',1080,2090),('9:16',1080,1920)],402/778)[1:],(1080,1920))   # the bug
  a,w,h=portrait.RES[0];self.assertAlmostEqual(float(a.split(':')[0])/float(a.split(':')[1]),w/h,places=6)   # square pixels
 def test_home_button_phones_keep_9_16(self):
  self.assertEqual(self.kodi_choice(portrait.RES,375/667)[1:],(1080,1920))
 def test_an_existing_skin_copy_is_upgraded_once(self):
  import tempfile
  with tempfile.TemporaryDirectory() as d:
   addon=Path(d)/'addon.xml'
   addon.write_text('<addon><extension point="xbmc.gui.skin">\n        <res aspect="9:19.5" default="false" folder="portrait" width="1080" height="2090" />\n        '
                    '<res aspect="9:16" default="false" folder="portrait" width="1080" height="1920" />\n        '
                    '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />\n</extension></addon>')
   self.assertTrue(portrait.add_resolutions(addon));text=addon.read_text()
   self.assertIn('aspect="1080:2090"',text);self.assertNotIn('9:19.5',text);self.assertEqual(text.count('folder="portrait"'),2)
   self.assertFalse(portrait.add_resolutions(addon));self.assertEqual(addon.read_text(),text)
  self.assertIn("if add_resolutions(Path(skin)/'addon.xml'):",Path(portrait.__file__).read_text(encoding='utf-8'))   # every start

class HeroLoadingFeedback(unittest.TestCase):
 """Roadmap 1D.4 (owner screenshot, build 229: a loading ring over a spotlight that already showed a title). The hero
 draws loading feedback only while Container(4000) has no items: the soft placeholder (board 13, no ring, no words).
 Once the spotlight has a title, nothing on the hero reads the list's IsUpdating state or opens a busy ring."""
 def hero(self):
  return ET.fromstring('<w>'+portrait.hero('home','Home')+'</w>')
 def test_the_only_loading_feedback_is_the_placeholder_for_an_empty_spotlight(self):
  root=self.hero();text=ET.tostring(root,encoding='unicode')
  # IsUpdating appears once, as the placeholder's pulse, inside the group shown only while the list is empty.
  self.assertEqual(text.count('IsUpdating'),1)
  holders=[g for g in root.iter('control') if g.get('type')=='group' and any('IsUpdating' in (a.get('condition') or '') for a in g.findall('animation'))]
  self.assertEqual(len(holders),1);self.assertEqual(holders[0].findtext('visible'),'Integer.IsEqual(Container(4000).NumItems,0)')
  # Play and Info are the opposite group: shown only once there is a title.
  self.assertIn('<visible>Integer.IsGreater(Container(4000).NumItems,0)</visible>',text)
 def test_no_busy_ring_or_spinner_belongs_to_the_spotlight_itself(self):
  text=ET.tostring(self.hero(),encoding='unicode')
  for forbidden in ('busydialog','DialogBusy','spinner','Window.IsActive(busy','loading.png'):
   self.assertNotIn(forbidden,text)
  # The rings that remain are the header's: the refresh arrow (only while a refresh press runs) and the bell.
  rings=[c for c in self.hero().iter('control') if any(re.search(r'/ring[_0-9]*\.png$',(t.text or '')) for t in c.findall('texture'))]
  self.assertTrue(rings)
  for control in rings:
   condition=control.findtext('visible') or ''
   self.assertTrue('Refreshing' in condition or 'Notices' in condition,condition)
 def test_the_rig_board_is_still_the_empty_state_only(self):
  self.assertIn('FF15161A',portrait.hero('home','Home'))   # the placeholder's dark base, board 13

class BufferingPill(unittest.TestCase):
 """Build 206 (owner, build 205: "have it show like a buffer percentage so i know its working"). The desktop Kodi rig
 showed the pill over a playing video (forced visible): "Buffering 99%" between the centre controls and the title."""
 def test_the_percentage_is_in_the_controls_and_the_dialog_never_opens(self):
  # Build 210 (logs 34cd7aac 15:07:09, 3efdc5ca 15:53:08): Kodi's main thread stopped each time the pill's own dialog
  # opened (33 s and 100 s, taps queued). The percentage moved into the video controls; the dialog stays, never shown.
  osd=portrait.player_osd;xml=osd.buffering_window()
  root=ET.fromstring(xml.split('\n',2)[2]);self.assertEqual(root.findtext('visible'),'false')
  src=open(osd.__file__,encoding='utf-8').read()
  # 2026-11-23 (owner: the bar sat at 0 and jumped to 100): no percentage in the words, a pulse while empty, a short linger when full; the Kodi patch eases the bar
  self.assertIn("'Buffering','font_main_bold','FFFFFFFF','center','<visible>Player.Caching</visible>'+LINGER",src)
  self.assertNotIn('Buffering $INFO[Player.CacheLevel]',osd.window())   # the controls; the legacy dialog above is never shown
 def test_kodi_cache_is_tuned_once(self):
  calls=[]
  class X:
   def executeJSONRPC(self,text):calls.append(json.loads(text)['params']);return '{}'
  with tempfile.TemporaryDirectory() as d:
   self.assertTrue(portrait.tune_cache(X(),d));self.assertFalse(portrait.tune_cache(X(),d))
  self.assertEqual(calls,[{'setting':'filecache.memorysize','value':96},{'setting':'filecache.readfactor','value':1000}])

class QuietReload(unittest.TestCase):
 """Owner log 4dbe5fd7: the skin reload came while the person was on a Sports page."""
 def xbmc(self,states):
  class X:
   logs=[];LOGINFO=1
   def getCondVisibility(self,c):return next(states)[c] if False else states.get(c,False)
   def log(self,*a):self.logs.append(a)
  return X()
 def test_waits_until_home_with_nothing_playing(self):
  states={'Window.IsActive(home)':False,'Player.HasMedia':False};waits=[]
  def wait(seconds):
   waits.append(seconds)
   if len(waits)==3:states['Window.IsActive(home)']=True
   return False
  self.assertTrue(portrait.quiet_before_reload(self.xbmc(states),wait));self.assertEqual(len(waits),3)
 def test_another_page_holds_it_and_the_limit_lets_it_go(self):
  waits=[]
  def wait(seconds):waits.append(seconds);return False
  self.assertTrue(portrait.quiet_before_reload(self.xbmc({'Window.IsActive(home)':False}),wait,limit=10,every=2));self.assertEqual(len(waits),5)
 def test_a_film_holds_it_as_long_as_it_lasts(self):   # also a paused one: Player.HasMedia stays true. Its time does not count, what was left of the limit goes on after it
  states={'Window.IsActive(home)':False};waits=[]
  def wait(seconds):
   waits.append(seconds)
   if len(waits)==2:states['Player.HasMedia']=True
   if len(waits)==4000:states['Player.HasMedia']=False
   return False
  self.assertTrue(portrait.quiet_before_reload(self.xbmc(states),wait,limit=10,every=2));self.assertEqual(len(waits),4003)
 def test_closing_the_app_during_a_film_cancels_it(self):
  self.assertFalse(portrait.quiet_before_reload(self.xbmc({'Player.HasMedia':True}),lambda seconds:True))
 def test_an_open_page_of_ours_holds_it(self):   # owner, build 1116: the Live page was open over Home when the update's reload threw him back
  states={'Window.IsActive(home)':True,'Player.HasMedia':False,'System.HasActiveModalDialog':True};waits=[]
  def wait(seconds):
   waits.append(seconds)
   if len(waits)==2:states['System.HasActiveModalDialog']=False
   return False
  self.assertTrue(portrait.quiet_before_reload(self.xbmc(states),wait));self.assertEqual(len(waits),2)
 def test_closing_the_app_cancels_it(self):
  self.assertFalse(portrait.quiet_before_reload(self.xbmc({}),lambda seconds:True))

if __name__=='__main__':unittest.main()
