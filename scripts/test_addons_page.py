"""The phone's Add-ons page: its counts and Search repositories (addons_page.py; board v1.2/mobile-look screens 2 and 3)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,unittest
from pathlib import Path
from unittest import mock
import shared_files
ROOT=Path(__file__).resolve().parents[1]
for part in ('migration/bundled-bootstrap/resources/lib','migration/bundled-bootstrap'):sys.path.insert(0,str(shared_files.path(part)))
import addons_page as page

class Home(dict):
 def getProperty(self,key):return self.get(key,'')
 def setProperty(self,key,value):self[key]=value

class Kodi:
 """xbmc, xbmcgui and xbmcvfs in one. `looks`: per second, what the page shows ('root', 'list' or 'gone')."""
 def __init__(self,looks=(),names=('Kodi Add-on repository',),updates='0',lists=None):
  self.looks=list(looks);self.at=0;self.names=names;self.updates='9';self.home=Home();self.home[page.addon_outdated.WAITING]='' if updates=='0' else updates;self.counts=0;self.did=[]
  self.lists=lists if lists is not None else {'addons://user/all/':([],['a.one','b.two','c.three']),'addons://running/':([],['a.one'])}
 def Window(self,_):return self.home
 def Monitor(self):return self
 def waitForAbort(self,_):self.at+=1;return self.at>=len(self.looks)
 def look(self):return self.looks[min(self.at,len(self.looks)-1)] if self.looks else 'list'
 def getCondVisibility(self,ask):return self.look()!='gone' if ask==page.OPEN else self.look()=='root' if ask==page.ROOT else False
 def getInfoLabel(self,_):return self.updates
 def listdir(self,folder):
  if folder=='addons://user/all/':self.counts+=1
  return self.lists[folder]
 def executeJSONRPC(self,_):return json.dumps({'result':{'addons':[{'addonid':'repo.%d'%n,'name':name} for n,name in enumerate(self.names)]}})
 def executebuiltin(self,what):self.did.append(what)
 def sleep(self,_):pass

class Counts(unittest.TestCase):
 def test_the_lines_of_the_board(self):
  self.assertEqual(page.lines(38,2,3,1),{'Installed':'38 installed','Updates':'2 add-ons can update','Running':'3 working in the background','Repos':'Browse add-ons \u00b7 1 repository'})
  self.assertEqual(page.lines(0,1,0,2),{'Installed':'0 installed','Updates':'1 add-on can update','Running':"Only the app's own parts",'Repos':'Browse add-ons \u00b7 2 repositories'})
 def test_a_count_kodi_does_not_give_is_left_out(self):
  self.assertEqual(page.lines(None,0,None,None),{'Installed':'','Updates':'','Running':'','Repos':'Browse add-ons'})
  kodi=Kodi(lists={});page.count(kodi,kodi,kodi);self.assertEqual(kodi.home['KodiIOS.Addons.Installed'],'')
 def test_the_numbers_are_the_length_of_kodis_own_lists(self):
  kodi=Kodi(updates='2');page.count(kodi,kodi,kodi)
  self.assertEqual([kodi.home[page.KEY+k] for k in ('Installed','Updates','Running','Repos')],['3 installed','2 add-ons can update','1 working in the background','Browse add-ons \u00b7 1 repository'])
 def test_it_counts_again_on_the_way_back_and_ends_with_the_page(self):
  kodi=Kodi(['gone','root','root','list','list','root','gone','root','root']);page.follow(kodi,kodi,kodi,'1')
  self.assertEqual((kodi.counts,kodi.at),(2,6))
 def test_an_open_front_page_is_counted_again_now_and_then(self):
  kodi=Kodi(['root']*40);page.follow(kodi,kodi,kodi,'1');self.assertEqual(kodi.counts,3)
 def test_a_newer_page_takes_over(self):
  kodi=Kodi(['root']*40);step=kodi.waitForAbort
  def wait(seconds):kodi.home['KodiIOS.Addons.Mark']='2';return step(seconds)
  kodi.waitForAbort=wait;page.follow(kodi,kodi,kodi,'1');self.assertEqual(kodi.at,1)

class SearchRepositories(unittest.TestCase):
 def ask(self,names,typed,pick=0,again=False):
  kodi=Kodi(names=names);box=mock.Mock();box.input.side_effect=list(typed);box.select.return_value=pick;box.yesno.return_value=again
  page.search(kodi,mock.Mock(Dialog=lambda:box));return kodi.did,box
 def test_one_match_opens_it(self):
  did,box=self.ask(('Kodi Add-on repository','Other'),['kodi add'])
  self.assertEqual(did,['Container.Update(addons://repo.0/)']);box.select.assert_not_called()
 def test_more_matches_are_offered(self):
  self.assertEqual(self.ask(('One repo','Two repo'),['repo'],pick=1)[0],['Container.Update(addons://repo.1/)'])
  self.assertEqual(self.ask(('One repo','Two repo'),['repo'],pick=-1)[0],[])
 def test_no_match_says_so_and_can_ask_again(self):
  did,box=self.ask(('One',),['zzz','one'],again=True)
  self.assertEqual(did,['Container.Update(addons://repo.0/)']);self.assertIn('zzz',box.yesno.call_args[0][1])
  self.assertEqual(self.ask(('One',),['zzz'])[0],[])
 def test_nothing_typed_does_nothing(self):self.assertEqual(self.ask(('One',),[''])[0],[])

if __name__=='__main__':unittest.main()
