"""Windows desktop notifications (the PC's answer to native_notify, which is the iPhone's). Compatible with Kodi's embedded Python 3.8.

A toast is shown by PowerShell's own toast API under PowerShell's app id, so Windows asks for no permission and nothing is installed. The title and text travel in environment
variables (never in the command text), so no character in a show or game name can change what runs. A notice for later is kept in a small file and shown by the service's alert
thread (windows_alerts in the Windows bootstrap) when it is due; Kodi keeps running when the window is closed (Close only hides it), so these still arrive then, but not after Quit.
"""
import json
import os
import subprocess
import time

APP_ID = r'{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
FILE = 'win-alerts.json'
TRIED = 'win-alerts-tried'
LATE = 6 * 3600            # a notice more than this late (Kodi was closed) is dropped, not shown as if it were news
MAX_KEPT = 200

SCRIPT = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
    "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null;"
    "$x = New-Object Windows.Data.Xml.Dom.XmlDocument;"
    "$x.LoadXml('<toast><visual><binding template=\"ToastGeneric\"><text/><text/></binding></visual></toast>');"
    "$n = $x.GetElementsByTagName('text');"
    "$n.Item(0).AppendChild($x.CreateTextNode($env:KODI_TOAST_TITLE)) | Out-Null;"
    "$n.Item(1).AppendChild($x.CreateTextNode($env:KODI_TOAST_TEXT)) | Out-Null;"
    "$t = [Windows.UI.Notifications.ToastNotification]::new($x);"
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('%s').Show($t)" % APP_ID)


def command():
    return ['powershell', '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-ExecutionPolicy', 'Bypass', '-Command', SCRIPT]


def post(title, text, popen=None, environ=None):
    """Show a toast now. True when PowerShell was started (not when Windows showed it: Focus Assist or a person's own settings may hold it back)."""
    if os.name != 'nt' and popen is None:
        return False
    try:
        env = dict(os.environ if environ is None else environ)
        env['KODI_TOAST_TITLE'] = str(title or '')[:200]
        env['KODI_TOAST_TEXT'] = str(text or '')[:400]
        if popen is None:
            subprocess.Popen(command(), env=env, creationflags=0x08000000, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)   # no window
        else:
            popen(command(), env=env)
        return True
    except Exception:
        return False


def _path(folder):
    return os.path.join(folder, FILE)


def load(folder):
    try:
        with open(_path(folder), encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(folder, data):
    try:
        os.makedirs(folder, exist_ok=True)
        tmp = _path(folder) + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f)
        os.replace(tmp, _path(folder))
        return True
    except OSError:
        return False


def add(folder, ident, when, title, text):
    """Keep a notice for `when` (epoch seconds). The same ident replaces the earlier one."""
    data = load(folder)
    data[str(ident)] = {'when': float(when), 'title': str(title or ''), 'text': str(text or '')}
    if len(data) > MAX_KEPT:
        for key in sorted(data, key=lambda k: data[k].get('when', 0))[:len(data) - MAX_KEPT]:
            data.pop(key, None)
    return save(folder, data)


def remove(folder, ident):
    data = load(folder)
    if data.pop(str(ident), None) is not None:
        save(folder, data)
        return True
    return False


def due(folder, now=None):
    """[(title, text)] that are due now, and drops them (and any more than LATE seconds late) from the file."""
    now = time.time() if now is None else now
    data = load(folder)
    out, keep = [], {}
    for ident, item in data.items():
        try:
            when = float(item.get('when', 0))
        except (TypeError, ValueError):
            continue
        if when > now:
            keep[ident] = item
        elif now - when <= LATE:
            out.append((when, item.get('title', ''), item.get('text', '')))
    if keep != data:
        save(folder, keep)
    return [(t, x) for _, t, x in sorted(out)]


def tried(folder):
    return os.path.isfile(os.path.join(folder, TRIED))


def mark_tried(folder):
    try:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, TRIED), 'w') as f:
            f.write('1')
    except OSError:
        pass
