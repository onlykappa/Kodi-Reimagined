import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'migration/bundled-bootstrap/resources/lib'))
import quiet
class Quiet(unittest.TestCase):
 def setUp(self):quiet._SEEN.clear()
 def test_one_line_per_place_and_error_type(self):
  out=[]
  self.assertTrue(quiet.note('a',ValueError('x'),out.append));self.assertFalse(quiet.note('a',ValueError('y'),out.append))
  self.assertTrue(quiet.note('a',KeyError('k'),out.append));self.assertTrue(quiet.note('b',ValueError('x'),out.append))
  self.assertEqual(len(out),3);self.assertTrue(out[0].startswith('Kodi iOS quiet failure: a: ValueError x'))
 def test_never_raises(self):
  def bad(line):raise RuntimeError('log broke')
  self.assertFalse(quiet.note('c',ValueError('x'),bad))
 def test_bounded(self):
  for i in range(quiet.LIMIT+50):quiet.note('p%d'%i,ValueError(),lambda t:None)
  self.assertEqual(len(quiet._SEEN),quiet.LIMIT)
if __name__=='__main__':unittest.main()
