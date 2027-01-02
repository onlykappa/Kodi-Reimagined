"""Round 2 portrait pages (pages.py), Umbrella's getting-ready parser (umbrella_ready.py) and the Play on TV sheet
(cast.py). The pages were also checked in desktop Kodi 21.2; these tests pin what that found."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,re,sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.BOOT;LIB=BOOT/'resources/lib'
sys.dont_write_bytecode=True
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
sys.path.insert(0,str(LIB))
ready=load('umbrella_ready_t',LIB/'umbrella_ready.py')
portrait=load('portrait_pages',LIB/'portrait.py')
navigation=load('navigation_pages',LIB/'navigation.py')
castui=load('cast_page',BOOT/'cast.py')

UMBRELLA=('[COLOR FF00FFFF]Twenty-six years after outrunning a masked killer.[/COLOR][CR][CR]'
          '[COLOR FFFFFF00]ALLDEBRID[CR]TORRENTIO[CR]4K[CR]47.02 GB  DOLBY-VISION  HDR  HEVC  REMUX  BLURAY  MULTI-LANG[CR]'
          '02 - Scary.Movie.2026.2160p.Theatri[/COLOR]')

class UmbrellaText(unittest.TestCase):
 def test_resolve_text_becomes_card_fields(self):
  out=ready.parse(UMBRELLA)
  self.assertEqual((out['Provider'],out['Via'],out['Quality'],out['Size'],out['File'],out['Index'],out['Ready']),
                   ('AllDebrid','Torrentio','4K','47.02 GB','Scary.Movie.2026.2160p.Theatri','02','true'))
  self.assertEqual(out['Badges'].split('   '),['DOLBY VISION','HDR','HEVC','REMUX','BLU-RAY','MULTI-LANG'])
  self.assertEqual(out['Text'],'')
 def test_other_layout_without_quality(self):
  out=ready.parse('[COLOR x]REALDEBRID[CR]03 - Movie.2024.1080p.WEB.mkv[CR]4.37 GB[/COLOR]')
  self.assertEqual((out['Provider'],out['File'],out['Size'],out['Quality'],out['Ready']),('Real-Debrid','Movie.2024.1080p.WEB.mkv','4.37 GB','','true'))
 def test_unknown_text_is_kept_as_text(self):
  for text in ('[COLOR x]Resolving...[/COLOR]Some.File.mkv','[COLOR x]4K:[/COLOR]  3  |  1080p:  5[CR]Remaining: 2',''):
   out=ready.parse(text);self.assertEqual(out['Ready'],'');self.assertNotIn('[COLOR',out['Text'])
 def test_watch_publishes_then_clears(self):
  frames=iter([(True,UMBRELLA),(True,UMBRELLA),(False,''),(False,'')]);state={'v':False,'t':''};props={};ticks=[0]
  def wait(_):
   ticks[0]+=1
   try:state['v'],state['t']=next(frames)
   except StopIteration:return True
   return False
  ready.watch(lambda:state['v'],lambda:state['t'],props.__setitem__,lambda k:props.pop(k,None),wait)
  self.assertEqual(props,{},'properties stay behind after the window closed')
  props.clear();frames=iter([(True,UMBRELLA)]);ready.watch(lambda:state['v'],lambda:state['t'],props.__setitem__,lambda k:props.pop(k,None),wait)
  self.assertEqual(props.get('IOSReady.Provider'),'AllDebrid')

class PlayOnTV(unittest.TestCase):
 TVS=[{'kind':'roku','host':'1.2.3.4','name':'Bedroom TV'},{'kind':'dlna','host':'1.2.3.5','name':'Samsung'},
      {'kind':'airplay','host':'','name':'Apple TV / AirPlay TV'}]
 def test_last_tv_first_and_iphone_on_top(self):
  tvs=castui.ordered(self.TVS,'dlna|1.2.3.5');self.assertEqual(tvs[0]['name'],'Samsung')
  rows=castui.rows(tvs);self.assertEqual(rows[0]['name'],'This iPhone');self.assertEqual(rows[0]['on'],'true')
  self.assertEqual([r['kind'] for r in rows[1:]],['Smart TV','Roku','Choose a TV'])   # AirPlay is named plainly, with a blue tile
  self.assertEqual([r['name'] for r in rows[1:]][-1],'AirPlay');self.assertEqual(rows[-1]['accent'],'true')
 def test_sheet_height_follows_rows(self):
  # Owner (2026-12-06): no search row and no spinner; the height follows the rows shown.
  self.assertEqual(castui.properties([],False,'t','n')['count'],'1')         # This iPhone only
  self.assertEqual(castui.properties(self.TVS,False,'t','n')['count'],'4')   # iPhone + 3 TVs
  self.assertEqual(castui.properties(self.TVS*4,False,'t','n')['count'],str(castui.ROWS))
  self.assertFalse(castui.SEARCH_OTHER_TVS)
 def test_rows_match_the_sheet(self):
  pages=portrait.pages;self.assertEqual(castui.ROWS,pages.TV_ROWS)
  root=ET.fromstring(pages.play_on_tv());ids={c.get('id') for c in root.iter('control')}
  self.assertTrue({str(castui.ROW_BASE+n) for n in range(1,castui.ROWS+1)}|{'9500','9099'}<=ids)
  backs=[v.text for v in root.iter('visible') if v.text and 'Property(count)' in v.text]
  self.assertEqual(len(backs),castui.ROWS+1)

# Fuse 3.4.8's DialogBusy: its Kodi logo in a white circle with a spinning arc, bottom right of a 1920x1080 screen.
FUSE_BUSY=('<window><zorder>1000</zorder><controls><include content="Furniture_Busy"><param name="hasspinner">true</param>'
           '<param name="icon">special://skin/extras/icons/kodi.png</param><param name="haslabel">false</param></include>'
           '<control type="progress" id="10"><include>Object_Hidden_Button_Definition</include></control></controls></window>')

class Pages(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();skin=Path(cls.tmp.name)/'skin.arctic.fuse.3';(skin/'1080i').mkdir(parents=True)
  (skin/'addon.xml').write_text('<addon id="skin.arctic.fuse.3"><extension point="xbmc.gui.skin"><res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" /></extension></addon>')
  plain='<window><controls><control type="label" id="1"><label>x</label></control></controls></window>'
  for name in ('Font.xml','Includes.xml','DialogConfirm.xml','AddonBrowser.xml','DialogAddonInfo.xml','FileBrowser.xml','EventLog.xml','SettingsSystemInfo.xml','FileManager.xml',
               'DialogTextViewer.xml','DialogSettings.xml','Home.xml','VideoOSD.xml','DialogSeekBar.xml','Settings.xml'):
   (skin/'1080i'/name).write_text('<fonts><fontset id="Default" /></fonts>' if name=='Font.xml' else '<includes />' if name=='Includes.xml'
                                 else plain.replace('<window>','<window><views>50</views>') if name in ('AddonBrowser.xml','EventLog.xml') else plain)
  (skin/'1080i/DialogBusy.xml').write_text(FUSE_BUSY)
  cls.profile=Path(cls.tmp.name)/'profile';cls.profile.mkdir()
  navigation.patch_skin(skin);portrait.build(skin,cls.profile);cls.skin=skin
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def ids(self,name):
  root=ET.parse(self.skin/name).getroot();return root,{c.get('id'):c.get('type') for c in root.iter('control') if c.get('id')}
 def test_kodi_control_ids(self):
  for name,need in (('DialogConfirm.xml',{'1':'label','9':'textbox','10':'button','11':'button','12':'button','20':'progress'}),
                    ('DialogTextViewer.xml',{'1':'label','5':'textbox'}),
                    ('AddonBrowser.xml',{'50':'list','9001':'button','9030':'button'}),
                    # Kodi writes the labels and states of these into the dialog; the page draws rows that press them.
                    ('DialogAddonInfo.xml',{'6':'button','7':'button','8':'button','9':'button','10':'button','12':'button','13':'radiobutton','14':'button'}),
                    ('FileBrowser.xml',{'450':'list','411':'label','412':'label','413':'button','414':'button','415':'button','416':'radiobutton'}),
                    ('EventLog.xml',{'50':'list','20':'button','21':'button','22':'togglebutton','4':'togglebutton'}),
                    ('SettingsSystemInfo.xml',dict({str(i):'label' for i in range(2,12)},**{'30':'textbox','94':'button','100':'button','52':'label'})),
                    ('FileManager.xml',{'20':'list','21':'list','101':'label','102':'label','12':'label','13':'label'}),
                    ('DialogSettings.xml',{'2':'label','3':'grouplist','5':'grouplist','28':'button','29':'button','7':'button','8':'radiobutton'}),
                    ('source_progress.xml',{'2001':'textbox'})):
   _,ids=self.ids('portrait/'+name)
   self.assertEqual({k:ids.get(k) for k in need},need,name)
 def test_addon_info_is_one_page_that_presses_kodis_buttons(self):
  # Owner-approved docs/design/addon-info-mockups.html: the drawn rows press the real controls, never duplicate their ids.
  root,_=self.ids('portrait/DialogAddonInfo.xml')
  self.assertEqual(root.get('type'),'dialog');self.assertIsNone(root.find('menucontrol'))
  ids=[c.get('id') for c in root.iter('control') if c.get('id')];self.assertEqual(len(ids),len(set(ids)),'duplicate control ids')
  clicks={o.text for o in root.iter('onclick')}
  for need in ('SendClick(6)','SendClick(7)','SendClick(8)','SendClick(9)','SendClick(10)','SendClick(12)','SendClick(14)'):self.assertIn(need,clicks)
  text=(self.skin/'portrait/DialogAddonInfo.xml').read_text()
  self.assertIn('ListItem.AddonDescription',text);self.assertNotIn('…',text)
 def test_addons_front_page_has_no_pill_row(self):
  text=(self.skin/'portrait/AddonBrowser.xml').read_text()
  for gone in ('9011','9012','9013','9014','From Zip','My Add-ons'):self.assertNotIn(gone,text)
  self.assertIn('RunScript(service.kodi.ios.bootstrap,addon_search)',text)
 def test_addons_front_page_has_the_two_groups_of_the_board(self):
  # Board v1.5/mobile-22 screen 1 (approved 2026-12-29), in place of v1.2/mobile-look screen 2: On this device and Get more. Recently updated and Downloading stay from before.
  root,_=self.ids('portrait/AddonBrowser.xml')
  front=next(c for c in root.iter('control') if c.get('id')=='9039')
  said=[re.sub(r'\[/?[A-Z]+\]','',l.text) for l in front.iter('label') if l.text]
  order=['On this device','My add-ons','Available updates','Recently updated','Running','Downloading','Get more','Install from repository','Install from zip file','Search']
  self.assertEqual([t for t in said if t in order],order)
  for key in ('Installed','Updates','Running','Repos'):self.assertIn('$INFO[Window(Home).Property(KodiIOS.Addons.%s)]'%key,said)
  rows={c.get('id'):c for c in front.iter('control') if c.get('type')=='button'}
  self.assertEqual([rows[str(n)].findtext('onclick') for n in (9040,9043,9047)],
                   ['Container.Update(addons://user/all/)','Container.Update(addons://running/)','RunScript(service.kodi.ios.bootstrap,addon_search)'])
  self.assertIn('RunScript(service.kodi.ios.bootstrap,addons_page)',[o.text for o in root.findall('onload')])
 def test_install_page_looks_among_the_repositories(self):
  # Screen 3: the field reads Search repositories there, and stays the add-on search in every other list.
  root,_=self.ids('portrait/AddonBrowser.xml')
  field=next(c for c in root.iter('control') if c.get('id')=='9030');repos='String.IsEqual(Container.FolderPath,addons://repos/)'
  self.assertEqual({o.get('condition'):o.text for o in field.findall('onclick')},
                   {'![%s]'%repos:'RunScript(service.kodi.ios.bootstrap,addon_search)',repos:'RunScript(service.kodi.ios.bootstrap,addons_page,repos)'})
  said=[l.text for l in root.iter('label')]
  for text in ('Search repositories','Install','To add another repository, use Install from zip file.'):self.assertIn(text,said)
 def test_front_page_rows_are_our_own_buttons(self):
  # Kodi's list rows run Kodi's own actions (its zip file browser, its search keyboard); ours run the new flows.
  text=(self.skin/'portrait/AddonBrowser.xml').read_text()
  for action in ('RunScript(service.kodi.ios.bootstrap,addon_zip)','Container.Update(addons://repos/)','Container.Update(addons://user/all/)','RunScript(service.kodi.ios.bootstrap,addon_search)'):
   self.assertIn(action,text)
  self.assertNotIn('InstallFromZip',text)
 def test_select_dialog_shows_koditis_ok_button(self):
  # The install prompt ("The following additional add-ons will be installed") confirms with the select dialog's button 5.
  root,ids=self.ids('portrait/DialogSelect.xml');self.assertEqual(ids.get('5'),'button')
  five=[c for c in root.iter('control') if c.get('id')=='5'][0];self.assertIsNone(five.find('visible'))
 def test_event_log_rows_keep_kodis_ids(self):
  root,ids=self.ids('portrait/EventLog.xml')
  self.assertEqual({k:ids.get(k) for k in ('20','21','22','4','50')},{'20':'button','21':'button','22':'togglebutton','4':'togglebutton','50':'list'})
 def test_system_info_focuses_a_tab_after_fuse(self):
  root,_=self.ids('portrait/SettingsSystemInfo.xml');self.assertEqual([o.text for o in root.findall('onload')][-1],'SetFocus(95)')
 def test_media_windows_keep_their_views(self):
  for name in ('AddonBrowser.xml','EventLog.xml'):
   self.assertEqual(self.ids('portrait/'+name)[0].findtext('views'),'50',name)
 def test_progress_dialog_focus_reaches_cancel(self):
  # Found in Kodi: with Yes hidden (progress dialogs) nothing had focus, so a remote could not cancel.
  root,_=self.ids('portrait/DialogConfirm.xml');self.assertEqual(root.findtext('defaultcontrol'),'9101')
  relay=[c for c in root.iter('control') if c.get('id')=='9101'][0]
  self.assertEqual([o.text for o in relay.findall('onfocus')],['SetFocus(11)','SetFocus(10)','SetFocus(12)'])
 def test_every_pop_up_is_a_card_at_the_foot(self):
  # Approved board v1.5/mobile-18-popups (2026-12-29): stacked full-width buttons, No/Cancel lowest, red for what removes, a tap beside the card is Back, and the card as high as its words.
  root,ids=self.ids('portrait/DialogConfirm.xml');by={c.get('id'):c for c in root.iter('control') if c.get('id')}
  for i in ('10','11','12'):
   self.assertEqual((by[i].findtext('left'),by[i].findtext('width'),by[i].findtext('height')),(by['10'].findtext('left'),by['10'].findtext('width'),'137'),i)
  slides=lambda c:[(a.get('end'),a.get('condition')) for a in c.findall('animation')]
  self.assertEqual(slides(by['10']),[]);self.assertEqual(slides(by['12']),[('0,-161','Control.IsVisible(10)')])
  self.assertEqual(slides(by['11']),[('0,-161','Control.IsVisible(10)'),('0,-161','Control.IsVisible(12)')])
  self.assertEqual(by['9119'].findtext('onclick'),'Action(Back)')
  self.assertEqual(by['12'].findtext('visible'),'!String.IsEmpty(Control.GetLabel(12))')   # seen on the rig: an empty third button
  # The unseen copies whose pages are the lines: exactly one line high in their font (35 and 46 points), never two.
  self.assertEqual([by[i].findtext('label') for i in ('9111','9112')],['$INFO[Control.GetLabel(1)]','$INFO[Control.GetLabel(9)]'])
  # Every step that lifts the words also makes the background higher by the same amount.
  made=(self.skin/'portrait/DialogConfirm.xml').read_text(encoding='utf-8')
  for n in range(2,portrait.pages.CONFIRM_LINES+1):self.assertGreaterEqual(made.count('Container(9112).NumPages,%d)'%n),3,n)
 def test_red_is_for_what_removes_or_stops_in_all_six_languages(self):
  import reimagined_words as rw
  pages=portrait.pages;folder=ROOT/'migration/windows/service.kodi.windows.bootstrap/resources/language'
  starts=lambda text:any(text.startswith(w) for w in pages.RED_STARTS) or any(w in text for w in pages.RED_WORDS)
  tables=[{}]+[{e:l for (e,c),(n,l) in ((k,v) for k,v in self.table(f).items())} for f in sorted(folder.glob('*/strings.po')) if 'en_gb' not in str(f)]
  self.assertEqual(len(tables),6)
  for table in tables:
   for word in ('Delete','Clear','Clear All','Remove','Remove All','Stop','Cancel All','Cancel Copy'):self.assertTrue(starts(table.get(word) or word),table.get(word))
   for word in ('OK','Play Anyway','Download again','Continue','Try again','Sign in','Confirm','Close','Get them'):self.assertFalse(starts(table.get(word) or word),table.get(word))
   self.assertIn(table.get('Yes') or 'Yes',pages.YES_WORDS)
 def table(self,path):
  text=path.read_text(encoding='utf-8')
  return {(json.loads(m[1]),''):(0,json.loads(m[2])) for m in re.finditer(r'msgid ("(?:[^"\\]|\\.)*")\nmsgstr ("(?:[^"\\]|\\.)*")',text)}
 def test_play_on_tv_is_landscape_only_and_left_alone_by_navigation(self):
  self.assertTrue((self.skin/'1080i/IOSPlayOnTV.xml').is_file());self.assertFalse((self.skin/'portrait/IOSPlayOnTV.xml').exists())
  # Found by test_portrait: the navigation patch framed it and the portrait refresh rewrote it on every start.
  self.assertEqual(navigation.patch_skin(self.skin),[]);self.assertEqual(portrait.refresh(self.skin,self.profile),[])
 def test_play_on_tv_is_centred_for_any_width(self):
  # Found on iPhone: the sheet sat left of centre in the 2340-wide landscape layout (left was worked out for 1920).
  root=ET.parse(self.skin/'1080i/IOSPlayOnTV.xml').getroot();sheet=root.find('controls/control[@type="group"]')
  self.assertEqual(sheet.findtext('centerleft'),'50%');self.assertIsNone(sheet.find('left'))
  self.assertNotIn('1920',(self.skin/'1080i/IOSPlayOnTV.xml').read_text())
 def test_conditions_use_kodi_brackets(self):
  for name in portrait.pages.HANDMADE|{'source_progress.xml'}:
   self.assertNotIn('!(',(self.skin/'portrait'/name).read_text(),name)
  self.assertNotIn('!(',(self.skin/'1080i/IOSPlayOnTV.xml').read_text())
 def test_umbrella_page_reads_the_published_fields(self):
  xml=(self.skin/'portrait/source_progress.xml').read_text()
  for key in ('Provider','Via','Size','Text','Ready','Head','Sub'):self.assertIn('IOSReady.'+key,xml)
  for gone in ('Quality','Badges','File'):self.assertNotIn('IOSReady.'+gone,xml)   # owner, 2026-11-21: no tags, no file name, no umbrella tile on the opening page
  self.assertIn('Window.Property(umbrella.fanart)',xml);self.assertIn('Integer.IsGreaterOrEqual(Window.Property(percent),100)',xml)
 def test_settings_dialog_has_no_empty_category_pill(self):
  root,_=self.ids('portrait/DialogSettings.xml')
  cats=[c for c in root.iter('control') if c.get('id')=='3'][0];self.assertEqual(cats.findtext('visible'),'false')
 def test_no_control_id_twice(self):
  # Found here: System Info used 3 for its tabs and for Kodi's third info line (that line went missing).
  import collections
  names=sorted(portrait.pages.HANDMADE|{'source_progress.xml','Settings.xml','IOSAccounts.xml','SettingsCategory.xml','DialogAddonSettings.xml'})
  for name in names:
   ids=collections.Counter(c.get('id') for c in ET.parse(self.skin/'portrait'/name).getroot().iter('control') if c.get('id'))
   self.assertEqual({k:v for k,v in ids.items() if v>1},{},name)
 def test_busy_is_the_same_centred_pill_in_both_folders(self):
  # Build 191 (owner): Fuse's busy logo, shrunk into portrait, sat as a white Kodi badge on a Library poster's corner,
  # and over landscape video its spinner showed instead of the pill loader.
  shapes=[]
  for rel,font in (('portrait/DialogBusy.xml','p_pill'),('1080i/DialogBusy.xml','font_main_bold')):
   xml=(self.skin/rel).read_text(encoding='utf-8');root=ET.fromstring(xml)
   for stock in ('kodi.png','Furniture_Busy','provider_circle','loading-spinner','landscape window'):self.assertNotIn(stock,xml,rel)
   # No window <visible>: Kodi would open a dialog with one by itself. Roadmap 2.18: the only thing to tap is Cancel
   # (Kodi's Back), in a group that fades in after 2 s.
   self.assertIsNone(root.find('visible'),rel)
   taps=[c for c in root.iter('control') if c.get('type') in ('button','list')]
   self.assertEqual([(c.get('id'),c.findtext('label'),c.findtext('onclick')) for c in taps],[('9850','Cancel','Action(Back)'),('9851','','Dialog.Close(busydialognocancel,true)')]+([('9852','','SetProperty(KodiIOS.Trailer.Leave,1,home)'),('9853','','SetProperty(KodiIOS.Trailer.Leave,1,home)')] if rel.startswith('portrait/') else []),rel)   # 9851: a tap on a background wait's circle closes it (owner, 2026-11-29)
   # DEC-037 (owner, 2026-11-12): Cancel only on the opening card; any other wait is the white spinning circle.
   self.assertIn('<visible>!String.IsEmpty(Window(home).Property(IOSOpen.Title)) + [String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) | String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))] + String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds))</visible></control>'.replace('&','&amp;'),xml,rel)   # the opening card is not drawn while the get-it page is held, nor while the quality sheet holds the screen (pages.busy_dialog)
   # Boards 04/05 (DEC-036): the opening card with a sliding bar replaces the ring; the only ring is the bell's.
   card=root.find('controls/control[@type="group"]')
   self.assertEqual((card.findtext('centerleft'),card.findtext('centertop')),('50%','50%'),rel);self.assertIsNone(card.find('left'),rel)
   self.assertEqual(xml.count('ring.png'),1,rel);self.assertIn('IOSOpen.Title',xml);self.assertIn('IOSOpen.Stage',xml);self.assertIn('IOSOpen.Slow',xml)
   slide=[c for c in card.iter('control') if c.find('animation') is not None and c.find('animation').get('effect')=='slide' and c.find('animation').get('loop')=='true']
   self.assertTrue(slide,rel)
   self.assertEqual(slide[0].find('texture').get('colordiffuse'),'FF0A84FF')
   # Kodi's progress 10 stays for Kodi, inside a group that is never drawn.
   hidden=[g for g in root.iter('control') if g.get('type')=='group' and g.findtext('visible')=='false'][0]
   self.assertEqual([c.get('id') for c in hidden.iter('control') if c.get('id')],['10'],rel)
   shapes.append([(c.get('type'),c.findtext('left'),c.findtext('top'),c.findtext('width'),c.findtext('height')) for c in card.iter('control')])
  self.assertEqual(shapes[0],shapes[1])
  self.assertIn('DialogBusy.xml',portrait.OWN_1080I);self.assertIn('DialogBusy.xml',portrait.LOADED_AT_START)
  self.assertIn('Kodi-iOS player controls',(self.skin/'1080i/DialogBusy.xml').read_text(encoding='utf-8'))
 def test_shared_textures(self):
  for name in ('alert.png','sheet_l.png'):self.assertTrue((self.skin/'extras/portrait'/name).read_bytes().startswith(b'\x89PNG'))

class HeroTaps(unittest.TestCase):
 def test_play_and_info_ignore_taps_while_the_spotlight_slides(self):
  # Roadmap 2.10 (owner screenshot): the watch question named another title than the one on screen.
  import portrait
  xml=portrait.hero('home','Home')
  for action in ('PlayMedia($ESCINFO[Container(4000).ListItem.FileNameAndPath])','Action(Info)'):
   onclick=[l for l in xml.split('<onclick') if action in l]
   self.assertTrue(onclick,action)
   self.assertTrue(all('!Container(4000).Scrolling' in l for l in onclick),action)


class SliderUnderTrackMenu(unittest.TestCase):
 def test_kodi_offset_slider_hidden_while_the_menu_is_open(self):
  # Owner (2026-11-12): Timing -/+ showed Kodi's "Subtitle offset" slider over the video above the menu.
  import pages
  fuse='<window type="dialog" id="10145"><controls><control type="slider" id="11"/><control type="label" id="10"/></controls></window>'
  once=pages.slider_quiet(fuse);twice=pages.slider_quiet(once)
  self.assertEqual(once,twice)
  root=ET.fromstring(once.split('-->',1)[1])
  wrap=root.find('controls/control')
  self.assertEqual(wrap.findtext('visible'),'String.IsEmpty(Window(Home).Property(KodiIOS.TrackMenu))')
  self.assertEqual(sorted(c.get('id') for c in wrap.findall('control')),['10','11'])
  self.assertIsNone(root.find('visible'))
  src=(shared_files.BOOT/'tracks.py').read_text()
  self.assertIn("setProperty('KodiIOS.TrackMenu', 'open')",src);self.assertIn("clearProperty('KodiIOS.TrackMenu')",src)

class OpeningStages(unittest.TestCase):
 """ISSUE-280, owner-approved board S1 (docs/design/stream-opening-mockups.html): the card's line says the step, with
 real numbers only (build 430: "Getting ready to play… 0%" for 30 s)."""
 MB=1024*1024
 def test_three_stages(self):
  s=ready.stage
  self.assertEqual(s('AllDebrid',3,False,{}),{'Line':'Getting the link from AllDebrid','Right':'3 s','Fill':'','Slow':'','Head':'Getting the link','Sub':''})   # the service is in the capitals line above, so a long name never runs out of the headline
  cache={'kodi':True,'block_size':4*self.MB,'cached_blocks':2}
  self.assertEqual(s('AllDebrid',6,True,cache,3),{'Line':'Opening the video \u00b7 8 of 12 MB','Right':'66%','Fill':'66','Slow':'','Head':'Opening the video','Sub':'8 of 12 MB'})
  done=s('AllDebrid',14,True,dict(cache,cached_blocks=3),12)
  self.assertEqual((done['Line'],done['Right'],done['Fill']),('Starting the video','14 s',''))
  self.assertEqual(done['Slow'],'AllDebrid is sending it slowly right now (1.0 MB/s).')   # only after 10 s, real speed
  self.assertEqual(s('AllDebrid',14,True,dict(cache,cached_blocks=3),3)['Slow'],'')          # 4 MB/s: no note
  self.assertEqual(s('AllDebrid',5,True,{})['Line'],'Starting the video')             # an MP4: no cache, no made-up %
  self.assertEqual(s('AllDebrid',5,True,{'kodi':False,'block_size':4*self.MB,'cached_blocks':3})['Fill'],'')   # a TV's source
 def test_the_centred_opening_page(self):
  """Owner, 2026-11-21 (chosen from the mockups of that day): no card, no umbrella tile, no tags, no file name; the source in small capitals, a large
  headline, one thin bar, the numbers under it, and Cancel as a blue text button."""
  import pages
  xml=pages.umbrella_ready(portrait);root=ET.fromstring(xml.split('\n',2)[2])
  for gone in ('umbrella.png','tile100.png','pill_56.png','glass_card.png','IOSReady.Quality','IOSReady.Badges','IOSReady.File'):self.assertNotIn(gone,xml)
  self.assertIn('[UPPERCASE]$INFO[Window(home).Property(IOSReady.Provider)][/UPPERCASE]',xml)
  self.assertIn('<font>p_h2</font>',xml)
  cancel=[c for c in root.iter('control') if c.get('id')=='9001'][0]
  self.assertGreaterEqual(int(cancel.findtext('height')),118);self.assertGreaterEqual(int(cancel.findtext('width')),118)   # a 44 pt hit area
  self.assertEqual(cancel.findtext('textcolor'),portrait.ACCENT)                                                          # the text blue, not a third blue
  self.assertEqual(cancel.findtext('onclick'),'Action(Back)')
  self.assertIn('IOSReady.Size),, file]',xml)                                                                            # "2.56 GB file" under the bar
  for c in root.iter('control'):                                                                                         # a headline is never cut off
   if c.get('type')=='label' and c.findtext('font')=='p_h2':self.assertEqual(c.findtext('scroll'),'false')
 def test_the_elapsed_time_is_published_and_drawn_under_the_size(self):
  """Owner, 2026-11-21: "id like the elapsed time to show under the size of file so i know how long it takes to load video"."""
  self.assertEqual([ready.elapsed_text(n) for n in (0,7,59,60,65,3599,-3)],['0 s','7 s','59 s','1:00','1:05','59:59','0 s'])
  props={};now=[0.0];ticks=iter(range(8));seen=[]
  def wait(_):
   n=next(ticks,None);now[0]+=1;seen.append(props.get('IOSReady.Elapsed'));return n is None
  ready.watch(lambda:True,lambda:'',props.__setitem__,lambda k:props.pop(k,None),wait,clock=lambda:now[0])
  self.assertEqual([x for x in dict.fromkeys(seen) if x][:4],['0 s','1 s','2 s','3 s'])                           # it counts from when the window appears
  import pages
  xml=pages.umbrella_ready(portrait);root=ET.fromstring(xml.split('\n',2)[2])
  self.assertIn('$INFO[Window(home).Property(IOSReady.Elapsed)]',xml)
  tops={c.findtext('label'):int(c.findtext('top')) for c in root.iter('control') if c.get('type')=='label' and c.findtext('top')}
  size=[int(c.findtext('top')) for c in root.iter('control') if c.get('type')=='grouplist' and 'IOSReady.Size' in ET.tostring(c,encoding='unicode')][0]
  elapsed=tops['$INFO[Window(home).Property(IOSReady.Elapsed)]'];self.assertGreater(elapsed,size)                  # under the line with the size
 def test_a_remembered_link_is_tried_for_three_days(self):
  import importlib.util
  spec=importlib.util.spec_from_file_location('iwd',ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py')
  self.assertIn('STREAM_FRESH=72*3600',(ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py').read_text())
 def test_no_dots_and_the_bar_follows_the_real_progress(self):
  """Owner, 2026-11-21: no "..." on the page, and the page shows real progress: the link step, then the bytes Kodi has read (0, 4, 8 of 12 MB) filling the bar,
  then "Starting the video" (published through watch(), as the service does)."""
  import pages
  xml=pages.umbrella_ready(portrait);self.assertNotIn('\u2026',xml);self.assertNotIn('...',xml)
  for value in ready.stage('AllDebrid',3,False,{}).values():self.assertNotIn('\u2026',value)
  props={};now=[0.0];ticks=iter(range(14));link=['old'];log=[]
  text='[COLOR x]ALLDEBRID[/COLOR][CR]TORRENTIO[CR]1080P[CR]AVC WEB 2.56 GB[CR]01 - Dragon.Ball.Super.mkv'
  cache={'kodi':True,'block_size':4*self.MB,'cached_blocks':0}
  def wait(_):
   n=next(ticks,None);now[0]+=1
   if n==2:link[0]='new'
   if n is not None and n>=4:cache['cached_blocks']=min(3,n-3)
   log.append((props.get('IOSReady.Head'),props.get('IOSReady.Sub'),props.get('IOSReady.Fill')))
   return n is None
  ready.watch(lambda:True,lambda:text,props.__setitem__,lambda k:props.pop(k,None),wait,linked=lambda:link[0],cache=lambda:dict(cache),clock=lambda:now[0])
  steps=list(dict.fromkeys(log))
  self.assertEqual(steps[1:],[('Getting the link','',''),('Opening the video','0 of 12 MB','0'),('Opening the video','4 of 12 MB','33'),
                              ('Opening the video','8 of 12 MB','66'),('Starting the video','','')])
 def test_the_bar_follows_the_bytes_read_not_only_whole_blocks(self):
  """Owner, 2026-11-21: "why does the bar not load 1 at a time": the 4 MB blocks alone moved it 0, 33, 66. The source's read_bytes (every chunk) fills it
  smoothly; only the blocks all being in memory says Starting, and the bar never reads full before that."""
  def at(blocks,read):
   return ready.stage('AllDebrid',4,True,{'kodi':True,'block_size':4*self.MB,'cached_blocks':blocks,'read_bytes':read},2)
  steps=[(at(0,0),'0 of 12 MB','0'),(at(0,300000),'0.2 of 12 MB','2'),(at(0,2300000),'2.1 of 12 MB','18'),(at(1,5700000),'5.4 of 12 MB','45'),
         (at(2,9100000),'8.6 of 12 MB','72'),(at(2,13000000),'11.9 of 12 MB','99')]
  for out,sub,fill in steps:self.assertEqual((out['Head'],out['Sub'],out['Fill']),('Opening the video',sub,fill),sub)
  fills=[int(o['Fill']) for o,_,_ in steps];self.assertEqual(fills,sorted(fills))
  done=at(3,13000000);self.assertEqual((done['Head'],done['Fill']),('Starting the video',''))
  self.assertEqual(at(1,0)['Sub'],'4 of 12 MB')   # a source with no byte count (a TV's, an older service) still moves by blocks
  self.assertIn('range(1,51)',(shared_files.LIB/'pages.py').read_text().replace(' ',''))   # a 2 % step bar, not 5 %
 def test_the_getting_the_link_headline_never_carries_a_long_service_name(self):
  for name in ('AllDebrid','Real-Debrid','Premiumize','Debrid-Link'):
   self.assertEqual(ready.stage(name,3,False,{})['Head'],'Getting the link')
 def test_watch_follows_the_link_and_the_cache(self):
  props={};now=[0.0];link=['old'];ticks=iter(range(40))
  text='[COLOR x]ALLDEBRID[/COLOR][CR]TORRENTIO[CR]1080P[CR]AVC WEB 1.70 GB[CR]01 - Black.Clover.S02E07.mkv'
  cache={'kodi':True,'block_size':4*self.MB,'cached_blocks':1}
  seen=[]
  def wait(_):
   n=next(ticks,None);now[0]+=1
   if n==5:link[0]='new'
   seen.append(props.get('IOSReady.Line'))
   return n is None
  ready.watch(lambda:True,lambda:text,props.__setitem__,lambda k:props.pop(k,None),wait,linked=lambda:link[0],cache=lambda:cache,clock=lambda:now[0])
  self.assertIn('Getting the link from AllDebrid',seen);self.assertIn('Opening the video \u00b7 4 of 12 MB',seen)
  self.assertEqual(props['IOSReady.Provider'],'AllDebrid')
 def test_card_shows_the_line_and_keeps_umbrellas_percent_as_fallback(self):
  import pages
  xml=pages.umbrella_ready(portrait);ET.fromstring(xml.split('\n',2)[2])
  self.assertIn('$INFO[Window(home).Property(IOSReady.Head)]',xml);self.assertIn('$INFO[Window(home).Property(IOSReady.Slow)]',xml)
  self.assertIn('IOSReady.Line',xml)   # the staged/unstaged switch still reads it
  self.assertIn('Integer.IsGreaterOrEqual(Window(home).Property(IOSReady.Fill),50)',xml)
  self.assertIn('Getting ready to play',xml);self.assertNotIn('!!',xml)


class JetBoxes(unittest.TestCase):
    def test_kodis_install_boxes_fade_to_nothing_while_the_service_installs_for_the_person(self):
        # Owner, 2026-12-03 (build 987 photo "Installing The Loop..."): invisible but answerable, so a transparent control, not visible=false.
        xml = (shared_files.LIB / 'pages.py').read_text()
        self.assertIn('condition="!String.IsEmpty(Window(home).Property(KodiIOS.QuietBox))">Conditional</animation>', xml)

    def test_the_progress_box_of_the_loops_jetextractors_is_never_drawn(self):
        import portrait
        xml = (shared_files.LIB / 'pages.py').read_text()
        self.assertIn("!String.StartsWith(Control.GetLabel(1),JetExtractor)", xml)
        self.assertEqual(xml.count("quiet='!String.StartsWith(Control.GetLabel(1),JetExtractor)"), 1)   # (and, ISSUE-592, not while the torrent card is up)
        made = portrait.pages.confirm_dialog(portrait, '<window><controls></controls></window>')
        self.assertIn('<visible>!String.StartsWith(Control.GetLabel(1),JetExtractor) + String.IsEmpty(Window(home).Property(IOSTorrent.Active))</visible>', made)   # the card carries it
        self.assertIn('<visible>!String.StartsWith(Control.GetLabel(1),JetExtractor) + String.IsEmpty(Window(home).Property(KodiIOS.QuietBox))</visible>', made)   # and the dim behind it, which the torrent card keeps


if __name__=='__main__':unittest.main()
