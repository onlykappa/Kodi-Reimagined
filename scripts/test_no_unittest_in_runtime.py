"""Kodi for Windows ships a Python without unittest: no add-on runtime file may import it unguarded (beta 5 live: provider_worker died with ModuleNotFoundError)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import pathlib,re,unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
RUNTIME=[ROOT/'migration/bundled-bootstrap',ROOT/'migration/windows']


class NoUnittestAtRuntime(unittest.TestCase):
    def test_every_unittest_import_in_add_on_code_is_guarded(self):
        bad=[]
        for base in RUNTIME:
            for path in base.rglob('*.py'):
                lines=path.read_text(encoding='utf-8').splitlines()
                for number,line in enumerate(lines):
                    if re.match(r'\s*(from|import)\s+unittest\b',line) and 'try:' not in lines[number-1]:
                        bad.append('%s:%d'%(path.relative_to(ROOT),number+1))
        self.assertEqual(bad,[])

    def test_the_worker_still_patches_when_unittest_is_missing(self):
        import importlib,sys,types,builtins
        sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'))
        real=builtins.__import__
        def blocked(name,*a,**k):
            if name.split('.')[0]=='unittest':raise ImportError(name)
            return real(name,*a,**k)
        for stub in ('xbmc','xbmcaddon','xbmcgui','xbmcvfs'):
            sys.modules.setdefault(stub,types.ModuleType(stub))
        sys.modules.pop('provider_fallback_worker',None)
        builtins.__import__=blocked
        try:worker=importlib.import_module('provider_fallback_worker')
        finally:builtins.__import__=real
        box=types.SimpleNamespace(a=1)
        with worker.patch.object(box,'a',2):self.assertEqual(box.a,2)
        self.assertEqual(box.a,1)
        out=sys.stdout
        with worker.patch('sys.stdout',object()):self.assertIsNot(sys.stdout,out)
        self.assertIs(sys.stdout,out)


if __name__=='__main__':unittest.main()
