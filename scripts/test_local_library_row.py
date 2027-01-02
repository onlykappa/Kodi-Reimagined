"""Home's last row, Local library: what lies on this device (ios_here.py), and when Home loads it again."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qs,urlsplit
import shared_files

ROOT=Path(__file__).resolve().parents[1]
WATCH=ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch'
sys.path.insert(0,str(WATCH/'resources/lib'))
sys.path.append(str(shared_files.LIB))
import drivelibrary as drive
import ios_downloaded,ios_here,library_watch
import ios_library as page

def query(path):return {k:v[0] for k,v in parse_qs(urlsplit(path).query).items()}

class Here(unittest.TestCase):
 def setUp(self):
  folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup);self.at=Path(folder.name);self.library={}
  self.patch(ios_downloaded,'folders',lambda:[]);self.patch(ios_downloaded,'default_completed_folder',lambda kind:[])
  self.patch(ios_downloaded,'pc_roots',lambda kind:[str(self.at/('Movies' if kind=='movie' else 'TV Shows'))])
  for name in ('cloud_entries','drive_rows','pm_rows'):self.patch(page,name,mock.Mock(side_effect=AssertionError('nothing online is asked')))
 def patch(self,where,name,value):
  p=mock.patch.object(where,name,value);p.start();self.addCleanup(p.stop)
 def save(self,name,age):
  path=self.at/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'video');self.ages=dict(getattr(self,'ages',{}),**{str(path):1000000-age});return str(path)
 def rows(self,history=None,art=None):
  return ios_here.rows(ios_here.found(drive),drive,art or {},'',lambda method,args:self.library.get(method,{}),history or {},when=lambda path:self.ages[path])
 def test_films_and_shows_together_newest_first_each_once(self):
  self.save('Movies/Old Film (2020)/Old.Film.2020.1080p.mkv',900);self.save('TV Shows/A Show/Season 01/A.Show.S01E01.mkv',800)
  film=self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',100);self.save('TV Shows/A Show/Season 01/A.Show.S01E02.mkv',50);self.save('TV Shows/B Show/B.Show.S02E01.mkv',500)
  self.save('Movies/Half (2024)/Half.2024.mkv.part',1)
  rows=self.rows();self.assertEqual([r[1] for r in rows],['A Show','New Film','B Show','Old Film']);self.assertEqual([r[4] for r in rows],[True,False,True,False])
  self.assertEqual({k:query(rows[0][0])[k] for k in ('action','type','local','show')},{'action':'library','type':'tv','local':'1','show':'A Show'})
  self.assertEqual((query(rows[1][0])['action'],query(rows[1][0])['path']),('library_play',film))      # its "Continue from" question, as on the Library page
 def test_a_poster_the_library_pages_know_is_used_and_none_is_asked_for_here(self):
  self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',1);art={'movie:new film:2024':{'poster':'https://image.tmdb.org/p.jpg','fanart':'f'}}
  self.assertEqual(self.rows(art=art)[0][2]['poster'],'https://image.tmdb.org/p.jpg')
 def test_what_a_person_added_to_kodis_own_library_stays_and_an_online_link_does_not_come(self):
  self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',100)
  self.library={'VideoLibrary.GetMovies':{'movies':[{'title':'Own Film','year':2001,'file':'D:/Films/own.mkv','dateadded':'2099-01-01 10:00:00'},{'title':'New Film','year':2024,'file':'D:/Films/new.mkv','dateadded':''},
                                                    {'title':'Cloud Film','year':2002,'file':'plugin://plugin.googledrive/?item_id=1','dateadded':''}]},
                'VideoLibrary.GetTVShows':{'tvshows':[{'title':'Own Show','year':2003,'tvshowid':7,'dateadded':''}]}}
  rows=self.rows();self.assertEqual([r[1] for r in rows],['Own Film','New Film','Own Show']);self.assertEqual(query(rows[1][0])['action'],'library_play');self.assertEqual(rows[2][0],'videodb://tvshows/titles/7/')
 def test_an_empty_pc_has_an_empty_row(self):self.assertEqual(self.rows(),[])
 def open(self,argv=(page.ME,'7','?action=here'),again=None):
  if again is None:self.props={}
  self.plugin=mock.Mock();self.items=[]
  def item(**kw):self.items.append(mock.Mock(label_=kw['label']));return self.items[-1]
  window=SimpleNamespace(getProperty=lambda k:self.props.get(k,''),setProperty=self.props.__setitem__)
  xbmc=SimpleNamespace(log=mock.Mock(),LOGINFO=1,LOGWARNING=2,executeJSONRPC=lambda text:'{}',getCondVisibility=lambda c:True)
  modules={'xbmc':xbmc,'xbmcgui':SimpleNamespace(ListItem=item,Window=lambda n:window),'xbmcplugin':self.plugin,'xbmcaddon':mock.Mock(),'xbmcvfs':SimpleNamespace(translatePath=lambda p:str(self.at/'none'),File=mock.Mock(side_effect=OSError))}
  spec=importlib.util.spec_from_file_location('watch_entry_here',WATCH/'default.py');entry=importlib.util.module_from_spec(spec)
  with mock.patch.dict(sys.modules,modules):spec.loader.exec_module(entry);entry.run(list(argv))
 def test_the_address_opens_the_list_and_says_which_files_it_listed(self):
  self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',1);self.open()
  self.assertEqual([i.label_ for i in self.items],['New Film']);self.items[0].setProperty.assert_any_call('IsPlayable','true');self.assertIn('library_remove',str(self.items[0].addContextMenuItems.call_args))
  self.plugin.endOfDirectory.assert_called_once_with(7,cacheToDisc=False);self.assertEqual(self.props[ios_here.LISTED],ios_here.signature(ios_here.found(drive)))
 def test_a_folder_that_cannot_be_read_ends_the_row_and_does_not_hang_home(self):
  self.patch(ios_here,'found',mock.Mock(side_effect=PermissionError));self.open();self.assertEqual(self.items,[]);self.plugin.endOfDirectory.assert_called_once();self.assertEqual(self.props[ios_here.LISTED],'failed')

 def test_the_first_list_of_a_run_is_the_kept_one_and_the_files_are_looked_at_once_more(self):
  film=self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',1);gone=self.save('Movies/Gone Film (2023)/Gone.Film.2023.1080p.mkv',2);self.save('TV Shows/A Show/A.Show.S01E01.mkv',3)
  self.open();first=sorted(i.label_ for i in self.items);self.assertEqual(first,['A Show','Gone Film','New Film'])
  os.unlink(gone);found=ios_here.found
  self.patch(ios_here,'found',mock.Mock(side_effect=AssertionError('the start looks at no folder')))
  self.open();self.assertEqual(sorted(i.label_ for i in self.items),['A Show','New Film']);self.plugin.endOfDirectory.assert_called_once_with(7,cacheToDisc=False)
  self.assertIn(film,[query(c.args[1]).get('path') for c in self.plugin.addDirectoryItem.call_args_list])
  self.assertEqual(self.props[ios_here.LISTED],'kept')
  follow=ios_here.Follow(lambda k:self.props.get(k,''),self.props.__setitem__,lambda:True,lambda:found(drive),lambda files:False,clock=lambda:99,now=lambda:99)
  self.assertTrue(follow());self.assertEqual(self.props[ios_here.STAMP],'99000')
  self.patch(ios_here,'found',found);self.open(again=True)      # its new address: the row is made from the files
  self.assertEqual(self.props[ios_here.LISTED],ios_here.signature(found(drive)))
 def test_a_row_that_was_empty_is_made_from_the_files(self):
  """It is hidden while it is empty, so nothing would load it again (seen in Kodi, 2026-12-31)."""
  self.open();self.assertEqual(self.items,[]);self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',1);self.open()
  self.assertEqual([i.label_ for i in self.items],['New Film']);self.assertNotEqual(self.props[ios_here.LISTED],'kept')
 def test_a_kept_list_that_cannot_be_read_is_not_used(self):
  self.save('Movies/New Film (2024)/New.Film.2024.1080p.mkv',1)
  for text in ('','{','[]','{"rows":[["a"]]}','{"rows":null}'):
   with self.subTest(text):
    store=self.at/'none';store.unlink(missing_ok=True);store.write_text(text,encoding='utf-8');self.open()
    self.assertEqual([i.label_ for i in self.items],['New Film']);self.assertNotEqual(self.props[ios_here.LISTED],'kept')

class LoadsAgain(unittest.TestCase):
 def setUp(self):
  self.files={'movie':[{'path':'a'}],'tv':[]};self.props={ios_here.LISTED:ios_here.signature(self.files)};self.time=0;self.home=True;self.filled=False;self.looks=0
  def files():self.looks+=1;return self.files
  self.follow=ios_here.Follow(lambda k:self.props.get(k,''),self.props.__setitem__,lambda:self.home,files,lambda f:self.filled,clock=lambda:self.time,now=lambda:self.time)
 def look(self,after=15):self.time+=after;return self.follow()
 def test_nothing_new_leaves_the_row_alone(self):self.assertFalse(self.look());self.assertFalse(self.look());self.assertNotIn(ios_here.STAMP,self.props)
 def test_a_finished_or_removed_download_loads_it_once(self):
  for files in ([{'path':'a'},{'path':'b'}],[]):
   self.files={'movie':files,'tv':[]};self.assertTrue(self.look());stamp=self.props[ios_here.STAMP]
   self.assertFalse(self.look());self.assertEqual(self.props[ios_here.STAMP],stamp)      # a row that could not be read is not asked for over and over
   self.props[ios_here.LISTED]=ios_here.signature(self.files);self.assertFalse(self.look())
 def test_a_new_poster_loads_it(self):self.filled=True;self.assertTrue(self.look())
 def test_it_looks_only_at_home_with_the_row_there_and_not_all_the_time(self):
  self.look();self.assertEqual(self.looks,1);self.look(after=5);self.assertEqual(self.looks,1)
  self.home=False;self.look();self.assertEqual(self.looks,1);self.home=True;self.props[ios_here.LISTED]='';self.look();self.assertEqual(self.looks,1)
 def test_the_library_watch_calls_it_while_no_library_page_is_open(self):
  waits=iter([False,False,True]);home=mock.Mock(side_effect=[OSError('one bad look'),True])
  library_watch.watch(lambda:'',lambda:False,mock.Mock(),lambda s:next(waits),page,drive,'',home=home);self.assertEqual(home.call_count,2)
 def test_the_stamp_in_the_rows_address_is_this_one(self):
  import portrait;self.assertIn('Property(%s)'%ios_here.STAMP,portrait.HERE_STAMP)

if __name__=='__main__':unittest.main()
