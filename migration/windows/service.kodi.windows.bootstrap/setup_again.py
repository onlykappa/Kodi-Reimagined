"""Try again on the card of safe_update.py: puts the newest setup copy back while Kodi is closed, says how that went and opens Kodi again. Run by the app's own Python 3.11, on its own:
python -I -B setup_again.py <the app's folder>"""
import os
import subprocess
import sys
import time

RESULT = os.path.join('portable_data', 'safe-update.result')      # safe_update.read


def closed(program, seconds, sleep=time.sleep, clock=time.time):
    """A program that runs cannot be opened for writing."""
    end = clock() + seconds
    while True:
        try:
            with open(program, 'r+b'):
                return True
        except OSError:
            if clock() >= end:
                return False
            sleep(0.2)


def main(root, put_back=None, start=subprocess.Popen, seconds=60, sleep=time.sleep):
    kodi = os.path.join(root, 'kodi.exe')
    if not closed(kodi, seconds, sleep):
        return 2      # Kodi did not close: nothing was touched, and the card comes at its next start
    if put_back is None:
        sys.path.append(os.path.join(root, 'addons', 'service.kodi.ios.bootstrap', 'resources', 'lib'))
        import setup_copy

        def put_back():
            return setup_copy.main(['put-back', root, os.path.join(root, 'portable_data', 'setup-copies')])
    code = 1
    for _ in range(5):      # something may hold a file for a moment
        try:
            code = put_back()
        except Exception:      # noqa: BLE001
            code = 1
        if code == 0:
            break
        sleep(1)
    with open(os.path.join(root, RESULT), 'w', encoding='utf-8') as handle:
        handle.write('copy loaded' if code == 0 else 'copy not loaded')
    start([kodi, '-p'], cwd=root, close_fds=True)
    return code


if __name__ == '__main__':
    sys.exit(main(os.path.abspath(sys.argv[1])))
