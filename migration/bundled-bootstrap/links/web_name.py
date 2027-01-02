"""The app's own name on every request it sends to a server on the internet. Without one Python says "Python-urllib", and a file host behind Cloudflare answers that with
403 (error 1010) in 0.1 s although the same file is given to anyone with a name (iPhone log bb2290cc, 2026-12-29). A name the caller or the link's own `|User-Agent=` set is kept,
devices at home get none, and a real refusal stays a refusal: this is our own name, never a browser's. test_web_name.py finds a request without a name. Python 3.8."""
import ipaddress
import urllib.parse
import urllib.request

NAME = 'KodiReimagined'


def at_home(url):
    """This phone or PC, or a device on the home network."""
    try:
        host = (urllib.parse.urlsplit(url).hostname or '').lower()
    except ValueError:
        return False
    if not host or host == 'localhost' or host.endswith('.local'):
        return True
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return '.' not in host


def named(request):
    if not request.has_header('User-agent') and not at_home(request.full_url):
        request.add_header('User-Agent', NAME)
    return request


def request(url, data=None, headers=None, method=None):
    """urllib.request.Request with the name on it."""
    return named(urllib.request.Request(url, data=data, headers=headers or {}, method=method))


def urlopen(url, **kw):
    """urllib.request.urlopen for an address that is asked without any headers."""
    return urllib.request.urlopen(request(url) if isinstance(url, str) else named(url), **kw)
