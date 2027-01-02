import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import importlib.util,sys,types,unittest
from pathlib import Path
from unittest import mock
import shared_files
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('deck_picker',ROOT/'migration/deck-picker/deck_picker.py')
dp=importlib.util.module_from_spec(spec);spec.loader.exec_module(dp)
# The streams Elementum listed on the phone for Orange Is the New Black S01E01 (owner's screenshot), in its format.
ITEMS=['[B][COLOR FF5AB3FF]1080p[/COLOR][/B] (75 / 0) [B][1.71 GB][/B] Blu-Ray H.265 AC3 - [B]Torrentio[/B]\nIs the New Black (2013) Season 1-7 S01-S07 (1080p BluRay x265 HEVC 10bit AAC 5.1 Silence) [QxR] Season 1/Orange Is the New Black (2013) - S01E01.mkv\nicon.png',
 '1080p (39 / 0) [347.48 MB] WebDL H.265 AC3 - Torrentio\n[RE-UP] Orange Is The New Black (2013) Season 01 S01 (1080p WEBRip x265 HEVC AAC 5.1 Joy) [UTR] Orange Is The New Black S01E01.mkv\nicon.png',
 '1080p (22 / 0) [1.3 GB] Blu-Ray H.265 - Torrentio\nOrange.Is.The.New.Black.S01-S07.Complete.Series.1080p.Bluray.x265-HiQVE/Orange.Is.The.New.Black.S01E01.mkv\nicon.png',
 '1080p (17 / 0) [3.97 GB] Blu-Ray H.264 - Torrentio\nOrange.is.the.New.Black.S01.1080p.BluRay.x264-ROVERS[rartv] orange.is.the.new.black.s01e01.1080p.bluray.x264-rovers.mkv\nicon.png',
 '1080p (9 / 0) [1.59 GB] Blu-Ray H.265 - Torrentio\nOrange.Is.the.New.Black.S01.1080p.BluRay.x265-YAWNiX Orange.Is.the.New.Black.S01E01.1080p.BluRay.x265-YAWNiX.mkv\nicon.png',
 '1080p (6 / 0) [995.3 MB] WebDL H.264 AC3 - Torrentio\n[moon] Orange is the New Black - Season 1 1080p WEBRip x264 AC3 MultiSubs E01 I Wasn\'t Ready.mp4\nicon.png',
 '1080p (6 / 0) [1.82 GB] Blu-Ray H.264 - Torrentio\nOrange.is.the.New.Black.S01.Season.1.Complete.1080p.BluRay.x264-maximersk [mrsktv] Orange.Is.The.New.Black.S01E01.1080p.BluRa.mkv\nicon.png',
 '1080p (7 / 0) [1.49 GB] H.264 AC3 - Torrentio\nOrange Is The New Black - Season 1 to 6 - Mp4 x264 AC3 1080p Season 1/Orange Is The New Black S01E01.mp4\nicon.png',
 '720p (7 / 0) [278.58 MB] Blu-Ray H.265 AC3 - Torrentio\nOrange Is the New Black S01 Complete 720p HEVC [Hindi 5.1 English] BluRay Dual-Audio x265 - KatmovieHD Orange.is.the.New.Black.S0.mkv\nicon.png']

class DeckPicker(unittest.TestCase):
 def test_reads_every_stream_from_the_phone(self):
  parsed=dp.parse_all(ITEMS);self.assertEqual(len(parsed),len(ITEMS))
  self.assertEqual((parsed[0]['quality'],parsed[0]['seeds'],round(parsed[0]['size'],2),parsed[0]['providers']),('1080p',75,1.71,['Torrentio']))
 def test_quality_first_then_five_best_and_the_choice_maps_back(self):
  seen={}
  def quality(labels,*a):seen['qualities']=labels;return 0
  def source(title,rows,quality,count):seen['rows']=rows;seen['quality']=quality;return 1
  with mock.patch.object(dp,'choose_quality',quality),mock.patch.object(dp,'choose_source',source):
   choice=dp.run('Orange Is the New Black S01E01',ITEMS)
  self.assertIn('1080p Full HD',seen['qualities'][0]);self.assertTrue(seen['qualities'][-1].startswith('Show all 9'))
  self.assertEqual(len(seen['rows']),dp.TOP_N+1)
  shown=dp.pick(dp.group_by_quality(dp.parse_all(ITEMS))[1]['1080p'],dp.TOP_N)
  self.assertEqual(choice,shown[1]['idx']);self.assertTrue(0<=choice<len(ITEMS))
 def test_cancel_and_show_all_fall_back_safely(self):
  with mock.patch.object(dp,'choose_quality',lambda labels,*a:-1):self.assertEqual(dp.run('t',ITEMS),-1)
  with mock.patch.object(dp,'choose_quality',lambda labels,*a:len(labels)-1):self.assertIsNone(dp.run('t',ITEMS))
  self.assertIsNone(dp.run('t',['not a torrent line']*10))
  # Kodi-iOS: a short list gets the page too (its links are checked against the title: source_match.py).
  seen=[]
  with mock.patch.object(dp,'choose_source',lambda title,rows,q,c,*a:seen.append(rows) or 2):self.assertEqual(dp.run('t',ITEMS[:3]),2)
  self.assertEqual(len(seen[0]),3)

class WatchMenuDetails(unittest.TestCase):
 def test_details_left_for_the_picker(self):
  spec=importlib.util.spec_from_file_location('watch',ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py')
  watch=importlib.util.module_from_spec(spec);spec.loader.exec_module(watch)
  props={};window=types.SimpleNamespace(setProperty=props.__setitem__)
  player=types.SimpleNamespace(tmdb_type='tv',details=types.SimpleNamespace(
   infolabels={'tvshowtitle':'Orange Is the New Black','season':1,'episode':1,'year':2013,'duration':3540,'plot':'Piper goes to prison.'},
   art={'tvshow.poster':'poster.jpg','fanart':'fan.jpg'}))
  watch.share_details(player,window)
  self.assertEqual(props['Deck.Picker.Title'],'Orange Is the New Black');self.assertEqual(props['Deck.Picker.Meta'],'S01E01  |  2013  |  59 min')
  self.assertEqual((props['Deck.Picker.Poster'],props['Deck.Picker.Fanart'],props['Deck.Picker.Plot']),('poster.jpg','fan.jpg','Piper goes to prison.'))

UMB=shared_files.LIB
uspec=importlib.util.spec_from_file_location('umbrella_picker',UMB/'umbrella_picker.py')
up=importlib.util.module_from_spec(uspec);uspec.loader.exec_module(up)
def source(q,name,size,info,source='TORRENT UNCHECKED',debrid='AllDebrid'):
 return {'quality':q,'name':name,'size':size,'info':info,'debrid':debrid,'provider':'torrentio','source':source,'seeders':0,'url':'u'}
UMBRELLA=[source('4K','Scary.Movie.2026.2160p.UHD.Blu-ray.REMUX.DV.HDR.HEVC.TrueHD.Atmos.7.1',48.0,'DV | HDR | HEVC | REMUX | ATMOS | 48.0 GB'),
 source('4K','Scary.Movie.2026.2160p.BluRay.x265.10bit.HDR.DDP5.1',47.0,'HDR | HEVC | 10BIT | 47.02 GB'),
 source('4K','Scary.Movie.2026.2160p.UNCACHED',30.0,'30 GB','TORRENT UNCACHED'),
 source('4K','Scary.Movie.2026.2160p.WEB-DL.DV.H.265',18.05,'DV | HEVC | WEB-DL | 18.05 GB'),
 source('4K','Scary.Movie.2026.2160p.WEBRip.x265',9.4,'HEVC | WEBRIP | 9.4 GB'),
 source('4K','Scary.Movie.2026.2160p.AMZN.WEB-DL.H.265',16.2,'HEVC | WEB-DL | 16.2 GB'),
 source('1080p','Scary.Movie.2026.1080p.BluRay.x264',14.8,'AVC | BLURAY | 14.8 GB'),
 source('CAM','Scary.Movie.2026.CAM.x264',1.0,'CAM | 1.0 GB')]

class FakeItem:
 def __init__(self):self.props={}
 def setProperty(self,k,v):self.props[k]=v
 def getProperty(self,k):return self.props.get(k,'')

class UmbrellaPage(unittest.TestCase):
 def deck(self):
  with mock.patch.dict(sys.modules,{'xbmc':types.ModuleType('xbmc'),'xbmcgui':types.ModuleType('xbmcgui')}):
   for name in ('kodi_six','elementum','elementum.dialog','elementum.addon'):sys.modules.pop(name,None)
   return up.load(str(ROOT/'migration/deck-picker/deck_picker.py'),'/addon')
 def test_umbrella_sources_read_as_deck_entries(self):
  deck=self.deck();parsed=[deck.parse_item(up.label(i),n) for n,i in enumerate(UMBRELLA)]
  self.assertTrue(all(parsed))
  self.assertEqual([p['quality'] for p in parsed],['4k','4k','4k','4k','4k','4k','1080p','sd'])
  self.assertEqual(deck.source_type(parsed[0]),'Blu-ray Remux');self.assertTrue(deck.is_bad(parsed[7]))
  self.assertIn('AllDebrid',parsed[0]['providers']);self.assertAlmostEqual(parsed[1]['size'],47.0)
  # No seed counts for debrid links: size and where it comes from.
  self.assertEqual(deck.meta_text(parsed[0]),'48.00 GB  \u2022  AllDebrid, Torrentio, unchecked')
  labels=deck.quality_menu_labels(*deck.group_by_quality(parsed))
  self.assertEqual([l.split('\x1f')[0] for l in labels[:2]],['[B]4K Ultra HD[/B]','[B]1080p Full HD[/B]'])
  # the second line (split off by choose_quality): how many versions and the size they start from
  self.assertTrue(labels[0].split('\x1f')[1].startswith('6 versions \u00b7 ') and ' \u00b7 from ' in labels[0]);self.assertTrue(labels[1].split('\x1f')[1].startswith('1 version \u00b7 from '))
  self.assertFalse(any('top pick' in l or 'seeds' in l for l in labels))
  self.assertEqual(sys.modules.get('elementum'),None)  # stand-ins only lived inside load()
 def test_run_returns_what_umbrellas_window_returns(self):
  deck=types.SimpleNamespace(run=lambda title,labels,expect=None,mode=None:1)
  with mock.patch.object(up,'share',lambda meta:None):
   action,item=up.run(UMBRELLA,{'title':'Scary Movie'},deck,FakeItem)
   self.assertEqual(action,'play_Item')
   # The uncached torrent is left to Umbrella's own list, so the second playable entry is UMBRELLA[1].
   self.assertEqual(json.loads(item.getProperty('umbrella.source_dict')),[UMBRELLA[1]])
   self.assertEqual(up.run(UMBRELLA,{},types.SimpleNamespace(run=lambda t,l,expect=None,mode=None:-1),FakeItem),(None,''))
   self.assertIsNone(up.run(UMBRELLA,{},types.SimpleNamespace(run=lambda t,l,expect=None,mode=None:None),FakeItem))
   self.assertIsNone(up.run([UMBRELLA[2]],{},deck,FakeItem))
 def test_hook_goes_into_umbrellas_window_once(self):
  import tempfile
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'source_results.py'
   path.write_text('class SourceResultsXML:\n\tdef run(self):\n\t\tself.doModal()\n\t\tself.clearProperties()\n\t\treturn self.selected\n')
   self.assertTrue(up.umbrella_hook(str(path)));self.assertFalse(up.umbrella_hook(str(path)))
   text=path.read_text();compile(text,'source_results.py','exec')
   self.assertEqual(text.count(up.HOOK_MARK),1);self.assertIn('_kpick.run(self.results, self.meta)',text)
   other=Path(tmp)/'other.py';other.write_text('def run():pass\n');self.assertFalse(up.umbrella_hook(str(other)))
   # A phone with the r1 hook (Umbrella's own list opened after the Deck page) gets the r2 hook in its place.
   old=Path(tmp)/'r1.py';old.write_text('class W:\n'+up.HOOK_R1+'\t\treturn self.selected\n')
   self.assertTrue(up.umbrella_hook(str(old)));text=old.read_text()
   self.assertIn(up.HOOK,text);self.assertNotIn('clearProperties',text);self.assertFalse(up.umbrella_hook(str(old)))
   # The r2 hook returns the Deck choice without touching Umbrella's (never shown) window.
   class Win:
    results=[];meta={};shown=0
    def doModal(self):Win.shown+=1
   ns={};exec('import sys,types\nclass W:\n'+up.HOOK.replace('\t\t\timport sys as _ksys, xbmcvfs as _kvfs\n','\t\t\timport sys as _ksys\n').replace("\t\t\t_klib = _kvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')\n\t\t\tif _klib not in _ksys.path: _ksys.path.insert(0, _klib)\n",''),ns)
   fake=types.ModuleType('umbrella_picker');fake.run=lambda results,meta:('play_Item','x')
   with mock.patch.dict(sys.modules,{'umbrella_picker':fake}):
    w=Win();self.assertEqual(ns['W'].run(w),('play_Item','x'));self.assertEqual(Win.shown,0)
   self.assertFalse(up.umbrella_hook(str(Path(tmp)/'missing.py')))

 def test_continue_watching_plays_the_same_version(self):
  import json,time
  home=mock.Mock();home.getProperty.return_value=json.dumps({'name':ITEMS and dp.parse_all(ITEMS)[3]['name'],'quality':'1080p','time':time.time()})
  self.assertEqual(dp.find_same(dp.parse_all(ITEMS),dp.resume_wanted(home))['idx'],3);home.clearProperty.assert_called_with(dp.RESUME_PROPERTY)
  stale=mock.Mock();stale.getProperty.return_value=json.dumps({'name':'x','time':time.time()-dp.RESUME_FRESH-5});self.assertIsNone(dp.resume_wanted(stale))
  wanted={'name':dp.parse_all(ITEMS)[3]['name'],'quality':'1080p','time':time.time()}
  with mock.patch.object(dp,'resume_wanted',lambda:wanted),mock.patch.object(dp,'choose_source',side_effect=AssertionError('asked')):
   self.assertEqual(dp.run('Orange Is the New Black S01E01',ITEMS),3)
  # Gone from the list: the normal page.
  with mock.patch.object(dp,'resume_wanted',lambda:{'name':'Not.There','time':time.time()}),mock.patch.object(dp,'choose_quality',lambda labels,*a:-1):
   self.assertEqual(dp.run('Orange Is the New Black S01E01',ITEMS),-1)
 def test_next_episode_picks_the_closest_to_the_previous_quality(self):
  # ISSUE-331: Next Episode: no page; the version nearest the previous episode's quality and size.
  import json,time
  home=mock.Mock();home.getProperty.return_value=json.dumps({'quality':'720p','size':0.3,'time':time.time(),'tmdb':'9','season':'1','episode':'3'})
  self.assertIsNone(dp.next_wanted({'tmdb':'9','season':'1','episode':'4'},home));home.clearProperty.assert_not_called()   # another episode
  self.assertEqual(dp.next_wanted({'tmdb':'9','season':'1','episode':'3'},home)['quality'],'720p');home.clearProperty.assert_called_with(dp.NEXT_PROPERTY)
  stale=mock.Mock();stale.getProperty.return_value=json.dumps({'quality':'720p','time':time.time()-dp.RESUME_FRESH-5});self.assertIsNone(dp.next_wanted(None,stale))
  remembered=[]
  with mock.patch.object(dp,'resume_wanted',lambda:None),mock.patch.object(dp,'next_wanted',lambda exp=None:{'quality':'720p','size':0.3}),\
       mock.patch.object(dp,'remember',lambda item,title:remembered.append(item['quality'])),\
       mock.patch.object(dp,'choose_source',side_effect=AssertionError('asked')),mock.patch.object(dp,'choose_quality',side_effect=AssertionError('asked')):
   choice=dp.run('Orange Is the New Black S01E01',ITEMS)
  self.assertEqual(dp.parse_all(ITEMS)[choice]['quality'],'720p');self.assertEqual(remembered,['720p'])
 def test_a_pick_is_remembered_for_the_title_just_started(self):
  import json,tempfile,time,os
  with tempfile.TemporaryDirectory() as tmp:
   import importlib.util
   import shared_files
   sys.path.insert(0,str(shared_files.LIB))
   spec=importlib.util.spec_from_file_location('watch_continue',shared_files.ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_continue.py')
   module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
   path=os.path.join(tmp,'continue.json');door=module.Files(path);store=(module,door.read,door.write)
   json.dump({'current':'episode:1:1:1','items':{'episode:1:1:1':{'title':'I Wasn\'t Ready','tvshowtitle':'Orange Is the New Black','played':time.time()}}},open(path,'w'))
   item=dp.parse_all(ITEMS)[2]
   self.assertTrue(dp.remember(item,'Orange Is the New Black S01E01',store))
   saved=json.load(open(path))['items']['episode:1:1:1']['version'];self.assertEqual((saved['name'],saved['quality']),(item['name'],'1080p'))
   self.assertFalse(dp.remember(item,'Some Other Show S02E03',store))   # another title: left alone
   self.assertFalse(dp.remember(item,'Orange Is the New Black S01E01',store,now=time.time()+3600))   # too long ago
 def test_disc_copies_and_huge_files_go_last_with_a_warning(self):
  items=['2160p (40 / 0) [72.4 GB] Blu-Ray H.265 - Torrentio\nThe.Dark.Knight.2008.COMPLETE.UHD.BLURAY-GROUP\nicon.png',
         '2160p (30 / 0) [55.0 GB] Remux H.265 - Torrentio\nThe.Dark.Knight.2008.2160p.UHD.BluRay.REMUX-GROUP\nicon.png',
         '2160p (20 / 0) [18.2 GB] WebDL H.265 - Torrentio\nThe.Dark.Knight.2008.2160p.WEB-DL.x265-GROUP\nicon.png',
         '2160p (10 / 0) [9.1 GB] Blu-Ray H.265 - Torrentio\nThe.Dark.Knight.2008.2160p.BluRay.x265-GROUP\nicon.png']
  parsed=dp.parse_all(items)
  self.assertEqual([dp.too_heavy(p) for p in parsed],[True,True,False,False])
  shown=dp.pick(parsed,5);self.assertEqual([p['idx'] for p in shown][:2],[2,3])
  rows=dp.build_rows(shown);self.assertEqual([r['badge'] for r in rows][2:],['MAY STUTTER','MAY STUTTER']);self.assertNotEqual(rows[0]['badge'],'MAY STUTTER')
AV1_ITEMS=['2160p (90 / 0) [8.9 GB] WebDL AV1 - Torrentio\nInception.2010.2160p.WEB-DL.AV1.10bit.HDR.mkv\nicon.png',
 '2160p (40 / 0) [14.2 GB] Blu-Ray H.265 - Torrentio\nInception.2010.2160p.BluRay.x265.10bit.HDR.mkv\nicon.png',
 '1080p (60 / 0) [2.1 GB] Blu-Ray H.264 - Torrentio\nInception.2010.1080p.BluRay.x264.mkv\nicon.png',
 '2160p (30 / 0) [12.0 GB] WebDL H.265 - Torrentio\nInception.2010.2160p.WEB-DL.HEVC.HDR10.mkv\nicon.png']

class SlowToPrepare(unittest.TestCase):
 """Owner (build 184): AV1 movies took hours to prepare; "find the same quality in a different source that won't
 require conversion"."""
 def test_av1_goes_last_and_says_so(self):
  q=dp.group_by_quality(dp.parse_all(AV1_ITEMS))[1]['4k']
  shown=dp.pick(q,dp.TOP_N)
  self.assertEqual([dp.codec(i) for i in shown],['H.265','H.265','AV1'])
  rows=dp.build_rows(shown);self.assertEqual(rows[-1]['badge'],'AV1 \u00b7 SLOW TO PREPARE')
 def test_without_converting_same_quality_only(self):
  seen={}
  def source(title,rows,quality,count):seen['rows']=rows;seen['quality']=quality;return 0
  with mock.patch.object(dp,'avoid_request',lambda:'4k'),mock.patch.object(dp,'choose_source',source):
   choice=dp.run('Inception 2010',AV1_ITEMS,expect={})
  self.assertEqual(len(seen['rows']),2);self.assertTrue(all(r['badge']=='NO CONVERSION NEEDED' for r in seen['rows']))
  self.assertEqual(seen['quality'],dp.quality_label('4k'));self.assertNotEqual(choice,0)   # never the AV1 link
  self.assertIn(choice,(1,3))
 def test_request_expires(self):
  self.assertEqual(dp.avoid_request(now=1000,read=lambda:'4k|900'),'4k')
  self.assertIsNone(dp.avoid_request(now=1000+dp.AVOID_FOR+100,read=lambda:'4k|900'))
  self.assertIsNone(dp.avoid_request(now=1000,read=lambda:''))

class TvReady(unittest.TestCase):
 """Roadmap 1B.1: 10-bit H.264 (Hi10P) is converted for AirPlay; say so on the version row."""
 def item(self,name,tags=''):return {'name':name,'tags_text':tags,'providers':[],'quality':'1080p','seeds':5,'size':1.0,'icon':'','idx':0}
 def test_only_ten_bit_h264(self):
  self.assertTrue(dp.converts_for_tv(self.item('Show.S01E01.1080p.WEB.x264.10bit-GRP')))
  self.assertTrue(dp.converts_for_tv(self.item('Show S01E01 [1080p Hi10P AVC]')))
  self.assertFalse(dp.converts_for_tv(self.item('Show.S01E01.1080p.WEB.x264-GRP')))
  self.assertFalse(dp.converts_for_tv(self.item('Show.S01E01.1080p.WEB.x265.10bit-GRP')))
 def test_row_badge(self):
  rows=dp.build_rows([self.item('Show.S01E01.1080p.WEB.x264-GRP'),self.item('Show.S01E01.1080p.x264.10bit-GRP')])
  self.assertEqual([r['badge'] for r in rows],['BEST MATCH','10-BIT \u00b7 SLOW ON AIRPLAY'])

class AllLinks(unittest.TestCase):
    def test_sorts_keep_the_hidden_row_last(self):
        rows=[{'size':8.4,'seeds':188},{'size':58,'seeds':214},{'size':2.6,'seeds':120},{'headline':'Show hidden'}]
        self.assertEqual(dp.sort_order(rows,u'best'),[0,1,2,3])
        self.assertEqual(dp.sort_order(rows,u'small'),[2,0,1,3])
        self.assertEqual(dp.sort_order(rows,u'seeds'),[1,0,2,3])
    def test_rows_carry_pills_size_and_seeds(self):
        r=dp.build_rows(dp.parse_all(ITEMS[:1]))[0]
        self.assertLessEqual(len(r['pills']),4);self.assertIn('size',r);self.assertIn('seeds',r)


class NoStutter(unittest.TestCase):
    def test_ten_bit_h264_goes_after_versions_that_play_as_they_are(self):
        raw=['1080p (500 / 0) [4.0 GB] WebDL H.264 - Torrentio\nShow.S01.1080p.WEB.10bit.x264-A.mkv\nicon.png',
             '1080p (50 / 0) [3.0 GB] WebDL H.265 - Torrentio\nShow.S01.1080p.WEB.x265-B.mkv\nicon.png']
        self.assertTrue(dp.converts_for_tv(dp.parse_all(raw)[0]))
        try:
            dp.MODE[0]=u'stream'   # Umbrella: live playback, nothing AirPlay must convert first
            self.assertEqual([r['idx'] for r in dp.pick(dp.parse_all(raw),top_n=5)],[1,0])
            dp.MODE[0]=u'download' # Elementum: prepared once on Drive, Elementum's order (best seeded first)
            self.assertEqual([r['idx'] for r in dp.pick(dp.parse_all(raw),top_n=5)],[0,1])
        finally:
            dp.MODE[0]=u'download'
    def test_dolby_vision_without_hdr10_counts_as_live_conversion(self):
        dv=dp.parse_all(['2160p (90 / 0) [12 GB] WebDL H.265 - Torrentio\nShow.S01E01.2160p.WEB-DL.DV.HEVC.mkv\nicon.png',
                         '2160p (90 / 0) [12 GB] WebDL H.265 - Torrentio\nShow.S01E01.2160p.WEB-DL.DV.HDR10.HEVC.mkv\nicon.png'])
        self.assertEqual([dp.dv_only(i) for i in dv],[True,False])


class NothingFoundState(unittest.TestCase):
 def test_all_links_sets_and_clears_the_empty_state_and_try_again_closes(self):
  # Board 09: the page's empty group shows on deck.empty and Try Again is id 32512 (portrait.deck_page).
  code=(ROOT/'migration/deck-picker/deck_picker.py').read_text()
  self.assertIn("self.setProperty('deck.empty', u'' if self.rows or self.mode != u'all' else",code)
  self.assertIn('elif controlId == 32512:',code)
  self.assertIn("SetProperty(deck.retry,true)",(shared_files.LIB/'portrait.py').read_text())

class SeasonBuildPicks(unittest.TestCase):
 def test_whole_series_pack_comes_after_a_single_episode(self):
  # Owner log 15e6cbc4: episode 1 was taken from "Naruto Shippuden (001-500) [Complete Series ...]".
  pack=dp.parse_item('1080p (232 / 0) [262.85 MB] WebDL H.264 - Torrentio\nNaruto Shippuden (001-500) [Complete Series + Movies (1080p)] (Dual Audio)/Naruto Shippuden Episode 001 Homecoming.mkv\nicon.png',0)
  single=dp.parse_item('1080p (12 / 0) [400 MB] WebDL H.264 - Torrentio\nNaruto.Shippuden.S01E01.1080p.WEB.x264\nicon.png',1)
  self.assertEqual(dp.auto_choose([pack,single],{'quality':'1080p','strict_quality':True})['idx'],1)
  self.assertEqual(dp.auto_choose([pack],{'quality':'1080p','strict_quality':True})['idx'],0)   # still used when alone

class SmallerEpisodes(unittest.TestCase):
 def test_a_normal_size_episode_without_conversion_beats_a_huge_10bit_one(self):
  # Owner log b2f10d1f (build 327): 4-6 GB 10-bit H.264 episodes took 4 h each and then needed converting.
  huge=dp.parse_item('1080p (300 / 0) [4.6 GB] BluRay H.264 10bit - Torrentio\nNaruto.Shippuden.S01E03.1080p.BluRay.10bit.x264\nicon.png',0)
  big8=dp.parse_item('1080p (200 / 0) [4.2 GB] BluRay H.264 - Torrentio\nNaruto.Shippuden.S01E03.1080p.BluRay.REMUX\nicon.png',1)
  normal=dp.parse_item('1080p (20 / 0) [1.1 GB] WebDL H.264 - Torrentio\nNaruto.Shippuden.S01E03.1080p.WEB.x264\nicon.png',2)
  want={'quality':'1080p','strict_quality':True}
  self.assertTrue(dp.converts_for_tv(huge));self.assertTrue(dp.oversized_episode(big8));self.assertFalse(dp.oversized_episode(normal))
  self.assertEqual(dp.auto_choose([huge,big8,normal],want)['idx'],2)
  self.assertEqual(dp.auto_choose([huge,big8],want)['idx'],1)     # no conversion beats size
  self.assertEqual(dp.auto_choose([huge],want)['idx'],0)          # still taken when it is the only one

class BestOverall(unittest.TestCase):
 """Owner (build 328): "pick the genuine best options based off size and the quality i pick not just the smallest"."""
 def mk(self,i,seeds,size,name,tag='WebDL H.264'):
  return dp.parse_item('1080p (%d / 0) [%s] %s - Torrentio\n%s\nicon.png'%(seeds,size,tag,name),i)
 def test_the_right_size_for_the_length_then_the_better_source(self):
  # A 23-minute 1080p episode: 2.5-10 Mbit/s is 0.4-1.6 GB (H.264).
  starved=self.mk(0,300,'180 MB','Naruto.Shippuden.S01E03.1080p.WEB.x264')               # 1 Mbit/s: too little picture
  web=self.mk(1,40,'900 MB','Naruto.Shippuden.S01E03.1080p.WEB-DL.x264')
  bluray=self.mk(2,25,'1.3 GB','Naruto.Shippuden.S01E03.1080p.BluRay.x264','BluRay H.264')
  remux=self.mk(3,500,'4.6 GB','Naruto.Shippuden.S01E03.1080p.BluRay.REMUX','BluRay H.264')
  want={'quality':'1080p','strict_quality':True,'runtime':23}
  self.assertEqual([dp.size_fit(x,23) for x in (starved,web,bluray,remux)],[2,0,0,2])
  self.assertEqual(dp.auto_choose([starved,web,bluray,remux],want)['idx'],2)               # Blu-ray at a good size
  self.assertEqual(dp.auto_choose([starved,web,remux],want)['idx'],1)                      # not the smallest, not the biggest
 def test_hevc_is_judged_by_its_own_bitrate_and_seeds_still_matter(self):
  hevc=self.mk(0,30,'400 MB','Naruto.Shippuden.S01E03.1080p.WEB.x265','WebDL H.265')      # 2.4 Mbit/s HEVC: fine
  self.assertEqual(dp.size_fit(hevc,23),0)
  dead=self.mk(1,2,'1.2 GB','Naruto.Shippuden.S01E03.1080p.BluRay.x264','BluRay H.264')
  self.assertEqual(dp.auto_choose([hevc,dead],{'quality':'1080p','strict_quality':True,'runtime':23})['idx'],0)
 def test_runtime_reaches_the_pick(self):
  src=(shared_files.LIB/'season_sources.py').read_text()
  self.assertIn("runtime=episode_minutes(tmdb,season,episode)",src)

class Lanes(unittest.TestCase):
 def test_each_episode_finds_its_own_lane(self):
  import json,time as t
  props={}
  home=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=props.__setitem__)
  for lane,ep in (('',1),('.1',2),('.2',3)):
   props[dp.AUTO_PICK+lane]=json.dumps({'request_id':'r%d'%ep,'until':t.time()+60,'purpose':'scan','target':{'tmdb':'31910','season':1,'episode':ep}})
  exp={'tmdb':'31910','season':1,'episode':3}
  got=dp.auto_request(home,exp=exp)
  self.assertEqual((got['request_id'],got['_lane']),('r3','.2'))
  with mock.patch.object(dp,'_home',return_value=home):dp._auto_result(got,{'request_id':'r3'})
  self.assertEqual(json.loads(props[dp.AUTO_RESULT+'.2'])['request_id'],'r3');self.assertNotIn(dp.AUTO_RESULT,props)

 def test_a_page_for_no_running_lane_answers_nobody(self):
  # ISSUE-178 (owner log 77b35834): episode 1's page answered episode 3's lane; episode 1 then read "not found".
  import json,time as t
  props={}
  home=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=props.__setitem__)
  for lane,ep in (('',2),('.1',3),('.2',4)):
   props[dp.AUTO_PICK+lane]=json.dumps({'request_id':'r%d'%ep,'until':t.time()+60,'purpose':'scan','target':{'tmdb':'31910','season':1,'episode':ep}})
  got=dp.auto_request(home,exp={'tmdb':'31910','season':1,'episode':1})
  self.assertTrue(got.get('_unmatched'))
  with mock.patch.object(dp,'_home',return_value=home):dp._auto_result(got,{'request_id':'x'})
  self.assertFalse([k for k in props if k.startswith(dp.AUTO_RESULT)])
 def test_one_lane_keeps_the_old_answer(self):
  import json,time as t
  props={dp.AUTO_PICK:json.dumps({'request_id':'r1','until':t.time()+60,'purpose':'scan','target':{'tmdb':'1','season':1,'episode':1}})}
  home=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=props.__setitem__)
  self.assertEqual(dp.auto_request(home,exp={'tmdb':'1','season':1,'episode':9})['request_id'],'r1')

class NoMenuDuringBuildSeason(unittest.TestCase):
 def test_a_page_with_no_identity_does_not_ask_while_a_season_is_built(self):
  # Owner (build 309): the version menu opened in the middle of a Build Season.
  import json,time as t
  props={dp.AUTO_PICK:json.dumps({'request_id':'r1','until':t.time()+60,'purpose':'queue','target':{'tmdb':'31910','season':1,'episode':9}})}
  home=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=props.__setitem__)
  item='1080p (12 / 0) [400 MB] WebDL H.264 - Torrentio\nNaruto.Shippuden.S01E09.1080p\nicon.png'
  with mock.patch.object(dp,'_home',return_value=home),mock.patch.object(dp,'_matcher',return_value=None),\
       mock.patch.object(dp,'show_list',side_effect=AssertionError('menu shown')) as menu:
   self.assertEqual(dp.run('Available streams for Naruto Shippuden S01E09 (2007)',[item]),-1)
  menu.assert_not_called()

class OneEpisodeFirst(unittest.TestCase):
 def items(self):
  one=lambda i,seeds,size:dp.parse_item('1080p (%d / 0) [%d MB] WebDL H.264 - Torrentio\nNaruto.Shippuden.S01E05.1080p.WEB.x264\nicon.png'%(seeds,size),i)
  box=dp.parse_item('1080p (90 / 0) [4198 MB] BDRip x264 - Torrentio\n[uP] Naruto Shippuden - Box 1 (BDRip 1080p) [uP] Naruto Shippuden - 005.mkv\nicon.png',3)
  return [one(0,10,250),one(1,8,260),one(2,6,255),box]
 def test_a_box_set_does_not_set_the_episode_size_or_the_pick(self):
  # ISSUE-178: episode 5 read "4.1 GB" (a better-seeded box set) in the ready sheet and would have downloaded it.
  kept=dp.mark_multi(self.items(),{'kind':'episode','season':1,'episode':5,'titles':['Naruto Shippuden']})
  self.assertEqual([p['multi'] for p in kept],[False,False,False,True])
  self.assertEqual(dp.auto_choose(kept,{'quality':'1080p','strict_quality':True})['idx'],0)
 def test_the_box_is_still_used_when_alone(self):
  kept=dp.mark_multi(self.items()[3:],{'kind':'episode','season':1,'episode':5})
  self.assertEqual(dp.auto_choose(kept,{'quality':'1080p','strict_quality':True})['idx'],3)

class PacksLast(unittest.TestCase):
 # ISSUE-492 (owner log 4e3d5e2c): a pick whose release names no episode makes Umbrella list the pack and unlock its files one by one (3 files 2.2 s, 92 files 27.3 s)
 def item(self,name,n):return {'name':name,'tags_text':'','providers':[],'quality':'1080p','seeds':5,'size':1.0+n,'icon':'','idx':n}
 def test_for_a_streamed_episode_releases_naming_it_come_before_packs_and_nothing_is_dropped(self):
  items=[self.item('Show.S01.Complete.1080p.BluRay',0),self.item('Show.1999.Series.Pack',1),self.item('Show.S01E01.1080p.WEB',2),self.item('Show.S02E01.1080p.WEB',3),self.item('Show 1x01 1080p',4)]
  old=(dp.MODE[0],dp._CONTEXT.get('exp'))
  try:
   dp.MODE[0]=u'stream';dp._CONTEXT['exp']={'kind':'episode','season':1,'episode':1}
   self.assertEqual([i['idx'] for i in dp.pick(list(items),10)],[2,4,0,1,3])
   dp._CONTEXT['exp']={'kind':'movie'};self.assertEqual([i['idx'] for i in dp.pick(list(items),10)],[0,1,2,3,4])      # a film: unchanged
   dp.MODE[0]=u'download';dp._CONTEXT['exp']={'kind':'episode','season':1,'episode':1};self.assertEqual([i['idx'] for i in dp.pick(list(items),10)],[0,1,2,3,4])   # a download: unchanged
  finally:dp.MODE[0],dp._CONTEXT['exp']=old
 def test_episode_names(self):
  for name in ('Show.S01E01.mkv','show s1 e1','Show.1x01','Show Season 1 Episode 1'):self.assertTrue(dp.names_episode(name,1,1),name)
  for name in ('Show.S01.Complete','Show.S01E02','Show.S01E011','Show.S11E01',''):self.assertFalse(dp.names_episode(name,1,1),name)
  self.assertFalse(dp.names_episode('Show.S01E01','x',1))

class WifiLine(unittest.TestCase):
 # ISSUE-503 (owner mockup, then log f821266d: the line did 82 Mbit/s but streams got about 13): the page says what the line gives and judges each version by what streams get
 def run_state(self,wifi,limit,stream=13.0,mode=u'stream'):
  old=(dp.MODE[0],dp.RUNTIME[0],dp.WIFI[0],dp.LIMIT[0],dp.STREAM[0],dp.RUNTIME_GUESSED[0])
  dp.MODE[0]=mode;dp.RUNTIME[0]=7200.0;dp.WIFI[0]=wifi;dp.LIMIT[0]=limit;dp.STREAM[0]=stream;dp.RUNTIME_GUESSED[0]=False
  return old
 def restore(self,old):dp.MODE[0],dp.RUNTIME[0],dp.WIFI[0],dp.LIMIT[0],dp.STREAM[0],dp.RUNTIME_GUESSED[0]=old
 def test_subtitle_and_lines_judge_against_what_streams_get_not_the_line(self):
  old=self.run_state(82.0,9.1)
  try:
   self.assertEqual(dp.wifi_text(),u' \u00b7 [COLOR FF0A84FF]Wi-Fi 82 Mbit/s[/COLOR]');self.assertEqual(dp.count_label(5,12),u'Top 5 of 12 versions')   # the page adds the Wi-Fi text, so a live reading can change it
   dp.PROBING[0]=True;self.assertIn('Wi-Fi 82 Mbit/s \u00b7 measuring',dp.wifi_text());dp.WIFI[0]=0.0;self.assertIn('Wi-Fi measuring',dp.wifi_text());dp.WIFI[0]=82.0;dp.PROBING[0]=False
   self.assertEqual(dp.fit_text({'size':4.5}),u'Fits your connection \u00b7 needs 5 Mbit/s')          # 4.5 GB over 2 h
   self.assertEqual(dp.fit_text({'size':8.0}),u'Tight \u00b7 needs 10 Mbit/s')                          # over the safe 9.1, under the 13 streams get
   self.assertEqual(dp.fit_text({'size':16.0}),u'Needs 19 Mbit/s \u00b7 streams get about 13')         # the Wi-Fi (82) is not the limit
   self.assertFalse(dp.too_heavy_for_wifi({'size':4.5}));self.assertTrue(dp.too_heavy_for_wifi({'size':8.0}));self.assertTrue(dp.too_heavy_for_wifi({'size':16.0}))
  finally:self.restore(old)
 def test_nothing_changes_for_downloads_or_without_any_speed(self):
  for wifi,stream,mode in ((0.0,0.0,u'stream'),(14.0,13.0,u'download')):
   old=self.run_state(wifi,0.0,stream,mode)
   try:self.assertEqual(dp.wifi_text(),u'');self.assertEqual(dp.fit_text({'size':4.5}),u'');self.assertFalse(dp.too_heavy_for_wifi({'size':16.0}))
   finally:self.restore(old)
 def test_rows_carry_the_line_and_a_may_buffer_badge(self):
  old=self.run_state(82.0,9.1)
  try:
   items=[dict(name='Film.1080p.WEB-DL.x264',tags_text='',providers=[],quality='1080p',seeds=5,size=4.5,icon='',idx=0),dict(name='Film.1080p.WEB.x265',tags_text='',providers=[],quality='1080p',seeds=4,size=16.0,icon='',idx=1)]
   dp._CONTEXT['exp']=None;rows=dp.build_rows(dp.pick(items,10))
   self.assertEqual([r['badge'] for r in rows],[u'BEST MATCH',u'MAY BUFFER']);self.assertEqual([bool(r['fitwarn']) for r in rows],[False,True]);self.assertTrue(rows[0]['fit'].startswith(u'Fits'))
  finally:self.restore(old)
 def test_a_guessed_length_says_about_and_a_live_reading_updates_the_page(self):
  old=self.run_state(14.0,9.1)
  try:
   dp.RUNTIME_GUESSED[0]=True;self.assertEqual(dp.fit_text({'size':4.5}),u'Fits your connection \u00b7 needs about 5 Mbit/s');dp.RUNTIME_GUESSED[0]=False
   class Page:
    def __init__(s):s.calls=0
    def refresh_live(s):s.calls+=1
   page=Page();dp.LIVE[0]=page;dp.PROBING[0]=True
   dp.apply_wifi(40.0,9.1);self.assertEqual((dp.WIFI[0],dp.LIMIT[0],dp.PROBING[0],page.calls),(40.0,9.1,False,1))
   dp.apply_wifi(None,None);self.assertEqual((dp.WIFI[0],page.calls),(40.0,2))   # a failed reading keeps what was known
  finally:
   dp.LIVE[0]=None;dp.PROBING[0]=False;self.restore(old)

class LighterFirst(unittest.TestCase):
 # ISSUE-497 (owner log c703d50a): an 11-15 Mbit/s HDR stream could not be made at real time from an AllDebrid link that gave 13.7 Mbit/s
 def item(self,name,n,gb):return {'name':name,'tags_text':'','providers':[],'quality':'1080p','seeds':5,'size':gb,'icon':'','idx':n}
 def order(self,runtime,mode=u'stream'):
  items=[self.item('Film.2160p.HDR.Remux.1080p',0,22.0),self.item('Film.1080p.WEB-DL.x264',1,4.5),self.item('Film.1080p.BluRay.x265',2,9.0),self.item('Film.1080p.Remux',3,16.0)]
  old=(dp.MODE[0],dp.RUNTIME[0],dp._CONTEXT.get('exp'))
  try:
   dp.MODE[0]=mode;dp.RUNTIME[0]=runtime;dp._CONTEXT['exp']=None
   return [i['idx'] for i in dp.pick(list(items),10)]
  finally:dp.MODE[0],dp.RUNTIME[0],dp._CONTEXT['exp']=old
 def test_the_bitrate_comes_from_size_and_length(self):
  old=dp.RUNTIME[0]
  try:
   dp.RUNTIME[0]=7200.0;self.assertAlmostEqual(dp.stream_mbps({'size':9.0}),10.74,1);self.assertAlmostEqual(dp.stream_mbps({'size':4.5}),5.37,1)
   for runtime in (0,None,30,'x'):
    dp.RUNTIME[0]=runtime;self.assertEqual(dp.stream_mbps({'size':9.0}),0.0)
   dp.RUNTIME[0]=7200.0;self.assertEqual(dp.stream_mbps({'size':0}),0.0);self.assertEqual(dp.stream_mbps({}),0.0)
  finally:dp.RUNTIME[0]=old
 def test_a_film_of_two_hours_lists_the_light_streams_first_and_keeps_the_heavy_ones(self):
  got=self.order(7200.0)
  self.assertEqual(got[0],1);self.assertEqual(sorted(got),[0,1,2,3]);self.assertLess(got.index(1),got.index(2));self.assertLess(got.index(2),got.index(3))   # 4.5 GB, 9 GB (10.7 Mbit/s: over), 16 GB, 22 GB
 def test_unknown_length_and_downloads_are_left_alone(self):
  self.assertEqual(self.order(0.0),[0,1,2,3]);self.assertEqual(self.order(7200.0,u'download'),[0,1,2,3])
 def test_the_umbrella_picker_gives_the_list_the_titles_length(self):
  text=(shared_files.LIB/'umbrella_picker.py').read_text()
  self.assertIn("deck.RUNTIME[0],deck.RUNTIME_GUESSED[0]=title_seconds(meta)",text)
  import importlib.util
  spec=importlib.util.spec_from_file_location('up_t',shared_files.LIB/'umbrella_picker.py');up=importlib.util.module_from_spec(spec);spec.loader.exec_module(up)
  self.assertEqual(up.title_seconds({'duration':1320}),(1320.0,False));self.assertEqual(up.title_seconds({'duration':22}),(1320.0,False));self.assertEqual(up.title_seconds({'runtime':22}),(1320.0,False))   # seconds, or a small number of minutes
  self.assertEqual(up.title_seconds({'tvshowtitle':'New Girl'}),(2700.0,True));self.assertEqual(up.title_seconds({'title':'Heat'}),(6600.0,True)); self.assertEqual(up.title_seconds(None),(6600.0,True))   # no length: a typical one, marked as a guess

class SheetLoadsOnWindows(unittest.TestCase):
 def test_our_quality_sheet_loads_when_kodi_six_has_no_xbmc_modules(self):
  """Beta 5 on Windows: `from kodi_six import xbmcaddon` failed, the error was swallowed and Kodi's plain Pick a quality box showed."""
  boot=str(shared_files.BOOT)
  stubs={'kodi_six':types.ModuleType('kodi_six')}   # a kodi_six that has no xbmcaddon, as on Windows
  for name in ('xbmc','xbmcgui','xbmcvfs'):stubs[name]=mock.MagicMock()
  addon=types.ModuleType('xbmcaddon');addon.Addon=lambda *a,**k:types.SimpleNamespace(getAddonInfo=lambda key:boot)
  stubs['xbmcaddon']=addon
  with mock.patch.dict(sys.modules,stubs):
   sheet=dp._sheet()
  self.assertIsNotNone(sheet,'the Reimagined choice sheet must load from deck_picker; otherwise Kodi\'s stock select box is shown')
  self.assertTrue(hasattr(sheet,'choose'))

 def test_no_stock_kodi_import_route_is_left_in_the_picker(self):
  self.assertNotIn('from kodi_six import',(ROOT/'migration/deck-picker/deck_picker.py').read_text(encoding='utf-8'))


class WindowsQualityCard(unittest.TestCase):
 def groups(self):
  parsed=dp.parse_all(ITEMS);keys,groups=dp.group_by_quality([p for p in parsed])
  return keys,groups

 def test_on_windows_the_quality_step_uses_the_pc_card_never_the_phone_sheet_or_the_select_box(self):
  keys,groups=self.groups()
  dp.QUALITY_LIST['keys'],dp.QUALITY_LIST['groups']=keys,groups
  seen={}
  def card(k,g,title=u'',total=0):seen['called']=(list(k),title);return 0
  def boom(*a,**k):raise AssertionError('the phone sheet or the stock select box was used on Windows')
  fake=types.ModuleType('kodi_six');fake.xbmcgui=types.SimpleNamespace(Dialog=boom,ListItem=boom)
  with mock.patch.object(dp.os,'name','nt'),mock.patch.object(dp,'choose_quality_windows',card),mock.patch.object(dp,'_sheet',boom),mock.patch.dict(sys.modules,{'kodi_six':fake,'xbmcgui':fake.xbmcgui}):
   self.assertEqual(dp.choose_quality(['a','b'],'Charade',9),0)
  self.assertEqual(seen['called'][1],'Charade')

 def test_if_the_card_cannot_open_windows_takes_the_best_quality_not_a_stock_box(self):
  keys,groups=self.groups()
  dp.QUALITY_LIST['keys'],dp.QUALITY_LIST['groups']=keys,groups
  def broken(*a,**k):raise RuntimeError('no window')
  def boom(*a,**k):raise AssertionError('stock box')
  with mock.patch.object(dp.os,'name','nt'),mock.patch.object(dp,'choose_quality_windows',broken),mock.patch.object(dp,'_sheet',boom):
   self.assertEqual(dp.choose_quality(['a'],'t',1),0)

 def test_the_four_boxes_are_fixed_and_the_best_quality_carries_best_fit(self):
  cards=dp._windows_cards(['1080p','720p','480p'],{'1080p':[{'size':2.5}],'720p':[{'size':1.2}],'480p':[{'size':0.7}]})
  self.assertEqual([c['key'] for c in cards],['4k','1080p','720p','sd'])
  self.assertEqual([c['found'] for c in cards],[False,True,True,True])
  self.assertEqual([c['tag'] for c in cards],['','BEST FIT','',''])
  self.assertEqual(cards[3]['line'],'Smallest');self.assertEqual(cards[1]['size'],'2.5 GB')


if __name__=='__main__':unittest.main()
