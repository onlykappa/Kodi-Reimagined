"""The Subtitle settings and Audio settings sheets (IOSSubtitleSettings.xml, IOSAudioSettings.xml, drawn by migration/windows/ui/tracksheets.py). Compatible with Kodi's embedded Python 3.8.

What Kodi's JSON-RPC and builtins give a script: Application volume, the audio and subtitle streams (next), the audio delay (Player.Get/SetAudioDelay), the subtitle delay (the SubtitleDelayPlus and
SubtitleDelayMinus actions, read back from the Player.SubtitleDelay label), subtitles on or off, and the subtitle search page. Left and Right change the focused row by one step (Right switches subtitles on, Left off); a click does
the main thing (the list of streams, a sub-page with its own Back; switch; open the search). Back goes one step up.
"""
import json

from shared import t

VOLUME_STEP = 5
AUDIO_DELAY_STEP = 0.1        # board player-01: Left / Right change the audio delay by 0.1 sec
STREAM_ROW, BACK_LINK, STREAM_LIST = 9930, 9901, 9970
STREAM_ROWS = 5


def stream_text(stream):
    """'English 5.1 (AC3)' from a Player.GetProperties stream: its language, name and codec, whatever the file gives."""
    if not stream:
        return ''
    parts = []
    for key in ('language', 'name'):
        value = str(stream.get(key) or '').strip()
        if value and value not in parts:
            parts.append(value)
    text = ' '.join(parts) or t('Unnamed')
    detail = str(stream.get('codec') or '').upper()
    channels = stream.get('channels')
    if detail and channels:
        detail = '%s %s' % (channels, detail)
    return '%s (%s)' % (text, detail) if detail else text


def seconds(value):
    return '%.3f s' % float(value)


def stream_rows(streams, current):
    """[(index, words, in use)] of a Player.GetProperties list of streams."""
    now = (current or {}).get('index')
    return [(s.get('index'), stream_text(s), s.get('index') == now) for s in streams or [] if s.get('index') is not None]


def volume_step(volume):
    return max(0, min(20, int(round(float(volume) / VOLUME_STEP))))


def show(kind):
    import xbmc
    import xbmcgui
    import xbmcaddon

    def rpc(method, params):
        reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
        return None if 'error' in reply else reply.get('result', True)

    def player():
        found = rpc('Player.GetActivePlayers', {}) or []
        return next((item['playerid'] for item in found if item.get('type') == 'video'), None)

    audio = kind == 'audio'

    class Sheet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            if player() is None:
                self.close()
                return
            self.rows = []
            self.draw()
            self.setFocusId(9910 if audio else 9920)

        def streams(self):
            """The stream row opens the list: the streams of the video, a tick on the one in use."""
            pid = player()
            if pid is None:
                return
            names = ['audiostreams', 'currentaudiostream'] if audio else ['subtitles', 'currentsubtitle']
            props = rpc('Player.GetProperties', {'playerid': pid, 'properties': names}) or {}
            self.rows = stream_rows(props.get(names[0]), props.get(names[1]))
            if not self.rows:
                return                     # nothing to pick from: the row stays as it is
            items = []
            for _, words, on in self.rows:
                item = xbmcgui.ListItem(words)
                item.setProperty('on', '1' if on else '')
                items.append(item)
            found = self.getControl(STREAM_LIST)
            found.reset()
            found.addItems(items)
            self.setProperty('rows', str(min(STREAM_ROWS, len(items))))
            self.setProperty('page', 'streams')
            xbmc.sleep(80)                 # the list can take the ring once it is drawn
            self.setFocusId(STREAM_LIST)
            found.selectItem(next((n for n, row in enumerate(self.rows) if row[2]), 0))

        def up(self):
            """From the list of streams back to the sheet, the ring on the row that opened it."""
            self.setProperty('page', '')
            self.draw()
            xbmc.sleep(80)
            self.setFocusId(STREAM_ROW)

        def pick(self, n):
            pid = player()
            if pid is None or not 0 <= n < len(self.rows):
                return
            if audio:
                rpc('Player.SetAudioStream', {'playerid': pid, 'stream': self.rows[n][0]})
            else:
                rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': self.rows[n][0], 'enable': True})
            xbmc.sleep(150)
            self.up()

        def subtitles(self, on):
            pid = player()
            if pid is not None:
                rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'on' if on else 'off'})
                xbmc.sleep(150)
                self.draw()

        def draw(self):
            pid = player()
            if pid is None:
                self.close()
                return
            if audio:
                props = rpc('Application.GetProperties', {'properties': ['volume', 'muted']})
                volume = int(round(float((props or {}).get('volume', 0))))
                self.drawn_volume = volume
                # PC #127: the sheet opened at 0 while the tester believed 100; what Kodi really answered is logged (volume, muted, the volume info label) so the next log settles it.
                xbmc.log('Kodi Windows audio sheet: opened with %s (Player.Volume label %s)' % (props if props is not None else 'no answer', xbmc.getInfoLabel('Player.Volume')), xbmc.LOGINFO)
                self.setProperty('au.volume', '%d%%' % volume)
                self.setProperty('au.step', str(volume_step(volume)))
                props = rpc('Player.GetProperties', {'playerid': pid, 'properties': ['currentaudiostream']}) or {}
                self.setProperty('au.stream', stream_text(props.get('currentaudiostream')))
                delay = rpc('Player.GetAudioDelay', {'playerid': pid}) or {}
                self.setProperty('au.delay', seconds(delay.get('offset', 0)))
            else:
                props = rpc('Player.GetProperties', {'playerid': pid, 'properties': ['currentsubtitle', 'subtitleenabled']}) or {}
                self.setProperty('ts.on', '1' if props.get('subtitleenabled') else '')
                self.setProperty('ts.stream', stream_text(props.get('currentsubtitle')) or t('None'))
                self.setProperty('ts.delay', xbmc.getInfoLabel('Player.SubtitleDelay') or '0.000 s')

        def change(self, control, direction):
            pid = player()
            if pid is None:
                return
            if audio and control == 9910:
                reading = (rpc('Application.GetProperties', {'properties': ['volume']}) or {}).get('volume')
                shown = getattr(self, 'drawn_volume', None)
                # PC #125 test 51: one Left press at 100 logged "volume 0 -> 0 (step -5)": the reading just before the press came back as 0 (or none) while the sheet showed 100.
                # The step is taken from the number the sheet is showing unless the live reading is a real, different number; an odd 0 does not mute anything.
                try:
                    volume = int(round(float(reading)))
                except (TypeError, ValueError):
                    volume = shown if shown is not None else 0
                if direction and volume == 0 and shown:
                    xbmc.log('Kodi Windows audio sheet: volume read as 0 but the sheet shows %d; using %d' % (shown, shown), xbmc.LOGINFO)
                    volume = shown
                if direction:
                    rpc('Application.SetVolume', {'volume': max(0, min(100, volume + VOLUME_STEP * direction))})
                    xbmc.log('Kodi Windows audio sheet: volume %d -> %d (step %d, reading %s, sheet %s)' % (volume, max(0, min(100, volume + VOLUME_STEP * direction)), VOLUME_STEP * direction, reading, shown), xbmc.LOGINFO)   # PC #124: 3 Left presses went 100 -> 0
                else:   # a click or a drag on the bar
                    try:
                        rpc('Application.SetVolume', {'volume': int(round(self.getControl(9910).getPercent()))})
                    except Exception:
                        pass
            elif control in (9940, 9941, 9942):
                d = direction or (-1 if control == 9941 else 1)
                if audio:
                    current = float((rpc('Player.GetAudioDelay', {'playerid': pid}) or {}).get('offset', 0))
                    rpc('Player.SetAudioDelay', {'playerid': pid, 'offset': round(current + AUDIO_DELAY_STEP * d, 3)})
                else:
                    xbmc.executebuiltin('Action(%s)' % ('SubtitleDelayPlus' if d > 0 else 'SubtitleDelayMinus'))
                    xbmc.sleep(150)
            self.draw()

        def onClick(self, control):
            pid = player()
            if control == 9900:
                self.close()
            elif control == 9910 and audio:
                self.change(control, 0)
            elif control == STREAM_ROW:
                self.streams()
            elif control == BACK_LINK:
                self.up()
            elif control == STREAM_LIST:
                self.pick(self.getControl(STREAM_LIST).getSelectedPosition())
            elif control == 9920 and not audio and pid is not None:
                on = bool((rpc('Player.GetProperties', {'playerid': pid, 'properties': ['subtitleenabled']}) or {}).get('subtitleenabled'))
                self.subtitles(not on)
            elif control == 9950 and not audio:   # the app's own search, download and sync (tracks.py 'auto'), as the phone's "Download and apply"
                self.close()
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tracks,auto)')
            elif control in (9941, 9942):
                self.change(control, 0)

        def onAction(self, action):
            aid = action.getId()
            if aid in (9, 10, 92):
                if self.getProperty('page'):
                    self.up()
                else:
                    self.close()
            elif aid in (1, 2):
                focus = self.getFocusId()   # Kodi may already have moved focus to the - or + button of the delay row
                if not audio and focus == 9920:
                    self.subtitles(aid == 2)
                elif audio and focus == 9910:
                    self.change(focus, -1 if aid == 1 else 1)
                elif focus in (9940, 9941, 9942):
                    self.change(9940, -1 if aid == 1 else 1)
                    self.setFocusId(9940)

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    sheet = Sheet('IOSAudioSettings.xml' if audio else 'IOSSubtitleSettings.xml', path, 'Default', '1080i')
    sheet.doModal()
    del sheet
