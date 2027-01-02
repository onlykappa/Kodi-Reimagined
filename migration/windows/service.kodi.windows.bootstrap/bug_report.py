"""scrub(): takes sign-ins and keys out of a log line before it is shown on this PC (events_page.py, toast_watch.py). A file that leaves the PC is made by report_win.py, with the much
stricter rules of the shared add-on's report_privacy.py; this is not enough for that.

The shared redaction keeps e-mail addresses, which are how most sign-ins are named, and local network addresses, so both go here (2026-12-22)."""
import re

EMAIL = re.compile(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b')
LOCAL_IP = re.compile(r'\b(?:10|127|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2,3}\b')
LONG_SECRET = re.compile(r'\b[A-Za-z0-9_-]{32,}\b')        # a long run of letters and digits: an API key or token that escaped the shared rules
# a short piece of a key written after the word (beta 2: Elementum's "TMDB API key check passed, using key 1a2b3c4 ..." left 7 characters of the TMDb key)
KEYED = re.compile(r'(?i)\b(key|token|secret|password|passwd|apikey)(\W{1,3}(?:(?:is|was|=|:)\s*)?)(?:(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{6,}|[0-9a-f]{6,}\b)')


def scrub(text):
    text = EMAIL.sub('[e-mail removed]', text)
    text = LOCAL_IP.sub('[local address]', text)
    text = KEYED.sub(lambda m: m.group(1) + m.group(2) + '[key removed]', text)
    return LONG_SECRET.sub('[key removed]', text)
