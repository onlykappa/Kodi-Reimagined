"""Save a bug report (Version 1.2 Set 2 board 10 screen 2): one button saves Downloads\\kodi-report.zip, which the person can send if they choose. Nothing is sent anywhere.

The report is the shared support log (service.kodi.ios.bootstrap diagnostics.export: kodi.log and kodi.old.log with links, tokens, passwords, cookies, headers, magnet links
and the Windows user name already removed) plus a short summary of this PC. Board 10 says sign-ins and keys must be left out; checked while building
(2026-12-22): the shared redaction keeps e-mail addresses, which are how most sign-ins are named, and local network addresses, so scrub() removes both here
before the file is zipped. No account file, key file or settings file is ever added.
"""
import os
import re
import zipfile
from shared import t

EMAIL = re.compile(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b')
LOCAL_IP = re.compile(r'\b(?:10|127|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2,3}\b')
LONG_SECRET = re.compile(r'\b[A-Za-z0-9_-]{32,}\b')        # a long run of letters and digits: an API key or token that escaped the shared rules
# a short piece of a key written after the word (beta 2: Elementum's "TMDB API key check passed, using key 1a2b3c4 ..." left 7 characters of the TMDb key)
KEYED = re.compile(r'(?i)\b(key|token|secret|password|passwd|apikey)(\W{1,3}(?:(?:is|was|=|:)\s*)?)(?:(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{6,}|[0-9a-f]{6,}\b)')
NAME = 'kodi-report.zip'


def scrub(text):
    text = EMAIL.sub('[e-mail removed]', text)
    text = LOCAL_IP.sub('[local address]', text)
    text = KEYED.sub(lambda m: m.group(1) + m.group(2) + '[key removed]', text)
    return LONG_SECRET.sub('[key removed]', text)


def target_path(folder):
    """Downloads\\kodi-report.zip, or kodi-report-2.zip and on when one is already there."""
    path = os.path.join(folder, NAME)
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, 'kodi-report-%d.zip' % n)
        n += 1
    return path


def downloads():
    folder = os.path.join(os.path.expanduser('~'), 'Downloads')
    return folder if os.path.isdir(folder) else os.path.expanduser('~')


def build(log_file, summary, dest):
    """Zip the scrubbed log and the summary as dest."""
    with open(log_file, encoding='utf-8', errors='replace') as handle:
        text = scrub(handle.read())
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('kodi-report.log', text)
        z.writestr('this-pc.txt', scrub(summary))
    return dest


def save(summary=''):
    """Board 10 screen 2: ask, save, then say where (Open the folder / Close). Windows only."""
    import shutil
    import sys
    import tempfile
    import xbmcaddon
    import xbmcvfs
    from pathlib import Path
    import set_controls as ui
    if not ui.ask(t('Save a bug report?'), t('A file with what the app did lately, saved to Downloads. Sign-ins and keys are left out.'), t('Cancel'), t('Save')):
        return
    shared = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    sys.path.insert(0, os.path.join(shared, 'resources', 'lib'))
    import diagnostics
    work = tempfile.mkdtemp(prefix='kodi-report-')
    try:
        log = diagnostics.export(Path(shared), Path(xbmcvfs.translatePath('special://profile/')), xbmcvfs.translatePath('special://logpath/'), work)
        dest = build(str(log), summary, target_path(downloads()))
    except Exception as error:
        ui.message(t("That didn't work"), t('The report could not be saved (%s).') % type(error).__name__)
        return
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if ui.ask(t('Report saved'), t('Downloads › %s[CR]Nothing is sent anywhere.') % os.path.basename(dest), t('Close'), t('Open the folder')) and os.name == 'nt':
        os.startfile(os.path.dirname(dest))
