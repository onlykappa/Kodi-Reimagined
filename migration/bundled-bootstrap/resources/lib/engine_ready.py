"""Has the peer engine taken the settings that opened it (Windows)? Read from its own log lines after it has answered a reload (engine_reload.py). A reload logs, in this order:
"Reloading configuration...", every setting it read ("  DisableDHT: false,"), "Libtorrent listen_interfaces set to: ...", "Starting DHT..." when DHT is on, and then
"listen_succeeded_alert: successfully listening on [TCP] address:port" (PC logs of 2026-12-25 and 2026-12-26). Python 3.8."""
import re
import time

RELOAD = 'Reloading configuration'
STARTED = 'Starting DHT...'
STEP = 0.1
LIMIT = 1.0      # seconds the log may trail the engine's answer
LOGS = ('special://logpath/kodi.log', 'special://profile/addon_data/plugin.video.elementum/elementum.log')      # the daemon writes into Kodi's log, the in-process engine into its own


def mark():
    """Where the logs end now -> {path: size}. Taken before the settings are written."""
    import os

    import xbmcvfs
    sizes = {}
    for name in LOGS:
        try:
            path = xbmcvfs.translatePath(name)
            sizes[path] = os.path.getsize(path) if os.path.exists(path) else 0
        except OSError:
            pass
    return sizes


def _since(sizes):
    texts = []
    for path, size in sizes.items():
        try:
            with open(path, 'rb') as handle:
                handle.seek(size)
                texts.append(handle.read().decode('utf-8', 'replace'))
        except OSError:
            pass
    return texts


def locked(sizes, pause=time.sleep, limit=None):
    """After a reload that shuts the engine: True when its log shows DHT not allowed, False when it shows it still allowed, None when the log says neither."""
    waited, limit = 0.0, LIMIT if limit is None else limit
    while True:
        for text in _since(sizes):
            found = re.findall(r'DisableDHT: (true|false)\b', text[text.rfind(RELOAD):]) if RELOAD in text else []
            if found:
                return found[-1] == 'true'
        if waited >= limit - 1e-9:
            return None
        pause(STEP)
        waited += STEP


def proof(sizes, port='', opened=True, pause=lambda seconds: False, limit=None):
    """After the engine has answered /reload: what its log does not show it took. [] is proof. `port`: the forwarded port as text, '' for none; `opened`: DHT was switched on
    just now. Only what follows its last "Reloading configuration" counts. The names that come back carry no number. The log can trail the answer a little: LIMIT at most."""
    needs = [('the reload', None), ('DHT allowed', re.compile(r'DisableDHT: false\b'))]
    if opened:
        needs.append(('DHT started', re.compile(re.escape(STARTED))))
    if port:
        needs.append(('the forwarded port set', re.compile(r'ListenPortMin: %s\b' % re.escape(port))))
        needs.append(('the forwarded port open', re.compile(r'successfully listening on \[TCP\] \S+:%s\b' % re.escape(port))))
    began, waited, limit = time.monotonic(), 0.0, LIMIT if limit is None else limit
    while True:
        after = [text[text.rfind(RELOAD):] for text in _since(sizes) if RELOAD in text]
        missing = [name for name, shape in needs if not after or shape is not None and not any(shape.search(text) for text in after)]
        if not missing or waited >= limit - 1e-9 or pause(STEP):
            return missing
        waited = max(waited + STEP, time.monotonic() - began)      # a busy PC sleeps longer than asked
