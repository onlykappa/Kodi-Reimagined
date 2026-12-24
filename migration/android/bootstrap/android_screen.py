"""Android only: how tall the portrait pages are drawn, from the phone's own screen shape.

The pages are drawn 1080 wide. On the iPhone they are 2090 tall, the shape of its screen between the safe areas. Android screens differ (the
rig's Pixel 5 gives Kodi 1080 x 2195), and Kodi stretched the 2090 canvas over them: round pictures became ovals (rig run 51472991379).
android_payload.py puts this file in the bootstrap's library folder and makes portrait.py ask it. The pages are written on the phone at
first start, so each phone gets its own height. In the build there is no screen, and the iPhone's height is used.
"""
WIDTH, IPHONE = 1080, 2090
SHORTEST, TALLEST = 1920, 2520          # 16:9 to 21:9; anything else (tablets, unfolded phones) keeps the iPhone's shape for now


def canvas(width, height):
    """The canvas height for a screen, whichever way it is held."""
    try:
        short, long = sorted((int(width), int(height)))
    except (TypeError, ValueError):
        return IPHONE
    tall = round(WIDTH * long / short) if short > 0 else 0
    return tall if SHORTEST <= tall <= TALLEST else IPHONE


def height():
    try:
        import xbmc
        return canvas(xbmc.getInfoLabel('System.ScreenWidth'), xbmc.getInfoLabel('System.ScreenHeight'))
    except Exception:
        return IPHONE
