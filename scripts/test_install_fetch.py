import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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

        self.assertEqual(fetch.locate('https://github.com/Kodi-vStream/venom-xbmc-addons', PART, read=read),
                         'https://raw.githubusercontent.com/Kodi-vStream/venom-xbmc-addons/HEAD/repo/repository.vstream-0.0.6.zip')
        self.assertEqual(len(asked), 1)
        self.assertIsNone(fetch.locate('https://example.org/a/b', PART, read=read))
        self.assertEqual(len(asked), 1)

    def test_the_zip_must_be_the_part(self):
        with tempfile.TemporaryDirectory() as folder:
            path = fetch.download('https://x/a.zip', PART, folder, zip_install.inspect, read=lambda url: zip_of(PART))
            self.assertTrue(path and os.path.isfile(path))
        with tempfile.TemporaryDirectory() as folder:
            for data in (zip_of('repository.other'), b'not a zip'):
                self.assertIsNone(fetch.download('https://x/a.zip', PART, folder, zip_install.inspect, read=lambda url: data))
                self.assertEqual(os.listdir(folder), [])

    def test_plain_http_is_refused(self):
        with self.assertRaises(ValueError):
            fetch.read_https('http://github.com/a/b')


REPO = 'https://github.com/a/b'


def answer(value):
    return lambda url: value if isinstance(value, bytes) else json.dumps(value).encode()


def refuse(error):
    def read(url):
        raise error
    return read


class Limits(unittest.TestCase):
    def test_the_asked_version(self):
        tree = {'tree': [{'path': '%s-0.0.5.zip' % PART}]}
        self.assertIsNone(fetch.locate(REPO, PART, '0.0.6', answer(tree)))
        self.assertTrue(fetch.locate(REPO, PART, '0.0.5', answer(tree)))
        with tempfile.TemporaryDirectory() as folder:      # zip_of says version 1.0
            self.assertIsNone(fetch.download('u', PART, folder, zip_install.inspect, '2.0', lambda url: zip_of(PART)))
            self.assertTrue(fetch.download('u', PART, folder, zip_install.inspect, '1.0', lambda url: zip_of(PART)))

    def test_anything_unclear_is_not_found(self):
        from urllib.error import HTTPError, URLError
        for read in (answer({'truncated': True, 'tree': [{'path': '%s-1.zip' % PART}]}), answer(b'<html>'), answer({'message': 'x'}), answer([1]),
                     refuse(HTTPError('u', 403, 'rate', {}, None)), refuse(HTTPError('u', 404, 'no', {}, None))):
            self.assertIsNone(fetch.locate(REPO, PART, read=read))
        with self.assertRaises(OSError):
            fetch.locate(REPO, PART, read=refuse(URLError('no network')))

    def test_only_github_hosts(self):
        for url in ('https://example.org/a', 'https://github.com/a/b', 'http://api.github.com/x'):
            with self.assertRaises(ValueError):
                fetch.read_https(url)


class Whole(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addons = os.path.join(self.tmp.name, 'addons')
        os.makedirs(os.path.join(self.addons, PART))
        Path(self.addons, PART, 'old.txt').write_text('old')
        self.zip = os.path.join(self.tmp.name, 'a.zip')
        Path(self.zip).write_bytes(zip_of(PART))

    def test_the_new_one_takes_its_place(self):
        fetch.unpack_whole(self.zip, PART, self.addons, zip_install.unpack)
        self.assertEqual(os.listdir(os.path.join(self.addons, PART)), ['addon.xml'])
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ['a.zip', 'addons'])

    def test_a_failure_keeps_the_installed_one_and_leaves_nothing(self):
        def half(path, folder, dest):
            os.makedirs(os.path.join(dest, folder))
            raise OSError('disk full')
        with self.assertRaises(OSError):
            fetch.unpack_whole(self.zip, PART, self.addons, half)
        self.assertEqual(os.listdir(os.path.join(self.addons, PART)), ['old.txt'])
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ['a.zip', 'addons'])

    def test_the_last_copy_is_never_deleted(self):
        real = os.rename
        target = os.path.join(self.addons, PART)

        def rename(a, b):
            if os.path.normpath(b) == os.path.normpath(target):      # neither the new one nor the old one can be moved in
                raise OSError('held by another program')
            real(a, b)

        fetch.os.rename = rename
        self.addCleanup(setattr, fetch.os, 'rename', real)
        with self.assertRaises(fetch.OldKept) as raised:
            fetch.unpack_whole(self.zip, PART, self.addons, zip_install.unpack, wait=lambda s: None)
        self.assertEqual(os.listdir(raised.exception.kept), ['old.txt'])

    def test_a_zip_that_grows_huge_is_refused(self):
        limit, fetch.UNPACKED = fetch.UNPACKED, 10
        self.addCleanup(setattr, fetch, 'UNPACKED', limit)
        self.assertFalse(fetch.reasonable(self.zip))
        with self.assertRaises(ValueError):
            fetch.unpack_whole(self.zip, PART, self.addons, zip_install.unpack)


if __name__ == '__main__':
    unittest.main()
