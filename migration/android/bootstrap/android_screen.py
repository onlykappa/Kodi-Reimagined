"""Android only: how tall the portrait pages are drawn, from the phone's own screen shape.

The pages are drawn 1080 wide. On the iPhone they are 2090 tall, the shape of its screen between the safe areas. Android screens differ (the
rig's Pixel 5 gives Kodi 1080 x 2195), and Kodi stretched the 2090 canvas over them: round pictures became ovals (rig run 51472991379).
android_payload.py puts this file in the bootstrap's library folder and makes portrait.py ask it. The pages are written on the phone at
first start, so each phone gets its own height. In the build there is no screen, and the iPhone's height is used.
"""
WIDTH, IPHONE = 1080, 2090
SHORTEST, TALLEST = 1920, 2520          # 16:9 to 21:9; anything else keeps the iPhone's shape; a tablet's page is tablet.py's


def canvas(width, height):
    """The canvas height for a screen, whichever way it is held."""
    try:
        short, long = sorted((int(width), int(height)))
    except (TypeError, ValueError):
        return IPHONE
    tall = round(WIDTH * long / short) if short > 0 else 0
    return tall if SHORTEST <= tall <= TALLEST else IPHONE


def density(java=None):
    """Dots per inch as Android uses them now, with the person's own choice in the display settings; None when it cannot be asked. tablet.py needs it. Android's Java says it:
    the command `wm` answers only the computer's shell, and `getprop` knows the maker's number, not the person's."""
    try:
        if java is None:
            import android_java
            java = android_java.Java(android_java.kodis_env())
        with java:
            import android_java
            resources = java.call(android_java.application(java), 'getResources', '()Landroid/content/res/Resources;')
            return java.number(java.call(resources, 'getConfiguration', '()Landroid/content/res/Configuration;'), 'densityDpi') or None
    except Exception:
        return None


def height():
    try:
        import xbmc
        return canvas(xbmc.getInfoLabel('System.ScreenWidth'), xbmc.getInfoLabel('System.ScreenHeight'))
    except Exception:
        return IPHONE
