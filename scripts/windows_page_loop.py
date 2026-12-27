"""Opens and leaves each of our settings pages 30 times in a Windows TEST copy that is already running (the beta 3 crash: a page left while a thread still read it).

    py -3 -B scripts/windows_page_loop.py "<folder of the test copy>" [times]

It sends nothing unless the program that answers on port 9090 is the Kodi.exe of that folder, and never to an installed Kodi. Pages are only opened and left with Back: nothing is
chosen. Every other time a page is left almost at once. At the end it says whether Kodi still runs and what the log gained. Exit code 0: Kodi runs, no such lines.
"""
import ctypes
import json
import re
import socket
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

PORT = 9090
OURS = 'service.kodi.windows.bootstrap'
PAGES = [['addons'], ['addons_list'], ['files'], ['events_page']] + [['setpage', key] for key in ('interface', 'player', 'media', 'services', 'system', 'skin', 'sysinfo', 'livetv', 'games', 'profiles')]
BAD = ('Window id does not exist', 'EXCEPTION Thrown (PythonToCppException)')
OPENING = 8                # seconds a page may take
QUICK, SLOW = .15, 1.5     # seconds a page stays


def owner(port=PORT, listing=None):
    """The process number that listens on this port of this PC, or 0."""
    text = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True).stdout if listing is None else listing
    found = re.search(r'^\s*TCP\s+\S+:%d\s+\S+:0\s+\S+\s+(\d+)\s*$' % port, text, re.M)
    return int(found.group(1)) if found else 0


def program(pid):
    """The full path of a running program, or ''."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return ''
    try:
        size, text = wintypes.DWORD(1024), ctypes.create_unicode_buffer(1024)
        return text.value if kernel.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, text, ctypes.byref(size)) else ''
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def allowed(folder, running):
    """True only for the Kodi.exe inside this test folder."""
    folder, running = Path(folder).resolve(), Path(running or '.').resolve()
    return 'test' in folder.name.lower() and 'programs' not in [p.lower() for p in folder.parts] and running == folder / running.name and running.name.lower() == 'kodi.exe'


def call(method, params=None):
    with socket.create_connection(('127.0.0.1', PORT), 10) as sock:
        sock.settimeout(10)
        sock.sendall(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode())
        text, read = '', json.JSONDecoder()
        while True:
            data = sock.recv(65536)
            if not data:
                raise OSError('Kodi closed the connection')
            text += data.decode('utf-8', 'replace')
            while text:                               # notices may come before the answer
                try:
                    answer, end = read.raw_decode(text)
                except ValueError:
                    break
                text = text[end:].lstrip()
                if answer.get('id') == 1:
                    return answer.get('result')


def window():
    return ((call('GUI.GetProperties', {'properties': ['currentwindow']}) or {}).get('currentwindow') or {}).get('id')


def until(test, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(.05)
    return False


def visit(page, stay, ask=call, now=window, wait=until, sleep=time.sleep):
    """Open one page, leave it. True when it opened and Kodi came back to where it was."""
    before = now()
    ask('Addons.ExecuteAddon', {'addonid': OURS, 'params': page})
    if not wait(lambda: now() != before, OPENING):
        return False
    sleep(stay)
    for _ in range(3):
        ask('Input.Back')
        if wait(lambda: now() == before, 2):
            return True
    return False


def main(args):
    if not args:
        print(__doc__)
        return 2
    folder, times = Path(args[0]), int(args[1]) if len(args) > 1 else 30
    pid = owner()
    if not pid or not allowed(folder, program(pid)):
        print('Nothing was sent: port %d is not held by the Kodi.exe of that test folder.' % PORT)
        return 2
    log = folder / 'portable_data/kodi.log'
    start = log.stat().st_size
    missed = {}
    call('GUI.ActivateWindow', {'window': 'settings'})
    time.sleep(2)
    try:
        for page in PAGES:
            name = ' '.join(page)
            for n in range(times):
                if owner() != pid:
                    raise OSError('Kodi is gone')
                if not visit(page, SLOW if n % 2 else QUICK):
                    missed[name] = missed.get(name, 0) + 1
                    call('GUI.ActivateWindow', {'window': 'settings'})
                    time.sleep(2)
            print('%-22s %d times, %d did not open or close' % (name, times, missed.get(name, 0)), flush=True)
    except OSError as error:
        print('STOPPED at %s: %s' % (name, error))
    time.sleep(3)
    with open(log, 'rb') as handle:
        handle.seek(start)
        gained = handle.read().decode('utf-8', 'replace')
    counts = {text: gained.count(text) for text in BAD}
    runs = owner() == pid
    print('Kodi still runs: %s' % ('yes' if runs else 'NO, it crashed or was closed'))
    for text, count in counts.items():
        print('Log, "%s": %d' % (text, count))
    return 0 if runs and not any(counts.values()) and not missed else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
