"""Android: what the downloads do, in Android's own notification area while Kodi is not in front (board v1.5/mobile-15; plan "Android background downloads").

The trial on Android 11 passed on 2026-12-31 (run 53051569739), so scripts/android_payload.py packs it and plugs it in (NOTICES there): download_notice.py sends through send()
(what ended), a thread of the service is run() (what is going on, and the question below), and a download a person starts says wanted(). android_downloads.py is not in the app yet.

Two sources, both the app's own: the status model says what runs and waits (this phone, Google Drive, Premiumize), and download_notice says what ended, a season once.
One notice for each download, changed in place. Kodi in front: none at all, the app has its own. What Android's download service fetches (android_downloads.py) has
Android's own notice, so there is none of ours beside it.

What Android does not allow:
  - Android 13 and newer shows nothing of ours until the person has said yes to Android's own question "Allow notifications?". Sir, 2026-12-31: asked once, at the first download,
    and never again after a no. Python cannot ask (it touches Kodi's window): our Kodi library does (ReimaginedNotices, migration/android/kodi/android_ask.py). Without that
    library nothing is asked and nothing shown. Older than 8: nothing either. All of it is silent, and the download goes on.
  - Android may stop Kodi when it is not in front. A notice about something that moves therefore goes by itself after GONE seconds without news.
Never in the log: a title. Never in a notice: a link."""
import os
import re
import threading
import time
import zlib

import device_words
import transfer_rows
from reimagined_words import t

GONE = 60           # seconds without news: Android takes the notice away
FRESH = 20          # the same words again, so that it stays
PACE = 5            # not more often than this for one download
LOOK = 1            # seconds between two looks whether Kodi is in front
READ = 3            # seconds between two looks at the downloads, only while it is not
TRIES = 5           # Android failed so often without a notice getting through: no more until Kodi starts again
CHANNEL = 'downloads'
EXTRA = 'reimagined.notice'                       # what a tapped notice brings along: the page it opens
RUNNING, ENDED = 'running', 'history'             # the two tabs of Transfers
KINDS = ('down', 'copy')
WISH, ANSWER, BUILTIN = 'Reimagined.NoticesWanted', 'Reimagined.Notices', 'ReimaginedNotices'      # Home's property: a download began; the library's answer; its command
ASKED = 'android-notices-asked'                   # this file in the app's folder: the question was there, whatever was said
ANSWERS = ('asked', 'allowed', 'older')           # of the library: it need not be asked again
PATIENCE, STALE = 10, 120                         # seconds for the library's answer; so long after the download began it is no longer asked
SAVED = ('Saved to this PC', 'Already on this PC', 'In Premiumize cloud', 'Saved to Google Drive')      # as Windows says them; anything else is a failure
LINK = re.compile(r'\w+://\S+')
ICONS = {'moving': 0x01080081, 'waiting': 0x0108008a, 'full': 0x0108008a, 'done': 0x01080082, 'failed': 0x01080078}      # Android's own: stat_sys_download, stat_sys_warning, stat_sys_download_done, stat_notify_error


def words(job):
    """(icon, title, text, percent) of a download that runs or waits, None for one that needs no notice (paused by the person, or in line). percent None: no bar, -1: not known."""
    state, hold, name = job.get('state'), job.get('hold'), str(job.get('title') or '')
    pct = max(0, min(100, int(float(job.get('pct') or 0))))
    if not name or job.get('kind') not in KINDS:
        return None
    if hold == 'room':
        return 'full', t('Paused: not enough room'), t('%s is at %d%%. Free some space to go on.') % (name, pct), None
    seen = transfer_rows.describe(job)
    if hold or state == 'waiting_network':
        return 'waiting', name, _join(str(job.get('line') or t('Paused')), '%d%%' % pct if pct else ''), None
    if state not in ('running', 'slowed'):
        return None
    there = '' if seen['dest'] == 'pc' else seen['dest_name']
    if seen['cloud']:
        return 'moving', name, _join(seen['pct_text'], seen['words']), pct if pct else -1
    known = pct > 0 or seen['total'] > 0
    if not known:
        return 'moving', name, _join(str(job.get('line') or ''), there), -1
    return 'moving', name, _join('%d%%' % pct, seen['done_text'], t('%s left') % seen['left_text'] if seen['left_text'] else '', there), pct


def _join(*parts):
    return ' \u00b7 '.join(part for part in parts if part)


def _clean(text):
    return LINK.sub('', str(text or '')).strip()[:300]


def going(profile):
    """The downloads as the Transfers page has them."""
    import work_state
    return [job for job in (work_state.current(profile) or {}).get('jobs') or [] if job.get('kind') in KINDS]


def _tag(job):
    return 'job:%08x' % zlib.crc32(str(job.get('id') or job.get('hash') or job.get('title')).encode('utf-8'))


class Shade:
    """door: Phone below, or a made-up one. theirs(): {id: name} of the downloads that are with Android's download service (android_downloads.Hands.names)."""

    def __init__(self, door, theirs=dict, clock=time.monotonic, log=lambda text: None):
        self.door, self.theirs, self.clock, self.log = door, theirs, clock, log
        self.lock, self.up, self.failed = threading.RLock(), {}, 0      # up: {tag: [words, when, page, swiped away]}
        self.told = set(self._handed().values())      # names Android itself speaks of

    # --- Android may fail at any time: that is never the download's trouble

    def _safe(self, does, otherwise):
        if self.failed >= TRIES:
            return otherwise
        try:
            return does()
        except Exception as error:      # noqa: BLE001
            self.failed += 1
            if self.failed == TRIES:
                self.log('Android notices: off, %s' % type(error).__name__)      # never its words: they can hold a title
            return otherwise

    def _handed(self):
        try:
            return dict(self.theirs())
        except Exception:      # noqa: BLE001
            return {}

    def front(self):
        return self._safe(self.door.front, True)      # not known: as if it were, so nothing is shown

    # --- what is going on

    def round(self, jobs):
        """One look at the downloads while Kodi is not in front."""
        with self.lock:
            if not self._safe(self.door.allowed, False):
                return
            handed = self._handed()
            self.told |= set(handed.values())
            now, there, seen = self.clock(), self._safe(self.door.shown, None), set()
            for job in jobs:
                tag, ident = _tag(job), str(job.get('id') or '')
                if ident not in handed:
                    self.told.discard(str(job.get('title') or ''))      # tried again, by Kodi itself
                said = words(job)
                if not said or ident in handed and said[0] != 'full':
                    continue
                seen.add(tag)
                self._show(tag, said, now, there)
            for tag in [tag for tag, held in self.up.items() if held[2] == RUNNING and tag not in seen]:
                self._hide(tag)

    def _show(self, tag, said, now, there):
        icon, title, text, percent = said
        said, stays = (icon, _clean(title), _clean(text), percent), icon == 'full'      # a full phone is full without Kodi too
        held = self.up.get(tag)
        if held:
            old, when, _, swiped = held
            age, same = now - when, old[0] == icon
            if there is not None and tag not in there and age > 1 and (stays or age < GONE - 1):
                swiped = held[3] = True      # a person took it away
            if same and (swiped or age < (PACE if old != said else FRESH) or stays and old == said):
                return      # taken away, it comes back only when something else is the matter
        if self._out(tag, *said, page=RUNNING, seconds=0 if stays else GONE):
            self.up[tag] = [said, now, RUNNING, False]

    def _out(self, tag, *said, **more):
        def does():
            self.door.show(tag, *said, **more)
            self.failed = 0
            return True
        return self._safe(does, False)

    def _hide(self, tag):
        self.up.pop(tag, None)
        self._safe(lambda: self.door.hide(tag), None)

    # --- what ended (in the place of native_notify.send, which Android does not have)

    def send(self, head, text, when=0, ident=''):
        """True when Android has the notice. The words are those of the app's own notice, in the person's language."""
        with self.lock:
            head, text = _clean(head), _clean(text)
            if not (head or text) or when and float(when) > time.time() + 1:      # Kodi cannot leave one with Android for later
                return False
            if text.endswith(t(device_words.here('Not enough free space on this PC.'))):
                return False      # round() has it, for as long as it is true
            if self.front() or not self._safe(self.door.allowed, False):
                return False
            failed = head not in [t(device_words.here(words_)) for words_ in SAVED]
            if not failed and self._android_said_it(text):
                return False
            tag = 'end:' + str(ident or zlib.crc32((head + text).encode('utf-8')))
            if not self._out(tag, 'failed' if failed else 'done', head, text, None, page=ENDED, seconds=0):
                return False
            self.up[tag] = [None, self.clock(), ENDED, False]
            return True

    def _android_said_it(self, text):
        name, _, rest = text.partition(' \u00b7 ')
        if any(told and (text == told or text.startswith(told + ' \u00b7 ')) for told in self.told):
            return True
        return not re.match(r'S\d+ ?E\d+', rest) and any(re.match(r'S\d+ ?E\d+', told[len(name) + 3:]) for told in self.told if told.startswith(name + ' \u00b7 '))      # a season

    # --- Kodi is in front again

    def back(self):
        """All of ours go. -> the page of the notice that was tapped, '' when Kodi was opened in another way."""
        with self.lock:
            tapped = [held[2] for tag, held in list(self.up.items()) if self._safe(lambda tag=tag: self.door.tapped(tag), False)]
            for tag in list(self.up):
                self._hide(tag)
            return tapped[0] if tapped else ''

    def begin(self):
        """Once, as Kodi starts: what an ended Kodi left standing goes. -> the page of the notice that opened Kodi, or ''."""
        with self.lock:
            self._safe(self.door.hide_all, None)
            page = self._safe(self.door.opened_by, '')
            return page if page in (RUNNING, ENDED) else ''

    def end(self):
        """Kodi closes in good order: what was moving stands still now. What ended, and a full phone, stay true."""
        with self.lock:
            for tag in [tag for tag, held in self.up.items() if held[2] == RUNNING and held[0][0] != 'full']:
                self._hide(tag)


# --- Android's question "Allow notifications?"

def wanted(request=None):
    """A download goes into the list (own_download, hosted_download). One that began by itself (`auto`) asks nothing. Only says so: the service asks, and the download never waits."""
    try:
        if not (request or {}).get('auto'):
            import xbmcgui
            xbmcgui.Window(10000).setProperty(WISH, '1')
    except Exception:      # noqa: BLE001
        pass


class Question:
    """Asked once in the life of this app, by the service, at the first download a person starts. home: Kodi's window 10000. command(text) runs a built-in. busy(): not now."""

    def __init__(self, allowed, home, command, busy, folder, clock=time.monotonic, log=lambda text: None):
        self.allowed, self.home, self.command, self.busy, self.clock, self.log = allowed, home, command, busy, clock, log
        self.mark = os.path.join(str(folder), ASKED)
        self.over, self.since, self.sent = os.path.exists(self.mark), None, None

    def look(self, front):
        if self.over or not self.home.getProperty(WISH):
            return
        now = self.clock()
        if self.sent is not None:
            answer = self.home.getProperty(ANSWER)
            if answer in ANSWERS:
                self._done(answer)
            elif answer or now - self.sent >= PATIENCE:
                self._later(answer or 'no answer')
            return
        self.since = now if self.since is None else self.since
        if now - self.since > STALE:
            return self._later('too late')
        if not front or self.busy():
            return
        try:
            if self.allowed():
                return self._done('allowed')
        except Exception:      # noqa: BLE001 - the library looks for itself
            pass
        self.home.clearProperty(ANSWER)
        self.sent = now
        self.command(BUILTIN)

    def _done(self, answer):
        self.over = True
        self.home.clearProperty(WISH)
        self.log('Android notices: question %s' % answer)
        try:
            with open(self.mark, 'w', encoding='utf-8') as stream:
                stream.write(answer)
        except OSError:      # not again until Kodi starts anew
            pass

    def _later(self, why):
        """Nothing was asked: the next download may."""
        self.since = self.sent = None
        self.home.clearProperty(WISH)
        self.log('Android notices: not asked, %s' % why)


SHADE = []      # the service's one


def send(head, text, when=0, ident=''):
    return SHADE[0].send(head, text, when, ident) if SHADE else False


def watch(shade, wait, jobs, open_page, question=None):
    """Until `wait(seconds)` says that Kodi ends. jobs(): going(profile). open_page(page): Transfers, on that tab, once Home is there."""
    SHADE[:] = [shade]
    page = shade.begin()
    if page:
        open_page(page)
    away, read = False, 0.0
    while not wait(LOOK):
        front = shade.front()
        if question:
            question.look(front)
        if front:
            if away:
                away, page = False, shade.back()
                if page:
                    open_page(page)
            continue
        if away and shade.clock() - read < READ:
            continue
        away, read = True, shade.clock()
        try:
            shade.round(jobs())
        except Exception as error:      # noqa: BLE001 - the list is being written, or worse: the next look
            shade.log('Android notices: %s' % type(error).__name__)
    shade.end()


def page_command(page):
    return 'RunScript(service.kodi.ios.bootstrap,transfers%s)' % (',history' if page == ENDED else '')


def run(xbmc, xbmcgui, profile, folder, wait, ready, log):
    """The service's thread, until Kodi ends. folder: the app's own. ready(): the set-up is over, a page can be opened."""
    def open_page(page):
        log('Android notices: a tap opens %s' % page)
        once_ready(page_command(page))

    def once_ready(command):
        for _ in range(300):
            if ready() and not xbmc.getCondVisibility('Window.IsActive(startup)'):
                break
            if wait(1):
                return
        xbmc.executebuiltin(command)
    import android_updates
    if android_updates.closed_by_android(folder):
        log('Android closed Kodi for its install switch: Check for updates opens again')
        once_ready('RunScript(service.kodi.ios.bootstrap,check_updates)')
    phone = Phone()
    busy = lambda: bool(xbmc.getCondVisibility('Player.HasVideo | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel) | Window.IsActive(virtualkeyboard)'))
    watch(Shade(phone, log=log), wait, lambda: going(profile), open_page, Question(phone.allowed, xbmcgui.Window(10000), xbmc.executebuiltin, busy, folder, log=log))


class Phone:
    """The real door. Each call may raise. Works from any of Kodi's Python threads."""

    BUILDER, MANAGER = 'android/app/Notification$Builder', 'android/app/NotificationManager'
    ONCE, ONLY_LOOK, ANEW, FIXED = 0x40000000, 0x20000000, 0x10000000, 0x04000000      # PendingIntent.FLAG_ONE_SHOT, _NO_CREATE, _CANCEL_CURRENT, _IMMUTABLE
    FROM_RECENTS = 0x00100000                                                          # Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY

    def __init__(self, env=None):
        import android_java
        self.java, self.env, self.held, self.ready = android_java, env or android_java.kodis_env, {}, False      # held: {tag: what a tap uses up}

    def _open(self):
        return self.java.Java(self.env())      # the way in belongs to the thread, so it is asked for each time

    def _manager(self, java):
        return java.call(self.java.application(java), 'getSystemService', '(Ljava/lang/String;)Ljava/lang/Object;', 'notification')

    def front(self):
        kind = 'android/app/ActivityManager$RunningAppProcessInfo'
        with self._open() as java:
            state = java.new(kind)
            java.static_do('android/app/ActivityManager', 'getMyMemoryState', '(L%s;)V' % kind, state)
            return java.number(state, 'importance') == 100      # IMPORTANCE_FOREGROUND; another app, or the screen is locked: a higher number

    def allowed(self):
        with self._open() as java:
            manager = self._manager(java)
            if not self.ready:      # Android older than 8 has no channels: that is an error here, and so no notices
                channel = java.new('android/app/NotificationChannel', '(Ljava/lang/String;Ljava/lang/CharSequence;I)V', CHANNEL, t('Downloads'), 2)      # IMPORTANCE_LOW: no sound
                java.call(manager, 'createNotificationChannel', '(Landroid/app/NotificationChannel;)V', channel)
                self.ready = True
            return bool(java.call(manager, 'areNotificationsEnabled', '()Z'))

    def _tap(self, java, tag, page, flags):
        """What a tap does: it opens Kodi as its icon does, and is used up. Asked with ONLY_LOOK it is nothing once it has been used."""
        app = self.java.application(java)
        package = java.text(java.call(app, 'getPackageName', '()Ljava/lang/String;'))
        packages = java.call(app, 'getPackageManager', '()Landroid/content/pm/PackageManager;')
        intent = java.call(packages, 'getLaunchIntentForPackage', '(Ljava/lang/String;)Landroid/content/Intent;', package)
        java.call(intent, 'putExtra', '(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;', EXTRA, page)
        return java.static('android/app/PendingIntent', 'getActivity', '(Landroid/content/Context;ILandroid/content/Intent;I)Landroid/app/PendingIntent;',
                           app, zlib.crc32(tag.encode()) & 0x7fffffff, intent, flags | self.ONCE | self.FIXED)

    def show(self, tag, icon, title, text, percent, page, seconds):
        gives = ')L%s;' % self.BUILDER
        with self._open() as java:
            if tag not in self.held:
                self.held[tag] = java.hold(self._tap(java, tag, page, self.ANEW))
            build = java.new(self.BUILDER, '(Landroid/content/Context;Ljava/lang/String;)V', self.java.application(java), CHANNEL)
            moving = percent is not None
            for name, signature, *values in (
                    ('setSmallIcon', '(I', ICONS[icon]), ('setContentTitle', '(Ljava/lang/CharSequence;', title), ('setContentText', '(Ljava/lang/CharSequence;', text),
                    ('setSubText', '(Ljava/lang/CharSequence;', t('Downloads')), ('setOnlyAlertOnce', '(Z', 1), ('setOngoing', '(Z', int(moving)), ('setAutoCancel', '(Z', 1),
                    ('setContentIntent', '(Landroid/app/PendingIntent;', self.held[tag])):
                java.call(build, name, signature + gives, *values)
            if moving:
                java.call(build, 'setProgress', '(IIZ' + gives, 100, max(0, percent), int(percent < 0))
            else:      # a long line is whole when it is opened
                style = java.new('android/app/Notification$BigTextStyle')
                java.call(style, 'bigText', '(Ljava/lang/CharSequence;)Landroid/app/Notification$BigTextStyle;', text)
                java.call(build, 'setStyle', '(Landroid/app/Notification$Style;' + gives, style)
            if seconds:
                java.call(build, 'setTimeoutAfter', '(J' + gives, int(seconds * 1000))
            java.call(self._manager(java), 'notify', '(Ljava/lang/String;ILandroid/app/Notification;)V', tag, 1, java.call(build, 'build', '()Landroid/app/Notification;'))

    def shown(self):
        """The tags of ours that stand there now."""
        with self._open() as java:
            rows = java.items(java.call(self._manager(java), 'getActiveNotifications', '()[Landroid/service/notification/StatusBarNotification;'))
            return {java.text(java.call(row, 'getTag', '()Ljava/lang/String;')) for row in rows}

    def hide(self, tag):
        with self._open() as java:
            held = self.held.pop(tag, None)
            if held:
                java.let_go(held)
            java.call(self._manager(java), 'cancel', '(Ljava/lang/String;I)V', tag, 1)

    def hide_all(self):
        with self._open() as java:
            for tag in list(self.held):
                java.let_go(self.held.pop(tag))
            java.call(self._manager(java), 'cancelAll', '()V')

    def tapped(self, tag):
        if tag not in self.held:
            return False
        with self._open() as java:
            return not self._tap(java, tag, '', self.ONLY_LOOK).at      # our hold keeps it alive, so it is gone only when it was used

    def opened_by(self):
        """The page a tapped notice asked for when it started Kodi, '' otherwise. Said once."""
        with self._open() as java:
            app = self.java.application(java)
            loader = java.call(app, 'getClassLoader', '()Ljava/lang/ClassLoader;')      # Kodi's own classes are not found from a Python thread otherwise
            name = java.text(java.call(app, 'getPackageName', '()Ljava/lang/String;')) + '.Main'
            kind = java.call(loader, 'loadClass', '(Ljava/lang/String;)Ljava/lang/Class;', name)
            main = java.static_thing(kind, 'MainActivity', 'L%s;' % name.replace('.', '/'))
            if not main.at:
                return ''
            intent = java.call(main, 'getIntent', '()Landroid/content/Intent;')
            if not intent.at or java.call(intent, 'getFlags', '()I') & self.FROM_RECENTS:
                return ''
            page = java.text(java.call(intent, 'getStringExtra', '(Ljava/lang/String;)Ljava/lang/String;', EXTRA))
            java.call(intent, 'removeExtra', '(Ljava/lang/String;)V', EXTRA)
            return page
