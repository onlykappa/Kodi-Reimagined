"""Resolve a verified torrent through the signed-in debrid services (AllDebrid, TorBox), without Drive.

debrid_pick runs the whole resolve on the first usable service and, when that service is down, refused or rejects the account, on the next one
(the same item, nothing for the person to do). A torrent the service itself could not fetch is not retried elsewhere."""
import time
import alldebrid
import backup_playback


def _note(log,text):
    try:log(text)
    except Exception:pass


def _look(api,code,fraction,words):
    """One line on what the service says: its words, percent, peers and speed (fields it does not send are left out)."""
    magnet=getattr(api,'last_magnet',None) or {}
    parts=['status=%s'%(words or code),'%d%%'%int(fraction*100)]
    for key,name in (('seeders','seeders'),('peers','peers')):
        if magnet.get(key) not in (None,''):parts.append('%s=%s'%(name,magnet.get(key)))
    speed=magnet.get('downloadSpeed')
    if isinstance(speed,(int,float)):parts.append('speed=%.1f MB/s'%(speed/1048576.0))
    return ' '.join(parts)


def _discard(api,ident,note=None):
    """Real-Debrid and Premiumize keep every torrent the app adds in the account's list: one the app did not use is removed so the list does not fill up. AllDebrid and TorBox have no discard (nothing changes for them)."""
    drop=getattr(api,'discard',None)
    if drop is None:return
    drop(ident)
    if note:note('removed from the account (not used)')


COOL_SECONDS=60
_cooling={}


def cooled(name,clock=time.monotonic):
    _cooling[name]=clock()+COOL_SECONDS


def cooling(name,clock=time.monotonic):
    return clock()<_cooling.get(name,0)


def _add(api,name,digest,request,clock=time.monotonic):
    """api.add. While a play on a phone is streaming, AllDebrid's cooldown answer ends the adds to that service: the next ones are refused here, without asking, for COOL_SECONDS.
    It is raised as a Busy "refused", so another signed-in service takes over. Downloads and Windows add as before."""
    if not request.get('streaming'):return api.add(digest)
    busy=alldebrid.Busy(alldebrid.t(alldebrid.ERRORS[alldebrid.COOLDOWN]))
    busy.kind,busy.code='refused',alldebrid.COOLDOWN
    if cooling(name,clock):raise busy
    try:return api.add(digest)
    except alldebrid.Problem as error:
        if getattr(error,'code',None)!=alldebrid.COOLDOWN:raise
        cooled(name,clock)
        raise busy


def kick(candidate,request,token,pool=None,log=lambda text:None):
    """Only start the service fetching a torrent it does not hold (add, no waiting): called for the best few sources the moment a play starts, so the fetch runs while the person
    picks a quality and the race that follows finds it under way. The same torrent added twice is one torrent on the service."""
    import provider_fallback
    if not provider_fallback.verified([candidate],request,candidate.get('provider')):return False
    digest=backup_playback.verify_torrent(candidate)
    import debrid_pick
    pool=pool if pool is not None else debrid_pick.services(alldebrid_token=token)
    if not pool:return False
    began=time.monotonic()
    ident,ready=_add(pool[0].make(),pool[0].name,digest,request)
    _note(log,'fetch %s [%s %s %s peers]: started before the quality was chosen, %s (+%.1fs)'%(pool[0].label,candidate.get('site') or candidate.get('provider') or '?',candidate.get('quality') or '?',candidate.get('seeders') or 0,'stored already' if ready else 'not stored',time.monotonic()-began))
    return True


def probe(candidate,request,token,pool=None):
    """Whether the service already holds this torrent: it is added (no waiting) and the service's own `ready` answer is read, which is how it says "stored already" (owner log
    588ec98e: a stored 1080p came back ready in 0.3 s while three unstored ones were waited for 25 s each). True stored, False not stored (the service has started fetching it,
    as kick does), None when it cannot be asked."""
    import provider_fallback
    if not provider_fallback.verified([candidate],request,candidate.get('provider')):return None
    digest=backup_playback.verify_torrent(candidate)
    import debrid_pick
    pool=pool if pool is not None else debrid_pick.services(alldebrid_token=token)
    if not pool:return None
    api=pool[0].make()
    ident,ready=_add(api,pool[0].name,digest,request)
    if not ready:_discard(api,ident)       # a torrent the service does not hold is not left in the account of a service that keeps them
    return bool(ready)


def _choose(files,candidate,request):
    """alldebrid.pick, but a stored collection that stands for one film (pack_rule, `file`) gives only a file that names this film: the largest file may be another one."""
    import provider_fallback,source_match
    kind='episode' if request.get('media_type')=='episode' else 'movie'
    if kind=='movie' and candidate.get('file'):
        exp=provider_fallback.expected(request)
        files=[f for f in files if source_match.check(f[0].rsplit('/',1)[-1],exp)[0]]
    return alldebrid.pick(files,kind,request.get('season'),request.get('episode'),offset=request.get('absolute_base'),
                          expected=request.get('expected'),release=candidate.get('name') or '')


def size_inside(candidate,request,pool):
    """The size of the asked episode's or film's file in a torrent the service holds, or 0 (not in it, or not held). Nothing is fetched (pack_rule)."""
    service=next(s for s in pool if s.name==candidate.get('cache_service'))
    api=service.make()
    digest=backup_playback.verify_torrent(candidate)
    look=getattr(api,'look',None)      # Real-Debrid: ready or not is learned here, and nothing stays in the account
    if look is not None:inside=look(digest)
    else:
        ident,ready=_add(api,service.name,digest,request)
        inside=api.files(ident) if ready else []
    picked=inside and _choose(inside,dict(candidate,file=True),request)
    return int(picked[0][1] or 0) if picked else 0


def _dead(error):
    """An answer about this very torrent (backup_links.about_torrent)."""
    error.about_torrent=True
    return error


def resolve(candidate, request, token, cancel=lambda:False, api=None, clock=time.monotonic,
            sleep=time.sleep, timeout=90, pool=None, log=lambda text:None, progress=None, stall=None):
    """`progress(label, fraction)` is told how far the service's own fetch has got (Transfers and the bell show "Real-Debrid is fetching it \u00b7 37%"); `stall` is how many seconds
    the fetch may go without moving before the source is given up (the same "Choose another source" message as a failed one); a fetch that keeps moving is waited for."""
    import provider_fallback
    if not provider_fallback.verified([candidate],request,candidate.get('provider')):
        raise ValueError('Source does not match this title')
    digest=backup_playback.verify_torrent(candidate)
    end=clock()+timeout
    def check(label='AllDebrid'):
        if cancel():raise provider_fallback.Canceled('Source search canceled')
        if clock()>=end:raise TimeoutError('%s is still fetching this version. Try again later.'%label)
    check()
    def through(api,label,name='debrid'):
        began=clock()
        ident,ready=_add(api,name,digest,request)
        who='%s %s %s peers'%(candidate.get('site') or candidate.get('provider') or '?',candidate.get('quality') or '?',candidate.get('seeders') or 0)
        note=lambda text:_note(log,'fetch %s [%s]: %s (+%.1fs)'%(label,who,text,clock()-began))
        note('added, %s'%('stored already' if ready else 'not stored, the service has to fetch it'))
        shown,last=None,began
        best=[-1.0,began]
        try:
            while not ready:
                check(label)
                code,fraction,words=api.status(ident)
                if progress:
                    try:progress(label,fraction)
                    except Exception:pass
                if fraction>best[0]+0.005:best[:]=[fraction,clock()]
                elif stall and code<alldebrid.READY and clock()-best[1]>=stall:
                    _discard(api,ident,note)
                    raise _dead(RuntimeError('%s could not fetch this version. Choose another source.'%label))
                mark=(code,words,int(fraction*100)//5)
                if mark!=shown or clock()-last>=5:     # every change, and at least every 5 s: a stall shows as the same line repeating
                    shown,last=mark,clock()
                    note(_look(api,code,fraction,words))
                if code>=alldebrid.FAILED:
                    _discard(api,ident,note)
                    raise _dead(RuntimeError('%s could not fetch this version. Choose another source.'%label))
                ready=code==alldebrid.READY
                if not ready:sleep(.5)
        except BaseException as error:
            if stall and isinstance(error,TimeoutError):_discard(api,ident,note)     # a download gives the source up for the next one: it is not left in the account
            note('stopped: %s'%type(error).__name__)
            raise
        note('ready')
        check(label)
        kind='episode' if request.get('media_type')=='episode' else 'movie'
        inside=api.files(ident)
        picked=_choose(inside,candidate,request)
        if not picked:
            note('no file in it is the %s asked for (%d files)'%('episode' if kind=='episode' else 'film',len(inside)))
            _discard(api,ident,note)
            raise _dead(ValueError('This version has no matching video'))
        check(label)
        url,_,_=api.unlock(picked[0][2])
        check(label)
        return url
    if api is not None:return through(api,'AllDebrid')
    import debrid_pick
    pool=pool if pool is not None else debrid_pick.services(alldebrid_token=token)
    if candidate.get('file'):pool=[s for s in pool if s.name==candidate.get('cache_service')] or pool      # a pack is ready at this service only: another one would fetch all of it
    if not pool:pool=debrid_pick.services(alldebrid_token=token or 'unset')   # a caller that passed a key means AllDebrid is signed in
    return debrid_pick.attempt(pool,lambda service:through(service.make(),service.label,service.name),log)[1]
