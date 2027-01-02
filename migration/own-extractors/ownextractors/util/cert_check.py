"""The one place where a site with a bad certificate may still be read.

Every request is made with the certificate check on (chain and host name). Only when that check itself fails, and only for a plain GET or HEAD that carries
no sign-in or key, the same request is sent once more without it: some stream hosts let their certificate run out. The second try is a session of its own,
so nothing stays unchecked, no cookie goes along or comes back, and it never follows a redirect to another host. In doubt the first answer stands.
The log and the error name the scraper only, never an address."""
import re
import ssl
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit

import requests
import urllib3
import xbmc
from requests.adapters import HTTPAdapter

from ..tools import debug_log

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)   # it would write the host into the log

REFUSED = "certificate not valid"
MAX_REDIRECTS = 5

_KEY_WORDS = re.compile(
    r"token|auth|key|secret|session|passw|pwd|cookie|credential|signature|signed|indians|jwt|csrf|xsrf|ticket|hmac|hash|expire", re.I)
_KEY_NAMES = {"t", "tk", "sig", "sign", "st", "e", "exp", "ck", "k", "h", "md5", "sid", "pass", "user", "username", "login", "mac", "code", "policy",
              "hdnts", "hdnea", "hdntl", "access", "wmsauthsign", "p"}
_ACCOUNT_PATHS = (re.compile(r"^/(?:live|movie|series|timeshift|hls)/[^/]+/[^/]+/"), re.compile(r"^/[^/]+/[^/]+/\d+(?:\.\w+)?$"))   # user and password (Xtream)

_MIXED = re.compile(r"(?=[A-Za-z]*\d)(?=\d*[A-Za-z])[A-Za-z0-9]{8,}")   # letters and digits in one piece: in a query that may be a key


def _opaque(text):
    """Looks like a token: a long run of characters that is no word, number or date."""
    whole = re.sub(r"\.\w{1,5}$", "", text)
    if len(whole) >= 20 and re.search(r"[a-z]", whole) and re.search(r"[A-Z]", whole) and re.search(r"\d", whole):
        return True
    for piece in re.split(r"[^A-Za-z0-9]+", whole):
        if len(piece) >= 16 and (re.search(r"\d", piece) and re.search(r"[A-Za-z]", piece) or re.search(r"[a-z][A-Z].*[a-z][A-Z]", piece)):
            return True
        if len(piece) >= 10 and re.search(r"[a-z]", piece) and re.search(r"[A-Z]", piece) and re.search(r"\d", piece):
            return True
        if len(piece) >= 32:
            return True
    return False


def _key_in_address(url, depth=0):
    parts = urlsplit(url)
    if parts.username or parts.password:
        return True
    path = unquote(parts.path)
    if any(rule.search(path) for rule in _ACCOUNT_PATHS) or any(_opaque(piece) or re.search(r"token|secret|[;=]", piece, re.I) for piece in path.split("/")):
        return True
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    if parts.query and not pairs:
        return True
    for name, value in pairs:
        if name.lower() in _KEY_NAMES or _KEY_WORDS.search(name) or _MIXED.search(name) or _opaque(value) or _MIXED.search(value):
            return True
        if "://" in value and (depth >= 2 or _key_in_address(value, depth + 1)):
            return True
    return False


def signed_in(method, url, headers, body=None):
    """Whether the request carries a sign-in or a key, or might. A body is never sent a second time, whatever is in it."""
    if (method or "").upper() not in ("GET", "HEAD") or body:
        return True
    for name, value in (headers or {}).items():
        name, value = str(name), value.decode("latin-1") if isinstance(value, bytes) else str(value)
        if _KEY_WORDS.search(name):
            return True
        if name.lower() in ("referer", "origin"):
            if _key_in_address(value):
                return True
        elif not re.match(r"user-agent$|accept|sec-", name, re.I) and _opaque(value):
            return True
    return _key_in_address(url)


def _certificate_failed(error):
    """Only a failed certificate check: not another TLS error, a timeout or a lost connection."""
    seen = 0
    while error is not None and seen < 8:
        if isinstance(error, ssl.SSLCertVerificationError) or type(error).__name__ == "CertificateError":      # urllib3 before 2 has its own for a wrong name
            return True
        inner = getattr(error, "reason", None)
        if not isinstance(inner, BaseException):
            inner = next((x for x in getattr(error, "args", ()) if isinstance(x, BaseException)), None)
        error, seen = inner, seen + 1
    return False


def _refused(request=None):
    return requests.exceptions.SSLError(REFUSED, request=request)


def _origin(url):
    parts = urlsplit(url)
    return parts.scheme.lower(), (parts.hostname or "").lower(), parts.port or {"https": 443, "http": 80}.get(parts.scheme.lower())


_said = set()


def _say(who):
    """Once for each scraper: a stream asks for a new piece every few seconds. Some stream proxies are named after their host: that is not logged."""
    who = who if re.match(r"^[\w -]+$", who or "") else "stream proxy"
    if who in _said:
        return
    _said.add(who)
    debug_log("[%s] certificate not valid, asked once more without the check" % who, xbmc.LOGWARNING)


def _unchecked_adapter(adapter):
    """A new adapter of the same kind (it looks like the same browser) with its own context, unchecked."""
    try:
        twin = type(adapter)()
        context = twin.poolmanager.connection_pool_kw.get("ssl_context")
        if context is not None:
            if context is adapter.poolmanager.connection_pool_kw.get("ssl_context"):
                raise ValueError("shared context")
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        return twin
    except Exception:
        return HTTPAdapter()


def _unchecked(session, request, options):
    once = requests.Session()
    once.trust_env = False
    once.mount("https://", _unchecked_adapter(session.get_adapter(request.url)))
    proxies = session.merge_environment_settings(request.url, dict(options.get("proxies") or {}), None, None, None)["proxies"]
    first, follow = _origin(request.url), options.get("allow_redirects", True)
    for _ in range(MAX_REDIRECTS + 1):
        response = once.send(request, verify=False, cert=None, proxies=proxies, timeout=options.get("timeout"), stream=bool(options.get("stream")),
                             allow_redirects=False)
        once.cookies.clear()
        target = once.get_redirect_target(response) if follow else None
        if not target:
            response.checked_by = once      # keeps the connection of a streamed answer
            return response
        target = urljoin(request.url, target)
        response.close()
        request = request.copy()
        request.url = target
        if _origin(target) != first or signed_in(request.method, request.url, request.headers):
            raise ValueError("redirect")
    raise ValueError("redirects")


def send(ask, session, who, method, url, **options):
    """`ask` is the session's own request method. The answer, or the error of the checked try."""
    options.pop("verify", None)
    try:
        return ask(method, url, **options)
    except requests.exceptions.SSLError as error:
        if not _certificate_failed(error):
            raise
        request = error.request      # the hop that failed; what came before it had a good certificate
    if request is None or session.auth or session.cert or options.get("auth") or options.get("cert") or signed_in(
            request.method, request.url, request.headers, request.body):
        raise _refused(request) from None
    _say(who)
    try:
        return _unchecked(session, request, options)
    except Exception:
        pass
    raise _refused(request)


def get(session, who, url, **options):
    return send(session.request, session, who, "GET", url, **options)


class CheckedSession(requests.Session):
    """A session for one scraper: its requests are checked, with the exception above."""

    def __init__(self, who):
        super().__init__()
        self.who = who

    def request(self, method, url, **options):
        return send(super().request, self, self.who, method, url, **options)


def strict(context):
    """Chain and host name. The list of issuers is the one requests uses: a phone has none of its own, and newer requests gives none to a made context."""
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    context.load_verify_locations(requests.certs.where())
    return context


def checked_context():
    return strict(ssl.create_default_context())


class _Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, request, follow, one_host):
        self.last, self.follow, self.one_host = request, follow, one_host

    def redirect_request(self, request, *args):
        if not self.follow:
            return None
        new = super().redirect_request(request, *args)
        if new is not None:
            if self.one_host and (_origin(new.full_url) != _origin(request.full_url) or signed_in(new.get_method(), new.full_url, dict(new.header_items()))):
                raise ValueError("redirect")
            self.last = new
        return new


def open_url(request, who, timeout, follow=True):
    """The same for a urllib Request."""
    handler = _Redirects(request, follow, False)
    try:
        return urllib.request.build_opener(urllib.request.HTTPSHandler(context=checked_context()), handler).open(request, timeout=timeout)
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as error:
        if not _certificate_failed(error):
            raise
    failed = handler.last
    if signed_in(failed.get_method(), failed.full_url, dict(failed.header_items()), failed.data):
        raise urllib.error.URLError(REFUSED)
    _say(who)
    context = checked_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _Redirects(failed, follow, True)).open(failed, timeout=timeout)
    except urllib.error.HTTPError:
        raise
    except Exception:
        pass
    raise urllib.error.URLError(REFUSED)
