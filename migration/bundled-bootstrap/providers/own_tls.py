"""The TLS settings the stream sites are asked with.

Owner 2026-12-15 (PC build 153): college games had no streams. The same requests that give two 1080p streams from a normal Python answered "403 Forbidden" inside Kodi on Windows. The
sites (the nginx in front of crackstreams, the taifood issuer and the stream hosts) refuse a client whose cipher list looks like an old OpenSSL's whole default list, and Kodi's own
Python 3.8 offers exactly that. Measured outside Kodi with one change at a time: the default list 0 streams, a modern browser's list (AES-GCM and ChaCha20 first) 2 streams, TLS 1.2 only 2.
Windows only: the phone's Python is not touched.
"""
import os
import ssl

CIPHERS = ('TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256:ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:'
           'ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:ECDHE-RSA-AES128-SHA:ECDHE-RSA-AES256-SHA:AES128-GCM-SHA256:AES256-GCM-SHA384:'
           'AES128-SHA:AES256-SHA')
_CONTEXT = []


def context():
    """An SSL context with the browser-like cipher list on Windows, None elsewhere (callers then keep the library's default). Never raises."""
    if os.name != 'nt':
        return None
    if not _CONTEXT:
        try:
            ctx = ssl.create_default_context()
            ctx.set_ciphers(CIPHERS)
            _CONTEXT.append(ctx)
        except Exception:
            _CONTEXT.append(None)
    return _CONTEXT[0]


def handlers():
    """The extra urllib handlers for build_opener: an HTTPSHandler with that context, or nothing."""
    import urllib.request
    ctx = context()
    return [urllib.request.HTTPSHandler(context=ctx)] if ctx is not None else []
