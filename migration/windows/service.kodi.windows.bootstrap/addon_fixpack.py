"""Our changes to somebody else's add-on, written down so that they can be put into a newer version of it. Plain Python 3.8, no Kodi.

make()   at the package build: from the add-on as its maker published it and as we ship it -> a pack (JSON): per file the changed lines with the lines around them, the files we
         added or left out, and what we changed in addon.xml by meaning (services off, menu entries hidden, a need removed).
fit()    on the PC: the pack into a new version's files, in memory. It never guesses: every place has to be there exactly once, else Unfit says which one is not. Every Python
         file must compile here. And a name our lines use (a function of theirs) must still exist in that file: Elementum 0.1.123 still had all our places, but not a function our
         line called, and would have failed when run.
Fitting is not working: addon_selfupdate.py puts the version on trial after this."""
import base64
import difflib
import hashlib
import io
import re
import warnings
import xml.etree.ElementTree as ET

SCHEMA = 1
AROUND = 3
MARK = '1:'                       # windows_kept.py: our copy ranks above any online version
NATIVE = ('.exe', '.dll', '.pyd', '.so', '.dylib', '.bat', '.cmd', '.ps1', '.msi')
SERVICE, MENU = 'xbmc.service', 'kodi.context.item'
READS = re.compile(r'''((?:getAddonInfo|get_addon_?info|addonInfo)\(\s*(?:'version'|"version")\s*(?:,\s*[^()]*)?\))(?!\.split\(':'\))''')      # scripts/windows_kept.py, the same
WORD = re.compile(r'[A-Za-z_][A-Za-z0-9_]{2,}')
BLOCK = ('# >>> Kodi Reimagined', '# <<< Kodi Reimagined')      # a marked block of ours imports what it needs: it leans on nothing in their file


class Unfit(Exception):
    pass


def lines(data):
    """-> its lines without line ends, or None when it is not text."""
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return None
    return None if '\0' in text else text.replace('\r\n', '\n').split('\n')


def _own_version(files):
    """An add-on reads its own version without our mark (windows_kept.keep), wherever this version of it does that."""
    return {path: READS.sub(r"\1.split(':')[-1]", data.decode('utf-8', 'surrogateescape')).encode('utf-8', 'surrogateescape') if path.endswith('.py') and b'version' in data else data
            for path, data in files.items()}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(node):
    return (node.tag, tuple(sorted(node.attrib.items())), (node.text or '').strip(), tuple(_canonical(c) for c in node))


def _manifest(data):
    root = ET.fromstring(data)
    root.set('version', root.get('version', '').split(':')[-1].split('+ios')[0])      # without our own marks
    return root


def _change_manifest(root, change):
    if not change['service'] and SERVICE not in change['off'] and root.find("extension[@point='%s']" % SERVICE) is not None:
        raise Unfit('it brings a service of its own now')
    for extension in list(root.findall('extension')):
        if extension.get('point') in change['off']:
            root.remove(extension)
        elif change['menu'] and extension.get('point') == MENU:
            for item in extension.findall('.//item'):
                visible = item.find('visible')
                if visible is None:
                    visible = ET.SubElement(item, 'visible')
                visible.text = 'false'
    requires = root.find('requires')
    for need in list(requires) if requires is not None else []:
        if need.get('addon') in change['needless']:
            requires.remove(need)
    have = {need.get('addon') for need in root.findall('requires/import')}
    for ident, version in sorted(change['needed'].items()):
        if ident not in have:
            if requires is None:
                requires = ET.SubElement(root, 'requires')
            ET.SubElement(requires, 'import', addon=ident, version=version)
    if change['reuse'] is not None:                                     # one Python that stays open for its pages: ours for TMDb Helper
        for source in root.findall("extension[@point='xbmc.python.pluginsource']"):
            for old in source.findall('reuselanguageinvoker'):
                source.remove(old)
            ET.SubElement(source, 'reuselanguageinvoker').text = change['reuse']


def _manifest_change(before, after):
    points = lambda root: {e.get('point') for e in root.findall('extension')}
    needs = lambda root: {i.get('addon'): i.get('version') or '0' for i in root.findall('requires/import')}
    reuse = lambda root: root.findtext("extension[@point='xbmc.python.pluginsource']/reuselanguageinvoker")
    menu = [i.findtext('visible') for e in after.findall('extension') if e.get('point') == MENU for i in e.findall('.//item')]
    change = {'service': SERVICE in points(after), 'off': sorted(points(before) - points(after)), 'needless': sorted(set(needs(before)) - set(needs(after))),
              'needed': {i: v for i, v in needs(after).items() if i not in needs(before)}, 'reuse': reuse(after) if reuse(after) != reuse(before) else None,
              'menu': bool(menu) and all(v == 'false' for v in menu)}
    if set(change['off']) - {SERVICE}:
        raise Unfit('addon.xml: more than a service was taken out')
    _change_manifest(before, change)
    if _canonical(before) != _canonical(after):
        raise Unfit('addon.xml was changed in a way that is not understood')
    return change


def _python38(data):
    import ast
    try:
        ast.parse(data, feature_version=(3, 8))
        return True
    except (SyntaxError, ValueError):
        return False


def _leaning(new):
    """Of the lines a change adds, those that may need something of theirs."""
    out, inside = [], False
    for line in new:
        if line.lstrip('\ufeff').startswith(BLOCK[0]):
            inside = True
        elif inside and line.startswith(BLOCK[1]):
            inside = False
        elif not inside:
            out.append(line)
    return new if inside else out


def make(theirs, ours):
    """theirs, ours: {path inside the add-on: bytes}. Raises Unfit when a change cannot be written down (a changed picture or program)."""
    theirs, ours = _own_version(theirs), _own_version(ours)
    pack = {'schema': SCHEMA, 'version': _manifest(ours['addon.xml']).get('version'), 'manifest': _manifest_change(_manifest(theirs['addon.xml']), _manifest(ours['addon.xml'])),
            'gone': sorted(set(theirs) - set(ours)), 'new': {}, 'files': {},
            'odd': sorted(p for p, data in ours.items() if p.endswith('.py') and not _python38(data))}      # some carry files for other Pythons: those never compiled here
    for path in sorted(set(ours) - {'addon.xml'}):
        if path not in theirs:
            pack['new'][path] = base64.b64encode(ours[path]).decode()
            continue
        if ours[path] == theirs[path]:
            continue
        a, b = lines(theirs[path]), lines(ours[path])
        if a is None or b is None:
            raise Unfit(path + ' is not text and was changed')
        if a == b:
            continue                                                   # line ends only
        changes = []
        for tag, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag != 'equal':
                changes.append({'before': a[max(0, i - AROUND):i], 'old': a[i:j], 'new': b[k:m], 'after': a[j:j + AROUND]})
        added = set(WORD.findall('\n'.join('\n'.join(_leaning(c['new'])) for c in changes)))
        pack['files'][path] = {'changes': changes, 'uses': sorted(added & set(WORD.findall('\n'.join(a)))) if path.endswith('.py') else []}
    return pack


def digest(pack):
    import json
    return _sha(json.dumps(pack, sort_keys=True).encode())


def _places(text, block):
    first, size = block[0], len(block)
    return [n for n, line in enumerate(text) if line == first and text[n:n + size] == block]


def _place(text, change, path):
    """(start, end) of the old lines in the new file. With fewer lines around them when a neighbour changed, but always exactly one place."""
    old = change['old']
    for around in range(AROUND, 0, -1):
        before, after = change['before'][-around:], change['after'][:around]
        block = before + old + after
        if not ''.join(block).strip():
            break                                                      # only empty lines: that is no place
        found = _places(text, block)
        if len(found) == 1:
            return found[0] + len(before), found[0] + len(before) + len(old)
        if len(found) > 1:
            break                                                      # fewer lines would match more places, not fewer
    raise Unfit('%s: the place of "%s" is not there once' % (path, next((line.strip() for line in old + change['before'][::-1] if line.strip()), '')[:60]))


def fit(pack, files):
    """files: {path: bytes} of the new version. -> the same with our changes in, ready to be written."""
    if pack.get('schema') != SCHEMA or 'addon.xml' not in files:
        raise Unfit('no add-on')
    files = _own_version(files)
    out = dict(files)
    for path in files:
        if path.lower().endswith(NATIVE):
            raise Unfit(path + ' is a program')
    for path in pack['gone']:
        out.pop(path, None)
    for path, data in pack['new'].items():
        if path in files:
            raise Unfit(path + ' is theirs now')
        out[path] = base64.b64decode(data)
    for path, entry in pack['files'].items():
        if path not in files:
            raise Unfit(path + ' is gone')
        text, places = lines(files[path]), []
        if text is None:
            raise Unfit(path + ' is no text now')
        for change in entry['changes']:
            places.append(_place(text, change, path) + (change['new'],))
        spans = sorted(places)
        if any(b[0] < a[1] for a, b in zip(spans, spans[1:])):
            raise Unfit(path + ': two of our places meet')
        kept = list(text)
        for start, end, new in reversed(spans):
            kept[start:end] = new
        if entry['uses']:
            known = set(WORD.findall('\n'.join(text)))
            missing = [name for name in entry['uses'] if name not in known]
            if missing:
                raise Unfit('%s no longer has %s' % (path, ', '.join(missing[:3])))
        out[path] = '\n'.join(kept).encode('utf-8')
    root = _manifest(files['addon.xml'])
    _change_manifest(root, pack['manifest'])
    root.set('version', MARK + root.get('version'))
    buffer = io.BytesIO()
    ET.ElementTree(root).write(buffer, encoding='utf-8', xml_declaration=True)
    out['addon.xml'] = buffer.getvalue()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')                                # their old notations are not our business, and would fill Kodi's log
        for path, data in out.items():
            if path.endswith('.py') and path not in pack['odd']:
                try:
                    compile(data, path, 'exec', dont_inherit=True)
                except (SyntaxError, ValueError) as error:
                    raise Unfit('%s does not compile: %s' % (path, error))
    return out
