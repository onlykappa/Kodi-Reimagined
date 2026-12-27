"""The Subtitle settings and Audio settings sheets (IOSSubtitleSettings.xml, IOSAudioSettings.xml, drawn by migration/windows/ui/tracksheets.py). Compatible with Kodi's embedded Python 3.8.

What Kodi's JSON-RPC and builtins give a script: Application volume, the audio and subtitle streams (next), the audio delay (Player.Get/SetAudioDelay), the subtitle delay (the SubtitleDelayPlus and
SubtitleDelayMinus actions, read back from the Player.SubtitleDelay label), subtitles on or off, and the subtitle search page. Left and Right change the focused row by one step; a click does
the main thing (next stream, switch, open the page).
"""
import json

from shared import t

VOLUME_STEP = 5
AUDIO_DELAY_STEP = 0.025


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
            self.draw()
            self.setFocusId(9910 if audio else 9920)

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
            elif control == 9930 and pid is not None:
                if audio:
                    rpc('Player.SetAudioStream', {'playerid': pid, 'stream': 'next'})
                else:
                    rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'next', 'enable': True})
                self.draw()
            elif control == 9920 and not audio and pid is not None:
                on = bool((rpc('Player.GetProperties', {'playerid': pid, 'properties': ['subtitleenabled']}) or {}).get('subtitleenabled'))
                rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': 'off' if on else 'on'})
                xbmc.sleep(150)
                self.draw()
            elif control == 9950 and not audio:   # the app's own search, download and sync (tracks.py 'auto'), as the phone's "Download and apply"
                self.close()
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tracks,auto)')
            elif control in (9941, 9942):
                self.change(control, 0)

        def onAction(self, action):
            aid = action.getId()
            if aid in (9, 10, 92):
                self.close()
            elif aid in (1, 2):
                focus = self.getFocusId()   # Kodi may already have moved focus to the - or + button of the delay row
                if audio and focus == 9910:
                    self.change(focus, -1 if aid == 1 else 1)
                elif focus in (9940, 9941, 9942):
                    self.change(9940, -1 if aid == 1 else 1)
                    self.setFocusId(9940)

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    sheet = Sheet('IOSAudioSettings.xml' if audio else 'IOSSubtitleSettings.xml', path, 'Default', '1080i')
    sheet.doModal()
    del sheet
