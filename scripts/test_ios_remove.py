"""Long press › Remove on a downloaded title (owner, 2026-11-12): which copies go, and nothing else."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os,sys,tempfile,unittest,urllib.parse
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
sys.path.insert(0,str(shared_files.LIB))
import ios_remove as rm
import drivelibrary
ME='plugin://plugin.video.kodi.ios.watch/'
def page(**q):return ME+'?'+urllib.parse.urlencode(dict(action='library',**q))

class Targets(unittest.TestCase):
 def test_nameless_drive_show_folder_is_removed_whole(self):
  t=rm.target(page(type='tv',folder='F1',show='45e2c1e044af0'),'45e2c1e044af0',{'mediatype':'tvshow','source':'drive'})
  self.assertEqual(t,{'kind':'tv','name':'45e2c1e044af0','drive':'F1'})
 def test_drive_episode_and_movie_files(self):
  url=drivelibrary.play_url('D','FILE9')
  self.assertEqual(rm.target(url,'Episode 1',{'mediatype':'episode','source':'drive'})['drive'],'FILE9')
  route=ME+'?'+urllib.parse.urlencode({'action':'library_play','path':url})
  self.assertEqual(rm.target(route,'Episode 1',{'mediatype':'episode','source':'drive'})['drive'],'FILE9')
  self.assertEqual(rm.target(url,'Inception',{'mediatype':'movie','source':'drive'})['kind'],'movie')
 def test_phone_and_merged_shows(self):
  t=rm.target(page(type='tv',local='1',show='Phony',year='2026'),'Phony',{'mediatype':'tvshow','source':'local'})
  self.assertEqual((t['show'],t['year'],'drive' in t),('Phony','2026',False))
  t=rm.target(page(type='tv',show='Phony',merge='1',folder='F2'),'Phony',{'mediatype':'tvshow','source':'both'})
  self.assertEqual((t['drive'],t['show'],t['any']),('F2','Phony','1'))
  self.assertEqual(rm.target('/x/Kodi Downloads/Movies/A.2010.mkv','A',{'mediatype':'movie','source':'local'})['file'],'/x/Kodi Downloads/Movies/A.2010.mkv')
 def test_kodi_library_rows_and_refresh_have_no_remove(self):
  self.assertIsNone(rm.menu_entry('videodb://tvshows/titles/3/','Show',{'mediatype':'tvshow'}))
  self.assertIsNone(rm.menu_entry(page(type='tv',fresh='1'),'Refresh Library',{}))
  label,action=rm.menu_entry(page(type='tv',folder='F1',show='X'),'X',{'mediatype':'tvshow','source':'drive'})
  self.assertEqual(label,'Remove');self.assertIn('action=library_remove',action);self.assertTrue(action.startswith('RunPlugin('))

class PhoneFiles(unittest.TestCase):
 def test_only_listed_completed_files_of_that_show(self):
  done=['/d/Kodi Downloads/TV Shows/Phony.S01E01.mkv','/d/Kodi Downloads/TV Shows/Phony S01/S01E02.mkv',
        '/d/Kodi Downloads/TV Shows/Lanterns.S01E01.mkv']
  self.assertEqual(rm.local_files({'show':'Phony'},done,drivelibrary.parse),sorted(done[:2]))
  self.assertEqual(rm.local_files({'file':'/etc/passwd'},done,drivelibrary.parse),[])
  self.assertEqual(rm.local_files({'file':done[2]},done,drivelibrary.parse),[done[2]])
 def test_files_and_emptied_folders_go_but_kodi_downloads_stays(self):
  with tempfile.TemporaryDirectory() as tmp:
   show=Path(tmp,'Kodi Downloads','TV Shows','Phony S01');show.mkdir(parents=True)
   a=show/'S01E01.mkv';a.write_bytes(b'x')
   self.assertEqual(rm.delete_files([str(a)]),1)
   self.assertFalse(show.exists());self.assertTrue(Path(tmp,'Kodi Downloads','TV Shows').exists())

class WindowsPaths(unittest.TestCase):
 """A PC's downloads: C:\\..., another drive, a network folder (HOME PC, 2026-12-30: a downloaded film had no Remove)."""
 FILM=r'C:\Users\x\Videos\Kodi Downloads\Movies\Example Film.mkv'
 def test_film_and_episode_have_the_row(self):
  for path in (self.FILM,r'D:\Films\Movies\Example Film.mkv',r'\\server\films\Movies\Example Film.mkv','C:/Kodi/Movies/Example Film.mkv'):
   self.assertEqual(rm.target(path,'Example Film',{'mediatype':'movie','source':'local'}),{'kind':'movie','name':'Example Film','file':path})
   label,action=rm.menu_entry(path,'Example Film',{'mediatype':'movie','source':'local'})
   self.assertEqual(dict(urllib.parse.parse_qsl(action.split('?',1)[1][:-1]))['file'],path)      # it comes back whole
  self.assertEqual(rm.target(r'D:\Films\TV Shows\Example Show\S01E02.mkv','Episode 2',{'mediatype':'episode','source':'local'})['kind'],'tv')
  for other in ('smb://server/x.mkv','C:relative.mkv','https://example.org/x.mkv','x.mkv'):self.assertIsNone(rm.target(other,'X',{'mediatype':'movie','source':'local'}))
 @unittest.skipUnless(os.name=='nt','Windows compares names without capitals')
 def test_only_our_own_files_however_they_are_written(self):
  self.assertEqual(rm.local_files({'file':self.FILM.lower().replace('\\','/')},[self.FILM],drivelibrary.parse),[self.FILM])
  self.assertEqual(rm.local_files({'file':r'C:\Users\x\Videos\Kodi Downloads\Movies\..\other.mkv'},[self.FILM],drivelibrary.parse),[])
  shows=[r'D:\Films\TV Shows\Example Show\Example.Show.S01E01.mkv',r'D:\Films\TV Shows\Other\Other.S01E01.mkv']
  self.assertEqual(rm.local_files({'show':'Example Show'},shows,drivelibrary.parse),shows[:1])
 def test_the_chosen_folder_itself_stays(self):
  with tempfile.TemporaryDirectory() as tmp:
   for inner in ('Pack',''):
    root=Path(tmp,'my films');folder=root/inner;folder.mkdir(parents=True,exist_ok=True)
    film=folder/'A.mkv';film.write_bytes(b'x')
    self.assertEqual(rm.delete_files([str(film)],keep=[str(root).upper() if os.name=='nt' else str(root)]),1)
    self.assertTrue(root.exists());self.assertEqual(list(root.iterdir()),[])
 def test_the_card_of_a_downloaded_film_goes_too(self):
  other=self.FILM.upper() if os.name=='nt' else self.FILM
  data={'items':{'a':{'download_path':other,'playback_source':'local'},'b':{'download_path':self.FILM,'playback_source':'own'},'c':{'path':'other'}}}
  self.assertEqual(set(rm.forget_continue(data,'',{self.FILM})['items']),{'b','c'})      # b was streamed since: its card plays the stream
 def test_the_card_of_a_downloaded_episode_goes_too(self):
  import types
  import ios_continue
  kept={'text':''}
  player=types.SimpleNamespace(tmdb_type='tv',tmdb_id='1',season='1',episode='2',details=types.SimpleNamespace(infolabels={'title':'E','tvshowtitle':'S'},art={}))
  ios_continue.record(player,lambda name:kept['text'],lambda name,text:kept.update(text=text),choice='local',preserve_player=True,where=self.FILM)
  data=ios_continue.load(lambda name:kept['text']);self.assertEqual(len(data['items']),1)
  self.assertEqual(rm.forget_continue(data,'',{self.FILM})['items'],{})
 def test_a_file_in_use_is_said_and_its_card_stays(self):
  import types
  from unittest import mock
  asked,told,ran,stamps=[],[],[],[]
  card=types.SimpleNamespace(yesno=lambda *a,**k:asked.append(a) or True,ok=lambda *a:told.append(a))
  with tempfile.TemporaryDirectory() as tmp:
   film=Path(tmp,'Movies','A.mkv');film.parent.mkdir();film.write_bytes(b'x');kept={'items':{'a':{'download_path':str(film),'playback_source':'local'}}}
   class Door:
    def __enter__(self):return kept
    def __exit__(self,*_):return False
   note=types.SimpleNamespace(notification=lambda *a:told.append(a[:2]))
   mods={'xbmc':types.SimpleNamespace(log=lambda *a:None,LOGWARNING=2,executebuiltin=ran.append),'xbmcgui':types.SimpleNamespace(Dialog=lambda:note,NOTIFICATION_INFO='i',Window=lambda n:types.SimpleNamespace(setProperty=lambda k,v:stamps.append((n,k)))),
         'xbmcvfs':types.SimpleNamespace(translatePath=lambda p:tmp),'card_dialog':types.SimpleNamespace(get=lambda:card),'ios_library':types.SimpleNamespace(STATE='x',boot_path=lambda _:None),
         'ios_downloaded':types.SimpleNamespace(completed_files=lambda kind:[str(film)],kept_folders=lambda kind:[tmp]),'ios_continue':types.SimpleNamespace(STAMP='Stamp',changing=lambda *a:Door(),files=lambda _:())}
   with mock.patch.dict(sys.modules,mods):
    with mock.patch.object(rm.os,'remove',side_effect=PermissionError(13,'in use')):rm.run({'kind':'movie','name':'A','file':str(film)})
    self.assertEqual((len(asked),told[-1][0],set(kept['items'])),(1,'Could not remove everything',{'a'}));self.assertEqual(stamps,[])
    rm.run({'kind':'movie','name':'A','file':str(film)})
   self.assertEqual((told[-1][0],kept['items'],film.exists()),('Removed',{},False))
   self.assertEqual(stamps,[(10000,'Stamp')])      # Home's Continue Watching row loads again

class Records(unittest.TestCase):
 def test_listing_and_continue_watching_forget_the_removed_copy(self):
  cache={'tv:':{'time':1,'entries':[{'id':'F1'},{'id':'F2'}],'driveid':'D'},'tv:F1':{'time':1,'entries':[{'id':'E'}]}}
  out=rm.forget_listing(cache,'F1')
  self.assertEqual(out['tv:']['entries'],[{'id':'F2'}]);self.assertNotIn('tv:F1',out)
  data={'items':{'a':{'path':drivelibrary.play_url('D','FILE9')},'b':{'path':'/p/x.mkv'},'c':{'path':'other'},'d':{'download_path':drivelibrary.play_url('D','FILE9'),'playback_source':'local'}}}
  self.assertEqual(set(rm.forget_continue(data,'FILE9',{'/p/x.mkv'})['items']),{'c'})

if __name__=='__main__':unittest.main()
