"""Video controls › Next Episode (owner, build 205: "i want a button at the top to watch next episode").

Kodi's playlist when it holds the next episode (a library show, an add-on that queued the season); otherwise the
next episode of the same show the way the owner starts episodes: TMDb Helper's play, which asks Umbrella (or the
player the owner chose) for a source. Umbrella and TMDb Helper play one episode at a time, with no playlist."""
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))
from reimagined_words import t

TMDB_PLAY = 'plugin://plugin.video.themoviedb.helper/?'


LIBRARY = 'plugin://plugin.video.kodi.ios.watch/?'
PLAYING = 'KodiIOS.Playing'   # set by the Library's player (ios_library.play_downloaded) for a downloaded copy


def playing_download(raw, file):
    """The Library's record of the downloaded episode Kodi is playing now, or None (another video, an old record)."""
    try:
        data = json.loads(raw or '{}')
    except ValueError:
        return None
    if not data.get('downloaded') or str(data.get('kind') or 'episode') != 'episode' or not data.get('show') or not data.get('path'):
        return None
    if file and file in (data.get('file'), data.get('path')):
        return data
    # Kodi can report the Library's own play link for a resolved item instead of the address it plays
    if 'action=library_play' in file and dict(urllib.parse.parse_qsl(file.split('?', 1)[-1])).get('path') == data.get('path'):
        return data
    return None


def library_episodes(rpc, show):
    """The show's downloaded episodes in the Library's own order (season pages in order, episodes within each): their play links.
    The show page with merge=1 lists phone and Drive copies together."""
    def listing(url):
        answer = rpc('Files.GetDirectory', {'directory': url, 'media': 'video', 'properties': ['file']}).get('result') or {}
        return answer.get('files') or []
    out = []
    for entry in listing(LIBRARY + urllib.parse.urlencode({'action': 'library', 'type': 'tv', 'show': show, 'merge': '1'})):
        url = str(entry.get('file') or '')
        if entry.get('filetype') == 'directory' and 'action=library' in url:
            out += [str(e.get('file') or '') for e in listing(url) if 'action=library_play' in str(e.get('file') or '')]
        elif 'action=library_play' in url:
            out.append(url)
    return list(dict.fromkeys(out))


def downloaded_next(urls, path):
    """The play link after the one whose copy is `path`; None when it is the last one, False when `path` is not in the list."""
    for n, url in enumerate(urls):
        query = dict(urllib.parse.parse_qsl(url.split('?', 1)[-1]))
        if query.get('path') == path:
            return urls[n + 1] if n + 1 < len(urls) else None
    return False


def downloaded_plan(rpc, playing):
    """('play', url, (season, episode)) for the next downloaded episode, (None, why) when there is none, or None when the Library could not say
    (the TMDb Helper way is used then)."""
    try:
        urls = library_episodes(rpc, playing['show'])
    except Exception:
        return None
    following = downloaded_next(urls, playing['path'])
    if following is False:
        return None
    if following is None:
        return None, t('That was the last downloaded episode.')
    query = dict(urllib.parse.parse_qsl(following.split('?', 1)[-1]))
    return 'play', following, (query.get('season') or '?', query.get('episode') or '?')


CONTINUE_STORE = 'special://profile/addon_data/plugin.video.kodi.ios.watch/continue.json'
BUSY = 'KodiIOS.NextEpisode.At'   # ISSUE-331: a second tap while the first is still starting does nothing
BUSY_SECONDS = 10
JUST_STOPPED = 120      # seconds the record of the episode that just ended still counts (current_entry)


def current_entry(data, item, now=time.time):
    """ISSUE-331: Continue Watching's entry for the playing episode (the chooser records each episode it starts), when it
    is this show's season/episode: it has the show's TMDb id and the player and version picked.
    When the episode has just ended, its record may have left the row already: the one kept by ios_continue.stopped serves for JUST_STOPPED seconds (2026-12-30: the next
    episode then stopped on the Stream or Download sheet)."""
    data = data or {}
    last = data.get('just_stopped') or {}
    recent = last if 0 <= now() - float(last.get('at') or 0) <= JUST_STOPPED else {}
    for item_key, entry in ((data.get('current'), (data.get('items') or {}).get(data.get('current')) or {}), (recent.get('key'), recent)):
        if entry.get('kind') != 'episode' or not str(entry.get('tmdb_id') or '').isdigit():
            continue
        try:
            same = (int(entry.get('season')), int(entry.get('episode'))) == (int(item.get('season')), int(item.get('episode')))
        except (TypeError, ValueError):
            return None
        if same:
            return dict(entry, key=item_key)
    return None


def aired_seasons(show):
    """ISSUE-341: {season: episodes aired} from TMDb's /tv/{id} answer (specials, season 0, left out). The season that is
    airing counts up to its last aired episode; later seasons count 0, so Next Episode never asks for one not out yet."""
    show = show or {}
    last = show.get('last_episode_to_air') or {}
    try:
        last_season, last_episode = int(last.get('season_number')), int(last.get('episode_number'))
    except (TypeError, ValueError):
        last_season = last_episode = None
    out = {}
    for s in show.get('seasons') or []:
        try:
            number, count = int(s.get('season_number')), int(s.get('episode_count') or 0)
        except (TypeError, ValueError):
            continue
        if number < 1:
            continue
        if last_season is not None:
            if number > last_season:
                count = 0
            elif number == last_season:
                count = min(count, last_episode) if count else last_episode
        out[number] = count
    return out


def next_of(season, episode, seasons=None):
    """(season, episode) to play after this one, or None after the last aired episode. Without the season sizes
    (TMDb not reachable) it is the next episode of the same season, as before."""
    if not seasons or episode < int(seasons.get(season) or 0):
        return season, episode + 1
    for later in sorted(n for n in seasons if n > season):
        if int(seasons[later] or 0) > 0:
            return later, 1
    return None


def plan(item, position, size, current=None, seasons=None):
    """('playlist', None) | ('play', url) | (None, why). item: Player.GetItem's item (type, showtitle, season, episode,
    uniqueid); position/size: the video playlist's; current: current_entry() for the playing episode, or None.
    ISSUE-331 (owner, build 486: Next Episode "seemed to lag out"; "it should only show up for tv shows and it should
    simply select the next episode"): the link carries ios_next=<the playing episode's key>, so the watch menu skips its
    question, plays a downloaded copy when there is one, else uses the same player as this episode and the version page
    picks the one closest to this episode's quality by itself."""
    if size and 0 <= position < size - 1:
        return 'playlist', None
    item = item or {}
    if str(item.get('type') or '') == 'movie':
        return None, t('This video is not an episode of a show.')
    show = str(item.get('showtitle') or '').strip()
    try:
        season, episode = int(item.get('season')), int(item.get('episode'))
    except (TypeError, ValueError):
        season = episode = -1
    if not show or season < 0 or episode < 0:
        return None, t('This video is not an episode of a show.')
    # ISSUE-341 (owner): after a season's last episode, the next season's first (seasons: aired_seasons()).
    following = next_of(season, episode, seasons)
    if following is None:
        return None, t('That was the last episode out so far.')
    if current and current.get('player') == 'own':
        # Played by our own pipeline: the next episode goes there too, with the same show title and year Continue Watching saved.
        return 'play', 'plugin://plugin.video.kodi.ios.watch/?' + urllib.parse.urlencode({
            'action': 'own_play', 'type': 'episode', 'tmdb': current['tmdb_id'], 'title': current.get('tvshowtitle') or show, 'year': current.get('year') or '',
            'season': following[0], 'episode': following[1]})
    query = {'info': 'play', 'tmdb_type': 'tv', 'season': following[0], 'episode': following[1]}
    ids = item.get('uniqueid') or {}
    # Umbrella and TMDb Helper tag an episode with its show's TMDb id under 'tvshow.tmdb'; a bare 'tmdb' may be the
    # episode's own id, so the show's title is used instead.
    if str(ids.get('tvshow.tmdb') or '').isdigit():
        query['tmdb_id'] = ids['tvshow.tmdb']
    elif current:
        query['tmdb_id'] = current['tmdb_id']   # the id Continue Watching saved: no search by name (slower, can miss)
    else:
        query['query'] = show
    if current and current.get('key'):
        query['ios_next'] = current['key']
    return 'play', TMDB_PLAY + urllib.parse.urlencode(query)


def show_seasons(item, current, timeout=4):
    """The playing show's aired season sizes from TMDb (TMDb Helper's key), or None when its id or TMDb is not there."""
    ids = (item or {}).get('uniqueid') or {}
    show = str(ids.get('tvshow.tmdb') or '') if str(ids.get('tvshow.tmdb') or '').isdigit() else str((current or {}).get('tmdb_id') or '')
    if not show.isdigit():
        return None
    try:
        import source_match
        import urllib.request
        import web_name
        key = source_match.tmdb_key()
        if not key:
            return None
        with web_name.urlopen('https://api.themoviedb.org/3/tv/%s?api_key=%s' % (show, key), timeout=timeout) as response:
            return aired_seasons(json.loads(response.read(1024 * 1024)))
    except Exception:
        return None


CLOSE_AFTER_STOP = ('movieinformation', 'contextmenu', 'selectdialog', 'okdialog', 'yesnodialog')


def spinner(xbmc, on):
    """The white loading circle over whatever is on screen, so the person can see Next Episode is working (owner, build 634 log 4c4cf619: "add the loading circle
    so people know its loading"). It stays until the next video plays (finish) or 45 s have gone."""
    try:
        if on:
            xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
        else:       # with its note: the quality card of the next episode may be opening behind the same circle (back_shield)
            try:
                import busy_hold
                import xbmcgui
                busy_hold.close_circle(xbmc, xbmcgui.Window(10000), 'busydialognocancel')
            except Exception:
                xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
    except Exception:
        pass


def tidy(xbmc):
    """Close what Kodi reopened when the old video stopped. Build 634 log 4c4cf619: stopping the video brought back the info page of a film the person had opened
    earlier (DialogVideoInfo, 'Madden'); it stayed over the next episode, a tap on the video landed on its Play button, TMDb Helper asked "Download or Stream" for
    the film and the empty box and the failed film play stopped the episode."""
    for name in CLOSE_AFTER_STOP:
        try:
            xbmc.executebuiltin('Dialog.Close(%s,true)' % name)
        except Exception:
            pass


def finish(xbmc, limit=45.0, step=0.3):
    """After PlayMedia: wait for a picture (at most `limit` s), close the stray pages again (the info page can come back when the new video opens) and the circle."""
    monitor = xbmc.Monitor()
    waited = 0.0
    try:
        while waited < limit and not monitor.waitForAbort(step):
            waited += step
            if xbmc.getCondVisibility('Player.HasVideo') and not xbmc.getCondVisibility('Player.Caching'):
                try:
                    if xbmc.Player().getTime() > 0.5:
                        break
                except Exception:
                    pass
        tidy(xbmc)
    finally:
        spinner(xbmc, False)


def release_drive_reads(xbmc, home):
    """After the old video is closed: let the Drive proxy answer again (cut_drive_reads makes it refuse for a few seconds). Never raises."""
    try:
        port = home.getProperty('KodiIOS.DriveProxy')
        if not port.isdigit():
            return False
        import os
        import sys
        lib = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib')
        if lib not in sys.path:
            sys.path.insert(0, lib)
        import drive_proxy
        return drive_proxy.ask_abort(int(port), release=True)
    except Exception:
        return False


def cut_drive_reads(xbmc, home):
    """Before the playing video is stopped: if it is a Drive copy read through the app's proxy, cut the proxy's upstream reads so Kodi's close does not wait
    on them (ISSUE-428, owner build 623 log 8c570737: the old video took 40 s to close, Kodi's cache stuck on Drive reads). Never raises."""
    try:
        if '127.0.0.1' not in str(xbmc.Player().getPlayingFile() or ''):
            return False
        port = home.getProperty('KodiIOS.DriveProxy')
        if not port.isdigit():
            return False
        import os
        import sys
        lib = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib')
        if lib not in sys.path:
            sys.path.insert(0, lib)
        import drive_proxy
        return drive_proxy.ask_abort(int(port))
    except Exception:
        return False


def wait_stopped(xbmc, limit=6.0, step=0.1):
    """Stop the video and wait until Kodi has no video player (True), at most limit seconds."""
    cut = False
    try:
        import xbmcgui
        cut = cut_drive_reads(xbmc, xbmcgui.Window(10000))
    except Exception:
        pass
    began = __import__('time').monotonic()
    stopped = _wait_stopped(xbmc, limit, step)
    if cut:
        release_drive_reads(xbmc, xbmcgui.Window(10000))
    try:
        xbmc.log('Kodi iOS Next Episode: old video %s after %.1f s' % ('closed' if stopped else 'still closing', __import__('time').monotonic() - began), xbmc.LOGINFO)
    except Exception:
        pass
    return stopped


def _wait_stopped(xbmc, limit=6.0, step=0.1):
    __import__('p2p_leave').stop(xbmc)      # a P2P film must not be stopped from a script: 59 s frozen
    waited = 0.0
    monitor = xbmc.Monitor()
    while waited < limit:
        if not xbmc.getCondVisibility('Player.HasVideo') and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
            monitor.waitForAbort(0.3)   # let the video window and its dialogs finish closing
            return True
        if monitor.waitForAbort(step):
            return False
        waited += step
    return False


def current_now(item):
    """Continue Watching's entry for the episode that plays, or None."""
    try:
        import xbmcvfs
        f = xbmcvfs.File(CONTINUE_STORE)
        try:
            return current_entry(json.loads(f.read() or '{}'), item)
        finally:
            f.close()
    except Exception:
        return None


def from_download(item):
    """Does a downloaded copy play? Its next downloaded episode needs no preparation."""
    import xbmcgui
    return bool(playing_download(xbmcgui.Window(10000).getProperty(PLAYING), str(item.get('file') or '')))


def play_after(item, told=lambda target: None):
    """Auto-play (binge.py): the episode `item` (Player.GetItem's) ran to its end, so there is no player to stop. The same choice as the button: a downloaded copy's next
    downloaded episode, else the same player the episode used (the own route), else TMDb Helper. Quiet when there is nothing next, except one short notice.
    told({'season', 'episode'} or {} when the target does not say) just before it starts, told(None) when nothing starts (airplay_next.expect)."""
    import time
    import xbmc
    import xbmcgui
    rpc = lambda method, params: json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    home = xbmcgui.Window(10000)
    try:
        if time.time() - float(home.getProperty(BUSY) or 0) < BUSY_SECONDS:
            told({})      # the button is starting it already
            return
    except ValueError:
        pass
    current = current_now(item)
    target = None
    mine = playing_download(home.getProperty(PLAYING), str(item.get('file') or ''))
    if mine:
        found = downloaded_plan(rpc, mine)
        if found and found[0] == 'play':
            target = found[1]
        elif found:
            xbmc.log('Kodi iOS Next Episode: %s' % found[1], xbmc.LOGINFO)
            told(None)
            return
    if target is None:
        how, what = plan(item, -1, 0, current, show_seasons(item, current))
        if how != 'play':
            xbmc.log('Kodi iOS Next Episode (auto): %s' % what, xbmc.LOGINFO)
            told(None)
            if what:
                xbmcgui.Dialog().notification(t('Next Episode'), what, xbmcgui.NOTIFICATION_INFO, 3000)
            return
        target = what
    home.setProperty(BUSY, str(time.time()))
    xbmc.log('Kodi iOS Next Episode: auto-play after the end', xbmc.LOGINFO)
    query = {}
    try:
        query = dict(urllib.parse.parse_qsl(target.split('?', 1)[1]))
        xbmcgui.Dialog().notification(t('Next Episode'), t('S%d, E%d') % (int(query['season']), int(query['episode'])), xbmcgui.NOTIFICATION_INFO, 2500)
    except (TypeError, ValueError, KeyError, IndexError):
        pass
    told(query)
    spinner(xbmc, True)
    tidy(xbmc)
    xbmc.executebuiltin('PlayMedia(%s)' % target)
    finish(xbmc)


def run():
    import xbmc
    import xbmcgui
    rpc = lambda method, params: json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    players = rpc('Player.GetActivePlayers', {}).get('result') or []
    video = [p['playerid'] for p in players if p.get('type') == 'video']
    if not video:
        return
    import time
    home = xbmcgui.Window(10000)
    try:
        if time.time() - float(home.getProperty(BUSY) or 0) < BUSY_SECONDS:
            xbmc.log('Kodi iOS Next Episode: already starting; this tap is ignored', xbmc.LOGINFO)
            return
    except ValueError:
        pass
    import binge      # its answer is filled from the player's labels when a PC says "unknown"
    item = binge.playing_item(rpc, video[0], ['showtitle', 'season', 'episode', 'uniqueid', 'file'])
    props = rpc('Player.GetProperties', {'playerid': video[0], 'properties': ['playlistid', 'position']}).get('result') or {}
    size = 0
    if props.get('playlistid', -1) >= 0:
        size = int((rpc('Playlist.GetProperties', {'playlistid': props['playlistid'], 'properties': ['size']}).get('result') or {}).get('size') or 0)
    current = None
    try:
        import xbmcvfs
        f = xbmcvfs.File(CONTINUE_STORE)
        try:
            current = current_entry(json.loads(f.read() or '{}'), item)
        finally:
            f.close()
    except Exception:
        current = None
    # Owner (2026-11-21): on a downloaded show Next Episode did nothing (build 619: Kodi's item had no show, season or episode, so plan() said
    # "not an episode"). A downloaded copy plays the next downloaded episode, in the Library's order, without TMDb or Umbrella.
    if not (size and 0 <= int(props.get('position', -1)) < size - 1):
        # Build 622 (owner: "next episode doesn't do anything"; log ac85bba1): a copy opened by Continue plays inside TMDb Helper, so Kodi's item is
        # TMDb Helper's link; the player's own file is the copy's address the Library recorded.
        try:
            playing_file = xbmc.Player().getPlayingFile()
        except Exception:
            playing_file = ''
        raw = home.getProperty(PLAYING)
        mine = playing_download(raw, str(item.get('file') or '')) or playing_download(raw, str(playing_file or ''))
        if mine:
            found = downloaded_plan(rpc, mine)
            if found and found[0] == 'play':
                home.setProperty(BUSY, str(time.time()))
                xbmc.log('Kodi iOS Next Episode: next downloaded episode S%sE%s of a downloaded show' % found[2], xbmc.LOGINFO)
                try:
                    xbmcgui.Dialog().notification(t('Next Episode'), t('S%s, E%s') % found[2], xbmcgui.NOTIFICATION_INFO, 2500)
                except Exception:
                    pass
                spinner(xbmc, True)
                wait_stopped(xbmc)
                tidy(xbmc)
                xbmc.executebuiltin('PlayMedia(%s)' % found[1])
                finish(xbmc)
                return
            if found:
                xbmc.log('Kodi iOS Next Episode: %s' % found[1], xbmc.LOGINFO)
                xbmcgui.Dialog().notification(t('Next Episode'), found[1], xbmcgui.NOTIFICATION_INFO, 3000)
                return
            xbmc.log('Kodi iOS Next Episode: the Library did not list this downloaded episode; trying TMDb Helper', xbmc.LOGINFO)
    how, what = plan(item, int(props.get('position', -1)), size, current, show_seasons(item, current))
    if how is None:
        xbmc.log('Kodi iOS Next Episode: %s (item: type %r, show %r, S%r E%r)' % (what, item.get('type'), bool(item.get('showtitle')), item.get('season'),
                                                                               item.get('episode')), xbmc.LOGINFO)
    if how:
        home.setProperty(BUSY, str(time.time()))
    if how == 'playlist':
        if __import__('p2p_leave').leaving(xbmc):      # its server lets go, or the switch hangs on a waiting read
            xbmc.executebuiltin('Playlist.PlayOffset(1)')      # playnext() from a script froze Kodi with a P2P film up (p2p_leave)
        else:
            xbmc.Player().playnext()
    elif how == 'play':
        target = dict(urllib.parse.parse_qsl(what.split('?', 1)[1]))
        xbmc.log('Kodi iOS Next Episode: %s S%02dE%02d via TMDb Helper' % (item.get('showtitle'), int(target['season']), int(target['episode'])), xbmc.LOGINFO)
        # Roadmap 2.9 (owner log e8ab5995 09:32:47): the source question opened while this video was still closing and
        # was dismissed 0.12 s later ("picked -1", "lib.player - Failure!"). Stop first, start once it has closed.
        try:
            xbmcgui.Dialog().notification(t('Next Episode'), t('S%d, E%d') % (int(target['season']), int(target['episode'])),
                                          xbmcgui.NOTIFICATION_INFO, 2500)
        except (TypeError, ValueError, KeyError):
            pass
        spinner(xbmc, True)
        stopped = wait_stopped(xbmc)
        xbmc.log('Kodi iOS Next Episode: current video %s' % ('closed' if stopped else 'still closing after 6 s'), xbmc.LOGINFO)
        tidy(xbmc)
        xbmc.executebuiltin('PlayMedia(%s)' % what)
        finish(xbmc)
    else:
        xbmcgui.Dialog().notification(t('Next Episode'), what, xbmcgui.NOTIFICATION_INFO, 3000)


if __name__ == '__main__':
    run()
