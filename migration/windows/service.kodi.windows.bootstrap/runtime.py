"""Windows lifetime owner for unchanged shared application workers.

Does not execute the iOS launch function, portrait service or Apple native APIs.
Workers have independent retries; shutdown follows Kodi's monitor. Receipts contain
only worker names, state and exception classes, never account or media data.
"""
import importlib.util
import json
from pathlib import Path
import sys
import threading
import time
import traceback


class WorkerMonitor:
    """Cancel this service instance without changing Kodi's global abort state."""
    def __init__(self, kodi):self.kodi,self.stopping=kodi,threading.Event()
    def abortRequested(self):return self.stopping.is_set() or self.kodi.abortRequested()
    def cancel(self):self.stopping.set()
    def waitForAbort(self, seconds):
        end=time.monotonic()+seconds
        while not self.abortRequested():
            remaining=end-time.monotonic()
            if remaining<=0:return False
            if self.kodi.waitForAbort(min(.25,remaining)):return True
        return True


class Supervisor:
    CLOSING=2.0
    def __init__(self, monitor, report, log):
        self.monitor,self.report,self.log=monitor,report,log
        self.states={};self.threads=[];self.lock=threading.Lock();self.closed=False

    def mark(self,name,state,**fields):
        with self.lock:self.states[name]=dict(state=state,**fields)

    def start(self,name,work):
        with self.lock:
            if self.states.get(name,{}).get('state','failed_to_start')!='failed_to_start':raise ValueError('Duplicate worker')
            self.states[name]={'state':'starting'}
        def loop():
            failures=0
            while not self.monitor.abortRequested():
                self.mark(name,'running',retries=failures)
                try:
                    work()
                    if self.monitor.abortRequested():break
                    # An unexpectedly returned worker must not silently vanish.
                    raise RuntimeError('Worker returned before shutdown')
                except Exception as error:
                    failures+=1
                    self.mark(name,'retrying',retries=failures,error_type=type(error).__name__,
                        frames=[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name}
                                for f in traceback.extract_tb(error.__traceback__)[-4:]])
                    self.log('Windows worker %s failed: %s%s'%(name,type(error).__name__,''.join(' %s:%d'%(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(error.__traceback__)[-3:])))
                    if self.monitor.waitForAbort(min(300,30*2**min(failures-1,4))):break
            self.mark(name,'stopped')
        thread=threading.Thread(target=loop,name='Windows '+name,daemon=True)
        try:thread.start()
        except RuntimeError:
            self.mark(name,'failed_to_start');raise
        self.threads.append(thread)

    def run(self):
        try:
            while not self.monitor.waitForAbort(1):
                with self.lock:snapshot={k:dict(v) for k,v in self.states.items()}
                self.report(snapshot)
        finally:self.close()

    def close(self):
        """Once, and CLOSING seconds for all workers together: Kodi waits for this when it is closed. They are daemons; one that hangs is left behind."""
        if self.closed:return
        self.closed=True
        if hasattr(self.monitor,'cancel'):self.monitor.cancel()
        end=time.monotonic()+self.CLOSING
        for thread in list(self.threads):thread.join(timeout=max(0,end-time.monotonic()))
        with self.lock:snapshot={k:dict(v) for k,v in self.states.items()}
        self.report(snapshot)


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,str(path));module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module);return module


def run(root,profile,monitor,report):
    import xbmc,xbmcaddon,xbmcgui,xbmcvfs
    monitor=WorkerMonitor(monitor)
    shared=Path(root)/'addons/service.kodi.ios.bootstrap'
    sys.path.insert(0,str(shared/'resources/lib'))
    sys.path.insert(0,str(shared))
    import diagnostics,slowdown,notices
    log=lambda message:xbmc.log(message,xbmc.LOGINFO)
    diagnostics.configure(shared,profile)
    window=xbmcgui.Window(10000)
    # Module import defines the shared transfer workers; it does not call run().
    transfers=load('windows_shared_transfer_workers',shared/'service.py')
    import catalogue_service
    catalogues=catalogue_service.Service(str(profile),monitor.abortRequested)
    transfers.CATALOGUE_SERVICE=catalogues
    workers=Supervisor(monitor,report,log)
    def uploads():
        attempt=WorkerMonitor(monitor)
        try:transfers.drive_uploads(attempt,Path(xbmcvfs.translatePath('special://home/')),Path(profile))
        finally:attempt.cancel()  # shared child loops stop before the next attempt
    def proxy():
        import drivelibrary,drive_proxy
        while not monitor.abortRequested():
            drive,_=drivelibrary.client()
            if not drive:
                if monitor.waitForAbort(10):return
                continue
            def publish(port):
                if port:window.setProperty(drive_proxy.PROPERTY,str(port))
                else:window.clearProperty(drive_proxy.PROPERTY)
            try:
                drive_proxy.supervise(lambda port:drive_proxy.start(drive.token,port=port,
                    state_dir=Path(profile)/'addon_data/service.kodi.ios.bootstrap',log=log,
                    cache_dir=xbmcvfs.translatePath('special://temp/drive-playback-cache'),wifi_ok=lambda:True),
                    monitor.waitForAbort,publish,log)
            finally:publish(None)
            return
    def history():
        import portrait
        module=load('windows_continue',Path(root)/'addons/plugin.video.kodi.ios.watch/resources/lib/ios_continue.py')
        read,write=module.files(xbmcvfs)      # the one door to continue.json: locked, and swapped in whole
        def keep_opening(entry):
            # Item H: a stream that stopped keeps its opening (the blocks Kodi reads to open it and the ones around the resume point) on disk, so playing it again opens from disk, as on the phone.
            # A PC has no cellular link to spare: it counts as 'wifi'. The capture stops the moment a title is asked for or a video plays.
            import resume_cache,remote_media
            home=xbmcgui.Window(10000);began=home.getProperty('KodiIOS.OpenWanted')
            resume_cache.capture_later(entry,lambda link:remote_media.Foreground(link),kind=lambda:'wifi',log=lambda text:log('Kodi iOS '+text),
                                       stop=lambda:home.getProperty('KodiIOS.OpenWanted')!=began or xbmc.Player().isPlayingVideo(),idle=lambda:xbmc.getGlobalIdleTime()>=resume_cache.IDLE_SECONDS)
        tick=portrait.progress_tracker(xbmc.Player(),module,read,write,time.monotonic,log=log,on_stop=keep_opening)
        while not monitor.waitForAbort(1):tick()
        tick()
    def episodes():
        import episode_watch_runtime
        episode_watch_runtime.run(monitor,Path(profile),lambda:True)
    def setup():
        import setup_state
        setup_state.loop(xbmc,xbmcgui,xbmcaddon,xbmcvfs,monitor)
    def timing():
        # Item H (owner baseline 2026-12-14: Windows must log the same open line as the phone): 'Kodi iOS open timing' / 'open record' with the first picture, tap to playback clock moving.
        import open_timing,open_trace
        class FirstPicture(xbmc.Monitor):      # fast start: the one line of a play's steps, as the phones write it (open_trace)
            def onNotification(self,sender,method,data):
                if method=='Player.OnAVStart':
                    open_trace.finish(window,lambda:{'route':window.getProperty('KodiIOS.OpenRoute'),'uploads':bool(window.getProperty('KodiIOS.UploadsHeld')),
                                                     'p2p':bool(window.getProperty('IOSTorrent.Pct'))},log)
        first=FirstPicture() if hasattr(xbmc,'Monitor') else None      # noqa: F841 - held while this worker lives
        open_timing.watch(window,lambda:xbmc.getCondVisibility('Player.HasVideo + Player.Playing'),log,monitor.waitForAbort,
                          moving=lambda:xbmc.getCondVisibility('Player.Playing + !Player.Caching') and xbmc.Player().getTime()>0.4,
                          alive=lambda:xbmc.getCondVisibility('Player.HasVideo'),
                          probe=lambda:{'media':xbmc.getCondVisibility('Player.HasMedia'),'video':xbmc.getCondVisibility('Player.HasVideo')})
    def tracks_language():
        import audio_language
        audio_language.watch(xbmc,xbmcgui,xbmcvfs,monitor.waitForAbort,str(Path(profile)/'addon_data/service.kodi.ios.bootstrap'),lambda text:log('Kodi Windows '+text))
    def p2p_look():
        # P2P (boards settings-17 and 18): the Download buttons follow debrid and the switch, and a video that plays ends a title's wait for Try again.
        import p2p_switch,p2p_waiting
        while not monitor.abortRequested():
            p2p_switch.show_download(window=window)
            p2p_waiting.playing(bool(xbmc.getCondVisibility('Player.HasVideo')))
            if monitor.waitForAbort(3):return
    def trakt_sync():
        import trakt_twice
        trakt_twice.run(xbmc,monitor,str(Path(profile)/'addon_data/service.kodi.ios.bootstrap'),lambda text:log('Kodi Windows '+text))
    def simkl_sync():
        # Sir, 2026-12-27: Simkl keeps in step on the PC too. Only the sign-in file is looked at until it is signed in; signing in or out starts and stops it.
        import simkl_worker
        simkl_worker.run(xbmc,xbmcvfs,xbmcaddon,monitor,str(Path(profile)/'addon_data/service.kodi.ios.bootstrap'),log,
                         lambda head,text:notices.note('info',head,text),lambda error:log('Kodi Windows Simkl: %s'%type(error).__name__),first=45)
    def vpn_reminder():
        # Torrent add-ons the person installed ask before they look for a video with no VPN seen (board addon-windows-08): their few lines go in, and back after an update.
        import vpn_remind
        vpn_remind.watch(monitor,vpn_remind.reminders(xbmcvfs,lambda text:log('Kodi Windows '+text)))
    def osd_hold():
        # The video controls stay while the film is paused, whatever paused it (board player-01).
        import osd_keys
        osd_keys.hold(xbmc, monitor)
    def shared_jobs():
        import shared_jobs as jobs      # what the phones' service starts and this file did not; the list of all jobs is there
        jobs.run(workers.start,xbmc,xbmcgui,xbmcvfs,xbmcaddon,monitor,profile,log)
    def notifications():
        notices.publish(window,Path(profile),monitor.waitForAbort,lambda:xbmc.Player().isPlayingVideo())
    slowdown.configure(lambda:slowdown.play_reason(False,xbmc.getCondVisibility('Player.Caching'),
        xbmc.getCondVisibility('Player.HasVideo'),window.getProperty('KodiIOS.Open')))
    try:
        for name,work in [('transfers',uploads),('saved_links',lambda:catalogues.run(monitor.waitForAbort,log)),('drive_proxy',proxy),('continue_watching',history),
                          ('episode_watch',episodes),('setup_status',setup),('audio_language',tracks_language),
                          ('open_timing',timing),('notifications',notifications),('playback_pacing',lambda:slowdown.watch(monitor.waitForAbort,log=log)),
                          ('p2p_look',p2p_look),('trakt_sync',trakt_sync),('vpn_reminder',vpn_reminder),('simkl_sync',simkl_sync),('osd_hold',osd_hold),('shared_jobs',shared_jobs)]:
            workers.start(name,work)
        workers.run()
    finally:workers.close()
