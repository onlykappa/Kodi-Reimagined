"""Desktop input regression on the existing Linux Kodi rig, not Windows evidence.

Requires the existing rig at 1920x1080, XTest/xdotool and ImageMagick.
Screenshots and synthetic files stay under KODI_RIG_HOME, never in Git.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
import kodi_rig as rig


def main():
    env = dict(os.environ, DISPLAY=rig.DISPLAY)
    report = {'evidence_class': 'Linux desktop Kodi rig', 'skin': 'packaged Fuse landscape file browser', 'checks': {}}
    checks = report['checks']
    folder = rig.RIG / 'desktop-input-fixtures'
    folder.mkdir(exist_ok=True)
    for index in range(1, 51):
        (folder / ('Desktop input fixture %02d.mp4' % index)).touch()
    keymaps = rig.HOME / '.kodi/userdata/keymaps'
    keymaps.mkdir(exist_ok=True)
    shutil.copy2(Path(__file__).resolve().parents[1] / 'migration/windows/keymaps/desktop.xml', keymaps / 'zz-windows-desktop.xml')

    def rpc(method, params):
        value = rig.rpc(method, params)
        if 'error' in value:
            raise RuntimeError(str(value['error']))
        return value['result']

    def labels():
        return rpc('XBMC.GetInfoLabels', {'labels': ['ListItem.Label', 'System.ScreenMode', 'System.ScreenWidth', 'System.ScreenHeight']})

    def x(*args):
        subprocess.run(['xdotool', *map(str, args)], env=env, check=True, timeout=10)
        time.sleep(1)

    def menu():
        return rpc('XBMC.GetInfoBooleans', {'booleans': ['Window.IsActive(contextmenu)']})['Window.IsActive(contextmenu)']

    rpc('Settings.SetSettingValue', {'setting': 'videoscreen.screenmode', 'value': 'DESKTOP'})
    rig.run_builtins('Action(reloadkeymaps)', 'Dialog.Close(all,true)', 'ActivateWindow(Videos,%s,return)' % folder)
    time.sleep(3)
    before = labels()
    assert before['System.ScreenWidth'] == '1920', 'Rig must run at 1920x1080'
    rig.shot('desktop-baseline-1080p')
    x('mousemove', 430, 680, 'click', 3, 'mousemove', 930, 450)
    checks['right_click_context'] = menu()
    rig.shot('desktop-context-1080p')
    x('mousemove', 1180, 320, 'click', 1)
    checks['left_click_dismiss'] = not menu()
    before = labels()
    x('mousemove', 50, 30, 'key', 'Right', 'Right', 'Right')
    keyboard = labels()
    checks['keyboard_focus_changes'] = keyboard['ListItem.Label'] != before['ListItem.Label']
    rig.shot('desktop-keyboard-1080p')
    x('mousemove', 900, 680, 'click', '--repeat', 12, '--delay', 100, 5)
    scrolled = labels()
    checks['mouse_wheel_changes_selection'] = scrolled['ListItem.Label'] != keyboard['ListItem.Label']
    rig.shot('desktop-scrolled-1080p')
    rpc('Settings.SetSettingValue', {'setting': 'videoscreen.screenmode', 'value': 'WINDOW'})
    time.sleep(2)
    wid = subprocess.check_output(['xdotool', 'search', '--class', 'kodi'], env=env, text=True).splitlines()[-1]
    x('windowsize', wid, 1280, 720)
    time.sleep(1)
    windowed = labels()
    checks['windowed_720p'] = windowed['System.ScreenMode'] == 'Windowed' and windowed['System.ScreenWidth'] == '1280'
    subprocess.run(['import', '-display', rig.DISPLAY, '-window', wid, str(rig.SHOTS / 'desktop-windowed-720p.png')], check=True, timeout=15)
    rpc('Settings.SetSettingValue', {'setting': 'videoscreen.screenmode', 'value': 'DESKTOP'})
    time.sleep(2)
    fullscreen = labels()
    checks['fullscreen_1080p'] = fullscreen['System.ScreenMode'] != 'Windowed' and fullscreen['System.ScreenWidth'] == '1920'
    rig.shot('desktop-fullscreen-1080p')
    report.update(keyboard=keyboard, scrolled=scrolled, windowed=windowed, fullscreen=fullscreen)
    report['passed'] = all(checks.values())
    (rig.RIG / 'desktop-interaction-report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
