import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import install_fetch as fetch
import zip_install

PART = 'repository.vstream'


def zip_of(ident):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as z:
        z.writestr('%s/addon.xml' % ident, '<addon id="%s" name="x" version="1.0"/>' % ident)
    return data.getvalue()


class Fetch(unittest.TestCase):
    def test_only_a_github_repository_can_be_searched(self):
        self.assertEqual(fetch.github_repository('https://github.com/Kodi-vStream/venom-xbmc-addons'), ('Kodi-vStream', 'venom-xbmc-addons'))
        for address in ('http://github.com/a/b', 'https://github.com/a', 'https://example.org/a/b', 'https://github.com.evil.org/a/b', 'https://github.com/../b'):
            self.assertIsNone(fetch.github_repository(address), address)

    def test_the_newest_zip_of_exactly_that_part(self):
        paths = ['repo/repository.vstream/repository.vstream-0.0.5.zip', 'repo/repository.vstream/repository.vstream-0.0.10.zip',
                 'repo/other/my.repository.vstream-9.zip', 'repo/repository.vstream.old-9.zip', 'readme.md']
        self.assertEqual(fetch.newest_zip(paths, PART), 'repo/repository.vstream/repository.vstream-0.0.10.zip')
        self.assertIsNone(fetch.newest_zip(paths, 'script.missing'))

    def test_locate_reads_the_named_repository_only(self):
        asked = []

        def read(url):
            asked.append(url)
            return json.dumps({'tree': [{'path': 'repo/%s-0.0.6.zip' % PART}]}).encode()

        self.assertEqual(fetch.locate('https://github.com/Kodi-vStream/venom-xbmc-addons', PART, read),
                         'https://raw.githubusercontent.com/Kodi-vStream/venom-xbmc-addons/HEAD/repo/repository.vstream-0.0.6.zip')
        self.assertEqual(len(asked), 1)
        self.assertIsNone(fetch.locate('https://example.org/a/b', PART, read))
        self.assertEqual(len(asked), 1)

    def test_the_zip_must_be_the_part(self):
        with tempfile.TemporaryDirectory() as folder:
            path = fetch.download('https://x/a.zip', PART, folder, zip_install.inspect, lambda url: zip_of(PART))
            self.assertTrue(path and os.path.isfile(path))
        with tempfile.TemporaryDirectory() as folder:
            for data in (zip_of('repository.other'), b'not a zip'):
                self.assertIsNone(fetch.download('https://x/a.zip', PART, folder, zip_install.inspect, lambda url: data))
                self.assertEqual(os.listdir(folder), [])

    def test_plain_http_is_refused(self):
        with self.assertRaises(ValueError):
            fetch.read_https('http://github.com/a/b')


if __name__ == '__main__':
    unittest.main()
