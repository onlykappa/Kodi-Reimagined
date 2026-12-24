"""Why an add-on did not install, for the install help cards (board addon-windows-07). Pure, host-tested (scripts/test_install_reason.py). Python 3.8.

Kodi tells Python nothing when its own install fails, so the reason comes from the lines its installer writes in kodi.log (Kodi 21.3, xbmc/addons/AddonInstaller.cpp).
The zip file's path is not in them (only in a debug line), so for Kodi's own zip route the file cannot be read again."""
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

PART, DOWNLOAD, DAMAGED, OTHER_KODI, OTHER = 'part', 'download', 'damaged', 'other_kodi', 'other'

_JOB = re.compile(r'CAddonInstallJob(?:\[(?P<id>[^\]]+)\]|::\w+): (?P<words>.*)$')
_PART = (re.compile(r'^The dependency on (?P<part>\S+) version (?P<version>\S+) could not be satisfied'),
         re.compile(r'^failed to (?:find|install) dependency (?P<part>[\w.\-]+)'),
         re.compile(r"^found dependency \[(?P<part>[^/\]]+)/[^\]]*\] doesn't meet minimum version \[(?P<version>[^\]]+)\]"))
_REPOSITORY = re.compile(r'^failed to install repository \[(?P<id>[^\]]+)\]')
_ZIP = re.compile(r'CAddonInstaller: installing addon failed')


def _built_in(part):
    """Parts that are Kodi itself: when one cannot be met, the add-on was made for another Kodi."""
    return part.startswith(('xbmc.', 'kodi.'))


def parse(line):
    """{reason, addon, part, version} for a log line that says an install failed, else None. addon and part are '' when the line does not name them."""
    found = {'reason': OTHER, 'addon': '', 'part': '', 'version': ''}
    if _ZIP.search(line):
        return dict(found, reason=DAMAGED)
    job = _JOB.search(line.rstrip())
    if not job:
        return None
    words = job.group('words')
    found['addon'] = job.group('id') or ''
    for pattern in _PART:
        match = pattern.match(words)
        if match:
            part = match.group('part').rstrip('.')
            return dict(found, reason=OTHER_KODI if _built_in(part) else PART, part=part, version=match.groupdict().get('version') or '')
    repository = _REPOSITORY.match(words)
    if repository:
        return dict(found, addon=repository.group('id'))
    if words.startswith(('failed to download ', 'Hash mismatch after download')):
        return dict(found, reason=DOWNLOAD)
    if words.startswith('invalid package '):
        return dict(found, reason=DAMAGED)
    if words.startswith(('failed to resolve addon install source path', 'failed to open database', 'failed to unload addon', 'failed to reload addon')):
        return found
    return None


XML_LIMIT = 256 * 1024
_OWNER = re.compile(r'^[A-Za-z0-9-]{1,39}$')
_HOST = re.compile(r'^[a-z0-9.-]{3,60}$')
DISK_FLOOR = 50 * 1024 * 1024
NO_NET, NO_SPACE = 'no_net', 'no_space'


def download_reason(free_bytes, reachable, need_bytes=0):
    """A failed download is a full disk, no way to the server, or neither (card H)."""
    if free_bytes < max(need_bytes, DISK_FLOOR):
        return NO_SPACE
    return OTHER if reachable else NO_NET


def parsed(addon_xml):
    """A stranger's addon.xml as a tree, else None: nothing unreasonably large, nothing that declares a DOCTYPE or an entity."""
    data = addon_xml.encode('utf-8') if isinstance(addon_xml, str) else addon_xml
    if len(data) > XML_LIMIT or b'\0' in data or b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        return None
    try:
        return ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        return None


def proven_site(addon_xml):
    """(https address, words for the card such as 'github.com/Kodi-vStream') from the add-on's own <source> or <website> line, else None. Nothing is guessed."""
    root = parsed(addon_xml)
    if root is None:
        return None
    for tag in ('source', 'website'):
        for node in root.iter(tag):
            address = (node.text or '').strip()
            try:
                parts = urlsplit(address)
                host, port = (parts.hostname or ''), parts.port
            except ValueError:
                continue
            if parts.scheme != 'https' or '.' not in host or not _HOST.match(host) or parts.username or parts.password or port not in (None, 443):
                continue
            words = host[4:] if host.startswith('www.') else host
            owner = parts.path.strip('/').split('/')[0]
            if words in ('github.com', 'gitlab.com'):     # a shared site: its name alone says nothing about who
                if not _OWNER.match(owner):      # the words go into a Kodi label: nothing that could be formatting
                    continue
                words = '%s/%s' % (words, owner)
            return address, words
    return None
