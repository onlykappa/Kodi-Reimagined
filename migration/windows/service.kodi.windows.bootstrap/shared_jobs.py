"""The shared background jobs a PC did not have, and the list of all of them.

The phones start their background jobs in the shared service.py. A PC runs runtime.py instead and never calls that service's run(), so a job added there reached the phones only
(Sir, 2026-12-30: "24 missing pieces"). JOBS below names every job once: what it does for a person, where the phones start it, where a PC starts it, and why when one side has none.
scripts/test_shared_jobs.py reads both services and fails when a job is not in this list, so a new one cannot be forgotten again.

The modules are the shared ones; only the few lines that hand them Kodi are here. runtime.py starts run() as one worker; each job then becomes a worker of its own there, with the same
retries and the same line in workers.json. The light ones that belong to a film start at once, the search for an open page after 10 s (at 50 a page opened soon after the start waited 38 s for it), everything else after 30 s, one after the other, and none while a film opens.
"""
import collections
import json
import time
from pathlib import Path

FIRST = 30          # s after the start before anything that costs something begins
GAP = 4             # s between two starts
OPENING = 45        # s a film may take to open: that long no job starts because of it
PAUSE_EVERY = 15    # s between two looks at Trakt's switches

# phones: how the shared service.py starts it, as written there. windows: 'file: words in it' under this folder, or () and a reason in `why`. when: s after the start (started here).
Job = collections.namedtuple('Job', 'name what phones windows why when work')


class Kit:
    """What a job may use. monitor waits while a page scrolls; gentle also steps aside while a page opens."""
    def __init__(self, xbmc, xbmcgui, xbmcvfs, xbmcaddon, monitor, profile, log):
        self.xbmc, self.xbmcgui, self.xbmcvfs, self.xbmcaddon = xbmc, xbmcgui, xbmcvfs, xbmcaddon
        self.profile, self.home = Path(profile), xbmcgui.Window(10000)
        self.state = str(self.profile / 'addon_data/service.kodi.ios.bootstrap')
        self.log = lambda text: log('Kodi Windows ' + text)
        self.monitor = self.gentle = monitor
        try:
            import give_way
            self.monitor = give_way.Scroll(monitor)
            self.gentle = give_way.Monitor(self.monitor, self.home)
        except Exception as error:
            self.log('jobs: pages do not hold them back (%s)' % type(error).__name__)

    def see(self, rule):
        return bool(self.xbmc.getCondVisibility(rule))

    def continue_store(self):
        """(module, read, write) of Continue Watching's list."""
        import importlib.util
        folder = Path(self.xbmcvfs.translatePath(self.xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path')))
        spec = importlib.util.spec_from_file_location('ios_continue', str(folder / 'resources/lib/ios_continue.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return (module,) + tuple(module.files(self.xbmcvfs))      # the one door: locked, and swapped in whole


def opening(kit, now=time.time):
    """A film was asked for and has no picture yet."""
    if kit.see('Player.HasVideo'):
        return kit.see('Player.Caching')
    if kit.see('Player.HasMedia'):
        return True
    try:
        return 0 <= now() - float(kit.home.getProperty('KodiIOS.OpenWanted') or 0) < OPENING
    except ValueError:
        return False


# --- the jobs ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def subtitle_check(kit):
    import subtitle_match
    subtitle_match.run(kit.xbmc, kit.xbmcgui, kit.monitor)


def continue_opens(kit):
    """The remembered link of a Continue Watching title that does not open: the same title is played afresh, from the same place (continue_watch.py has the PC's own rules)."""
    import continue_watch
    continue_watch.run(kit.xbmc, kit.xbmcgui, kit.xbmcvfs, kit.monitor, kit.continue_store()[0], kit.log)


def continue_pictures(kit):
    import continue_art
    continue_art.run(kit)


def game_reminders(kit):
    import native_notify
    import notices
    import sports_provider
    import sports_reminders
    from reimagined_words import t

    def notify(title, text, action):
        notices.add(kit.profile, 'general', title, text, action=action)      # on a PC this shows the card too
        if text == t('A source is ready. Tap to play.'):      # the one before the start was handed to Windows when the reminder was set
            native_notify.send(title, text, 0, native_notify.ident_for('sport-source', title))
    sports_reminders.watch(kit.xbmcvfs.translatePath('special://profile/'), sports_provider.get, notify, kit.gentle.waitForAbort, log=lambda text: kit.log('Sports ' + text))


def show_bell(kit):
    import anticipated
    import source_match
    anticipated.bell_service(kit.gentle, kit.profile, kit.home, kit.xbmc.getInfoLabel, source_match.tmdb_key)


def torrent_names(kit):
    import driveupload
    import notices
    import source_guard
    source_guard.run(kit.home, notices.torrent_list, driveupload.remove_torrent, lambda title, text: notices.add(kit.profile, 'problem', title, text), kit.monitor.waitForAbort)


def one_watch_history(kit):
    import watch_history_pause
    while True:
        watch_history_pause.apply(kit.state, log=kit.log)
        if kit.gentle.waitForAbort(PAUSE_EVERY):
            return


def drive_cache(kit):
    """The film blocks kept while a Drive film plays go when it stops, but not while a TV is fed from them. (The PC keeps the last film for an hour: drive_proxy.clear_cache.)"""
    import cast_cache
    import drive_proxy

    def on_a_tv():
        try:
            return 0 <= time.time() - float(kit.home.getProperty('kw.tv.beat') or 0) < 30      # playontv_ui writes it while it sends
        except ValueError:
            return False
    keep = cast_cache.Keep(on_a_tv, lambda: kit.xbmc.Player().isPlaying(), drive_proxy.clear_cache, kit.log)

    class Stopped(kit.xbmc.Monitor):
        def onNotification(self, sender, method, data):
            if method == 'Player.OnStop':
                keep.stopped()
    stopped = Stopped()      # noqa: F841 - held while this job runs
    while not kit.monitor.waitForAbort(cast_cache.RECHECK):
        keep.tick()


def transfer_speeds(kit):
    import debrid_drive
    import notices
    import prepare_downloads
    import transfer_history

    def read():
        try:
            torrents = notices.torrent_list()
        except Exception:
            torrents = []
        copies = debrid_drive.load(kit.profile)
        return transfer_history.activity(torrents, copies.get('current'), prepare_downloads.load(kit.profile).get('current'), copies.get('lanes'))
    transfer_history.watch(kit.profile, read, kit.gentle.waitForAbort)


def ready_links(kit):
    """The first Continue Watching titles keep their opening on disk, so the next press starts from there."""
    import link_warm
    import remote_media
    import resume_cache
    module, read, _ = kit.continue_store()

    def busy():
        return kit.see('Player.HasMedia') or opening(kit)

    def keep(url, size, fraction=None, seconds=None):
        began = kit.home.getProperty('KodiIOS.OpenWanted')
        return resume_cache.capture(url, fraction, lambda link: remote_media.Foreground(link), log=kit.log,
                                    stop=lambda: busy() or kit.home.getProperty('KodiIOS.OpenWanted') != began,
                                    idle=lambda: kit.xbmc.getGlobalIdleTime() >= resume_cache.IDLE_SECONDS, seconds=seconds)
    link_warm.watch(lambda: module.entries(module.load(read), 'all'), busy, kit.gentle.waitForAbort, kit.log, warm_it=keep)


def sources_ahead(kit):
    import search_ahead
    search_ahead.run(kit)


def one_pace(kit):
    import notices
    import onepace_show
    onepace_show.run(kit.gentle, kit.profile, lambda: True, lambda: True, lambda title, text: notices.add(kit.profile, 'drive', title, text), kit.log)


# --- the list ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _here(name, what, phones, when, work):
    return Job(name, what, phones, ('shared_jobs',), '', when, work)


def _both(name, what, phones, *windows):
    return Job(name, what, phones, windows, '', None, None)


def _phones(name, what, phones, why):
    return Job(name, what, phones, (), why, None, None)


def _pc(name, what, why, *windows):
    return Job(name, what, (), windows, why, None, None)


DRIVE = 'runtime.py: transfers.drive_uploads('       # the shared service's drive_uploads(): a PC runs it whole
JOBS = (
    # Started by run() below.
    _here('subtitle check', 'A wrong subtitle goes off, the right one of the same language comes on; a dubbed film gets its captions.', ('subtitle_match.run',), 0, subtitle_check),
    _here('continue guard', 'A Continue Watching title whose old link is dead opens with a fresh one, at the same place.', ('continue_guard_loop',), 0, continue_opens),
    _here('game reminders', 'The notice that a game has a source, and that it starts in 15 minutes.', ('sports_reminder_loop',), FIRST, game_reminders),
    _here('show bell', 'The bell and the next episode date on a show page.', ('anticipated.bell_service',), FIRST, show_bell),
    _here('torrent names', 'A torrent that turns out to be another film is stopped, and Notifications says so.', ('source_guard.run',), FIRST, torrent_names),
    _here('one watch history', "Trakt's own switches rest while Simkl is in use, and come back, also after a crash.", ('step watch history pause',), FIRST, one_watch_history),
    _here('drive cache', 'The space a Drive film took while it played is given back.', ('cast_cache_loop',), FIRST, drive_cache),
    _here('transfer speeds', 'The speed graph on the Transfers page.', ('transfer_history.watch',), 40, transfer_speeds),
    _here('ready links', 'The first Continue Watching titles start faster.', ('link_warm_loop',), 60, ready_links),
    _here('search ahead', 'Sources are looked for while a title page is open, so Play has them at once.', ('title_watch', 'copy_job'), 10, sources_ahead),
    _here('one pace', 'A notice for new One Pace episodes and dubs.', ('onepace_show.run',), 90, one_pace),

    Job('continue pictures', 'Continue Watching shows at once; the pictures it lacks come after it.', (), (), "The phones' listing asks for them itself, before the row shows.", 0, continue_pictures),

    # A PC has these another way.
    _both('downloads', 'Downloads to this device.', ('pc_downloads_loop',), DRIVE),
    _both('drive copies', 'Downloads through a debrid service to Google Drive.', ('debrid_loop', 'check_beside', 'repack_lane', 'scan_gate_poll', 'keep_copying'), DRIVE),
    _both('library lists', "Google Drive's and Premiumize's videos in the Library.", ('library_lists', 'premiumize_lists', 'premiumize_transfers_loop'), DRIVE),
    _both('library index', 'One Library list every page reads.', ('library_index.publish',), DRIVE),
    _both('drive film start', 'The start of a film is read before a TV asks for it.', ('remote_media.watch',), DRIVE),
    _both('log lines of drive', 'Lines for the log: which page changed, how many jobs, a job that hangs.', ('page_watch_loop', 'thread_census', 'loop_watchdog', 'interpreter_wait'), DRIVE),
    _both('saved links', 'Saved links are checked and stored on Google Drive.', ('saving.run_saving',), "runtime.py: ('saved_links',"),
    _both('drive films', 'Films from Google Drive play.', ('drive_proxy_loop',), "runtime.py: ('drive_proxy',"),
    _both('continue watching', 'The place in a film, and the remembered subtitle.', ('portrait.run_service',), "runtime.py: ('continue_watching',", "runtime.py: ('audio_language',"),
    _both('new episodes', 'New episodes of followed shows.', ('episode_watch_runtime.run',), "runtime.py: ('episode_watch',"),
    _both('setup card', 'What is still to be set up.', ('setup_card_loop',), "runtime.py: ('setup_status',"),
    _both('sound language', "The chosen language's sound track.", ('audio_language_loop',), "runtime.py: ('audio_language',"),
    _both('open times', 'How long a film took to open, for the log.', ('open_timing.watch',), "runtime.py: ('open_timing',"),
    _both('bell', 'The Notifications bell.', ('notices.publish',), "runtime.py: ('notifications',"),
    _both('slower while a film plays', 'Transfers give way to a film.', ('slowdown.watch',), "runtime.py: ('playback_pacing',"),
    _both('trakt', "Trakt's sync twice a day.", ('trakt_sync_loop',), "runtime.py: ('trakt_sync',"),
    _both('simkl', 'Simkl in step.', ('simkl_loops',), "runtime.py: ('simkl_sync',"),
    _both('next episode', 'The next episode by itself, and Still watching.', ('next_episode.play_after', 'ask', '_card_loop'), 'service.py: next_after.start('),
    _both('lost stream', 'A film whose source stops sending goes on by itself, at the same place.', ('lost_stream_loop',), 'service.py: next_after.start('),
    _both('provider check', 'The first look at which sources work.', ('provider_autocheck.run',), 'service.py: provider_autocheck.run'),
    _both('sports data', "Games and scores, and the clubs' pictures.", ('sports_data_loop', 'sports_crest_warm.run'), 'service.py: sports_answer.run'),
    _both('sports sources', "A live game's sources, found ahead.", ('sports_prefetch_loop',), 'service.py: sports_prefetch.run'),
    _both('live', 'The Live tab and its first list.', ("lambda: xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tabs_sync)')", 'live_ahead'), 'service.py: target=start_live'),
    _both('library pages', 'An open Library page follows a finished download.', ('library_watch.run',), 'service.py: library_watch'),
    _both('trakt rows', "Trakt's rows on Home show once Trakt is signed in.", ('trakt_rows_loop',), 'service.py: def start_home_watch'),
    _both('update check', 'A quiet look for a newer app.', ('later',), 'service.py: target=updater.background'),
    _both('p2p buttons', 'Download follows debrid and the P2P switch.', ('_download_shown',), "runtime.py: ('p2p_look',"),
    _both('vpn', 'A hint when no VPN is seen.', ('step vpn look',), "runtime.py: ('vpn_reminder',"),
    _both('own add-ons', 'The add-ons this app mends stay mended.', ('pinned_loop',), 'service.py: kept_addons'),
    _both('first start', 'The welcome pages.', ('welcome', 'close_cover'), 'service.py: target=early_welcome'),
    Job('drive posters', 'Posters of new Drive titles are fetched ahead.', (), (DRIVE,), 'Written for the PC: it stands in the shared file and starts on Windows only.', None, None),

    # Phones only.
    _phones('seek bar pictures', 'Small pictures of the film over the seek bar.', ('thumb_strip_loop',), "Made by the iPhone's AirPlay framework; a PC has none, and its player shows no such card."),
    _phones('ends at', 'The end time under the finger while dragging.', ('ends_at_loop',), "The PC's player shows Kodi's own end time; nothing there reads this value."),
    _phones('network look', 'One log line of the TVs a phone can see.', ('network_scan_loop',), 'Only for the log, to build AirPlay on the phone. A PC finds its TVs in Play on TV.'),
    _phones('saturation', "A film's own saturation comes on with it.", ('step saturation',), "Kodi keeps it with the film's picture settings on a PC (saturation.py)."),
    _phones('ipad turn', 'An iPad shows its sideways or upright pages as it is held.', ('tablet_turn_loop',), 'A PC has one shape of page; the loop starts on iOS only.'),
    _phones('stay awake', 'iOS lets the app finish its transfers after it is left.', ('background.watch',), 'Windows does not stop an app that is not in front.'),
    _phones('details language', "Film details follow Kodi's language.", ('helper_language.watch',), "The PC's own language page changes it with the rest (reimagined_language.py)."),
    _phones('status file', 'The status of all transfers, written every second.', ('work_state.publish',), 'A PC works it out when a page opens (work_state.current); the bell has its own worker.'),
    _phones('upscale orders', "AI Upscale's cancel and order.", ('upscale_control',), 'AI Upscale is off on a PC.'),
    _phones('airplay', 'The iPhone sends to a TV, and goes on with the next episode there.', ('airplay_diagnostics.watch', '_timeline_loop', 'airplay.relay', 'airplay_next.finished'),
            "Apple's own framework. A PC sends with playontv_ui.py."),
    _phones('stuck circle', 'A loading circle nobody takes away is closed.', ('busy_watchdog_loop',), 'Closing it by force can end Kodi on a PC; held_back.py and the loading card take care of it.'),
    _phones('torrent card', "Elementum's box as a card.", ('torrent_card_loop',), 'The PC draws its own loading card.'),
    _phones('add-on progress', "An add-on's install progress.", ('step install progress',), 'The PC reads it itself (ui/loadingcard.py).'),
    _phones('burst errors', "Elementum's own search says when sites fail.", ('step burst errors',), "The app's own search is used on a PC; Elementum's is not asked."),
    _phones('page covers', "The iPhone's tab bar comes back after a page.", ('step page cover tidy',), "A PC has no such tab bar."),
    _phones('trakt sign-in page', "Trakt's sign-in as our page.", ('step trakt page',), 'Done when the PC app is packed (patch_trakt).'),
    _phones('notification right', 'What iOS answered about notifications.', ('step notify status',), 'Windows asks no such question.'),
    _phones('phone log lines', 'Lines for the log of a phone: speed, scrolling, crashes.',
            ('jump_loop', 'scroll_probe.watch', '_show_times_loop', '_ui_guard', 'tmdb_probe.run', 'step diagnostics snapshot', 'step perf summary', 'step thread count', 'step run breadcrumb',
             'step ui probe'), 'Nothing a person sees. A PC has its own lines (input_feel, gpu_probe, open_timing).'),
    _phones('the one thread for steps', 'Runs the small steps above.', ('housekeeping.run', 'housekeeping.watch'), 'Each PC job is a worker of runtime.py.'),

    # A PC only.
    _pc('paused controls', "The film's controls stay while it is paused.", "The phone's player does this itself.", "runtime.py: ('osd_hold',"),
)


# --- the start ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def run(start, xbmc, xbmcgui, xbmcvfs, xbmcaddon, monitor, profile, log, jobs=JOBS, clock=time.monotonic):
    """start(name, work) makes a worker with retries (runtime.Supervisor.start). Returns only when Kodi closes."""
    kit = Kit(xbmc, xbmcgui, xbmcvfs, xbmcaddon, monitor, profile, log)
    began = clock()
    for job in sorted((j for j in jobs if j.work), key=lambda j: j.when):
        if job.when:
            while clock() - began < job.when or opening(kit):
                if kit.gentle.waitForAbort(1):
                    return
        try:
            start(job.name, lambda work=job.work: work(kit))
        except ValueError:      # this worker itself was started again: the job is running already
            continue
        if job.when and kit.gentle.waitForAbort(GAP):
            return
    kit.log('jobs: %d shared jobs started' % sum(1 for j in jobs if j.work))
    while not monitor.waitForAbort(60):
        pass
