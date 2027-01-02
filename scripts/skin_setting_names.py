"""Every skin setting (Skin.HasSetting, Skin.String and the commands that set them) that a finished package names, so that the app's start page can name them all first.

Why: Kodi makes an unknown setting the moment somebody asks for it, and starts its save timer then. It does so on the asking thread and without a lock. At a first start a
script asked for a new name while the app itself set another, both stopped the same timer, and Kodi closed (12 of 171 first starts, 2027-01-01). Startup.xml is read and
run on Kodi's main thread before any service starts: what is named there exists before a script can ask. A name that is already there keeps its value, and a new one is
off or empty, exactly as Kodi makes it itself.

    python scripts/skin_setting_names.py <package>/addons          prints what it finds, stops when a script's name cannot be read

Kodi is the same everywhere, so any package can use it; only the iPhone's does so far (build_customized_ipa.py)."""
import ast
import collections
import itertools
import json
from pathlib import Path
import re
import sys
import warnings
import xml.etree.ElementTree as ET

import shared_files
sys.path.append(str(shared_files.LIB))
import setting_names  # noqa: E402

SKIN = 'skin.arctic.fuse.3'
LIB = 'service.kodi.ios.bootstrap/resources/lib'
SEED = 'seed/addon_data/skin.arctic.fuse.3/settings.xml'
OTHER_SKINS = ('skin.estuary', 'skin.estouchy')
BOOLS = ('hassetting', 'togglesetting', 'setbool')
TEXTS = ('string', 'numeric', 'setstring', 'setnumeric', 'setimage', 'setlargeimage', 'setpath', 'setfile', 'setaddon')
CALL = re.compile(r'Skin\.(%s)\(\s*((?:\$[A-Z]+\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]|[^(),\[\]])+)' % '|'.join(BOOLS + TEXTS), re.I)
NAME = re.compile(r'[A-Za-z0-9_][\w.\- ]*$')
PARAM = re.compile(r'\$PARAM\[([^\[\]]+)\]')
ASKS = re.compile(rb'Skin\.(?:HasSetting|String|Numeric|Set|Toggle)')
HOLE = '\0'

# Names a script only knows while it runs: (file, what it asks for) -> the names, Calls of the function whose table they stand in, or why there are none to give. A new one that is in neither stops the build.
Calls = collections.namedtuple('Calls', 'function place')
WRITTEN = 'the page maker writes it into the pages, and those are read'
KEPT = 'a copy of a row or a big picture: the pages name the same ones'
HASHES = ('script-skinvariables-hash', 'script-skinvariables-generator-hash', 'script-skinviewtypes-hash', 'script-skinviewtypes-checksum')
SEEDED = 'the settings the app brings (seed), and those are read'
BY_HAND = {
    ('setting_names.py', 'HasSetting(*)'): 'this list itself', ('setting_names.py', 'String(*)'): 'this list itself',
    ('portrait.py', 'String(*)'): WRITTEN, ('portrait.py', 'HasSetting(*)'): WRITTEN, ('portrait.py', 'HasSetting(**)'): WRITTEN, ('portrait.py', 'String(**)'): WRITTEN,
    ('portrait.py', 'String(HomeSwitcher.*.Spotlight.Path)'): WRITTEN, ('settings_page.py', 'HasSetting(*)'): Calls('S', 2),
    ('navigation.py', 'String(HomeSwitcher.*.Toggle)'): WRITTEN, ('navigation.py', 'String(HomeSwitcher.*.Name)'): WRITTEN,
    ('ios_cache.py', 'String(HomeSwitcher.*.Spotlight.Path)'): KEPT, ('ios_cache.py', 'String(**)'): KEPT, ('ios_cache.py', 'HasSetting(**)'): KEPT,
    ('service.py', 'HasSetting(*)'): SEEDED, ('service.py', 'String(*)'): SEEDED,
    ('futils.py', 'String(*)'): HASHES, ('skinvariables.py', 'String(*)'): HASHES, ('template.py', 'String(*)'): HASHES,
    ('set_page.py', 'HasSetting(*)'): Calls('SK', 0), ('switch_pages.py', 'HasSetting(*)'): 'the switches of settings_page.py, read there',
    ('set_extra.py', 'HasSetting(Portrait.TabOff.%s)'): ('Portrait.TabOff.movies', 'Portrait.TabOff.tv', 'Portrait.TabOff.live'),
    ('skinusers.py', 'String(SkinVariables.SkinUser.*.LastLogin)'): 'one for each Fuse user a person makes',
    ('method.py', 'String({})'): 'the name comes with a tap on a page',
    ('skinshortcuts.py', 'String(*)'): 'only skins made for Skin Shortcuts hand one over, ours does not',
}


class Names:
    def __init__(self):
        self.bools, self.texts, self.unread = {}, {}, []

    def add(self, kind, name):
        into = self.bools if kind.lower() in BOOLS else self.texts
        into.setdefault(name.lower(), name)      # Kodi does not mind capitals

    def lists(self):
        return {'bools': sorted(self.bools.values(), key=str.lower), 'texts': sorted(self.texts.values(), key=str.lower)}


# --- the skin's files ---------------------------------------------------------------------------------------
def _parse(data):
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        return None


def skin_names(skin, names):
    """`$PARAM[x]` stands for what the calls of that include hand over, so an include is read once for each value it is given."""
    roots = [root for path in sorted(Path(skin).rglob('*.xml')) for root in [_parse(path.read_bytes())] if root is not None]
    given = {}               # include -> param -> values as written, with the include the call stands in
    asked = []               # (include, kind, name)

    def walk(node, owner):
        if node.tag == 'include':
            called = node.get('content') or ((node.text or '').strip() if not node.get('name') else '')
            if node.get('name') and not node.get('content'):
                owner = node.get('name')
                for param in node.findall('param'):           # its own defaults
                    given.setdefault(owner, {}).setdefault(param.get('name'), set()).add((param.get('value') or param.text or '', owner))
            elif called:
                for param in node.findall('param'):
                    given.setdefault(called, {}).setdefault(param.get('name'), set()).add((param.get('value') or param.text or '', owner))
        for text in itertools.chain(node.attrib.values(), (node.text, node.tail)):
            if text and 'skin.' in text.lower():
                asked.extend((owner, kind, name) for kind, name in CALL.findall(text))
        for child in node:
            walk(child, owner)

    for root in roots:
        walk(root, None)
    for path in sorted(Path(skin).rglob('*')):          # what its scripts make pages and lists from, and the first start's own commands
        if path.suffix in ('.json', '.xmltemplate'):
            asked.extend((None, kind, name) for kind, name in CALL.findall(path.read_text(encoding='utf-8', errors='replace')))

    def values(text, owner, seen=()):
        found = PARAM.search(text)
        if not found:
            return {text}
        made = set()
        if (owner, found[1]) not in seen:
            for value, at in given.get(owner, {}).get(found[1], ()):
                for inner in values(value, at, seen + ((owner, found[1]),)):
                    made |= values(text[:found.start()] + inner + text[found.end():], owner, seen)
        return made

    for owner, kind, name in set(asked):
        for made in values(name, owner):
            made = made.strip().strip('"\'')
            if NAME.match(made):                     # $INFO and the like: only a tap on that page knows it, and a tap is on the main thread
                names.add(kind, made)


def seed_names(path, names):
    """The settings a first start compares one by one, from a script (navigation.sync_skin_preferences)."""
    for node in ET.fromstring(Path(path).read_bytes()).iter('setting'):
        names.add('hassetting' if node.get('type') == 'bool' else 'string', node.get('id'))


# --- the scripts --------------------------------------------------------------------------------------------
class Module:
    def __init__(self, path, data):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')         # other people's add-ons
            self.path, self.tree = path, ast.parse(data)
        self.parents = {child: node for node in ast.walk(self.tree) for child in ast.iter_child_nodes(node)}
        self.calls = {}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
                self.calls.setdefault(node.func.id if isinstance(node.func, ast.Name) else node.func.attr, []).append(node)

    def assigned(self, name, body=None):
        for node in (self.tree.body if body is None else body):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == name:
                        return node.value
                    if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                        for one, value in zip(target.elts, node.value.elts):
                            if isinstance(one, ast.Name) and one.id == name:
                                return value
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
                return node.value
        return None


class Scripts:
    """An add-on's files; one is taken apart only when it asks for a setting itself, or when one that does leads there."""
    def __init__(self, folder):
        self.data = {path: path.read_bytes() for path in sorted(Path(folder).rglob('*.py'))}
        self.parsed = {}
        self.back = 0

    def module(self, path):
        if path not in self.parsed:
            try:
                self.parsed[path] = Module(path, self.data[path])
            except (SyntaxError, UnicodeDecodeError, ValueError):
                if ASKS.search(self.data[path]):
                    raise
                self.parsed[path] = None            # Python 2 left in somebody's add-on
        return self.parsed[path]

    def named(self, name):
        return [module for path in self.data if path.stem == name for module in [self.module(path)] if module]

    def saying(self, word):
        return [module for path, data in self.data.items() if word.encode() in data for module in [self.module(path)] if module]

    def values(self, node, module, depth=0):
        """The strings an expression can be, or None."""
        if depth > 8 or node is None:
            return None
        again = lambda one, where=module: self.values(one, where, depth + 1)
        if isinstance(node, ast.Constant):
            return {node.value} if isinstance(node.value, str) else set()
        if isinstance(node, ast.Dict):
            return self._all([*node.keys], again)
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return self._all(node.elts, again)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('set', 'tuple', 'list', 'sorted', 'frozenset', 'dict') and len(node.args) == 1:
            return again(node.args[0])
        if isinstance(node, ast.IfExp):
            return self._all([node.body, node.orelse], again)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.BitOr)):
            left, right = again(node.left), again(node.right)
            if left is None or right is None:
                return None
            text = any(isinstance(side, ast.Constant) for side in (node.left, node.right)) or all(isinstance(side, (ast.Constant, ast.Name, ast.Attribute)) for side in (node.left, node.right)) and len(left) == len(right) == 1
            return {a + b for a in left for b in right} if text else left | right
        if isinstance(node, ast.Subscript):
            return self._members(node.value, module, depth)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id == 'self':
                up = module.parents.get(node)
                while up is not None and not isinstance(up, ast.ClassDef):
                    up = module.parents.get(up)
                return again(module.assigned(node.attr, up.body)) if up else None
            for other in self.named(node.value.id):
                found = other.assigned(node.attr)
                if found is not None:
                    return again(found, other)
            return None
        if isinstance(node, ast.Name):
            up = module.parents.get(node)
            while up is not None:                   # a loop it comes from
                loops = up.generators if isinstance(up, (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)) else [up] if isinstance(up, ast.For) else []
                for loop in loops:
                    if isinstance(loop.target, ast.Name) and loop.target.id == node.id:
                        return again(loop.iter)
                    if isinstance(loop.target, ast.Tuple) and isinstance(loop.iter, (ast.Tuple, ast.List)):
                        for place, one in enumerate(loop.target.elts):
                            if isinstance(one, ast.Name) and one.id == node.id:
                                return self._all([row.elts[place] for row in loop.iter.elts], again)
                if isinstance(up, ast.FunctionDef) and node.id in [one.arg for one in up.args.args]:
                    return self.handed(up.name, [one.arg for one in up.args.args].index(node.id))
                up = module.parents.get(up)
            found = module.assigned(node.id)
            if found is not None:
                return again(found)
            for statement in ast.walk(module.tree):
                if isinstance(statement, ast.ImportFrom) and statement.module:
                    for alias in statement.names:
                        if (alias.asname or alias.name) == node.id:
                            for other in self.named(statement.module.split('.')[-1]):
                                found = other.assigned(alias.name)
                                if found is not None:
                                    return again(found, other)
        return None

    def handed(self, function, place):
        """What the calls of this function hand over at that place; None when nobody calls it by its name."""
        if self.back == 2:
            return None                             # two steps back are enough, and the next ones never end
        self.back += 1
        try:
            every = []
            for module in self.saying(function):
                for call in module.calls.get(function, ()):
                    every.append(self.values(call.args[place], module) if len(call.args) > place else None)
                    if every[-1] is None:
                        return None
            return set().union(*every) if every else None
        finally:
            self.back -= 1

    def _members(self, node, module, depth):
        """What one entry of a table can be: its values, not its keys."""
        if isinstance(node, ast.Dict):
            return self._all(node.values, lambda one: self.values(one, module, depth + 1))
        if isinstance(node, ast.Name):
            found = module.assigned(node.id)
            return self._members(found, module, depth + 1) if isinstance(found, ast.Dict) else None
        return None

    @staticmethod
    def _all(nodes, read):
        every = [read(node) for node in nodes]
        return None if any(one is None for one in every) else set().union(*every) if every else set()

    def pieces(self, node):
        """A text put together, as (text with holes, what fills each hole), or None when this is no such text."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value, []
        if isinstance(node, ast.JoinedStr):
            text, holes = '', []
            for part in node.values:
                if isinstance(part, ast.Constant):
                    text += part.value
                else:
                    text += HOLE
                    holes.append(part.value)
            return text, holes
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            left = self.pieces(node.left)
            if not left or left[1]:
                return None
            fill = list(node.right.elts) if isinstance(node.right, ast.Tuple) else [node.right]
            text = re.sub(r'%(%|[-+#0-9.]*[a-zA-Z])', lambda found: '%' if found[1] == '%' else HOLE, left[0])
            return (text, fill) if text.count(HOLE) == len(fill) else None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            sides = [self.pieces(side) or (HOLE, [side]) for side in (node.left, node.right)]
            return sides[0][0] + sides[1][0], sides[0][1] + sides[1][1]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'format' and isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str):
            text = re.sub(r'\{\w*\}', HOLE, node.func.value.value)
            return (text, list(node.args)) if text.count(HOLE) == len(node.args) else None
        return None

    def read(self, names):
        for module in [self.module(path) for path, data in self.data.items() if ASKS.search(data)]:
            self._read(module, module.tree, names)

    def _read(self, module, node, names):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return                                  # a description, not code
        made = self.pieces(node)
        if made and isinstance(node, (ast.BinOp, ast.JoinedStr, ast.Call, ast.Constant)):
            self._calls(module, node, *made, names)
            for hole in made[1]:
                self._read(module, hole, names)
            return
        for child in ast.iter_child_nodes(node):
            self._read(module, child, names)

    def _calls(self, module, node, text, holes, names):
        for found in CALL.finditer(text):
            kind, asked = found[1], found[2].strip().strip('"\'')
            first = text.count(HOLE, 0, found.start(2))
            said = (module.path.name, '%s(%s)' % (kind, asked.replace(HOLE, '*')))
            if said in BY_HAND:
                made = BY_HAND[said]
                if isinstance(made, Calls):
                    made = self.handed(*made)
                elif isinstance(made, str):
                    made = ()
            else:
                fill = [self.values(hole, module) for hole in holes[first:first + asked.count(HOLE)]]
                made = []
                for values in itertools.product(*fill) if None not in fill else ():
                    parts = iter(values)
                    made.append(re.sub(HOLE, lambda _: next(parts), asked))
                if not made or not all(NAME.match(one) for one in made):
                    made = None
            if made is None:
                if kind.lower() in ('hassetting', 'string', 'numeric'):
                    names.unread.append('%s line %d: Skin.%s' % (said[0], getattr(node, 'lineno', 0), said[1]))
                continue
            for one in made:
                names.add(kind, one)


def collect(addons):
    names = Names()
    for folder in sorted(Path(addons).iterdir()):
        if folder.name in OTHER_SKINS or not folder.is_dir():
            continue
        if folder.name == SKIN:
            skin_names(folder, names)
        if (folder / SEED).is_file():
            seed_names(folder / SEED, names)
        Scripts(folder).read(names)
    return names



def read(addons):
    """The lists for a package. A script whose name cannot be read stops it: BY_HAND says what to do."""
    names = collect(addons)
    if names.unread:
        raise ValueError('Which skin setting is asked for here? Add it to BY_HAND in skin_setting_names.py: ' + '; '.join(names.unread))
    return names.lists()


def prepare(addons):
    """When the pages are made: the list beside the app's page maker, and its names into every start page that is there. The app makes the same page from the same list."""
    names = read(addons)
    (Path(addons) / LIB / setting_names.FILE).write_text(json.dumps(names, indent=0) + '\n', encoding='utf-8', newline='\n')
    for folder in ('portrait', 'tablet'):
        page = Path(addons) / SKIN / folder / 'Startup.xml'
        if page.is_file():
            page.write_bytes(setting_names.put(page.read_bytes().decode('utf-8'), names).encode('utf-8'))
    return names


def again(addons):
    """After something was added to a package that has the list; one without it (Android's, so far) stays as it is."""
    if (Path(addons) / LIB / setting_names.FILE).is_file():
        prepare(addons)


def complete(addons):
    """The finished package once more: a name the start pages do not have stops it."""
    now = read(addons)
    for folder in ('portrait', 'tablet'):
        page = Path(addons) / SKIN / folder / 'Startup.xml'
        if not page.is_file():
            continue
        first = ''.join(setting_names.OLD.findall(page.read_text(encoding='utf-8'))).lower()
        missing = [name for kind, asks in (('bools', 'skin.hassetting(%s)'), ('texts', 'skin.string(%s)')) for name in now[kind] if asks % name.lower() not in first]
        if missing:
            raise ValueError('The start page of %s does not name these skin settings: %s' % (folder, ', '.join(missing)))
    return {kind: len(names) for kind, names in now.items()}


if __name__ == '__main__':
    found = collect(sys.argv[1])
    print(json.dumps(found.lists(), indent=1))
    print('%d switches, %d texts' % (len(found.bools), len(found.texts)), *found.unread, sep='\n', file=sys.stderr)
    sys.exit(1 if found.unread else 0)
