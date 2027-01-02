"""Closes the connection Kodi's own paused player keeps to the film's server while that film goes to a TV (Sir's log 32bb906a, 2027-01-01: two sends stood at "0.0 of 38.0 MB").

The player's reading ahead already rests then (airplay.hold), but its connection stays open, unread, and a server that serves only one or two at a time leaves the TV's reader without a byte.
Kodi has no command for it. Its sockets are this very process's, so the one to the film's server is shut here. Kodi opens a new one by itself, at the place it stands, the moment it reads on
(CurlFile.cpp, FillBuffer: "Reconnect"); until then it has what the hold always leaves it, eight seconds of film and more.

iPhone and iPad only: no other Kodi has the hold, and without it the player would come back at once."""
import os
import socket
import stat
import sys

PORTS = {'http': 80, 'https': 443}


def plain(address):
    """An IPv4 address is one address, also when a socket names it the IPv6 way."""
    return address[7:] if address.lower().startswith('::ffff:') else address.split('%')[0]


def addresses(places, lookup=socket.getaddrinfo):
    """places: (host, port). Every address these names have now."""
    found = set()
    for host, port in places:
        try:
            found.update((plain(row[4][0]), port) for row in lookup(host, port, 0, socket.SOCK_STREAM))
        except OSError:
            pass
    return found


def most_files():
    try:
        import resource
        return min(4096, resource.getrlimit(resource.RLIMIT_NOFILE)[0])
    except Exception:
        return 1024


def shut(wanted, mine=(), most=None):
    """Shuts this process's connections to `wanted` that are not `mine` (their own side's address and port). Returns how many."""
    done = 0
    for number in range(3, most or most_files()):
        try:
            if not stat.S_ISSOCK(os.fstat(number).st_mode):
                continue
            copy = os.dup(number)      # Kodi goes on owning its own; the copy is closed here
        except OSError:
            continue
        try:
            link = socket.socket(fileno=copy)
        except OSError:
            os.close(copy)
            continue
        with link:
            try:
                peer, own = link.getpeername(), link.getsockname()
                if isinstance(peer, tuple) and (plain(peer[0]), peer[1]) in wanted and (plain(own[0]), own[1]) not in mine:
                    link.shutdown(socket.SHUT_RDWR)
                    done += 1
            except OSError:
                pass
    return done


def resting(xbmc, surely=False):
    """The player is paused and, as far as it says, has film in its memory: with none at all a closed connection would look like the film's end to it. Kodi also says 0 for a server that was slow,
    so after the first seconds of a send (`surely`) that no longer counts: the hold gives the player its eight seconds first."""
    return bool(xbmc.getCondVisibility('System.Platform.IOS + Player.Paused')) and (surely or xbmc.getInfoLabel('Player.CacheLevel').strip() != '0')


def cut(places, mine=(), surely=False):
    """How many connections of the paused player were closed; None where that is not done."""
    if sys.platform not in ('ios', 'darwin'):
        return None
    try:
        import xbmc
        return shut(addresses(places), mine) if resting(xbmc, surely) else None
    except Exception:
        return None
