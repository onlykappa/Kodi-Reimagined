"""Android: Play on TV without Apple's AirPlay framework (DEC-AND-008). The TV opens the video's own address, so it must be one it can reach.

A free channel plays here from a copy on the phone itself that is gone after 20 s (android_channel.py): the TV gets the channel's own address.
Added by scripts/android_payload.py; not in the iPhone app."""

CHANNEL = 'KodiIOS.Android.Channel'       # Home window property, set by live.py: the copy's address, a line break, the channel's own address
PHONE_ONLY = 'This video reaches Kodi through the phone, and a TV cannot open that yet. Videos from a debrid service and Live channels work.'


def address(playing, url, needs_phone, channel):
    """(address for the TV, whether only this phone can open it). channel: the CHANNEL property."""
    copy, _, own = (channel or '').partition('\n')
    if copy and own and (playing or '').split('|', 1)[0] == copy:
        return own.split('|', 1)[0], False
    return url, needs_phone
