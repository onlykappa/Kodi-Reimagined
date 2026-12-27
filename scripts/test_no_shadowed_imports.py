"""A function-level import of a name the module already imports makes that name a LOCAL of the whole function, so any other use of it that runs before the import fails with
UnboundLocalError. This took the whole background service down at start (owner log, build 874: service.py run() had `import diagnostics` inside an except branch, and
`diagnostics.configure(...)` ran when the branch had not): no queue, no AllDebrid-to-Drive worker, no Library status check. This test fails on that pattern anywhere in the bootstrap."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
BOOT = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap'


def module_names(tree):
    names = set()
    for node in tree.body:
        for m in (ast.walk(node) if isinstance(node, (ast.Try, ast.If)) else [node]):
            if isinstance(m, ast.Import):
                names |= {(a.asname or a.name).split('.')[0] for a in m.names}
            elif isinstance(m, ast.ImportFrom):
                names |= {a.asname or a.name for a in m.names}
    return names


def own_nodes(fn):
    """The nodes of one function's own scope (nested functions, lambdas and classes are their own scopes)."""
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(node))


def bound_by(imp):
    if isinstance(imp, ast.Import):
        return [(a.asname or a.name).split('.')[0] for a in imp.names]
    return [a.asname or a.name for a in imp.names]


def _rel(path):
    try:
        return path.relative_to(BOOT.parent.parent)
    except ValueError:
        return path.name


def problems(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    mod = module_names(tree)
    found = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        nodes = list(own_nodes(fn))
        parent = {}
        for n in nodes + [fn]:
            for c in ast.iter_child_nodes(n):
                parent[c] = n
        for imp in nodes:
            if not isinstance(imp, (ast.Import, ast.ImportFrom)):
                continue
            # the nearest enclosing branch (an except handler, an if, a loop, a with or a try body) inside this function
            branch, cur = None, parent.get(imp)
            while cur is not None and cur is not fn:
                if isinstance(cur, (ast.ExceptHandler, ast.If, ast.For, ast.While, ast.Try, ast.With)):
                    branch = cur
                    break
                cur = parent.get(cur)
            for name in bound_by(imp):
                if name not in mod:
                    continue
                uses = [u.lineno for u in nodes if isinstance(u, ast.Name) and u.id == name and isinstance(u.ctx, ast.Load) and u.lineno != imp.lineno]
                before = [u for u in uses if u < imp.lineno]
                outside = []
                if branch is not None:
                    lo, hi = branch.lineno, max(getattr(x, 'end_lineno', branch.lineno) for x in ast.walk(branch))
                    outside = [u for u in uses if not (lo <= u <= hi)]
                if before or outside:
                    found.append('%s:%d %s() imports %s locally but also uses it at line %d (outside the import or before it)' % (
                        _rel(path), imp.lineno, fn.name, name, min(before + outside)))
    return found


class Shadowing(unittest.TestCase):
    def test_no_function_imports_a_module_level_name_in_a_branch_and_uses_it_elsewhere(self):
        issues = []
        for path in sorted(BOOT.rglob('*.py')):
            try:
                issues += problems(path)
            except SyntaxError:
                continue
        self.assertEqual(issues, [], '\n'.join(issues))

    def test_the_pattern_that_killed_the_service_is_caught(self):
        import tempfile
        source = "import diagnostics\n\ndef run():\n    try:\n        pass\n    except Exception:\n        import diagnostics\n        diagnostics.x()\n    diagnostics.configure()\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sample.py'
            path.write_text(source)
            self.assertTrue(problems(path))


if __name__ == '__main__':
    unittest.main()
