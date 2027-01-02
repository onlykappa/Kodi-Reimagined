"""RunScript(service.kodi.ios.bootstrap,open_url,url=<address>): opens the address in Safari (native_open.py). The Google Drive sign-in dialog's "Open link" button runs it."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))
import native_open


def run(xbmc=None, argv=None):
    if xbmc is None:
        import xbmc
    args = dict(a.split('=', 1) for a in (sys.argv[1:] if argv is None else argv) if '=' in a)
    url = args.get('url', '')
    ok = native_open.open_url(url)
    xbmc.log('Kodi iOS open link: %s' % ('opened' if ok else 'not opened (no r9 framework, or not a web address)'), xbmc.LOGINFO)
    return ok


if __name__ == '__main__':
    run()
