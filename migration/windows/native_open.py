"""Windows browser handoff for the application's existing OAuth dialogs."""
import os
from urllib.parse import urlsplit


def allowed(address):
    try:
        text=str(address or '')
        parsed=urlsplit(text)
        return parsed.scheme in ('https','http') and bool(parsed.hostname) and len(text)<600 and not any(ord(c)<33 for c in text)
    except ValueError:return False


def library(xbmcvfs=None):return True


def open_url(address):
    if not allowed(address):return False
    try:os.startfile(str(address));return True
    except OSError:return False
