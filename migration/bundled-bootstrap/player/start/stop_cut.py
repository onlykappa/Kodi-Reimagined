"""RunScript(service.kodi.ios.bootstrap,stop_cut): the player's Back button runs this beside PlayerControl(Stop). Owner log 57fb08b4 (build 1322): leaving a Drive movie froze the
screen for 2.3-3.1 s, because Kodi's close waited for the 4 MB Drive block still being read. The proxy's upstream reads are cut at once (as Next Episode already does), the close
finishes, and the proxy answers again. Not a Drive copy: nothing happens."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    import xbmc
    import xbmcgui
    import next_episode
    home = xbmcgui.Window(10000)
    began = time.monotonic()
    if not next_episode.cut_drive_reads(xbmc, home):
        return
    stopped = next_episode._wait_stopped(xbmc, 6.0, 0.1)
    next_episode.release_drive_reads(xbmc, home)
    xbmc.log('Kodi iOS stop: Drive reads cut, video %s after %.1f s' % ('closed' if stopped else 'still closing', time.monotonic() - began), xbmc.LOGINFO)


if __name__ == '__main__':
    main()
