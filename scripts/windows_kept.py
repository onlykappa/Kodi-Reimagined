"""Our copies of add-ons keep their place on the PC (Sir, 2026-12-23: Update all replaced add-ons we fixed by the online ones, and nothing put ours back).

changed()  which add-ons the package build altered: a mark of every add-on's files as they came from their makers against the same after our steps. Nothing is listed by hand.
keep()     puts "1:" in front of the version of those (Kodi's own notation for "ranks higher whatever comes after"), so Kodi never offers or installs an online version over them,
           and lets each add-on read its own version without it: Elementum compares it with its engine's and would fetch a new engine otherwise.
Shared libraries we ship unchanged never get it: an add-on that needs a newer one has to be able to install it.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

MARK = '1:'
READS = re.compile(r'''((?:getAddonInfo|get_addon_?info|addonInfo)\(\s*(?:'version'|"version")\s*(?:,\s*[^()]*)?\))(?!\.split\(':'\))''')
RPC_LINE = '            info[key] = ADDON.getAddonInfo(key)\n'                # Elementum tells its engine everything about itself, the version too
RPC_READ = "            info[key] = ADDON.getAddonInfo(key).split(':')[-1] if key == 'version' else ADDON.getAddonInfo(key)\n"
VERSIONS_HERE, NEEDS_HERE = '<!-- kept versions -->', '<!-- kept needs -->'      # migration/windows/ui/addonparts.py
SHOWN = re.compile(r'\$INFO\[System\.AddonVersion\(([a-z0-9.]+)\)(?:,([^\],]*))?(?:,([^\]]*))?\]')


def mark(folder):
    """One value for all files of an add-on; line for line the same files give the same value."""
    out = hashlib.sha256()
    for path in sorted(p for p in Path(folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'):
        out.update(path.relative_to(folder).as_posix().encode() + b'\0' + hashlib.sha256(path.read_bytes()).digest())
    return out.hexdigest()


def marks(addons):
    return {p.name: mark(p) for p in Path(addons).iterdir() if (p / 'addon.xml').is_file()}


def changed(before, addons, receipts=()):
    """The add-ons whose files are no longer what their makers published (receipts: the source steps that already altered one while unpacking it)."""
    now = marks(addons)
    return sorted({i for i, was in before.items() if i in now and now[i] != was} | {r['id'] for r in receipts if r.get('patches') and r['id'] in now})


def plain(version):
    return (version or '').split(':')[-1]


def _descriptor(folder):
    path = Path(folder) / 'addon.xml'
    text = path.read_bytes().decode('utf-8-sig')
    found = re.search(r'<addon\b[^>]*?\sversion\s*=\s*(["\'])([^"\']+)\1', text, re.S)
    if not found or ET.fromstring(text.encode('utf-8')).get('version') != found.group(2):
        raise ValueError('No version to keep in ' + str(path.parent.name))
    return path, text, found


def keep(addons, kept):
    """Every file is prepared before the first one is written."""
    addons, writes = Path(addons), []
    shown, versions, needs = {}, set(), {}
    for name in kept:
        path, text, found = _descriptor(addons / name)
        shown[name] = plain(found.group(2))
        versions.add(MARK + shown[name])
        needs[name] = len(list(ET.fromstring(text.encode('utf-8')).iter('import')))
        if not found.group(2).startswith(MARK):
            text = text[:found.start(2)] + MARK + text[found.start(2):]
            writes.append((path, text.encode('utf-8')))
        for script in (addons / name).rglob('*.py'):
            data = script.read_bytes()
            if b'version' not in data:
                continue
            old = data.decode('utf-8', 'surrogateescape')
            new = READS.sub(r"\1.split(':')[-1]", old)
            if name == 'plugin.video.elementum' and script.name == 'rpc.py':
                line, read = (RPC_LINE, RPC_READ) if '\r\n' not in old else (RPC_LINE.replace('\n', '\r\n'), RPC_READ.replace('\n', '\r\n'))
                if new.count(line) != 1 and read not in new:
                    raise ValueError('Elementum rpc.py changed: its engine would read the version with "%s"' % MARK)
                new = new.replace(line, read)
            if new != old:
                writes.append((script, new.encode('utf-8', 'surrogateescape')))
    for name in kept:
        if not name.startswith('skin.'):
            continue
        for page in (addons / name).rglob('*.xml'):          # the skin's own pages: a kept add-on's version as plain words
            data = page.read_bytes()
            if b'System.AddonVersion(' not in data:
                continue
            old = data.decode('utf-8', 'surrogateescape')
            new = SHOWN.sub(lambda m: (m.group(2) or '') + shown[m.group(1)].split('+ios')[0] + (m.group(3) or '') if m.group(1) in shown else m.group(0), old)
            if new != old:
                writes.append((page, new.encode('utf-8', 'surrogateescape')))
    for page in (p for name in kept if name.startswith('skin.') for p in (addons / name).rglob('Includes_Windows_AddonPictures.xml')):
        text = page.read_bytes().decode('utf-8')
        exact = lambda v: 'String.StartsWith(ListItem.AddonVersion,%s)' % v.split('+')[0] if '+' in v else 'String.IsEqual(ListItem.AddonVersion,%s)' % v      # a + means "and" to Kodi
        text = text.replace(VERSIONS_HERE, ''.join('<value condition="%s">%s</value>' % (exact(v), plain(v).split('+ios')[0]) for v in sorted(versions)))
        text = text.replace(NEEDS_HERE, ''.join('<value condition="String.IsEqual(ListItem.Property(Addon.ID),%s)">%d add-on%s</value>' % (i, n, '' if n == 1 else 's') for i, n in sorted(needs.items()) if n))
        writes.append((page, text.encode('utf-8')))
    for path, data in writes:
        path.write_bytes(data)
    return shown
