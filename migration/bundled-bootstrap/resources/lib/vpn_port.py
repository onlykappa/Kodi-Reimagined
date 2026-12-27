"""Which forwarded port the engine listens on (board v1.2/settings-20, approved 2026-12-26). Windows.

A number the person typed wins until they clear it; else the one a finder reads from their VPN app; else none (the engine picks). The typed number is kept in our own profile
data on this PC and never logged. A new VPN app that can be read is one more line in FINDERS; the engine part does not change."""
import json
import os

import proton_port

FILE = 'p2p-port.json'
FINDERS = (('protonvpn', lambda: proton_port.forwarded()),)      # (what the engine's adapter is called, how its port is read)


def parse(text):
    """-> the number, or None: only 1024 to 65535."""
    text = str(text or '').strip()
    if not text.isdigit():
        return None
    port = int(text)
    return port if 1024 <= port <= 65535 else None


def profile():
    try:
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    except ImportError:
        return ''


def typed(folder):
    try:
        with open(os.path.join(folder, FILE), encoding='utf-8') as handle:
            return parse(json.load(handle).get('port'))
    except (OSError, ValueError, AttributeError):
        return None


def save(folder, port):
    """port None: the person pressed Automatic."""
    path = os.path.join(folder, FILE)
    if port is None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    os.makedirs(folder, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump({'port': int(port)}, handle)


def found(binding):
    """-> the port the VPN app the engine is tied to says it forwards, or None."""
    for name, read in FINDERS:
        if name in str(binding or '').lower():
            try:
                return read()
            except Exception:
                return None
    return None


def choose(binding, folder=None):
    """-> (port, 'typed' | 'found') or (None, ''). `binding`: the adapter the engine is tied to; the caller has confirmed the VPN."""
    binding = str(binding or '').strip()
    if not binding or binding.startswith('127.'):      # not tied to a VPN adapter
        return None, ''
    folder = profile() if folder is None else folder
    port = typed(folder) if folder else None
    if port:
        return port, 'typed'
    port = found(binding)
    return (port, 'found') if port else (None, '')
