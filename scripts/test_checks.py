import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,shutil,tempfile,unittest,urllib.parse
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('checks',PROJECT/'scripts/check_project.py')
checks=importlib.util.module_from_spec(spec);spec.loader.exec_module(checks)

class Checks(unittest.TestCase):
    """One copy of the project for all: each test changes one file and puts it back (put, or addCleanup)."""
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='kodi-ios-checks-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)/'project'
        shutil.copytree(PROJECT,cls.root,ignore=shutil.ignore_patterns('.git','shared-flat-*'))
        checks.ROOT=cls.root
    def put(self,name,text):
        p=self.root/name;old=p.read_bytes() if p.exists() else None
        self.addCleanup(lambda:p.write_bytes(old) if old is not None else p.unlink(missing_ok=True))
        if text is None:p.unlink();return
        p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
    def test_clean_baseline(self):
        found=checks.check()
        self.assertEqual((found['issues'],found['passed']),([],True))
    def test_the_quick_look_lets_nothing_through(self):
        """NEEDS only skips a pattern that cannot match: each one finds its own sample, and all agree with the pattern alone."""
        made={'private-key':'-----BEGIN '+'PRIVATE KEY-----','github-token':'ghp_'+'a1'*18,'google-api-key':'AIza'+'A'*35,'google-access-token':'ya29.'+'b'*24,'google-refresh-token':' 1/'+'/'+'c'*24,
              'aws-access-key':'AKIA'+'A1'*8,'slack-token':'xoxb-'+'d'*24,'jwt':'.'.join(('eyJ'+'e'*9,'eyJ'+'f'*9,'g'*9)),'credential-url':'HTTPS'+':/'+'/name:word'+chr(64)+'host.invalid','assigned-secret':'Api_Key = "'+'h'*16+'"'}
        self.assertEqual(set(made),set(checks.PATTERNS))
        for name,text in made.items():
            for full in (text,'x\n'+text+'\ny'):
                self.assertIn(name,checks.secrets_in(full),name)
                self.assertEqual(checks.secrets_in(full),[n for n,rx in checks.PATTERNS.items() if rx.search(full)])
    def test_only_the_named_logos_and_boards_are_let_in(self):
        logo=checks.LOGOS+'brand_other.png';board='docs/design/windows/windows-sports-home-round-3b.html'
        self.put(logo,'not a named logo');self.put('docs/design/windows/other.html','<html></html>');self.put(board,'x'*(checks.SPORTS_BOARDS[board]+1))
        found={(x['path'],x['rule']) for x in checks.check()['issues']}
        self.assertEqual(found,{(logo,'unexpected-file-type'),(logo,'private-or-runtime-file'),('docs/design/windows/other.html','unexpected-file-type'),(board,'oversized-file')})
    def test_only_the_named_licences_and_the_one_test_film_are_let_in(self):
        beside='migration/windows/licences/LICENSES/Other';film=checks.TEST_FILM[0]
        self.put(beside,'text');self.put(film,'another film');self.put('scripts/simulator/other.m','text')
        found={(x['path'],x['rule']) for x in checks.check()['issues']}
        self.assertEqual(found,{(beside,'unexpected-file-type'),('scripts/simulator/other.m','unexpected-file-type'),(film,'unexpected-file-type'),(film,'private-or-runtime-file')})
    def test_every_planted_fault_is_found_where_it_is(self):
        """One look at the whole project for all of them: each lies in a file of its own, so none can stand in for another."""
        address='https'+chr(58)+chr(47)*2+'example'+chr(58)+'examplepass'+chr(64)+'host.invalid'
        source=Path(self.temp.name)/'userdata';source.mkdir()
        value='sample-private-'+'value-for-check'
        (source/'settings.xml').write_text('<settings><setting id="refresh_token">'+value+'</setting></settings>')
        playlist='snapshot/userdata/playlists/video/offline_movies_action.xsp'
        planted=(('docs/probe-key.md','AIza'+'A'*35,'google-api-key'),('docs/probe-address.md',urllib.parse.quote(address,safe=''),'credential-url'),
                 ('docs/probe-twice.md',urllib.parse.quote(urllib.parse.quote(address,safe=''),safe=''),'credential-url'),
                 ('snapshot/userdata/guisettings.xml','<settings/>','snapshot-hash-mismatch'),(playlist,None,'missing-referenced-playlist'),
                 ('docs/probe.zip','test archive placeholder','private-or-runtime-file'),('docs/probe.ipa','test unsigned artifact placeholder','private-or-runtime-file'),
                 ('snapshot/userdata/probe.xml','<path>/home/example/private</path>','device-specific-absolute-path'),('docs/probe-value.md',value,'matches-private-source-value'),
                 ('.github/workflows/unapproved.yml','name: unapproved\n','unexpected-top-level-file'))
        for name,text,_ in planted:self.put(name,text)
        found={(x['path'],x['rule']) for x in checks.check(source)['issues']}
        for name,_,rule in planted:
            with self.subTest(name):self.assertIn((name,rule),found)
        self.assertEqual({path for path,_ in found}-{name for name,_,_ in planted},{'reports/snapshot-manifest.json'})      # one file too many in the snapshot, and nothing else in the project
    def test_symlink_directory(self):
        link=self.root/'snapshot/userdata/linked'
        try:link.symlink_to(self.root/'docs',target_is_directory=True)
        except OSError as error:
            if getattr(error,'winerror',0)==1314:self.skipTest('this Windows user may not make links')
            raise
        self.addCleanup(link.unlink)
        self.assertIn('symlink-not-publishable',{x['rule'] for x in checks.check()['issues']})

unittest.main(verbosity=1)
