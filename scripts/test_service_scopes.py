"""Regression: build 1.1 beta 3 put a `housekeeping.add(...)` line in drive_uploads, where `housekeeping` is not defined (it belongs to run()).
Every Windows start logged "Windows worker transfers failed: NameError" and the rest of drive_uploads never ran. Names the two functions share must be defined in each."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast, builtins, pathlib, unittest

SERVICE = pathlib.Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/service.py'


def stored_in(fn):
    names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    names |= {a.arg for n in ast.walk(fn) if isinstance(n, ast.arguments) for a in n.args + n.kwonlyargs}
    names |= {n.name for n in ast.walk(fn) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for n in ast.walk(fn):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names |= {(x.asname or x.name).split('.')[0] for x in n.names}
    return names


class Scopes(unittest.TestCase):
    def test_run_only_names_are_not_used_in_the_worker_functions(self):
        tree = ast.parse(SERVICE.read_text(encoding='utf-8'))
        funcs = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
        module = set(funcs)
        for s in tree.body:         # module level only, not inside the functions
            if isinstance(s, (ast.Import, ast.ImportFrom)):
                module |= {(x.asname or x.name).split('.')[0] for x in s.names}
            elif isinstance(s, (ast.Assign, ast.AnnAssign)):
                module |= {n.id for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        run_only = (stored_in(funcs['run']) - stored_in(funcs['drive_uploads'])) - module
        for name in ('housekeeping',):
            self.assertIn(name, run_only)       # the premise: only run() defines it
            for n in ast.walk(funcs['drive_uploads']):
                if isinstance(n, ast.Name) and n.id == name:
                    self.fail('%s is used in drive_uploads at line %d but defined only in run()' % (name, n.lineno))


if __name__ == '__main__':
    unittest.main()
