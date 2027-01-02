"""The port Proton VPN forwards to this PC, read from Proton's own log (Sir, 2026-12-26: people who cannot take our connection can then connect to us). Windows, read only.

Proton writes the port pair about every 10 s. Only the last part of its newest log is read, and only a line under FRESH seconds old counts, by the UTC stamp it starts with
(the date inside the line follows the PC's language and is not read). Anything else is no port. Nothing is written, the VPN is asked for nothing, the number is never logged."""
import calendar
import os
import re
import time

TAIL = 65536
FRESH = 90
LINE = re.compile(r'^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?Z .*PortForwarding.*Port pair (\d+)->(\d+)\b')


def path():
    return os.path.join(os.environ.get('LOCALAPPDATA') or '', 'Proton', 'Proton VPN', 'Logs', 'client-logs.txt')


def forwarded(log_path=None, now=None):
    """-> the port, or None."""
    try:
        with open(log_path or path(), 'rb') as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - TAIL))
            lines = handle.read().decode('utf-8', 'replace').splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        found = LINE.match(line)
        if found:                       # the newest line with a port pair decides; an older one is not fallen back to
            stamp, first, second = found.groups()
            age = (time.time() if now is None else now) - calendar.timegm(time.strptime(stamp, '%Y-%m-%dT%H:%M:%S'))
            port = int(first)
            return port if age < FRESH and first == second and 1024 <= port <= 65535 else None
    return None
