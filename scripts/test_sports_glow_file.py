import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os,struct,sys,tempfile,types,unittest,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import sports_glow_file as g


def pixels(data):
    assert data[:8]==b'\x89PNG\r\n\x1a\n'
    w,h=struct.unpack('>II',data[16:24]);i=33;raw=b''
    while i<len(data):
        n=struct.unpack('>I',data[i:i+4])[0];tag=data[i+4:i+8]
        if tag==b'IDAT':raw+=data[i+8:i+8+n]
        i+=12+n
    raw=zlib.decompress(raw);stride=w*4+1
    return w,h,[[tuple(raw[y*stride+1+x*4:y*stride+5+x*4]) for x in range(w)] for y in range(h)]


class GlowFile(unittest.TestCase):
    def test_every_pixel_is_the_teams_colour_and_only_alpha_fades(self):
        w,h,rows=pixels(g.make_png('B8112233',64))
        self.assertTrue(all(px[:3]==(0x11,0x22,0x33) for row in rows for px in row))   # nothing white can draw
        self.assertGreater(rows[h//2][w//2][3],150);self.assertEqual(rows[0][0][3],0);self.assertLessEqual(max(px[3] for row in rows for px in row),0xB8+1)

    def test_path_is_written_once_and_a_bad_colour_gives_no_file(self):
        with tempfile.TemporaryDirectory() as folder:
            first=g.path_for('FF0A1B2C',folder);self.assertTrue(first.endswith('iosglow-FF0A1B2C.png'))
            self.assertEqual(g.path_for('ff0a1b2c',folder),first)
            for bad in ('','zz','445F6B7',None,'GG112233'):self.assertEqual(g.path_for(bad,folder),'')
            self.assertEqual(g.glow_props({'away.tint':'B8112233','home.tint':''},folder)['home.glow'],'')

    def test_a_stub_that_returns_the_address_never_makes_a_folder_in_the_working_directory(self):
        stub=types.ModuleType('xbmcvfs');stub.translatePath=lambda path:path
        saved=sys.modules.get('xbmcvfs');sys.modules['xbmcvfs']=stub
        try:self.assertTrue(os.path.isabs(g.temp_dir()))      # it made a folder named "special:" here and broke check_project
        finally:
            if saved is None:sys.modules.pop('xbmcvfs',None)
            else:sys.modules['xbmcvfs']=saved

if __name__=='__main__':unittest.main()
