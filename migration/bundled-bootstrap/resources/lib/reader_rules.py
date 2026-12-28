"""Reader rules without a new build (repair system part 5, 1.4). Python 3.8, no Kodi.

A reader keeps the values that break when a site changes (search path, page mark, patterns) in a small RULES table. A file we sign may give a reader other values for
the same names, and nothing else: no site, no reader, no rule name, no host, no code. OFF until PUBLIC_KEY and URL are filled in (Sir's yes).

Checked, in this order: size, signature (the whole padded block is built and compared, never parsed), format, a version never lower than the highest seen, each
entry's names, groups, path and repeats; then a test on a real page. A reader that fails keeps its last working rules, and a reader missing from a higher version
goes back to its built-in ones. The signed files are kept and checked again at every load, since a file in the profile can be changed. Rules only decide what is read:
every address that comes out goes through the same checks as always."""
import hashlib
import json
import os
import re
import threading
import time

try:
    from re import _parser as sre_parse          # Python 3.11+
except ImportError:
    import sre_parse

PUBLIC_KEY = ''          # hex of the RSA modulus; the private key is never in any repository
URL = ''                 # where the file is published; its signature is at URL + '.sig'
EXPONENT = 65537
MAX_BYTES = 64 * 1024
MAX_PATTERN = 500
# The rules version this build's own readers already contain: files of that version or lower are not used. Raise it in a release that changes a reader.
BUILT_IN = 0
MIN_BITS = 2048
EVERY = 86400
STATE = 'reader-rules.json'
NAMES = ('p2p', 'sports')
_DIGEST_INFO = bytes.fromhex('3031300d060960864801650304020105000420')      # SHA-256 (RFC 8017)
_trial = {}              # reader -> rules being tried right now, in this process only
_cache = {}


# ---- the signature ----------------------------------------------------------------------------------------------------------------------------------------------------
def signed_block(data, size):
    tail = _DIGEST_INFO + hashlib.sha256(data).digest()
    return b'\x00\x01' + b'\xff' * (size - len(tail) - 3) + b'\x00' + tail


def verify(data, signature, key=None):
    try:
        n = int(PUBLIC_KEY if key is None else key, 16)
    except (ValueError, TypeError):
        return False
    size = (n.bit_length() + 7) // 8
    if n.bit_length() < MIN_BITS or len(data) > MAX_BYTES or len(signature) != size:
        return False
    number = int.from_bytes(signature, 'big')
    return number < n and pow(number, EXPONENT, n).to_bytes(size, 'big') == signed_block(data, size)


# ---- what the file may say --------------------------------------------------------------------------------------------------------------------------------------------
def defaults():
    """{'p2p:<name>' / 'sports:<key>': RULES} of every reader that takes part."""
    import independent_sites
    import own_sources
    out = {'p2p:' + a.name: a.RULES for a in independent_sites.SIMPLE + (independent_sites.Leet(),) if getattr(a, 'RULES', None)}      # names and patterns only, nothing is asked
    out.update({'sports:' + e.key: e.RULES for e in own_sources.EXTRACTORS if getattr(e, 'RULES', None)})
    return out


def _no_doubles(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError('a name twice')
    return out


def parse(data):
    """-> (version, {reader: entry}); ValueError for anything else."""
    made = json.loads(data.decode('utf-8'), object_pairs_hook=_no_doubles)
    if not isinstance(made, dict) or made.get('format') != 1:
        raise ValueError('format')
    version, readers = made.get('version'), made.get('readers')
    if type(version) is not int or version <= 0 or not isinstance(readers, dict):
        raise ValueError('version or readers')
    return version, readers


_SAMPLE = [chr(n) for n in range(9, 127)] + [u'\xe9', u'\u4e2d']
_CATEGORY = {'DIGIT': str.isdigit, 'SPACE': str.isspace, 'WORD': lambda c: c.isalnum() or c == '_'}


def _is(op, value, char):
    name, code = str(op), ord(char)
    if name == 'LITERAL':
        return code == value
    if name == 'NOT_LITERAL':
        return code != value
    if name == 'RANGE':
        return value[0] <= code <= value[1]
    if name == 'CATEGORY':
        kind = str(value).replace('CATEGORY_', '').replace('UNI_', '')
        if kind.startswith('NOT_'):
            return not _CATEGORY.get(kind[4:], lambda c: False)(char)
        return _CATEGORY.get(kind, lambda c: True)(char)
    return True


def _chars(tree):
    """The sample characters a one-character item can match; all of them for anything more than that."""
    if len(tree) != 1:
        return frozenset(_SAMPLE)
    op, value = tree[0]
    if str(op) == 'IN':
        negate = str(value[0][0]) == 'NEGATE'
        parts = value[1:] if negate else value
        return frozenset(c for c in _SAMPLE if any(_is(o, v, c) for o, v in parts) != negate)
    if str(op) == 'SUBPATTERN':
        return _chars(value[-1])
    return frozenset(c for c in _SAMPLE if _is(op, value, c))


def _flat(tree):
    """The items in a row, groups opened."""
    for op, value in tree:
        if str(op) == 'SUBPATTERN':
            for item in _flat(value[-1]):
                yield item
        else:
            yield op, value


def _neighbours(tree):
    """Two wide repeats next to each other (only optional or empty things between) that can match the same characters: each way of sharing them out is tried."""
    before = frozenset()
    for op, value in _flat(tree):
        name = str(op)
        if name.endswith('REPEAT'):
            low, high, sub = value
            if high > 10:
                chars = _chars(sub)
                if before & chars:
                    return True
                before = chars if low else before | chars
            elif low:
                before = frozenset()
        elif name not in ('AT', 'ASSERT', 'ASSERT_NOT'):
            before = frozenset()
    return False


def _nested(tree, inside=False):
    """The shapes that freeze Python: a wide repeat inside any repeat, or wide repeats side by side over the same characters."""
    if _neighbours(tree):
        return True
    for op, value in tree:
        name = str(op)
        if name.endswith('REPEAT'):
            low, high, sub = value
            if (high > 10 and inside) or _nested(sub, inside or high > 1):
                return True
        elif name == 'SUBPATTERN':
            if _nested(value[-1], inside):
                return True
        elif name == 'BRANCH':
            if any(_nested(branch, inside) for branch in value[1]):
                return True
        elif name in ('ASSERT', 'ASSERT_NOT'):
            if _nested(value[1], inside):
                return True
        elif name == 'ATOMIC_GROUP':
            if _nested(value, inside):
                return True
        elif name == 'GROUPREF_EXISTS':
            if any(_nested(branch, inside) for branch in value[1:] if branch):
                return True
    return False


def kind_of(name):
    return 'path' if name == 'path' else 'text' if name == 'mark' else 'pattern'


def value_ok(name, value, built_in):
    if not isinstance(value, str) or not value or len(value) > MAX_PATTERN:
        return False
    if value == built_in:
        return True
    kind = kind_of(name)
    if kind == 'path':
        return (value.startswith('/') and value.count('{q}') == 1 and value.count('{') == 1 and value.count('}') == 1 and '//' not in value and not any(c in value for c in '\\@#')
                and all(32 < ord(c) < 127 for c in value))
    if kind == 'text':
        return len(value) >= 6
    try:
        new, old = re.compile(value), re.compile(built_in)
        return new.groups == old.groups and set(new.groupindex) == set(old.groupindex) and not _nested(sre_parse.parse(value))
    except (re.error, ValueError, OverflowError, RecursionError):
        return False


def entry_ok(reader, entry, known):
    base = known.get(reader)
    return bool(base and isinstance(entry, dict) and entry and all(name in base and value_ok(name, value, base[name]) for name, value in entry.items()))


# ---- what is kept -----------------------------------------------------------------------------------------------------------------------------------------------------
def _files(folder, version):
    stem = os.path.join(str(folder), 'reader-rules-%d' % version)
    return stem + '.json', stem + '.sig'


def state(folder):
    """{'seen': highest version, 'use': {reader: version}, 'pending': {reader: version}, 'bad': [[version, reader]], 'trying': [version, reader] or None, 'fetched': time}"""
    try:
        with open(os.path.join(str(folder), STATE), encoding='utf-8') as handle:
            data = json.loads(handle.read(MAX_BYTES))
        assert isinstance(data, dict)
    except (OSError, ValueError, AssertionError):
        data = {}
    number = lambda v: v if type(v) is int and v > 0 else 0  # noqa: E731
    table = lambda v: {str(k): x for k, x in v.items() if number(x)} if isinstance(v, dict) else {}  # noqa: E731
    pair = lambda v: isinstance(v, list) and len(v) == 2 and number(v[0]) and isinstance(v[1], str)  # noqa: E731
    return {'seen': number(data.get('seen')), 'use': table(data.get('use')), 'pending': table(data.get('pending')),
            'bad': [v for v in data.get('bad') or [] if pair(v)][-200:] if isinstance(data.get('bad'), list) else [],
            'trying': data.get('trying') if pair(data.get('trying')) else None, 'fetched': data.get('fetched') if isinstance(data.get('fetched'), (int, float)) else 0}


def save(folder, data):
    from file_lock import replace
    os.makedirs(str(folder), exist_ok=True)
    where = os.path.join(str(folder), STATE)
    with open(where + '.tmp', 'w', encoding='utf-8') as handle:
        json.dump(data, handle, separators=(',', ':'))
    replace(where + '.tmp', where)


def read(folder, version):
    """The readers of one kept file, only when its signature still holds."""
    try:
        data_file, sig_file = _files(folder, version)
        with open(data_file, 'rb') as handle:
            data = handle.read(MAX_BYTES + 1)
        with open(sig_file, 'rb') as handle:
            signature = handle.read(1025)
        if not verify(data, signature):
            return {}
        said, readers = parse(data)
        return readers if said == version else {}
    except (OSError, ValueError, UnicodeError, RecursionError):
        return {}


def folder_now():
    import proven_addresses
    return proven_addresses.folder()


def rules_for(reader, base, folder=None):
    """The values `reader` reads with now: the built-in ones, with what a checked file says for the same names. Never raises."""
    if reader in _trial:
        return dict(base, **_trial[reader])
    try:
        if not PUBLIC_KEY:
            return base
        folder = folder_now() if folder is None else folder
        if not folder:
            return base
        stamp = os.stat(os.path.join(str(folder), STATE)).st_mtime_ns
        held = _cache.get((str(folder), reader))
        if held and held[0] == (stamp, PUBLIC_KEY, BUILT_IN):
            return held[1]
        version = state(folder)['use'].get(reader)
        entry = read(folder, version).get(reader) if version and version > BUILT_IN else None
        out = dict(base, **entry) if entry and entry_ok(reader, entry, {reader: base}) else base
        _cache[(str(folder), reader)] = ((stamp, PUBLIC_KEY, BUILT_IN), out)
        return out
    except Exception:      # noqa: BLE001 - the built-in rules always work as before
        return base


class trying(object):
    """For the page test: `reader` reads with `entry` inside this block, in this process only."""
    def __init__(self, reader, entry):
        self.reader, self.entry = reader, entry

    def __enter__(self):
        _trial[self.reader] = self.entry

    def __exit__(self, *exc):
        _trial.pop(self.reader, None)


def recover(folder):
    """At the start of the service: a test still marked as running hung or killed Kodi. That entry is never tried again."""
    data = state(folder)
    if data['trying']:
        data['bad'].append(data['trying'])
        data['pending'].pop(data['trying'][1], None)
        data['trying'] = None
        save(folder, data)


def judge(folder, tester, log=lambda text: None, limit=None):
    """Test what waits, at most `limit` readers. tester(reader, entry) -> True (take it), False (reject), None (cannot be told now, try again later)."""
    data, known = state(folder), defaults()
    for reader, version in list(data['pending'].items())[:limit]:
        entry = read(folder, version).get(reader)
        if version <= BUILT_IN or not entry_ok(reader, entry, known) or [version, reader] in data['bad']:
            data['pending'].pop(reader)
            save(folder, data)
            continue
        data['trying'] = [version, reader]
        save(folder, data)                       # first: if the test hangs Kodi, recover() finds it
        try:
            verdict = tester(reader, entry)
        except Exception:      # noqa: BLE001
            verdict = None
        data['trying'] = None
        if verdict is None:
            data['pending'][reader] = data['pending'].pop(reader)      # its turn comes again after the others
        if verdict is True:
            data['use'][reader] = version
            data['pending'].pop(reader)
        elif verdict is False:
            data['bad'].append([version, reader])
            data['pending'].pop(reader)
        save(folder, data)
        log('Kodi providers: new reader rules version %d for %s: %s' % (version, reader, {True: 'in use', False: 'refused', None: 'not judged yet'}[verdict]))
    _tidy(folder)


def offer(folder, data, signature, log=lambda text: None):
    """A fetched file. -> True when it is a newer, signed one: its readers then wait for their page test (judge)."""
    if not verify(data, signature):
        return False
    try:
        version, readers = parse(data)
    except (ValueError, UnicodeError, RecursionError):
        return False
    kept = state(folder)
    if version <= max(kept['seen'], BUILT_IN):
        return False
    os.makedirs(str(folder), exist_ok=True)
    for where, content in zip(_files(folder, version), (data, signature)):
        with open(where, 'wb') as handle:
            handle.write(content)
    known = defaults()
    kept['seen'] = version
    kept['use'] = {r: v for r, v in kept['use'].items() if r in readers}      # a reader left out goes back to its built-in rules
    kept['pending'] = {r: version for r, entry in readers.items() if entry_ok(r, entry, known)}
    save(folder, kept)
    log('Kodi providers: reader rules version %d received, %d reader(s) to test' % (version, len(kept['pending'])))
    return True


def _tidy(folder):
    data = state(folder)
    wanted = set(data['use'].values()) | set(data['pending'].values())
    try:
        for name in os.listdir(str(folder)):
            found = re.match(r'reader-rules-(\d+)\.(?:json|sig)$', name)
            if found and int(found.group(1)) not in wanted:
                os.remove(os.path.join(str(folder), name))
    except OSError:
        pass


def tick(folder, profile, log=lambda text: None, every=EVERY):
    """One idle look of the service: fetch when due, test one reader that waits. Nothing while URL or PUBLIC_KEY is empty."""
    if not (URL and PUBLIC_KEY and folder):
        return
    import reader_rules_test
    refresh(folder, log=log, every=every)
    if state(folder)['pending']:
        judge(folder, lambda reader, entry: reader_rules_test.run(reader, entry, profile), log, limit=1)


# ---- fetching ---------------------------------------------------------------------------------------------------------------------------------------------------------
def download(url):
    """One plain https request: no cookie, no id, no redirect to another host, at most MAX_BYTES."""
    import urllib.parse
    import urllib.request
    host = urllib.parse.urlsplit(url).hostname

    class SameHost(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, fp, code, msg, headers, newurl):
            parts = urllib.parse.urlsplit(newurl)
            if parts.scheme != 'https' or parts.hostname != host:
                raise ValueError('redirect')
            return super().redirect_request(request, fp, code, msg, headers, newurl)
    if urllib.parse.urlsplit(url).scheme != 'https':
        raise ValueError('https only')
    with urllib.request.build_opener(SameHost).open(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=10) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('too large')
    return data


def refresh(folder, now=None, fetch=download, log=lambda text: None, every=EVERY):
    """At most once per `every`: fetch, keep if newer. Nothing at all while URL or PUBLIC_KEY is empty. -> True when a new file came."""
    if not (URL and PUBLIC_KEY and folder):
        return False
    now = time.time() if now is None else now
    data = state(folder)
    if now - data['fetched'] < every:
        return False
    data['fetched'] = now
    save(folder, data)
    try:
        return offer(folder, fetch(URL), fetch(URL + '.sig'), log)
    except Exception:      # noqa: BLE001 - tomorrow again
        return False
