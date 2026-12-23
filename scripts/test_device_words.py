"""The device a message names (owner, beta 12: 'Already downloaded ... on this iPhone' on Windows)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import device_words
import elementum_download as dl


class Words(unittest.TestCase):
    def test_a_message_names_this_pc_on_windows_and_the_phone_elsewhere(self):
        real = os.name
        try:
            for name, pc in (('nt', 'this PC'), ('posix', None)):
                os.name = name
                self.assertEqual(device_words.this_device(), pc or 'this iPhone')
                self.assertEqual(device_words.this_device('phone'), pc or 'this phone')
                self.assertEqual(dl.where({'source': 'local'}), 'on ' + (pc or 'this iPhone'))
                self.assertEqual(dl.where({'source': 'drive'}), 'on Google Drive')
        finally:
            os.name = real


if __name__ == '__main__':
    unittest.main()
