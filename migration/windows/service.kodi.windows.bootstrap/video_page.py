"""The Video settings sheet (IOSVideoSettings.xml, drawn by migration/windows/ui/videosettings.py). Compatible with Kodi's embedded Python 3.8.

Saturation goes through saturation.py (a colour look-up table); View mode, Zoom amount, Vertical shift and Pixel ratio go through Kodi's own Player.SetViewMode / Player.GetViewMode.
Left and Right change the focused row by one step; the - and + buttons do the same for the mouse; Enter on View mode cycles the modes.
"""
import json
import re

from shared import t

MODES = ['normal', 'zoom', 'stretch4x3', 'widezoom', 'stretch16x9', 'original']
NAMES = {'normal': 'Normal', 'zoom': 'Zoom', 'stretch4x3': 'Stretch 4:3', 'widezoom': 'Wide zoom', 'stretch16x9': 'Stretch 16:9', 'original': 'Original size', 'custom': 'Custom'}
ROWS = {9940: ('zoom', 'zoom'), 9950: ('verticalshift', 'shift'), 9960: ('pixelratio', 'par')}   # id -> (Kodi's name, property)
STEP = {'zoom': 0.01, 'verticalshift': 0.01, 'pixelratio': 0.01}
SAT_STEP = 5
RESET = {9940: ('zoom', 1.0), 9950: ('verticalshift', 0.0), 9960: ('pixelratio', 1.0)}   # what a click on the row sets


def next_mode(current):
    """The mode after `current` in the list (Custom, from the steppers, goes back to Normal)."""
    return MODES[(MODES.index(current) + 1) % len(MODES)] if current in MODES else MODES[0]


def level_from_setting(value):
    """The saturation level from the saved look-up table name (saturation_+15.3dlut), 0 when there is none."""
    found = re.search(r'saturation_([+-]\d+)\.3dlut', str(value or ''))
    return int(found.group(1)) if found else 0


def number(value):
    return '%.2f' % float(value)


def stream_text(video):
    """'h264, 1920×1080' from Player.GetProperties' current video stream."""
    if not video:
        return ''
    size = '%s×%s' % (video.get('width'), video.get('height')) if video.get('width') and video.get('height') else ''
    return ', '.join(part for part in (video.get('codec'), size) if part)


def show():
    import xbmc
    import xbmcgui
    import xbmcaddon
    import saturation

    def rpc(method, params):
        reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
        return None if 'error' in reply else reply.get('result', True)

    def player():
        found = rpc('Player.GetActivePlayers', {}) or []
        return next((item['playerid'] for item in found if item.get('type') == 'video'), None)

    class Sheet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.draw()
            self.setFocusId(9910)

        def level(self):
            current = rpc('Settings.GetSettingValue', {'setting': 'videoscreen.cms3dlut'})
            return level_from_setting(current.get('value') if isinstance(current, dict) else '')

        def show_level(self, level):
            """The slider, and the fill under it, stand at the level (-50..+50 is 0..100 percent)."""
            self.setProperty('vs.step', str(max(0, min(20, int(round((level + 50) / 5.0))))))
            try:
                self.getControl(9910).setPercent(float(level + 50))
            except Exception:
                pass

        def draw(self):
            level = self.level()
            self.setProperty('vs.sat', '%+d' % level if level else '0')
            self.show_level(level)
            pid = player()
            if pid is None:
                self.close()
                return
            mode = (rpc('Player.GetViewMode', {}) or {})
            self.setProperty('vs.mode', t(NAMES.get(mode.get('viewmode'), str(mode.get('viewmode') or ''))))
            self.setProperty('vs.zoom', number(mode.get('zoom', 1)))
            self.setProperty('vs.shift', number(mode.get('verticalshift', 0)))
            self.setProperty('vs.par', number(mode.get('pixelratio', 1)))
            props = rpc('Player.GetProperties', {'playerid': pid, 'properties': ['currentvideostream']}) or {}
            self.setProperty('vs.stream', stream_text(props.get('currentvideostream')))

        def change(self, control, direction):
            if control == 9910:
                step = SAT_STEP * direction
                if step:
                    saturation.run(['step', str(step)])
                else:   # a click or a drag on the bar: the level it was left at
                    saturation.run([str(int(round(self.getControl(9910).getPercent())) - 50)])
            else:
                base = control - (control % 10)
                if base in ROWS:
                    kodi, _ = ROWS[base]
                    d = direction or (-1 if control % 10 == 1 else 1)
                    rpc('Player.SetViewMode', {'viewmode': {kodi: 'increase' if d > 0 else 'decrease'}})
            self.draw()

        def onClick(self, control):
            if control == 9900:
                self.close()
            elif control == 9920:   # Video stream: the next video stream, when the file has more than one
                pid = player()
                if pid is not None:
                    rpc('Player.SetVideoStream', {'playerid': pid, 'stream': 'next'})
                self.draw()
            elif control in RESET:   # a click on Zoom amount, Vertical shift or Pixel ratio puts it back to its normal value
                rpc('Player.SetViewMode', {'viewmode': {RESET[control][0]: RESET[control][1]}})
                self.draw()
            elif control == 9930:
                mode = (rpc('Player.GetViewMode', {}) or {}).get('viewmode')
                rpc('Player.SetViewMode', {'viewmode': next_mode(mode)})
                self.draw()
            elif control == 9910:
                self.change(control, 0)
            elif control in (9941, 9942, 9951, 9952, 9961, 9962):
                self.change(control, 0)

        def onAction(self, action):
            aid = action.getId()
            if aid in (9, 10, 92):
                self.close()
            elif aid in (1, 2):   # left, right
                # PC #105: Kodi had already moved focus to the row's - or + button by the time this ran, so the test for the row itself failed and the value stayed. The row is found from either.
                focus = self.getFocusId()
                base = focus - (focus % 10)
                if focus == 9910:
                    self.change(focus, -1 if aid == 1 else 1)
                elif base in (9940, 9950, 9960) and focus >= base:
                    self.change(base, -1 if aid == 1 else 1)
                    self.setFocusId(base)

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    sheet = Sheet('IOSVideoSettings.xml', path, 'Default', '1080i')
    sheet.doModal()
    del sheet
