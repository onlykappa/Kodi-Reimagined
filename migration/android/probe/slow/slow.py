"""Rig only, never shipped: a row with one trailer whose look-up takes 25 s, as the YouTube add-on's can (android_rig.trailer_back). What the look-up did stands in a file:
'began', and 'ended' only when nobody stopped this script by force."""
import sys
import time

import xbmcgui
import xbmcplugin
import xbmcvfs

handle, asked = int(sys.argv[1]), sys.argv[2]
if asked == '?list':
    row = xbmcgui.ListItem('Rig trailer', offscreen=True)
    row.setProperty('IsPlayable', 'true')
    xbmcplugin.addDirectoryItem(handle, sys.argv[0] + '?slow', row, False)
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)
else:
    with open(xbmcvfs.translatePath('special://temp/rig-trailer.txt'), 'w') as told:
        told.write('began\n')
        told.flush()
        for _ in range(50):
            time.sleep(.5)
        told.write('ended\n')
    xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem(offscreen=True))
