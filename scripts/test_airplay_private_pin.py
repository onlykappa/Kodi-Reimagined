"""The AirPlay framework from r85 on is kept only in the private builds repository (the components repository is public): the iPhone build takes it from its own
repository's release and checks the pinned digest; older pins still come from the public components. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import fetch_elementum_inputs as inputs
PIN={'tag':'kodi-airplay-r85','asset':'KodiAirPlay.framework.zip'}
SHA=hashlib.sha256(b'private').hexdigest()

class PrivatePin(unittest.TestCase):
 def take(self,own,public):
  asked=[]
  def get(url):asked.append(url);return public
  data=inputs.verified(inputs.airplay_get(PIN,get,own),inputs.COMPONENTS+'x',SHA,'AirPlay framework')
  return data,asked
 def test_the_own_release_comes_first_and_the_public_one_is_not_asked(self):
  seen=[]
  data,asked=self.take(lambda tag,asset:seen.append((tag,asset)) or b'private',b'public')
  self.assertEqual((data,asked,seen),(b'private',[],[('kodi-airplay-r85','KodiAirPlay.framework.zip')]))
 def test_without_one_the_public_components_are_asked_and_still_checked(self):
  self.assertEqual(self.take(lambda *a:None,b'private')[1],[inputs.COMPONENTS+'x'])
  with self.assertRaises(AssertionError):self.take(lambda *a:None,b'public')
 def test_a_different_file_in_the_own_release_is_refused(self):
  with self.assertRaises(AssertionError):self.take(lambda *a:b'other',b'private')
 def test_the_build_step_may_read_its_own_releases(self):
  text=(ROOT/'.github/workflows/import-review.yml').read_text(encoding='utf-8')
  step=text[text.index('Acquire pinned Python modules'):text.index('Acquire the five pinned subtitle fonts')]
  self.assertIn('GH_TOKEN: ${{ github.token }}',step)

if __name__=='__main__':unittest.main()
