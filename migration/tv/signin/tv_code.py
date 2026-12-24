# SPDX-License-Identifier: GPL-2.0-or-later
"""The picture a phone's camera reads on the sign-in pages. It is drawn here, on the TV: the address, which has the sign-in's own code in it, goes to nobody."""
import os
import struct
import sys
import time
import zlib

EDGE, DOT = 4, 10       # white dots around the code (the standard asks for four) and pixels per dot
PROPERTY = 'KodiTV.qr'


def matrix(address):
    try:
        import pyqrcode
    except ImportError:
        import xbmcaddon
        sys.path.append(os.path.join(xbmcaddon.Addon('script.module.pyqrcode').getAddonInfo('path'), 'lib'))
        import pyqrcode
    return [[bool(dot) for dot in row] for row in pyqrcode.create(address, error='M').code]


def png(rows, edge=EDGE, dot=DOT):
    side = len(rows) + 2 * edge
    white = [False] * side
    lines = [white] * edge + [[False] * edge + list(row) + [False] * edge for row in rows] + [white] * edge
    data = b''.join((b'\0' + b''.join((b'\0' if on else b'\xff') * dot for on in line)) * dot for line in lines)

    def chunk(name, body):
        return struct.pack('>I', len(body)) + name + body + struct.pack('>I', zlib.crc32(name + body))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', side * dot, side * dot, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(data, 9)) + chunk(b'IEND', b'')


def picture(address, folder=None):
    """A new picture for this address; '' when it cannot be made, and the page then shows the address in its place."""
    try:
        if not folder:
            import xbmcvfs
            folder = xbmcvfs.translatePath('special://temp/')
        for name in os.listdir(folder):
            if name.startswith('kodi-tv-qr-'):          # the last sign-in's
                os.remove(os.path.join(folder, name))
        path = os.path.join(folder, 'kodi-tv-qr-%d.png' % (time.time() * 1000))       # a new name each time: Kodi keeps pictures it has seen
        with open(path, 'wb') as out:
            out.write(png(matrix(address)))
        return path
    except Exception as error:
        try:
            import xbmc
            xbmc.log('Kodi TV: no picture for a sign-in address: ' + type(error).__name__, xbmc.LOGWARNING)
        except ImportError:
            pass
        return ''


def show(window, address):
    window.setProperty(PROPERTY, picture(address) if address else '')
