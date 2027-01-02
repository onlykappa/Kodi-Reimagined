"""Pixeldrain links we already know (a page link, or a file address), turned into a checked, playable file. No search, no account, no key, no setting.

A known link comes from a provider page (4KHDHub's button page, One Pace's watch page). Pixeldrain serves the file itself at /api/file/<id> with ranged reads,
and a free metadata answer at /api/file/<id>/info that says, before any byte is asked, whether the file still exists, its name, size and type, and whether
the host wants a captcha for it (a rate-limited or flagged file, which Kodi can never answer).
Failures are words, never an address. Python 3.8: nothing newer."""
import json
import re

HOSTS = r'pixeldrain\.(?:com|net|dev|org)'
_ID = r'[A-Za-z0-9]{3,32}'
_PAGE = re.compile(r'^https://(%s)/(?:u/|api/file/)(%s)(?:[/?#].*)?$' % (HOSTS, _ID))
VIDEO_TYPES = ('video/', 'application/octet-stream', 'application/x-matroska')


def parse_link(url):
    """(host, id) of a Pixeldrain file page (/u/<id>) or file address (/api/file/<id>), or None. Lists (/l/), other hosts and other schemes are not files."""
    found = _PAGE.match(str(url or '').strip())
    return (found.group(1), found.group(2)) if found else None


def is_pixeldrain(url):
    return parse_link(url) is not None


def file_url(url):
    """The address that serves the file itself (ranged), or '' when this is not a known Pixeldrain file link."""
    parsed = parse_link(url)
    return 'https://%s/api/file/%s?download' % parsed if parsed else ''


def info_url(url):
    parsed = parse_link(url)
    return 'https://%s/api/file/%s/info' % parsed if parsed else ''


OK, FAIL, UNKNOWN = 'ok', 'fail', 'unknown'


def _answer(state, why, name='', size=0, kind=''):
    return {'state': state, 'ok': state == OK, 'why': why, 'name': name, 'size': size, 'type': kind}


def parse_info(body):
    """The /info answer as {state, ok, why, name, size, type}.
    FAIL    : the host says no: success false (not found, forbidden), a captcha or rate-limit wall (availability), an abuse flag, a size under nothing, a clearly non-video type.
    UNKNOWN : the answer is readable but lacks what we need to judge (no size, no type), or is not JSON: the ranged read decides, it validates size and type itself.
    OK      : a video-like type and a size."""
    try:
        data = json.loads(body) if isinstance(body, (str, bytes)) else dict(body or {})
    except (ValueError, TypeError):
        return _answer(UNKNOWN, 'info not readable')
    if not isinstance(data, dict):
        return _answer(UNKNOWN, 'info not readable')
    if data.get('success') is False:
        return _answer(FAIL, 'file not found or refused')
    if str(data.get('availability') or '') or str(data.get('abuse_type') or ''):
        return _answer(FAIL, 'host wants a captcha, is limiting this file, or flagged it')
    name = str(data.get('name') or '')
    try:
        size = int(data.get('size') or 0)
    except (TypeError, ValueError):
        size = 0
    kind = str(data.get('mime_type') or '').strip().lower()
    if kind and not kind.startswith(VIDEO_TYPES):
        return _answer(FAIL, 'not a video', name, size, kind)
    if size < 0:
        return _answer(FAIL, 'bad size', name, 0, kind)
    if not size or not kind:
        return _answer(UNKNOWN, 'info lacks a size or a type', name, size, kind)
    return _answer(OK, '', name, size, kind)


def known(url, fetch, headers=None, gate=None):
    """Ask the free /info answer for a known link. -> parse_info dict plus 'url' (the file address). Never raises.
    A metadata-service failure (no answer, a timeout, a 5xx) is UNKNOWN: the file itself may still be fine, so the ranged read decides.
    Every explicit refusal stays FAIL: 401/403/404/429 and any other non-200 status, a challenge page, a captcha or rate wall, an abuse flag."""
    import free_http
    asked, target = info_url(url), file_url(url)
    if not free_http.allowed(gate):
        return dict(_answer(FAIL, 'free HTTP files not used'), url='')      # a direct entry point: no request unless the pathway is eligible
    if not asked:
        return dict(_answer(FAIL, 'not a pixeldrain file'), url='')
    try:
        response = fetch(asked, headers=dict(headers or {}, Accept='application/json')) or {}
    except Exception:       # noqa: BLE001 - no answer is "unknown", never an error for the scan
        return dict(_answer(UNKNOWN, 'info no answer'), url=target)
    status = response.get('status')
    reply_headers = response.get('headers') or {}
    if reply_headers.get('cf-mitigated') or (status in (200, 403, 503) and 'just a moment' in str(response.get('body') or '')[:2000].lower()):
        return dict(_answer(FAIL, 'info behind a challenge page'), url=target)
    if status is None or (isinstance(status, int) and 500 <= status <= 599):
        return dict(_answer(UNKNOWN, 'info status %s' % (status or 'none')), url=target)
    if status != 200:
        return dict(_answer(FAIL, 'info status %s' % status), url=target)
    out = parse_info(response.get('body') or '')
    out['url'] = target
    return out
