"""Desktop Kodi rig check for Settings > Player > Test subtitles (owner, 2026-11-29: "do rig testing for the subtitle test, adjust some subtitles then download a file and see if it matches
your test"). Host-side: drives the running rig through its JSON-RPC and the sheet's own buttons, takes a screenshot of the test's sample, applies, plays a SEPARATE video file (a 1280x720
test picture with its own subtitle file, standing in for a downloaded file) and compares how the subtitles are drawn. Evidence class: desktop Kodi rig (screenshots are not committed).
usage: KODI_RIG_HOME=... python3 -B scripts/rig_subtitle_compare.py   (the rig must be running with this checkout synced)"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RIG = Path(os.environ.get('KODI_RIG_HOME', Path.home() / '.cache/kodi-rig'))
SHOTS = RIG / 'shots'
WORK = RIG / 'subtitle-compare'
sys.path.insert(0, str(shared_files.LIB))
import subtitle_style as st  # noqa: E402
import subtitle_test_page as page  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402


def rpc(method, params=None):
    request = urllib.request.Request('http://127.0.0.1:8089/jsonrpc', json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(request, timeout=10)).get('result')


def rig(*args):
    return subprocess.run([sys.executable, '-B', str(HERE / 'kodi_rig.py'), *args], capture_output=True, text=True, timeout=120)


def click(ident, wait=1.2):
    rig('click', str(ident))
    time.sleep(wait)


def values():
    return st.snapshot(st.fetch(raw))


def raw(text):
    request = urllib.request.Request('http://127.0.0.1:8089/jsonrpc', text.encode(), {'Content-Type': 'application/json'})
    return urllib.request.urlopen(request, timeout=10).read().decode()


def shot(name):
    rig('shot', name)
    return Image.open(SHOTS / ('%s.png' % name)).convert('RGB')


def make_files():
    """The 'downloaded file': an 854x480 black picture with a subtitle file next to it (same text as the test)."""
    WORK.mkdir(parents=True, exist_ok=True)
    video = WORK / 'Downloaded.Movie.2026.1080p.mp4'
    subs = WORK / 'Downloaded.Movie.2026.1080p.en.srt'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=black:s=854x480:r=10:d=120', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '35', str(video)], check=True)
    subs.write_text(st.srt(120), encoding='utf-8')
    return video


def region(image, top=620):
    """The lower part of the screen, where Kodi draws subtitles (the test's sheet is above it)."""
    return image.crop((0, top, image.width, image.height))


def ink(image, bg=(0, 0, 0), floor=60):
    """(bounding box, pixel count) of what is drawn on the black picture."""
    gray = ImageChops.difference(image, Image.new('RGB', image.size, bg)).convert('L').point(lambda v: 255 if v > floor else 0)
    return gray.getbbox(), sum(1 for v in gray.getdata() if v)


DEFAULTS = {'subtitles.align': 2, 'subtitles.fontname': 'DEFAULT', 'subtitles.fontsize': 42, 'subtitles.style': 0, 'subtitles.opacity': 100, 'subtitles.bordersize': 25, 'subtitles.blur': 0,
            'subtitles.backgroundtype': 0, 'subtitles.bgopacity': 80, 'subtitles.colorpick': 'FFFFFFFF', 'subtitles.bordercolorpick': 'FF000000', 'subtitles.bgcolorpick': 'FF000000'}


def stop_player():
    """Stops playback the way the app does (subtitle_style.safe_stop): Kodi 21.3 in the rig crashes when a video with a box background is stopped, so the background is switched off for the stop."""
    try:
        st.safe_stop(raw, lambda: rpc('Player.Stop', {'playerid': 1}), time.sleep)
    except Exception:
        pass
    time.sleep(1.5)


def wait_idle(limit=20):
    """Waits until nothing is playing (the test's own stop has finished) before the next video is opened: opening one while the last is still stopping crashed the rig."""
    end = time.time() + limit
    while time.time() < end:
        if not rpc('Player.GetActivePlayers'):
            break
        time.sleep(0.5)
    time.sleep(2)


def settle(seconds=3):
    time.sleep(seconds)


def scenario(name, steps, video, top=620, preview=False):
    """Open the test, make `steps` (a list of (button id)), shoot, Apply, play the file, shoot, compare. Returns a report dict."""
    original = values()
    stop_player()
    rig('open', 'subtitle_test')
    settle(10)
    for ident in steps:
        click(ident)
    settle(2)
    if preview:                      # the sheet slides away so the whole screen (a Top position) is visible
        click(page.PREVIEW, 2)
    test_shot = shot('cmp_%s_test' % name)
    test_values = values()
    if preview:
        click(page.PREVIEW, 2)
    click(page.APPLY, 3)
    settle(2)
    kept = values()
    wait_idle()
    rpc('Player.Open', {'item': {'file': str(video)}})
    settle(9)
    file_shot = shot('cmp_%s_file' % name)
    stop_player()
    a, b = region(test_shot, top), region(file_shot, top)
    (box_a, ink_a), (box_b, ink_b) = ink(a), ink(b)
    diff = ImageChops.difference(a, b).convert('L')
    differing = sum(1 for v in diff.getdata() if v > 40)
    side = Image.new('RGB', (a.width * 2 + 20, a.height), (40, 40, 40))
    side.paste(a, (0, 0))
    side.paste(b, (a.width + 20, 0))
    side.save(SHOTS / ('cmp_%s_side.png' % name))
    return {'scenario': name, 'values_in_test': {k: test_values[k] for k in test_values if test_values[k] != original.get(k)}, 'kept_after_apply': kept == test_values,
            'test_box': box_a, 'file_box': box_b, 'test_ink': ink_a, 'file_ink': ink_b, 'differing_pixels': differing, 'original': original}


def restore(original):
    for sid, value in original.items():
        rpc('Settings.SetSettingValue', {'setting': sid, 'value': value})
    time.sleep(2)


def main():
    video = make_files()
    restore(DEFAULTS)
    original = values()
    reports = []
    try:
        # A: Size up 3 steps, a yellow colour, border off
        reports.append(scenario('a_yellow_big', [page.TAB + 0, page.PLUS + 0, page.PLUS + 0, page.PLUS + 0, page.TAB + 1, page.PLUS + 0, page.MINUS + 2, page.MINUS + 2, page.MINUS + 2, page.MINUS + 2, page.MINUS + 2], video))
        restore(original)
        # B: a box background, a green colour, smaller size
        reports.append(scenario('b_box_green', [page.TAB + 0, page.MINUS + 0, page.MINUS + 0, page.TAB + 1, page.PLUS + 0, page.PLUS + 0, page.PLUS + 0, page.TAB + 2, page.PLUS + 0, page.PLUS + 0], video))
        restore(original)
        # D: a box in a visible colour (the picture is black, so a black box would not show; black is the end of the colour list, so the arrows go back)
        reports.append(scenario('d_box_colour', [page.TAB + 2, page.PLUS + 0, page.PLUS + 0, page.MINUS + 1, page.MINUS + 1, page.MINUS + 1], video))
        restore(original)
        # E: "Box (text)" (3) in a visible colour
        reports.append(scenario('e_boxtext_colour', [page.TAB + 2, page.PLUS + 0, page.PLUS + 0, page.PLUS + 0, page.MINUS + 1, page.MINUS + 1], video))
        restore(original)
        # F: the Top position and a bold italic style, the whole screen compared (the sheet away)
        reports.append(scenario('f_top_bolditalic', [page.TAB + 0, page.PLUS + 2, page.PLUS + 3, page.PLUS + 3, page.PLUS + 3], video, top=150, preview=True))   # below the Cancel and Controls labels, which only the test shows
        restore(original)
        # C: Cancel puts everything back
        stop_player()
        rig('open', 'subtitle_test')
        settle(10)
        for ident in (page.TAB + 0, page.PLUS + 0, page.PLUS + 0, page.TAB + 1, page.PLUS + 0):
            click(ident)
        changed = values()
        click(page.CANCEL, 3)
        back = values()
        reports.append({'scenario': 'c_cancel', 'changed_during_test': changed != original, 'restored_on_cancel': back == original})
    finally:
        restore(original)
        stop_player()
    print(json.dumps(reports, indent=1, default=str))
    out = RIG / 'subtitle-compare-report.json'
    out.write_text(json.dumps(reports, indent=1, default=str))
    print('written', out)


if __name__ == '__main__':
    main()
