import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import host_limits  # noqa: E402
import struct,tempfile,unittest,zipfile,stat,os
from pathlib import Path
from build_unsigned_ipa import unsign,zip_tree,validate_staging,build_object,BUILD_OBJECTS
from inspect_ios_foundation import macho
from test_ios_foundation import image
class UnsignedTests(unittest.TestCase):
 def test_only_the_known_python_build_object_is_omitted(self):
  obj=bytearray(image());struct.pack_into('<I',obj,12,1)
  self.assertTrue(build_object(bytes(obj),next(iter(BUILD_OBJECTS))))
  with self.assertRaisesRegex(AssertionError,'Unsupported runtime Mach-O type'):
   build_object(bytes(obj),'Frameworks/unexpected.o')
  with self.assertRaisesRegex(AssertionError,'Unexpected native type'):
   build_object(image(),next(iter(BUILD_OBJECTS)))
 def test_signer_unsupported_objects_are_rejected(self):
  obj=bytearray(image());struct.pack_into('<I',obj,12,1)
  with self.assertRaisesRegex(AssertionError,'Unsupported runtime Mach-O type'):unsign(bytes(obj))
 def test_runtime_bundle_and_dylib_are_preserved(self):
  for kind in (2,6,8):
   data=bytearray(image());struct.pack_into('<I',data,12,kind)
   self.assertFalse(build_object(bytes(data),'Frameworks/runtime'))
   self.assertEqual(unsign(bytes(data)),(bytes(data),0))
 def test_signature_removed_payload_preserved(self):
  cmd=struct.pack('<4I',0x1d,16,56,4)
  original=image(cmd,1)+b'PAYLOAD!SIGN'
  result,count=unsign(original)
  self.assertEqual(count,1);self.assertFalse(macho(result)['code_signature_commands'])
  self.assertEqual(result[48:56],b'PAYLOAD!');self.assertEqual(result[56:],b'\0'*4)
  self.assertEqual(len(result),len(original))
 def test_source_descendant_output_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   app=Path(d)/'Kodi.app';app.mkdir()
   with self.assertRaises(AssertionError):validate_staging(app,app/'new-output')
 def test_existing_output_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   app=Path(d)/'Kodi.app';app.mkdir();out=Path(d)/'out';out.mkdir()
   with self.assertRaises(AssertionError):validate_staging(app,out)
 def test_unsigned_unchanged(self):self.assertEqual(unsign(image()),(image(),0))
 def test_overlapping_signature_rejected(self):
  with self.assertRaises(AssertionError):unsign(image(struct.pack('<4I',0x1d,16,32,4),1))
 @unittest.skipIf(host_limits.PC,host_limits.MODE_REASON)
 def test_reproducible_zip_and_executable_mode(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)/'root';root.mkdir();p=root/'Kodi';p.write_bytes(image());p.chmod(0o755)
   a=Path(d)/'a.zip';b=Path(d)/'b.zip';self.assertEqual(zip_tree(root,a),zip_tree(root,b))
   with zipfile.ZipFile(a) as z:self.assertEqual((z.getinfo('Kodi').external_attr>>16)&0o777,0o755)
 @unittest.skipIf(host_limits.NO_SYMLINKS,host_limits.LINKS_REASON)
 def test_symlink_preserved(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)/'root';root.mkdir();(root/'alias').symlink_to('target');out=Path(d)/'a.zip';zip_tree(root,out)
   with zipfile.ZipFile(out) as z:
    self.assertTrue(stat.S_ISLNK(z.getinfo('alias').external_attr>>16));self.assertEqual(z.read('alias'),b'target')
if __name__=='__main__':unittest.main()
