"""Windows only: the app opens on the page chosen in Settings > Interface > Start-up (Version 1.2 board settings-06, screen 4).

Kodi opens Startup.xml whenever a skin has one, whatever its own start window setting says, and the shared Startup.xml goes to Home. This adds the choice (skin string
Reimagined.OpenOn, written by set_extra.py) to the Windows copy that startup.py has just placed, so it runs after startup.install. With no choice every added line is skipped and the
start is the one it always was. Movies and TV shows are tabs of Home, so they are set before Home is drawn; Live and Library open over Home once nothing covers it
(set_extra.open_first). Never on a first launch or behind the Getting ready cover, and once per start: a skin reload must not take anyone away from where they are.
"""
from pathlib import Path

FILE = 'Startup.xml'
MARK = 'Reimagined.OpenOn'
READY = 'Skin.HasSetting(Portrait.FuseStartupDone)'
HOME = '<onload condition="%s">ReplaceWindow(Home)</onload>' % READY
FIRST = READY + ' + !Skin.HasSetting(Portrait.FirstCover) + String.IsEmpty(Window(Home).Property(Windows.OpenedOn))'
CHOSEN = 'String.IsEqual(Skin.String(' + MARK + '),%s)'
PILLS = {'movies': 102, 'tv': 104}          # the tab pills of ui/home.py
ROWS_TIME = '00:10'                         # how long the tab's empty rows stay shown so each fetches its list (home.LOAD_WINDOW, longer: Home itself is still loading at a start)


def _line(condition, action):
    return '<onload condition="%s">%s</onload>' % (condition, action)


def before_home():
    out = ''
    for tab in PILLS:
        when = '%s + %s + !Skin.HasSetting(Portrait.TabOff.%s)' % (FIRST, CHOSEN % tab, tab)
        for action in ('SetProperty(Portrait.Seen.%s,1,home)' % tab, 'SetProperty(Portrait.Tab,%s,home)' % tab,
                       'AlarmClock(KodiRows%s,SetProperty(Portrait.Rows.%s,1,home),%s,silent)' % (tab, tab, ROWS_TIME)):
            out += _line(when, action)
    return out


def after_home():
    out = ''
    for tab, pill in PILLS.items():         # Home starts with focus on the Home pill: move it to the tab that is shown
        out += _line('%s + %s + !Skin.HasSetting(Portrait.TabOff.%s)' % (FIRST, CHOSEN % tab, tab), 'AlarmClock(KodiOpenOn,SetFocus(%d),00:02,silent)' % pill)
    out += _line('%s + [%s | %s]' % (FIRST, CHOSEN % 'live', CHOSEN % 'library'), 'RunScript(service.kodi.windows.bootstrap,open_first)')
    return out + _line(READY, 'SetProperty(Windows.OpenedOn,1,home)')


def add(xml):
    if MARK in xml:
        return xml
    if xml.count(HOME) != 1:
        raise ValueError('Startup.xml has no single line that goes to Home')
    return xml.replace(HOME, before_home() + HOME + after_home())


def install(skin):
    path = Path(skin) / '1080i' / FILE
    old = path.read_bytes().decode('utf-8')
    new = add(old)
    if new == old:
        return []
    path.write_bytes(new.encode('utf-8'))
    return [FILE]
