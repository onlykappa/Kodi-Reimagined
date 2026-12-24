import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import install_reason as why

LINE = '2026-12-24 08:22:17.062 T:7244    error <general>: CAddonInstallJob[plugin.video.vstream]: '


def got(words):
    found = why.parse(LINE + words)
    return found and (found['reason'], found['part'], found['version'])


class Parse(unittest.TestCase):
    def test_a_missing_part(self):
        self.assertEqual(got('The dependency on repository.vstream version 0.0.0 could not be satisfied.'), (why.PART, 'repository.vstream', '0.0.0'))
        self.assertEqual(got('failed to find dependency script.module.qrcode'), (why.PART, 'script.module.qrcode', ''))
        self.assertEqual(got('failed to install dependency script.module.requests'), (why.PART, 'script.module.requests', ''))
        self.assertEqual(got("found dependency [script.module.six/1.0] doesn't meet minimum version [2.0]"), (why.PART, 'script.module.six', '2.0'))

    def test_the_add_on_is_named(self):
        self.assertEqual(why.parse(LINE + 'failed to find dependency a.b')['addon'], 'plugin.video.vstream')

    def test_made_for_another_kodi(self):
        self.assertEqual(got('The dependency on xbmc.python version 2.1.0 could not be satisfied.')[0], why.OTHER_KODI)

    def test_the_other_reasons(self):
        self.assertEqual(got('failed to download C:\\x\\a.zip')[0], why.DOWNLOAD)
        self.assertEqual(got('Hash mismatch after download. Expected a, was b')[0], why.DOWNLOAD)
        self.assertEqual(got('invalid package C:\\x\\a.zip')[0], why.DAMAGED)
        self.assertEqual(got('failed to open database')[0], why.OTHER)
        self.assertEqual(why.parse("error <general>: CAddonInstaller: installing addon failed 'x' - itemsize: 2, first item is folder: false")['reason'], why.DAMAGED)

    def test_ordinary_lines_are_not_failures(self):
        self.assertIsNone(got('requires a.b version 1 which is not available'))
        self.assertIsNone(why.parse('info <general>: CAddonMgr: plugin.video.vstream v4.3.4 installed'))


class Site(unittest.TestCase):
    def xml(self, tag, address):
        return '<addon><extension point="xbmc.addon.metadata"><%s>%s</%s></extension></addon>' % (tag, address, tag)

    def test_the_owner_on_a_shared_site(self):
        self.assertEqual(why.proven_site(self.xml('source', 'https://github.com/Kodi-vStream/venom-xbmc-addons'))[1], 'github.com/Kodi-vStream')

    def test_an_own_site(self):
        self.assertEqual(why.proven_site(self.xml('website', 'https://www.example.org/kodi'))[1], 'example.org')

    def test_refused(self):
        for address in ('http://github.com/a/b', 'https://github.com/', 'https://user@example.org/', 'https://example.org:8080/', 'https://localhost/', 'ftp://example.org/', 'example.org', ''):
            self.assertIsNone(why.proven_site(self.xml('source', address)), address)
        self.assertIsNone(why.proven_site('<addon>'))


if __name__ == '__main__':
    unittest.main()
