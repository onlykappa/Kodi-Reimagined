"""The white circle that answers a tap at once (Sir, 2026-12-23: "it would register a tap but wouldnt show up so then id have to tap it more").

Opening one of our pages starts a Python script, which on a busy start took seconds with nothing on the screen. Every row or button that opens one now first sets
KodiWindows.Opening, so the circle (the approved white one, 96 wide in the middle, as DialogBusy.xml) is drawn before any Python runs. page_guard.py takes it away when the
page is there; the alarm below does so after 8 seconds whatever happened. It has no controls to press and never takes the focus. The player's own windows are left alone."""
import importlib.util
import re
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

FILE = 'Custom_1157_TapCircle.xml'
SECONDS = 8
PLAYER = ('VideoOSD.xml', 'VideoFullScreen.xml', 'DialogSeekBar.xml', 'PlayerControls.xml')
LIB = shared_files.LIB / 'page_guard.py'
CLICK = re.compile(r'<onclick([^>]*)>(RunScript\([^<]*\))</onclick>')


def guard():
    spec = importlib.util.spec_from_file_location('windows_page_guard', LIB)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def window(name):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-Windows tap circle -->\n<window type="dialog" id="1157"><zorder>1001</zorder>'
            '<visible>!String.IsEmpty(Window(home).Property(%s)) + !Window.IsVisible(busydialog) + !Window.IsVisible(busydialognocancel)</visible>'
            '<onload>AlarmClock(kwopening,ClearProperty(%s,home),00:%02d,silent)</onload><onunload>CancelAlarm(kwopening,silent)</onunload>'
            '<controls><control type="image"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>96</width><height>96</height>'
            '<texture colordiffuse="FFFFFFFF">special://skin/extras/portrait/ring.png</texture><animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>'
            '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation></control></controls></window>'
            % (name, name, SECONDS))


def answer(text, module):
    """`text` with the circle switched on in front of every press that opens one of our pages."""
    def add(match):
        page = module.page_of(match[2])
        sets = '<onclick%s>SetProperty(%s,%s,home)</onclick>' % (match[1], module.PROPERTY, page)
        return sets + match[0] if page and not text[:match.start()].endswith(sets) else match[0]
    return CLICK.sub(add, text)


def install(skin):
    module, folder, changed = guard(), Path(skin) / '1080i', []
    if (folder / FILE).is_file() is False or (folder / FILE).read_text(encoding='utf-8') != window(module.PROPERTY):
        (folder / FILE).write_text(window(module.PROPERTY), encoding='utf-8', newline='')
        changed.append(FILE)
    for path in sorted(folder.glob('*.xml')):
        if path.name in PLAYER:
            continue
        raw = path.read_bytes()
        if b'RunScript(service.kodi.' not in raw:
            continue
        text = raw.decode('utf-8')
        out = answer(text, module)
        if out != text:
            path.write_bytes(out.encode('utf-8'))
            changed.append(path.name)
    return changed
