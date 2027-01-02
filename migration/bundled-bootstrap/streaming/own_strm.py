"""The game feed behind gostreameast.one / golygoals.com (cdn.strm-api.org), decoded by us. Kodi-free; tested in scripts/test_own_strm.py.

The feed answers `k1` + text. The text is reversed, each letter is swapped through a fixed 64 letter table (MIXED -> the base64 url alphabet), padded, and decoded;
the first 12 bytes are an AES-256-GCM nonce and the rest is ciphertext + 16 byte tag, key below. The plain answer is JSON: `matches`, each with `title`, `live`,
`starts_at`, `timestamp` and `streams` (each: language, embed_url, real_url, provider). The page's own script does the same; this is a small independent version
(pure Python, like own_taifood's ChaCha20: the phone's Python has no crypto package). The key and the table are read from the site's script and can change when the
site changes them: decode() then raises ValueError and the extractor gives no sources, which is a log line, never a broken page.
"""
import base64
import json

KEY = base64.b64decode('vqW3n/yB1R+GwSPc4kJs2dCkV7kRmXaNy3lQ/3XkHJI=')
MIXED = 'MiljRIn9PX1o63wGBYTtFsKmEkSur-pC_U02cvzAdy5e8ZqLDgJ4OhVN7QbHxfWa'
PLAIN = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
FEED = 'https://cdn.strm-api.org/api/v1/gsc/matches'
SITE = 'https://golygoals.com/'

# --- AES (encryption direction only: GCM uses it for the counter and the hash key) ---
def _build():
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ (q << 1 | q >> 7) & 0xFF ^ (q << 2 | q >> 6) & 0xFF ^ (q << 3 | q >> 5) & 0xFF ^ (q << 4 | q >> 4) & 0xFF
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox
_SBOX = _build()
_XT = [((i << 1) ^ 0x11B) & 0xFF if i & 0x80 else i << 1 for i in range(256)]


def _expand(key):
    words = [list(key[i:i + 4]) for i in range(0, len(key), 4)]
    nk = len(words)
    rcon = 1
    for i in range(nk, 4 * (nk + 7)):
        t = list(words[i - 1])
        if i % nk == 0:
            t = [_SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= rcon
            rcon = _XT[rcon]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        words.append([a ^ b for a, b in zip(words[i - nk], t)])
    return [sum(words[4 * r:4 * r + 4], []) for r in range(nk + 7)]


def _block(rounds, data):
    s = [a ^ b for a, b in zip(data, rounds[0])]
    last = len(rounds) - 1
    for r in range(1, last + 1):
        s = [_SBOX[b] for b in s]
        t = [0] * 16
        for c in range(4):
            for row in range(4):
                t[4 * c + row] = s[4 * ((c + row) % 4) + row]
        s = t
        if r != last:
            m = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                x = [_XT[v] for v in a]
                m += [x[0] ^ x[1] ^ a[1] ^ a[2] ^ a[3], a[0] ^ x[1] ^ x[2] ^ a[2] ^ a[3], a[0] ^ a[1] ^ x[2] ^ x[3] ^ a[3], x[0] ^ a[0] ^ a[1] ^ a[2] ^ x[3]]
            s = m
        s = [a ^ b for a, b in zip(s, rounds[r])]
    return bytes(s)


def _mul(x, y):
    z, v = 0, y
    for i in range(127, -1, -1):
        if (x >> i) & 1:
            z ^= v
        v = (v >> 1) ^ (0xE1 << 120) if v & 1 else v >> 1
    return z


def gcm_decrypt(key, nonce, data, aad=b''):
    """AES-GCM with a 12 byte nonce; `data` is ciphertext + 16 byte tag. ValueError when the tag does not match."""
    if len(nonce) != 12 or len(data) < 16:
        raise ValueError('bad length')
    body, tag = data[:-16], data[-16:]
    rounds = _expand(key)
    h = int.from_bytes(_block(rounds, bytes(16)), 'big')
    ghash = 0
    def feed(chunk):
        nonlocal ghash
        for i in range(0, len(chunk), 16):
            ghash = _mul(ghash ^ int.from_bytes(chunk[i:i + 16].ljust(16, b'\0'), 'big'), h)
    feed(aad)
    feed(body)
    feed(((len(aad) * 8) << 64 | len(body) * 8).to_bytes(16, 'big'))
    counter = int.from_bytes(nonce + b'\0\0\0\1', 'big')
    want = (int.from_bytes(_block(rounds, counter.to_bytes(16, 'big')), 'big') ^ ghash).to_bytes(16, 'big')
    diff = 0
    for a, b in zip(want, tag):
        diff |= a ^ b
    if diff:
        raise ValueError('tag mismatch')
    out = bytearray()
    for n in range((len(body) + 15) // 16):
        pad = _block(rounds, (int.from_bytes(nonce, 'big') << 32 | (2 + n)).to_bytes(16, 'big'))
        chunk = body[16 * n:16 * n + 16]
        out += bytes(a ^ b for a, b in zip(chunk, pad))
    return bytes(out)


def decode(text, key=KEY):
    """The feed's answer text -> the parsed JSON. ValueError (never anything else) when it cannot be read."""
    text = (text or '').strip()
    try:
        if not text.startswith('k1'):
            return json.loads(text)
        swap = {m: p for m, p in zip(MIXED, PLAIN)}
        plain = ''.join(swap[c] for c in reversed(text[2:])).replace('-', '+').replace('_', '/')
        raw = base64.b64decode(plain + '=' * (-len(plain) % 4))
        return json.loads(gcm_decrypt(key, raw[:12], raw[12:]).decode('utf-8'))
    except (KeyError, TypeError, UnicodeDecodeError, json.JSONDecodeError, base64.binascii.Error) as error:
        raise ValueError('feed could not be read: %s' % type(error).__name__)
