"""The taifood stream issuer many embed sites share (owner's link list, 2026-12-05): one POST asks for a fresh playlist address, the answer is a few bytes of a protobuf
whose payload is shifted printable ASCII, then base64, then ChaCha20-Poly1305 (the cipher key comes back in a response header). Readable protocol from the MIT-licensed
JetExtractors 3.3.35 (migration/own-extractors/ownextractors/util/taifood_mint.py and embedsportstop.py); this is our own small implementation with the decryption in pure
Python (RFC 8439), so it needs no crypto library on the phone. `post` is injected (tests); `mint` never raises, it returns '' when anything is off.

An address minted here is short-lived: ask again for every play and never keep one."""
import base64
import hmac
import re
import struct
import urllib.request
import web_name
from urllib.parse import urlsplit

HOST = 'https://streamer.st'      # the issuer's present name: taifood-blog.asia no longer exists (2026-12-27); same request, same key, same answer
HOSTS = ('streamer.st', 'taifood-blog.asia')       # names a site may still write in its frames
INDIANS_KEY = '18866ebec06934ba03ad3387e9fc9ebfbf2ea2d0e9305c86797b66c62ee4f8a5'    # the issuer's network-wide request key (public in the sites' own scripts)
TV_UA = 'Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/16.0 TV Safari/537.36'
DESKTOP_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36'

_MASK = 0xffffffff
_P1305 = (1 << 130) - 5
_CLAMP = 0x0ffffffc0ffffffc0ffffffc0fffffff


def _rol(x, n):
    return ((x << n) | (x >> (32 - n))) & _MASK


def _quarter(a, i, j, k, l):
    a[i] = (a[i] + a[j]) & _MASK; a[l] = _rol(a[l] ^ a[i], 16)
    a[k] = (a[k] + a[l]) & _MASK; a[j] = _rol(a[j] ^ a[k], 12)
    a[i] = (a[i] + a[j]) & _MASK; a[l] = _rol(a[l] ^ a[i], 8)
    a[k] = (a[k] + a[l]) & _MASK; a[j] = _rol(a[j] ^ a[k], 7)


def _block(key, nonce, counter):
    state = list(struct.unpack('<4I', b'expand 32-byte k')) + list(struct.unpack('<8I', key)) + [counter] + list(struct.unpack('<3I', nonce))
    work = state[:]
    for _ in range(10):
        _quarter(work, 0, 4, 8, 12); _quarter(work, 1, 5, 9, 13); _quarter(work, 2, 6, 10, 14); _quarter(work, 3, 7, 11, 15)
        _quarter(work, 0, 5, 10, 15); _quarter(work, 1, 6, 11, 12); _quarter(work, 2, 7, 8, 13); _quarter(work, 3, 4, 9, 14)
    return struct.pack('<16I', *((work[i] + state[i]) & _MASK for i in range(16)))


def _poly1305(message, key):
    r = int.from_bytes(key[:16], 'little') & _CLAMP
    s = int.from_bytes(key[16:], 'little')
    a = 0
    for start in range(0, len(message), 16):
        a = ((a + int.from_bytes(message[start:start + 16] + b'\x01', 'little')) * r) % _P1305
    return ((a + s) & ((1 << 128) - 1)).to_bytes(16, 'little')


def _pad(data):
    return b'\x00' * ((-len(data)) % 16)


def decrypt(key, nonce, data, aad=b''):
    """ChaCha20-Poly1305 (RFC 8439) authenticated decryption of ciphertext + 16 byte tag. ValueError when the tag does not match."""
    key, nonce, data, aad = bytes(key), bytes(nonce), bytes(data), bytes(aad)
    if len(key) != 32 or len(nonce) != 12 or len(data) < 16:
        raise ValueError('bad ChaCha20-Poly1305 input')
    body, tag = data[:-16], data[-16:]
    mac = _poly1305(aad + _pad(aad) + body + _pad(body) + struct.pack('<QQ', len(aad), len(body)), _block(key, nonce, 0)[:32])
    if not hmac.compare_digest(mac, tag):
        raise ValueError('ChaCha20-Poly1305 tag mismatch')
    out = bytearray(len(body))
    for offset in range(0, len(body), 64):
        mask = _block(key, nonce, offset // 64 + 1)
        for i, value in enumerate(body[offset:offset + 64]):
            out[offset + i] = value ^ mask[i]
    return bytes(out)


def issuer(url):
    """True for an address on one of the issuer's hosts."""
    return (urlsplit(str(url or '')).hostname or '').lower() in HOSTS


def ref_of(url):
    """The event reference in an issuer embed address (`/embed/<ref>`, `/embed-noads/<ref>`), '' for any other address."""
    match = re.search(r'/embed(?:-noads)?/(.+?)/?$', urlsplit(str(url)).path) if issuer(url) else None
    return match.group(1) if match else ''


def _varint(n):
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        out.append(byte | 0x80 if n else byte)
        if not n:
            return bytes(out)


def field(number, value):
    """One length-delimited protobuf field."""
    return bytes([(number << 3) | 2]) + _varint(len(value)) + value


def _first_field(content):
    i = 0
    while i < len(content):
        tag = content[i]; i += 1
        length = shift = 0
        while True:
            b = content[i]; i += 1
            length |= (b & 0x7F) << shift
            if not b & 0x80:
                break
            shift += 7
        value = content[i:i + length]; i += length
        if tag >> 3 == 1:
            return value
    raise ValueError('no cipher field')


def _unshift(data):
    return bytes(((b - 0x21 + 71) % 94) + 0x21 for b in data)


def open_answer(content, key):
    """The playlist address inside the issuer's answer (bytes) with the cipher key from its header (str); ValueError when anything does not fit."""
    raw = base64.b64decode(_unshift(_first_field(content)) + b'=' * 3)
    return decrypt(key.encode('utf-8'), raw[:12], raw[12:]).decode('utf-8').strip()


def real_post(url, data, headers, timeout=10):
    request = web_name.request(url, data=data, headers=headers, method='POST')
    import own_tls
    with urllib.request.urlopen(request, timeout=timeout, context=own_tls.context()) as answer:
        return answer.status, {k.lower(): v for k, v in answer.headers.items()}, answer.read(65536)


def _note(text):
    try:
        import xbmc
        xbmc.log(text, xbmc.LOGINFO)
    except Exception:
        pass


def mint(ref, post=real_post, host=HOST, key=INDIANS_KEY):
    """A fresh playlist address for an event reference (the path after /embed/ or /embed-noads/ of the issuer's embed page), or '' when the issuer will not give one."""
    headers = {'indians': key, 'content-type': 'application/octet-stream', 'origin': host, 'referer': host + '/', 'user-agent': DESKTOP_UA,
               'x-requested-with': 'XMLHttpRequest'}
    try:
        status, got, body = post(host + '/fetch', field(1, str(ref).encode()), headers)
        exposed = got.get('access-control-expose-headers')
        cipher_key = got.get(str(exposed).lower()) if exposed else None
        if status != 200 or not cipher_key:
            _note('taifood: no address (answer %s, key %s)' % (status, 'yes' if cipher_key else 'no'))
            return ''
        address = open_answer(body, cipher_key)
    except Exception as error:
        _note('taifood: no address (%s: %s)' % (type(error).__name__, str(getattr(error, 'reason', '') or error)[:60]))
        return ''
    return address if address.startswith('https://') and '.m3u8' in address and urlsplit(address).hostname else ''
