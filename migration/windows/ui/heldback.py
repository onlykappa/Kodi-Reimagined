"""What Back pressed during a load shows at once (held_back.py): the page goes black with "Going back…", under Kodi's spinner and, until the window has been left, on the window."""
from pathlib import Path

MARK = 'windows-held-back'
SHOWN = '!String.IsEmpty(Window(Home).Property(kr.backheld))'
COVER = ('<!-- %s --><control type="group"><visible>%s</visible>'
         '<control type="image"><left>0</left><top>0</top><width>1920</width><height>1080</height><texture colordiffuse="FF000000">special://skin/extras/portrait/white.png</texture></control>'
         '<control type="label"><left>0</left><top>640</top><width>1920</width><height>60</height><font>font_mini</font><align>center</align><textcolor>FFEBEBF5</textcolor>'
         '<label>Going back…</label></control></control>') % (MARK, SHOWN)
SOURCES_MARK = 'windows-no-addons-list'
# Kodi's own "Add-ons" lists are never seen (back_guard.py leaves them): black over them meanwhile.
SOURCES_COVER = ('<!-- %s --><control type="image"><left>0</left><top>0</top><width>1920</width><height>1080</height><texture colordiffuse="FF000000">special://skin/extras/portrait/white.png</texture>'
                 '<visible>String.StartsWith(Container.FolderPath,addons://sources)</visible></control>') % SOURCES_MARK
MEDIA_PAGES = ('MyVideoNav.xml', 'MyMusicNav.xml', 'MyPrograms.xml', 'MyPics.xml')
PAGES = ('MyVideoNav.xml', 'MyMusicNav.xml', 'MyPrograms.xml', 'MyPics.xml', 'AddonBrowser.xml')     # over the page
BUSY = ('DialogBusy.xml',)                                                                          # under the spinner


# The busy dialog's click-anywhere button cancels what is loading. Not while our trailer is being looked up (trailer_page.py): that would stop its add-on by force.
TAP_GUARD = 'String.IsEmpty(Window(Home).Property(KodiIOS.Trailer.Resolving))'


def guard_tap(text):
    """The busy dialog with its button 9851 hidden while a trailer is looked up; unchanged without one or when done."""
    at = text.find('id="9851"')
    end = text.find('</control>', at)
    if at < 0 or TAP_GUARD in text[at:end]:
        return text
    return text[:end] + '<visible>%s</visible>' % TAP_GUARD + text[end:]


def place(text, under):
    """The page with the cover as its first control (under the rest) or its last (over them); unchanged when it has it."""
    if MARK in text:
        return text
    at = text.find('<controls>') + len('<controls>') if under else text.rfind('</controls>')
    if at < len('<controls>'):
        raise ValueError('a page without controls')
    return text[:at] + COVER + text[at:]


def install(skin):
    done = []
    for name in PAGES + BUSY:
        path = Path(skin) / '1080i' / name
        if not path.is_file():
            continue
        text = path.read_bytes().decode('utf-8')
        new = place(text, name in BUSY)
        if name in BUSY:
            new = guard_tap(new)
        if name in MEDIA_PAGES and SOURCES_MARK not in new:
            at = new.rfind('</controls>')
            new = new[:at] + SOURCES_COVER + new[at:]
        if new != text:
            path.write_bytes(new.encode('utf-8'))
            done.append(name)
    return done
