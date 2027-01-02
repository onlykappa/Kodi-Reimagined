"""Windows only: a web page that came where the film should be. PC 2026-12-23: with a VPN on, AllDebrid answered every read of a film's link with "200 OK" and a page that says
"Server not allowed ... If you use a vpn, please allow it here". The app kept that page as the opening of the film, so the film still did not open after the VPN was off, and Play on TV and
Continue only said that it did not work."""
import os
import re

SMALLEST = 1024 * 1024      # no film is this small
TITLE = 'Your VPN is blocked'
TEXT = 'The streaming service does not send this film over your VPN. Turn the VPN off while you watch, or allow it on the website of the service.'


def is_page(data):
    """True for the start of a web page (or an error text), which no video file has."""
    head = bytes(data or b'')[:512].lstrip(b'\xef\xbb\xbf \t\r\n').lower()
    return head.startswith((b'<!doctype', b'<html', b'<?xml', b'<head', b'<body', b'{"'))


def is_film(size, data=None, windows=None):
    """False when what a link gave cannot be a film. Always True on the phone, whose rules stay as they are."""
    if not (os.name == 'nt' if windows is None else windows):
        return True
    return size >= SMALLEST and not (data and is_page(data))


def blocked(link, open_url=None, timeout=6):
    """'vpn' when the link's server says it refuses the VPN, 'page' for any other page instead of the film, '' for a film or no answer. Nothing of the link is logged."""
    import urllib.parse
    import urllib.request
    import web_name
    address, _, tail = str(link or '').partition('|')
    if not address.startswith(('http://', 'https://')):
        return ''
    headers = {'Range': 'bytes=0-8191'}
    headers.update({k: v for k, v in urllib.parse.parse_qsl(tail)})
    try:
        with (open_url or urllib.request.urlopen)(web_name.request(address, headers=headers), timeout=timeout) as answer:
            data = answer.read(8192)
    except Exception:
        return ''
    if not is_page(data):
        return ''
    return 'vpn' if re.search(rb'\bvpn\b', data, re.I) else 'page'
