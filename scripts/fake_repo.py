#!/usr/bin/env python3
"""A fake Kodi repository of dummy add-ons, built and served on this PC only (Version 1.2, outside add-on integration pass).

Agents never download or run third-party add-ons. This makes stand-ins that call Kodi's standard dialogs the way real add-ons do, so a beta can be driven through the
repository flow (zip with the unknown-sources card, repository, categories, dependencies, "Update ready", both settings formats, add-on windows, uninstall, disable).

    python scripts/fake_repo.py build  <folder> [--update]     writes <folder>/ (addons.xml, addons.xml.md5, <id>/<id>-<version>.zip, repository.fake.zip)
    python scripts/fake_repo.py serve  <folder>                serves it on 127.0.0.1:8765 only (the address written into the repository add-on)

--update writes version 1.0.1 of the dummy add-ons next to 1.0.0 (the repository then offers an update). Install repository.fake.zip from the folder with
"Install from zip file", then Install from repository > Fake dummy repository. Nothing here is a real add-on and nothing leaves this PC.

The dummy add-ons:
  plugin.video.fake.dialogs  a video add-on whose list items open select, multiselect, yes/no (three buttons too), OK, progress (cancellable), text viewer, file browser,
                             numeric entry, a toast and a context menu; its own window (Back closes it); and Films and shows: a film with every fact, a show with
                             a season and four episodes, and an item with only a title (they play a plain blue clip made here).
  plugin.video.fake.legacy   its settings in the legacy format (resources/settings.xml with <setting id= type=>).
  plugin.video.fake.v2       its settings in the v2 format (version="1": sections, categories, groups).
  script.module.fake.lib     a library the first one depends on (from this same repository).
"""
import hashlib
import io
import sys
import zipfile
from pathlib import Path

PORT = 8765
HOST = '127.0.0.1'
URL = 'http://%s:%d/' % (HOST, PORT)
PROVIDER = 'Kodi Reimagined test'
REPO_ID = 'repository.fake'

DIALOGS = '''import sys
import urllib.parse

import xbmc
import xbmcgui
import xbmcplugin

HANDLE = int(sys.argv[1])
BASE = sys.argv[0]
DIALOG = xbmcgui.Dialog()


def link(label, action, folder=False):
    item = xbmcgui.ListItem(label)
    xbmcplugin.addDirectoryItem(HANDLE, '%s?action=%s' % (BASE, action), item, folder)


def menu():
    for label, action in (('Select one', 'select'), ('Select several', 'multi'), ('Select with details', 'details'), ('Yes or no', 'yesno'),
                          ('Three buttons', 'three'), ('Countdown question', 'countdown'), ('Tell me something (OK)', 'ok'), ('Progress that can be cancelled', 'progress'),
                          ('Text viewer', 'text'), ('Pick a folder', 'folder'), ('Pick a file', 'file'), ('Enter a number', 'number'), ('Enter a password', 'password'),
                          ('Enter text', 'text_in'), ('A toast', 'toast'), ('Its own window', 'window')):
        link(label, action)
    link('A sub list', 'sub', True)
    link('Films and shows', 'films', True)
    xbmcplugin.endOfDirectory(HANDLE)


ART = 'special://home/addons/plugin.video.fake.dialogs/icon.png'
CLIP = 'special://home/addons/plugin.video.fake.dialogs/resources/clip.avi'


def title(label, action, kind='', folder=False, **facts):
    """An item the way a real add-on gives one. Without kind: a label and nothing else."""
    item = xbmcgui.ListItem(label)
    if kind:
        tag = item.getVideoInfoTag()
        tag.setMediaType(kind)
        for name, value in facts.items():
            getattr(tag, 'set' + name)(value)
        item.setArt({'poster': ART, 'thumb': ART, 'fanart': ART})
    if not folder:
        item.setProperty('IsPlayable', 'true')
    xbmcplugin.addDirectoryItem(HANDLE, '%s?action=%s' % (BASE, action), item, folder)


def films():
    title('Fake film', 'play', 'movie', Title='Fake film', Year=2024, Plot='A made-up film for testing the page about a title.', Genres=['Drama', 'Test'], Rating=7.4,
          Duration=5400, Mpaa='PG', Directors=['Test Director'], Cast=[xbmc.Actor('Test Actor', 'The lead', 1, ''), xbmc.Actor('Second Actor', 'A friend', 2, '')])
    title('Fake show', 'show', 'tvshow', True, Title='Fake show', TvShowTitle='Fake show', Year=2023, Plot='A made-up show with one season.', Genres=['Comedy'])
    title('Only a title', 'play')
    xbmcplugin.setContent(HANDLE, 'videos')


def show(action):
    if action == 'show':
        title('Season 1', 'season', 'season', True, Title='Season 1', TvShowTitle='Fake show', Season=1)
        xbmcplugin.setContent(HANDLE, 'seasons')
    else:
        for n in range(1, 5):
            title('Episode %d' % n, 'play', 'episode', Title='Episode %d' % n, TvShowTitle='Fake show', Season=1, Episode=n, Plot='What happens in episode %d.' % n)
        xbmcplugin.setContent(HANDLE, 'episodes')


def run(action):
    if action == 'play':
        xbmcplugin.setResolvedUrl(HANDLE, True, xbmcgui.ListItem(path=CLIP))
        return
    if action in ('films', 'show', 'season'):
        films() if action == 'films' else show(action)
        xbmcplugin.endOfDirectory(HANDLE)
        return
    if action == 'select':
        DIALOG.select('Pick a colour', ['Red', 'Green', 'Blue', 'A very long choice that does not fit on one line of the list at all, to see how it is cut'])
    elif action == 'multi':
        DIALOG.multiselect('Pick some', ['One', 'Two', 'Three', 'Four'], preselect=[1])
    elif action == 'details':
        items = []
        for name, line in (('Movie one', '2024 \\u00b7 1080p'), ('Movie two', '2023 \\u00b7 4K'), ('Movie three', '2022 \\u00b7 720p')):
            item = xbmcgui.ListItem(name, line)
            items.append(item)
        DIALOG.select('With details', items, useDetails=True)
    elif action == 'yesno':
        DIALOG.yesno('A question', 'Do you want to carry on?')
    elif action == 'three':
        DIALOG.yesnocustom('Three ways', 'Yes, no, or something else?', 'Something else')
    elif action == 'countdown':
        DIALOG.yesno('Going soon', 'This answers No by itself.', autoclose=8000)
    elif action == 'ok':
        DIALOG.ok('Heads up', 'This is a plain OK box.')
    elif action == 'progress':
        bar = xbmcgui.DialogProgress()
        bar.create('Working', 'Starting')
        for n in range(0, 101, 5):
            if bar.iscanceled():
                break
            bar.update(n, 'Step %d of 20' % (n // 5))
            xbmc.sleep(400)
        bar.close()
    elif action == 'text':
        DIALOG.textviewer('A long text', 'Line %d\\n' % 1 + '\\n'.join('Line %d of the text the add-on wants to show.' % n for n in range(2, 60)))
    elif action == 'folder':
        DIALOG.browse(3, 'Choose a folder', 'files')
    elif action == 'file':
        DIALOG.browse(1, 'Choose a file', 'video')
    elif action == 'number':
        DIALOG.numeric(0, 'Enter a number')
    elif action == 'password':
        DIALOG.input('Password', type=xbmcgui.INPUT_ALPHANUM, option=xbmcgui.ALPHANUM_HIDE_INPUT)
    elif action == 'text_in':
        DIALOG.input('Your name', type=xbmcgui.INPUT_ALPHANUM)
    elif action == 'toast':
        DIALOG.notification('Fake add-on', 'This is a toast from the add-on.', xbmcgui.NOTIFICATION_INFO, 4000)
    elif action == 'window':
        class Own(xbmcgui.WindowDialog):
            def onAction(self, action):
                if action.getId() in (9, 10, 92):
                    self.close()
        own = Own()
        own.addControl(xbmcgui.ControlLabel(560, 400, 800, 80, 'An add-on window. Back closes it.', textColor='FFFFFFFF'))
        own.doModal()
        del own
    elif action == 'sub':
        for n in range(1, 31):
            xbmcplugin.addDirectoryItem(HANDLE, '%s?action=ok' % BASE, xbmcgui.ListItem('Item %d' % n), False)
        xbmcplugin.endOfDirectory(HANDLE)
        return
    xbmcplugin.endOfDirectory(HANDLE, succeeded=False)


query = urllib.parse.parse_qs(sys.argv[2][1:] if len(sys.argv) > 2 else '')
action = (query.get('action') or [''])[0]
run(action) if action else menu()
'''

LEGACY_SETTINGS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<settings>
    <category label="General">
        <setting label="Show the thing" type="bool" id="show" default="true"/>
        <setting label="Your name" type="text" id="name" default=""/>
        <setting label="Colour" type="select" id="colour" values="Red|Green|Blue" default="Red"/>
        <setting label="Volume" type="slider" id="volume" range="0,5,100" option="int" default="50"/>
    </category>
    <category label="Account">
        <setting label="Password" type="text" id="pass" option="hidden" default=""/>
        <setting label="Folder" type="folder" id="folder" default=""/>
        <setting label="Clear everything" type="action" action="RunScript($CWD/clear.py)"/>
    </category>
</settings>
'''

V2_SETTINGS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<settings version="1">
    <section id="plugin.video.fake.v2">
        <category id="general" label="General" help="">
            <group id="1" label="Language">
                <setting id="lang" type="string" label="Language" help="">
                    <level>0</level><default>en</default>
                    <constraints><options><option label="English">en</option><option label="Dutch">nl</option></options></constraints>
                    <control type="list" format="string"><heading>Language</heading></control>
                </setting>
                <setting id="strict" type="boolean" label="Strict matching" help="">
                    <level>0</level><default>false</default><control type="toggle"/>
                </setting>
            </group>
            <group id="2" label="Quality">
                <setting id="quality" type="integer" label="Quality" help="">
                    <level>0</level><default>2</default>
                    <constraints><minimum>1</minimum><step>1</step><maximum>4</maximum></constraints>
                    <control type="spinner" format="integer"/>
                </setting>
            </group>
        </category>
        <category id="more" label="More">
            <group id="1">
                <setting id="note" type="string" label="A note" help="">
                    <level>0</level><default></default><control type="edit" format="string"><heading>A note</heading></control>
                </setting>
            </group>
        </category>
    </section>
</settings>
'''

LIB = '''"""A library for the dummy add-ons."""
VALUE = 1
'''

def clip() -> bytes:
    """Ten seconds of plain blue as an uncompressed AVI, made here, so Play has something of its own to play."""
    import struct
    wide, high, rate, count = 64, 36, 5, 50
    frame = bytes((160, 60, 20)) * (wide * high)
    chunk = lambda tag, data: tag + struct.pack('<I', len(data)) + data + b'\0' * (len(data) % 2)
    head = struct.pack('<14I', 1000000 // rate, len(frame) * rate, 0, 0x10, count, 0, 1, len(frame), wide, high, 0, 0, 0, 0)
    stream = b'vids' + b'\0' * 4 + struct.pack('<IHHIIIIIIII4H', 0, 0, 0, 0, 1, rate, 0, count, len(frame), 0xFFFFFFFF, 0, 0, 0, wide, high)
    look = struct.pack('<IiiHHIIiiII', 40, wide, high, 1, 24, 0, len(frame), 0, 0, 0, 0)
    frames = chunk(b'00db', frame) * count
    index = b''.join(b'00db' + struct.pack('<III', 0x10, 4 + n * (len(frame) + 8), len(frame)) for n in range(count))
    lists = chunk(b'LIST', b'hdrl' + chunk(b'avih', head) + chunk(b'LIST', b'strl' + chunk(b'strh', stream) + chunk(b'strf', look))) + chunk(b'LIST', b'movi' + frames) + chunk(b'idx1', index)
    return chunk(b'RIFF', b'AVI ' + lists)


SPECS = (
    # id, name, kind, requires, files
    ('script.module.fake.lib', 'Fake library', 'xbmc.python.module', (), {'lib/fakelib.py': LIB}, 'A library the dummy add-ons use.'),
    ('plugin.video.fake.dialogs', 'Fake dialogs', 'xbmc.python.pluginsource', ('script.module.fake.lib',), {'default.py': DIALOGS, 'resources/clip.avi': clip()},
     'Opens every standard Kodi dialog, to see how they look.'),
    ('plugin.video.fake.legacy', 'Fake legacy settings', 'xbmc.python.pluginsource', (), {'default.py': DIALOGS, 'resources/settings.xml': LEGACY_SETTINGS,
                                                                                    'clear.py': 'import xbmcgui\nxbmcgui.Dialog().ok("Clear", "Cleared.")\n'},
     'Settings in the legacy format.'),
    ('plugin.video.fake.v2', 'Fake v2 settings', 'xbmc.python.pluginsource', (), {'default.py': DIALOGS, 'resources/settings.xml': V2_SETTINGS},
     'Settings in the v2 format.'),
)


def png() -> bytes:
    """A 256 x 256 flat grey icon, no library needed."""
    import struct
    import zlib
    w = h = 256
    row = b'\x00' + bytes([0x5E, 0x5C, 0xE6]) * w
    raw = zlib.compress(row * h)

    def chunk(tag, data):
        body = tag + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', raw) + chunk(b'IEND', b'')


def addon_xml(ident, name, kind, requires, version, summary):
    imports = '<import addon="xbmc.python" version="3.0.0"/>' + ''.join('<import addon="%s" version="1.0.0"/>' % r for r in requires)
    if kind == 'xbmc.python.module':
        ext = '<extension point="xbmc.python.module" library="lib"/>'
    else:
        ext = ('<extension point="xbmc.python.pluginsource" library="default.py"><provides>video</provides></extension>'
               '<extension point="xbmc.addon.metadata"><summary lang="en_GB">%s</summary><description lang="en_GB">%s This is a dummy add-on made for testing; it does nothing else.</description>'
               '<platform>all</platform><license>MIT</license></extension>' % (summary, summary))
    if kind == 'xbmc.python.module':
        ext += '<extension point="xbmc.addon.metadata"><summary lang="en_GB">%s</summary><description lang="en_GB">%s</description><platform>all</platform></extension>' % (summary, summary)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addon id="%s" name="%s" version="%s" provider-name="%s"><requires>%s</requires>%s</addon>\n'
            % (ident, name, version, PROVIDER, imports, ext))


def repository_xml(version):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addon id="%s" name="Fake dummy repository" version="%s" provider-name="%s"><requires>'
            '<import addon="xbmc.addon" version="17.9.910"/></requires><extension point="xbmc.addon.repository" name="Fake dummy repository"><dir>'
            '<info compressed="false">%saddons.xml</info><checksum>%saddons.xml.md5</checksum><datadir zip="true">%s</datadir></dir></extension>'
            '<extension point="xbmc.addon.metadata"><summary lang="en_GB">Dummy add-ons for testing</summary><description lang="en_GB">A repository on this PC only, made for testing.'
            '</description><platform>all</platform></extension></addon>\n' % (REPO_ID, version, PROVIDER, URL, URL, URL))


def zip_of(ident, files, xml):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('%s/addon.xml' % ident, xml)
        z.writestr('%s/icon.png' % ident, png())
        for name, text in files.items():
            z.writestr('%s/%s' % (ident, name), text)
    return buffer.getvalue()


def build(folder, update=False):
    """Write the repository into `folder` (created if needed). Returns the list of files written."""
    folder = Path(folder)
    versions = ['1.0.0'] + (['1.0.1'] if update else [])
    written, entries = [], []
    for ident, name, kind, requires, files, summary in SPECS:
        for version in versions:
            xml = addon_xml(ident, name, kind, requires, version, summary)
            target = folder / ident / ('%s-%s.zip' % (ident, version))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zip_of(ident, files, xml))
            written.append(target)
        (folder / ident / 'icon.png').write_bytes(png())
        entries.append(addon_xml(ident, name, kind, requires, versions[-1], summary).split('?>', 1)[1].strip())
    repo_zip = folder / REPO_ID / ('%s-1.0.0.zip' % REPO_ID)
    repo_zip.parent.mkdir(parents=True, exist_ok=True)
    repo_zip.write_bytes(zip_of(REPO_ID, {}, repository_xml('1.0.0')))
    written.append(repo_zip)
    (folder / ('%s.zip' % REPO_ID)).write_bytes(repo_zip.read_bytes())
    entries.append(repository_xml('1.0.0').split('?>', 1)[1].strip())
    listing = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n%s\n</addons>\n' % '\n'.join(entries)
    (folder / 'addons.xml').write_text(listing, encoding='utf-8')
    (folder / 'addons.xml.md5').write_text(hashlib.md5(listing.encode('utf-8')).hexdigest(), encoding='ascii')
    written += [folder / 'addons.xml', folder / 'addons.xml.md5', folder / ('%s.zip' % REPO_ID)]
    return written


def serve(folder, port=PORT):
    import functools
    import http.server
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    with http.server.ThreadingHTTPServer((HOST, port), handler) as server:     # this PC only: never 0.0.0.0
        print('Serving %s at http://%s:%d/ (Ctrl+C stops it)' % (folder, HOST, port))
        server.serve_forever()


def main(argv):
    if len(argv) < 3 or argv[1] not in ('build', 'serve'):
        print(__doc__)
        return 2
    if argv[1] == 'build':
        for path in build(argv[2], '--update' in argv):
            print(path)
        return 0
    serve(argv[2])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
