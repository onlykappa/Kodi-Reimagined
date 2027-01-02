"""Kodi's side of AirPlay sending: starts airplay_helper.py in the add-on's own Python 3.11 (lib_airplay/python311) and talks to it in JSON lines.

Why a second Python: Kodi's Python 3.8 is built as python3.8.dll, and pyatv's compiled parts need python38.dll, so they cannot load inside Kodi (PC #125, ISSUE-WIN-91 / -98). This class
never imports pyatv. Calls block (run them from a script or thread, not from the skin's own thread). Never raises out of `call`: a failure comes back as {"ok": False, "error": ...}.
"""
import json
import os
import subprocess
import threading
import time

import airplay_spike

NO_WINDOW = 0x08000000      # CREATE_NO_WINDOW


def warm(add_on_folder, log=lambda text: None, wait=120):
    """Starts the helper once and stops it again, so its Python and libraries are read from the disk (and scanned by antivirus) before the first cast. The first Play on TV after a
    restart answered nothing for 30 s ("AirPlay is not ready", build 152, 2026-12-15); the next one was fine. Never raises."""
    try:
        helper = Helper(add_on_folder, log)
        began = time.monotonic()
        ok = helper.start(wait=wait)
        log('helper warm-up: %s in %.1f s' % ('ready' if ok else 'did not load (%s)' % ((helper.ready or {}).get('error') or '?'), time.monotonic() - began))
        helper.stop()
        return ok
    except Exception as error:   # noqa: BLE001
        log('helper warm-up: %s' % type(error).__name__)
        return False


def paths(add_on_folder):
    """(python.exe, helper script) inside the add-on, or (None, None) when this package carries no AirPlay Python."""
    python = os.path.join(add_on_folder, 'lib_airplay', 'python311', 'python.exe')
    helper = os.path.join(add_on_folder, 'airplay_helper.py')
    return (python, helper) if os.path.isfile(python) and os.path.isfile(helper) else (None, None)


class Helper(object):
    def __init__(self, add_on_folder, log=lambda text: None, popen=subprocess.Popen):
        self.folder, self.log, self.popen = add_on_folder, log, popen
        self.process = None
        self.ready = None
        self.lock = threading.Lock()

    def start(self, wait=30):
        """True when the helper is running and pyatv loaded in it; self.ready holds what it said (the reason when it did not load)."""
        python, helper = paths(self.folder)
        if python is None:
            self.ready = {'ok': False, 'error': 'NoHelper', 'text': 'This build has no AirPlay Python'}
            return False
        try:
            self.process = self.popen([python, '-u', helper], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.path.dirname(python),
                                      creationflags=NO_WINDOW if os.name == 'nt' else 0, bufsize=1, universal_newlines=True, encoding='utf-8')
        except OSError as error:
            self.ready = {'ok': False, 'error': type(error).__name__, 'text': str(error)[:160]}
            return False
        process = self.process
        timer = threading.Timer(wait, self.stop)
        timer.daemon = True
        timer.start()
        try:
            self.ready = self._read_until(process, lambda m: m.get('event') == 'ready')
        finally:
            timer.cancel()
        if self.ready and self.ready.get('ok'):
            return True
        tail = ''
        try:
            if process.poll() is not None:
                tail = (process.stderr.read() or '').strip().splitlines()[-1][:160]
        except Exception:
            pass
        self.ready = self.ready or {'ok': False, 'error': 'NoAnswer', 'text': tail}
        if tail and not self.ready.get('text'):
            self.ready['text'] = tail
        return False

    def _read_until(self, process, done):
        while True:
            line = process.stdout.readline()
            if not line:
                return None
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if message.get('event') == 'log':
                self.log('helper: ' + str(message.get('text'))[:160])
                continue
            if done(message):
                return message

    def call(self, request, wait=60):
        """One request, its reply. {"ok": False, "error": "Timeout"} when the helper stays silent for `wait` seconds (it is stopped then).
        A search tells airplay_spike where the TVs are; a link to this PC is sent with the address the chosen TV can reach."""
        if request.get('cmd') in ('start', 'play') and request.get('url'):
            request = dict(request, url=airplay_spike.for_tv(request['url'], request.get('id')))
            if airplay_spike.vpn_on():
                self.log('a VPN is on: the TV gets this PC\'s address on the home network')
        reply = self._call(request, wait)
        if request.get('cmd') == 'scan' and reply.get('ok'):
            airplay_spike.found(reply.get('devices') or [])
        return reply

    def _call(self, request, wait):
        with self.lock:
            process = self.process
            if process is None or process.poll() is not None:
                return {'ok': False, 'error': 'NotRunning', 'text': ''}
            timer = threading.Timer(wait, self.stop)
            timer.daemon = True
            timer.start()
            try:
                process.stdin.write(json.dumps(request) + '\n')
                process.stdin.flush()
                reply = self._read_until(process, lambda m: 'ok' in m)
            except (OSError, ValueError) as error:
                return {'ok': False, 'error': type(error).__name__, 'text': ''}
            finally:
                timer.cancel()
            return reply or {'ok': False, 'error': 'Timeout', 'text': ''}

    def stop(self):
        process, self.process = self.process, None
        if process is None:
            return
        try:
            process.stdin.write('{"cmd": "quit"}\n')
            process.stdin.flush()
        except Exception:
            pass
        try:
            process.terminate()
        except Exception:
            pass
