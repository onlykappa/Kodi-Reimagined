import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
path=Path(__file__).resolve().parents[1]/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py'
spec=importlib.util.spec_from_file_location('watch_dialog',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class DialogTests(unittest.TestCase):
 def setUp(self):
  self.copy_patch=mock.patch.object(module,'downloaded_item',return_value=None);self.copy_check=self.copy_patch.start();self.addCleanup(self.copy_patch.stop)
  self.dialog=mock.Mock();self.dialog.select.return_value=-1
  self.logged=[]
  self.xbmc=SimpleNamespace(getCondVisibility=mock.Mock(return_value=False),executebuiltin=mock.Mock(),log=lambda text,level=0:self.logged.append(text),LOGINFO=1,LOGWARNING=2)
  self.settings=mock.Mock();self.settings.getSettingBool.return_value=False
  self.home=mock.Mock()
  self.mods={'xbmc':self.xbmc,'xbmcgui':SimpleNamespace(Dialog=lambda:self.dialog,ListItem=mock.Mock(),Window=lambda id:self.home),'xbmcaddon':SimpleNamespace(Addon=lambda id:self.settings),'xbmcvfs':SimpleNamespace(exists=lambda path:True),'card_dialog':SimpleNamespace(get=lambda:self.dialog)}   # card_dialog: on Windows the yes/no and OK boxes are the approved card; here they are the mock
  self.patch=mock.patch.dict(sys.modules,self.mods);self.patch.start()
  self.engine=SimpleNamespace(file='ios.elementum.json',is_local=False,kodi_file=None)
  self.player=SimpleNamespace(allow_playlist=True,details=SimpleNamespace(art={'poster':'fixture'},infolabels={'title':'Fixture'}),player_items=SimpleNamespace(items_play=[self.engine]))
 def tearDown(self):self.patch.stop()
 def test_cancel_never_selects_a_backend(self):self.assertIsNone(module.choose_player(self.player));self.xbmc.executebuiltin.assert_not_called();self.assertFalse(self.player.allow_playlist)
 def test_the_log_says_what_was_offered_and_picked(self):
  # Owner logs: "lib.player - Failure!" after a tap, and nothing said why.
  module.choose_player(self.player)
  self.assertTrue(any('offered' in t and 'picked -1' in t for t in self.logged));self.assertTrue(any('nothing picked' in t for t in self.logged))
  self.assertIn('kr.cancelled',[c.args[0] for c in self.home.setProperty.call_args_list])   # held_back.py then closes Kodi's "Playback failed" box
 def pc(self,on=True):
  p=mock.patch.object(module,'_pc',return_value=on);p.start();self.addCleanup(p.stop)
 def test_unready_selection_shows_status_without_playback(self):
  self.pc();self.dialog.select.return_value=0;self.assertIsNone(module.choose_player(self.player));self.dialog.ok.assert_called_once();self.xbmc.executebuiltin.assert_not_called()
 def test_ready_elementum_is_first_and_explicit(self):
  for p in (mock.patch.object(module,'_pc',return_value=True),mock.patch('sys.platform','linux')):p.start();self.addCleanup(p.stop)      # the Download row is not a phone's
  self.xbmc.getCondVisibility.return_value=True;self.settings.getSettingBool.return_value=True;self.dialog.select.return_value=0
  self.assertIs(module.choose_player(self.player),self.engine)
 def test_a_phone_never_offers_an_elementum_that_is_still_installed(self):
  self.xbmc.getCondVisibility.return_value=True;self.settings.getSettingBool.return_value=True;self.dialog.select.return_value=0
  with mock.patch.object(module,'_pc',return_value=False):self.assertIsNone(module.choose_player(self.player))
  self.assertEqual([c.kwargs.get('label') for c in self.mods['xbmcgui'].ListItem.call_args_list][0],'Download — not available on iPhone yet')
 def test_deck_style_question_with_umbrella_slot(self):
  module.choose_player(self.player);title=self.dialog.select.call_args[0][0];self.assertTrue(title.startswith('How would you like to watch'))
  labels=[c.kwargs.get('label') for c in self.mods['xbmcgui'].ListItem.call_args_list];self.assertEqual(labels[:2],['Download — not available on iPhone yet','Stream'])
 def test_umbrella_offered_once_installed(self):
  umbrella=SimpleNamespace(file='ios.umbrella.json',is_local=False,kodi_file=None);self.player.player_items.items_play=[self.engine,umbrella]
  self.xbmc.getCondVisibility.side_effect=lambda cond:'umbrella' in cond;self.dialog.select.return_value=1
  self.assertIs(module.choose_player(self.player),umbrella)
 def test_stream_is_our_own_sources_even_when_umbrella_is_installed(self):
  own=SimpleNamespace(file='ios.own.json',is_local=False,kodi_file=None);umbrella=SimpleNamespace(file='ios.umbrella.json',is_local=False,kodi_file=None)
  self.player.player_items.items_play=[self.engine,umbrella,own];self.xbmc.getCondVisibility.side_effect=lambda cond:'umbrella' in cond;self.dialog.select.return_value=1
  self.assertIs(module.choose_player(self.player),own)
 def test_an_older_umbrella_choice_continues_with_our_own_sources(self):
  own=SimpleNamespace(file='ios.own.json',is_local=False,kodi_file=None)
  umbrella,recorded=self.continue_setup({'player':'umbrella','version':{'name':'Film.1080p','quality':'1080p'}},['plugin://x','1','?info=play&tmdb_type=movie&tmdb_id=1&ios_continue=1'])
  self.player.player_items.items_play=[self.engine,umbrella,own]
  self.assertIs(module.choose_player(self.player),own);self.dialog.select.assert_not_called();self.assertEqual(recorded,['own'])
 def early(self,page=None,pick=1,params=None,library=False,engine=True,argv=('plugin://x','1','?info=play&tmdb_type=movie&tmdb_id=1')):
  """The sheet that opens from the film page's own note. -> (what early_sheet said, how often TMDb Helper's details were asked for behind it)."""
  import json,time
  self.pc();self.xbmc.getCondVisibility.side_effect=lambda text:library if 'Library' in text else engine;self.settings.getSettingBool.return_value=True
  note=dict({'tmdb':'1','title':'Fixture','year':'1959','imdb':'tt1','poster':'p','at':time.time()},**(page or {}));warmed=[]
  self.home.getProperty.side_effect=lambda name:json.dumps(note) if name==module.PAGE_FILM else ''
  with mock.patch.object(module,'watch_get_choice',return_value=pick) as self.card,mock.patch.object(sys,'argv',list(argv)):
   return module.early_sheet(params or {'tmdb_type':'movie','tmdb_id':'1'},warm=lambda params:warmed.append(1)),len(warmed)
 def test_the_sheet_opens_from_the_page_and_its_pick_is_not_asked_again(self):
  own=SimpleNamespace(file='ios.own.json',is_local=False,kodi_file=None);self.player.player_items.items_play=[self.engine,own]
  self.assertEqual(self.early(),(False,1));self.assertEqual([r[0] for r in self.card.call_args[0][0]],['Download','Stream'])
  self.assertEqual((self.card.call_args[0][1],self.card.call_args[0][2]['title']),({'poster':'p'},'Fixture'))
  self.assertIn('KodiIOS.TitleHint',[c.args[0] for c in self.home.setProperty.call_args_list])
  self.assertIs(module.choose_player(self.player),own);self.dialog.select.assert_not_called();self.assertEqual(module.PICKED,{})
  self.dialog.select.return_value=-1;self.assertIsNone(module.choose_player(self.player));self.dialog.select.assert_called_once()      # the next one is asked again
 def test_the_details_are_asked_for_once_the_sheet_can_be_read(self):
  # Laptop, 2026-12-31: beside the sheet's own drawing they took turns with it, 0.6 to 4 s.
  root=str(Path(__file__).resolve().parents[1]);order=[]
  def card(facts,path=None):order.append('drawn');facts['shown']();facts['shown']();__import__('time').sleep(.2);order.append('tapped');return 1
  real=module.watch_get_choice;self.settings.getAddonInfo.return_value=root;self.mods['xbmcvfs'].translatePath=lambda p:p
  self.pc();self.xbmc.getCondVisibility.side_effect=lambda text:'Library' not in text;self.settings.getSettingBool.return_value=True
  import json,time
  note=json.dumps({'tmdb':'1','title':'Fixture','at':time.time()})      # written before the press, as the page does: made while it is read it came from the future, and Linux' fine clock sees that
  self.home.getProperty.side_effect=lambda name:note if name==module.PAGE_FILM else ''
  with mock.patch.dict(sys.modules,{'watch_get':SimpleNamespace(usable=lambda labels:True,choose=card),'own_prefetch':SimpleNamespace(key_of=lambda v:'',Store=lambda p:None)}),mock.patch.object(module,'_index_ahead',return_value=lambda s:None),mock.patch.object(sys,'argv',['x','1','?info=play']):
   module.early_sheet({'tmdb_type':'movie','tmdb_id':'1'},warm=lambda params:order.append('details'))
  self.assertEqual(order,['drawn','details','tapped'])
 def test_download_on_the_early_sheet_is_the_download_row(self):
  own=SimpleNamespace(file='ios.own.json',is_local=False,kodi_file=None);self.player.player_items.items_play=[self.engine,own];self.early(pick=0)
  with mock.patch('sys.platform','linux'):self.assertIs(module.choose_player(self.player),self.engine)
  self.dialog.select.assert_not_called()
 def test_a_pick_the_rows_do_not_have_is_asked_for(self):
  self.early(pick=0);self.xbmc.getCondVisibility.side_effect=lambda text:False;self.assertIsNone(module.choose_player(self.player));self.dialog.select.assert_called_once()
 def test_closing_the_early_sheet_plays_nothing(self):
  self.assertEqual(self.early(pick=-1)[0],True);self.assertEqual(module.PICKED,{});self.assertIn('kr.cancelled',[c.args[0] for c in self.home.setProperty.call_args_list])
 def test_the_early_sheet_is_for_a_plain_press_on_that_film_only(self):
  link='?info=play&tmdb_type=movie&tmdb_id=1'
  for more in ({'page':{'tmdb':'2'}},{'page':{'at':5}},{'page':{'title':''}},{'library':True},{'engine':False},{'params':{'tmdb_type':'tv','tmdb_id':'1'}},{'params':{'tmdb_type':'movie','tmdb_id':'1','ignore_default':'true'}},
               {'argv':('x','1',link+'&ios_choose=1')},{'argv':('x','1',link+'&ios_continue=1')},{'argv':('x','1',link+'&ios_next=k')}):
   with self.subTest(more):self.assertEqual(self.early(**more),(False,0));self.card.assert_not_called();self.assertEqual(module.PICKED,{})
  for what in ({'return_value':'a copy'},{'side_effect':module.DownloadLookupError('x')}):      # downloaded, or not known: the usual way
   with mock.patch.object(module,'downloaded_item',**what):self.assertEqual(self.early(),(False,0));self.card.assert_not_called()
  self.assertEqual(self.early(pick=None)[0],False);self.assertEqual(module.PICKED,{})
 def test_the_sheet_reads_the_index_ahead_and_only_stream_keeps_it(self):
  # Sir, 2026-12-31: "Yes, at the sheet"; it stops when the sheet is closed or Download is picked.
  root=str(Path(__file__).resolve().parents[1]);said=[];index=SimpleNamespace(PROPERTY='p',at_the_sheet=lambda file_of,home:said.append)
  self.pc();self.home.getProperty.side_effect=lambda name:'x';self.settings.getAddonInfo.return_value=root;self.mods['xbmcvfs'].translatePath=lambda p:p
  for picked,kept in ((1,True),(0,False),(-1,False),(None,False)):
   card=SimpleNamespace(usable=lambda labels:True,choose=lambda facts,path:picked)
   with mock.patch.dict(sys.modules,{'film_index':index,'watch_get':card,'own_prefetch':SimpleNamespace(key_of=lambda v:'')}):
    self.assertEqual(module.watch_get_choice([('Download','play',None),('Stream','play',None)],{},{},'x',self.player),picked)
   self.assertEqual(said.pop(),kept)
  with mock.patch.dict(sys.modules,{'film_index':index}),mock.patch.object(module,'_pc',return_value=False):module._index_ahead(self.player,False,'','')(False)
  self.assertEqual(said,[])      # a phone: not asked
 def test_a_phone_has_no_early_sheet(self):
  with mock.patch.object(module,'_pc',return_value=False):self.assertFalse(module.early_sheet({'tmdb_type':'movie','tmdb_id':'1'}))
 def test_missing_umbrella_opens_integrated_stream_entry(self):
  self.dialog.select.return_value=1;self.assertIsNone(module.choose_player(self.player));self.dialog.ok.assert_not_called()
  self.assertIn(',source_watch,',self.xbmc.executebuiltin.call_args.args[0])
 def test_no_google_drive_rows(self):
  module.choose_player(self.player);labels=[c.kwargs.get('label') for c in self.mods['xbmcgui'].ListItem.call_args_list]
  self.assertEqual(labels,['Download — not available on iPhone yet','Stream'])
 def test_a_phone_download_opens_the_coming_soon_page(self):
  # Phone fault (Version 1.5): the get-it card shows a plain Download button and its tap said "Elementum not available". Films and episodes, from the card and from the list.
  self.pc(False);soon=mock.call('RunScript(service.kodi.ios.bootstrap,coming_soon,p2p)')
  for kind in ('movie','tv'):
   for card in (0,None):
    self.player.tmdb_type=kind;self.xbmc.executebuiltin.reset_mock();self.dialog.ok.reset_mock();self.dialog.select.return_value=0
    with mock.patch.object(module,'watch_get_choice',return_value=card):self.assertIsNone(module.choose_player(self.player))
    self.dialog.ok.assert_not_called();self.assertEqual(self.xbmc.executebuiltin.call_args_list,[soon])
 def test_a_phone_download_starts_when_something_can_carry_it(self):
  # Debrid or free hosted files (Version 1.5): the card's Download is the page's Download, the quality card follows. Only with neither it says what comes later (the tests around this one).
  self.pc(False);self.home.getProperty.side_effect=lambda name:'';self.dialog.select.return_value=0
  self.player.tmdb_id=27205;self.player.details.infolabels={'title':'One, two','tvshowtitle':'A Show','year':2010}
  for kind,season,episode,told in (('movie',None,None,'kind=movie,tmdb=27205,title=One  two,year=2010'),('tv',2,3,'kind=episode,tvshow.tmdb_id=27205,season=2,episode=3,title=A Show')):
   self.player.tmdb_type,self.player.season,self.player.episode=kind,season,episode;self.xbmc.executebuiltin.reset_mock()
   self.assertIsNone(module.choose_player(self.player))
   self.assertEqual(self.xbmc.executebuiltin.call_args_list,[mock.call('RunScript(service.kodi.ios.bootstrap,download,%s)'%told)])
   said=self.mods['xbmcgui'].ListItem.call_args_list[0].kwargs;self.assertEqual(said['label'],'Download');self.assertTrue(said['label2'].startswith('Downloads to '))      # and the row says so
   self.mods['xbmcgui'].ListItem.reset_mock()
 def test_a_phone_download_with_an_unchecked_copy_opens_the_coming_soon_page(self):
  # no download can start on a phone, so nothing is said about checking for one first
  self.pc(False);self.copy_check.side_effect=module.DownloadLookupError('signed out');self.dialog.select.return_value=0
  self.assertIsNone(module.choose_player(self.player));self.dialog.ok.assert_not_called()
  self.xbmc.executebuiltin.assert_called_once_with('RunScript(service.kodi.ios.bootstrap,coming_soon,p2p)')
 def test_other_backend_not_substituted(self):
  self.pc()
  other=SimpleNamespace(file='some-other-player.json',is_local=False,kodi_file=None);self.player.player_items.items_play=[other];self.dialog.select.return_value=0
  self.assertIsNone(module.choose_player(self.player));self.dialog.ok.assert_called_once()
 def test_artwork_is_passed_to_native_kodi_listitems(self):
  module.choose_player(self.player);self.mods['xbmcgui'].ListItem.return_value.setArt.assert_called_with({'poster':'fixture'})
 def continue_setup(self,saved,argv):
  umbrella=SimpleNamespace(file='ios.umbrella.json',is_local=False,kodi_file=None);self.player.player_items.items_play=[self.engine,umbrella]
  self.player.tmdb_type='movie';self.player.tmdb_id='1'
  self.xbmc.getCondVisibility.return_value=True;self.settings.getSettingBool.return_value=True
  recorded=[]
  fake=SimpleNamespace(player_key=lambda player:'movie:1::',saved_choice=lambda read,key:saved,record=lambda *a,**k:recorded.append(k.get('choice')))
  self.patch_extra=mock.patch.dict(sys.modules,{'ios_continue':fake});self.patch_extra.start();self.addCleanup(self.patch_extra.stop)
  self.argv=mock.patch.object(sys,'argv',argv);self.argv.start();self.addCleanup(self.argv.stop)
  return umbrella,recorded
 def test_continue_watching_reuses_player_and_version(self):
  umbrella,recorded=self.continue_setup({'player':'umbrella','version':{'name':'Film.1080p','quality':'1080p'}},
                                        ['plugin://x','1','?info=play&tmdb_type=movie&tmdb_id=1&ios_continue=1'])
  self.assertIs(module.choose_player(self.player),umbrella);self.dialog.select.assert_not_called();self.assertEqual(recorded,['umbrella'])
  name,value=self.home.setProperty.call_args[0];self.assertEqual(name,'KodiIOS.Resume.Source')
  import json;self.assertEqual(json.loads(value)['name'],'Film.1080p')
 def test_next_episode_reuses_the_player_and_asks_for_the_same_quality(self):
  # ISSUE-331: Next Episode: no question; the previous episode's player; its quality for the version page to match.
  umbrella,recorded=self.continue_setup({'player':'umbrella','version':{'name':'Show.S01E02.1080p','quality':'1080p','size':1.4}},
                                        ['plugin://x','1','?info=play&tmdb_type=tv&tmdb_id=9&season=1&episode=3&ios_next=episode%3A9%3A1%3A2'])
  self.player.tmdb_type='tv';self.player.season='1';self.player.episode='3'
  self.assertEqual(module.following(['p','1','?info=play&ios_next=episode%3A9%3A1%3A2']),'episode:9:1:2')
  self.assertIs(module.choose_player(self.player),umbrella);self.dialog.select.assert_not_called();self.assertEqual(recorded,['umbrella'])
  sets=dict(c[0] for c in self.home.setProperty.call_args_list)
  import json;want=json.loads(sets['KodiIOS.Next.Source'])
  self.assertEqual((want['quality'],want['size'],want['episode']),('1080p',1.4,'3'))
  self.assertNotIn('KodiIOS.Resume.Source',sets)   # not the same release name: the closest version is picked
 def test_next_episode_without_a_saved_player_asks(self):
  for p in (mock.patch.object(module,'_pc',return_value=True),mock.patch('sys.platform','linux')):p.start();self.addCleanup(p.stop)      # the Download row is not a phone's
  umbrella,recorded=self.continue_setup({},['plugin://x','1','?info=play&tmdb_type=tv&tmdb_id=9&season=1&episode=3&ios_next=episode%3A9%3A1%3A2'])
  self.dialog.select.return_value=0
  self.assertIs(module.choose_player(self.player),self.engine);self.dialog.select.assert_called_once()
 def test_normal_play_still_asks(self):
  for p in (mock.patch.object(module,'_pc',return_value=True),mock.patch('sys.platform','linux')):p.start();self.addCleanup(p.stop)      # the Download row is not a phone's
  umbrella,recorded=self.continue_setup({'player':'umbrella','version':{'name':'Film.1080p'}},['plugin://x','1','?info=play&tmdb_type=movie&tmdb_id=1'])
  self.dialog.select.return_value=0
  self.assertIs(module.choose_player(self.player),self.engine);self.dialog.select.assert_called_once();self.assertEqual(recorded,['elementum'])
  self.assertNotIn('KodiIOS.Resume.Source',[c[0][0] for c in self.home.setProperty.call_args_list]);self.home.clearProperty.assert_any_call('KodiIOS.Resume.Source')
 def test_continue_without_a_saved_pick_asks(self):
  umbrella,recorded=self.continue_setup({},['plugin://x','1','?info=play&tmdb_type=movie&tmdb_id=1&ios_continue=1'])
  self.dialog.select.return_value=1
  self.assertIs(module.choose_player(self.player),umbrella);self.dialog.select.assert_called_once();self.assertEqual([c.args[0] for c in self.home.setProperty.call_args_list if c.args[0]!='KodiIOS.TitleHint'],[])   # only the title hint for the source search is set
if __name__=='__main__':unittest.main()
