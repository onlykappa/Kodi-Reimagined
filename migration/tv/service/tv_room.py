# SPDX-License-Identifier: GPL-2.0-or-later
"""Room in Kodi's list of labels, made once at the start.

Kodi 21.3 keeps every label that a page or a script ever asked for in one list. A script that asks for a new one makes that list longer on its own thread, without a lock.
When the list has no room left it moves in memory, and if the screen thread reads it at that moment Kodi is gone ("length_error", "bad_alloc"; seen on the desktop while
pages were opening). Any add-on can do it. So the list gets its room here, asked for on the screen thread itself, before the pages open: it need not move later."""
import json

LABELS = 8300       # more than 8192: the list then has room for 16384, several times what every page together uses
AT_ONCE = 700


def make(xbmc, log, labels=LABELS, at_once=AT_ONCE):
    for first in range(0, labels, at_once):
        names = ['Window(home).Property(tv.room.%d)' % n for n in range(first, min(first + at_once, labels))]
        xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'XBMC.GetInfoLabels', 'params': {'labels': names}}))
    log('Kodi TV: room made for labels')
