"""A downloaded (library) show's season page keeps the season row (owner, build 615: "when I scroll up I can't select a different
season without backing out"). The row was only drawn for TMDb Helper shows (their folder path); a library show's episodes now carry
KodiIOS.SeasonsPath and the page draws a second season list (id 47) from it. Checked in the desktop Kodi rig with a fake show."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re,sys,unittest
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LIB=ROOT/'migration/bundled-bootstrap/resources/lib'
sys.dont_write_bytecode=True
sys.path.insert(0,str(LIB))
import portrait as p

class SeasonRow(unittest.TestCase):
 def test_library_season_menu_reads_the_episodes_season_path(self):
  # Option A (2026-11-28): the season pills (lists 47, 48, 49) are gone; the "Season ⌄" link opens season_menu with the folder the episodes carry
  xml=p.video_nav(False) if p.video_nav.__code__.co_argcount else p.video_nav()
  self.assertIn('season_menu,mode=library)',xml)
  self.assertIn('!String.IsEmpty(Container(52).ListItem.Property(KodiIOS.SeasonsPath))',xml)
  ids=re.findall(r'<control type="[a-z]+" id="(\d+)"',xml)
  self.assertEqual(len(ids),len(set(ids)))   # no id used twice
  for gone in ('47','48','49'):self.assertNotIn('id="%s"'%gone,xml)
 def test_the_library_plugin_puts_the_season_list_on_every_episode(self):
  src=(ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_library.py').read_text()
  self.assertIn("'KodiIOS.SeasonsPath':seasons",src)
  self.assertIn("seasons=page_url({k:v for k,v in params.items() if k in ('type','folder','show','year','local','loose','merge')})",src)   # the show's route, without the season

 def test_there_is_no_pinned_season_row_any_more(self):
  # ISSUE-493 pinned a row of pills under Back; the owner removed it (2026-11-28) for the season link beside the Episodes heading
  src=(ROOT/'migration/bundled-bootstrap/resources/lib/portrait.py').read_text()
  self.assertNotIn('pinned_visible',src);self.assertNotIn('def season_pin',src);self.assertNotIn('pinned_chip',src)

if __name__=='__main__':unittest.main()
