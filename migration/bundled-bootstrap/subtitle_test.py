"""RunScript(service.kodi.ios.bootstrap,subtitle_test): Settings > Player > Test subtitles (owner-approved docs/design/settings-redesign-mockups.html, board J).
Plays a white sample video with a sample subtitle file, so Kodi itself draws the subtitles, and shows the sheet (portrait/IOSSubtitleTest.xml) over it. Each step on a
row changes Kodi's subtitle setting at once and the sample is redrawn; "Apply to all videos" keeps the values (Kodi has one subtitle style for every video) and Cancel puts every value
back. The sheet's content comes from subtitle_style.py."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
from reimagined_words import t
import subtitle_clip
import subtitle_style as st
import subtitle_test_page as page

BACK = (9, 10, 92, 110)
FOLDER = 'addon_data/service.kodi.ios.bootstrap/subtitle-test'


def sample_files(profile):
    """(clip path, subtitle path) of the sample, written to the profile (the clip once, the subtitle file every time)."""
    folder = os.path.join(profile, FOLDER)
    os.makedirs(folder, exist_ok=True)
    clip, subs = os.path.join(folder, 'test.mp4'), os.path.join(folder, 'test.srt')
    if not os.path.exists(clip) or os.path.getsize(clip) != len(subtitle_clip.data()):
        with open(clip, 'wb') as out:
            out.write(subtitle_clip.data())
    with open(subs, 'w', encoding='utf-8') as out:
        out.write(st.srt())
    return clip, subs


def properties(meta, tab):
    """The sheet's window properties for the chosen tab."""
    available = st.tabs(meta)
    if tab not in [k for k, _ in available] and available:
        tab = available[0][0]
    props = {'tab': tab}
    for n in range(page.TABS_MAX):
        key, label = available[n] if n < len(available) else ('', '')
        props.update({'tab.%d.key' % n: key, 'tab.%d.label' % n: label, 'tab.%d.on' % n: 'true' if key and key == tab else ''})
    shown = st.rows(tab, meta)
    props['rows'] = str(len(shown))
    for n in range(page.ROWS_MAX):
        r = shown[n] if n < len(shown) else {}
        props.update({'row.%d.label' % n: r.get('label', ''), 'row.%d.value' % n: r.get('value', ''), 'row.%d.swatch' % n: r.get('swatch', ''),
                      'row.%d.dec' % n: 'true' if r.get('dec') and r.get('enabled', True) else '', 'row.%d.inc' % n: 'true' if r.get('inc') and r.get('enabled', True) else '',
                      'row.%d.arrows' % n: 'true' if r.get('kind') in ('choice', 'color') else '',
                      'row.%d.off' % n: 'true' if r and not r.get('enabled', True) else '',
                      'row.%d.long' % n: 'true' if len(str(r.get('value', ''))) > page.LONG else ''})
    return props, tab, shown


def run():
    import xbmc
    import xbmcgui
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/')
    execute = xbmc.executeJSONRPC
    meta = st.fetch(execute)
    if not meta:
        xbmcgui.Dialog().ok(t('Test subtitles'), t('This version of Kodi has no subtitle style settings to try.'))
        return
    original = st.snapshot(meta)
    clip, subs = sample_files(profile)
    state = {'applied': False}

    class Sheet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.tab = ''
            self.setProperty('preview.label', t('Preview'))
            self.draw()

        def draw(self):
            props, self.tab, self.shown = properties(meta, self.tab or 'size')
            for key, value in props.items():
                self.setProperty(key, value)

        def refresh(self):
            """Kodi's own enabled / disabled state of dependent settings (Background colour only with a box) is read again after a change."""
            fresh = st.fetch(execute)
            for sid, m in fresh.items():
                if sid in meta:
                    meta[sid].update(value=m['value'], enabled=m['enabled'])
                else:       # Kodi will not read the box's colour and opacity while the background is none: they appear once a box is chosen
                    meta[sid] = m
            st.depend(meta)
            self.draw()

        def onAction(self, action):
            if action.getId() in BACK:
                self.close()

        def onClick(self, control):
            if control == page.CANCEL:
                self.close()
            elif control == page.PREVIEW:   # slide the sheet away to see the whole screen, and back
                hide = '' if self.getProperty('hide') else 'true'
                self.setProperty('hide', hide)
                self.setProperty('preview.label', t('Controls') if hide else t('Preview'))
            elif control == page.APPLY:
                state['applied'] = True
                self.close()
            elif page.TAB <= control < page.TAB + page.TABS_MAX:
                available = st.tabs(meta)
                n = control - page.TAB
                if n < len(available):
                    self.tab = available[n][0]
                    self.draw()
            elif page.MINUS <= control < page.MINUS + page.ROWS_MAX or page.PLUS <= control < page.PLUS + page.ROWS_MAX:
                n = control - (page.MINUS if control < page.PLUS else page.PLUS)
                if n < len(self.shown):
                    if st.change(execute, meta, self.shown[n]['id'], -1 if control < page.PLUS else 1) is not None:
                        self.refresh()

    # The Settings pages that led here are dialogs over a window; Kodi does not switch to the full-screen video while a modal dialog is still open ("Activate of window refused because
    # there are active modal dialogs"), so the video played under the Player page and the sample, black picture and subtitles were never on screen (owner log daf1ec37, build 849).
    xbmc.executebuiltin('Dialog.Close(all,true)')
    xbmc.sleep(400)
    player = xbmc.Player()
    player.play(clip)
    for _ in range(40):   # up to 10 s for the video to start
        if player.isPlayingVideo():
            break
        xbmc.sleep(250)
    shown = xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)')
    if not shown:
        xbmc.executebuiltin('ActivateWindow(fullscreenvideo)')
        for _ in range(12):
            if xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
                shown = True
                break
            xbmc.sleep(250)
    xbmc.log('Kodi iOS subtitle test: full-screen video %s' % ('on screen' if shown else 'NOT on screen'), xbmc.LOGINFO)
    xbmc.executebuiltin('PlayerControl(RepeatOne)')   # the clip is 3 minutes: it plays again while the test is open
    try:
        player.setSubtitles(subs)
        player.showSubtitles(True)
    except Exception:
        pass
    try:
        dialog = Sheet(page.SHEET, HERE, 'Default', '1080i')
    except RuntimeError:   # a page written while Kodi runs may not be in its directory listing yet: read the folder again and retry once
        xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'), 'portrait') + '/')
        dialog = Sheet(page.SHEET, HERE, 'Default', '1080i')
    dialog.doModal()
    del dialog
    if not state['applied']:
        st.restore(execute, original)
    xbmc.executebuiltin('PlayerControl(RepeatOff)')
    st.safe_stop(execute, player.stop, lambda seconds: xbmc.sleep(int(seconds * 1000)))
    if state['applied']:
        xbmcgui.Dialog().notification(t('Subtitles'), t('Saved for all videos'), xbmcgui.NOTIFICATION_INFO, 2500, False)


if __name__ == '__main__':
    run()
