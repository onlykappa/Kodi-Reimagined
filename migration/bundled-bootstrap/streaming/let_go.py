"""Back while a film is being found: our Play itself tells Kodi "nothing to play", at once. Kodi does not cancel it.

Kodi 21.3, CScriptInvocationManager::Stop: to cancel a script the main thread keeps the script manager's lock and waits up to 5 s until the script and every thread it started are gone,
and goes on taking messages meanwhile. A PlayMedia among them (a sheet of ours, a remote control) starts the next script inside that wait. Its watcher needs the same lock, the main
thread waits for the watcher, and Kodi stands still for good. Laptop tester, 2026-12-31: a film was given up while its host was silent, and another one pressed 4 s later; read from the
dump and replayed in a small Kodi (2 of 2). A script that ends early does not help: the threads it leaves behind count too, and none can be interrupted inside a network call.
A script that has answered is not waited for: the same replay held 3 of 3, and the wait of up to 5 s after Back is gone with it.

So the work runs in a thread of its own; the script waits for it and for the note held_back.py leaves in place of the Back. What is left of the work then ends by itself (ended), at the
latest where it would answer Kodi. Its windows are opened and used in that one thread, as Kodi wants it. Windows only: the phones have no held Back yet."""
import os
import secrets
import threading

HERE = os.name == 'nt'
RUNS = 'KodiIOS.PlayRuns'     # Home: the mark of the Play Kodi waits for now
END = 'KodiIOS.PlayEnd'       # Home: that mark again, from held_back.py: the person pressed Back
LOOK = 0.05                   # seconds between two looks
STACK = 4 << 20               # bytes: a new thread gets less than the script's own on some systems
_now = []


def ended():
    """-> a question for the work that runs now: did the person give up this Play? Bound to it: Kodi may use the same Python for the next one."""
    play = _now[0] if _now else None
    return lambda: bool(play and play.gone)


class Play:
    def __init__(self, handle, plugin, gui, home, abort):
        self.handle, self.plugin, self.gui, self.home, self.abort = handle, plugin, gui, home, abort
        self.mark, self.lock, self.answered, self.gone = secrets.token_hex(6), threading.Lock(), False, False
        self.real = plugin.setResolvedUrl

    def over(self):
        """Kodi no longer waits for this one: Back is its own again. (Never the mark of the next Play.)"""
        if self.home.getProperty(RUNS) == self.mark:
            self.home.clearProperty(RUNS)

    def answer(self, handle, good, item):
        """In place of setResolvedUrl while the work runs: Kodi gets one answer. A work that was given up ends here, before it can start a film."""
        if handle != self.handle:
            return self.real(handle, good, item)
        with self.lock:
            first, self.answered = not self.answered, True
        if first:
            self.over()
            self.real(handle, good, item)
        elif self.gone:
            raise SystemExit
        return None

    def give_up(self):
        with self.lock:
            if self.answered:
                return
            self.answered = self.gone = True
        self.real(self.handle, False, self.gui.ListItem(offscreen=True))
        self.over()      # after the answer: held_back.py takes this as "done"


def run(work, handle, plugin, gui, abort, free=lambda: None, on=None):
    """work() -> what it returned (its error is raised here); None when it was given up. `free`: called once then."""
    if not (HERE if on is None else on) or handle < 0:
        return work()
    home = gui.Window(10000)
    play, over, box = Play(handle, plugin, gui, home, abort), threading.Event(), {}

    def beside():
        try:
            box['answer'] = work()
        except BaseException as error:      # noqa: BLE001 - raised again below, in the script
            box['error'] = error
        finally:
            over.set()
    before = threading.stack_size()
    _now[:] = [play]
    plugin.setResolvedUrl = play.answer
    home.setProperty(RUNS, play.mark)
    try:
        threading.stack_size(STACK)
        threading.Thread(target=beside, name='play', daemon=True).start()
        threading.stack_size(before)
        while not over.wait(LOOK):
            if abort():      # Kodi cancels it all the same (a remote-control app's Back): it waits for the work, as before
                return None
            if not play.answered and home.getProperty(END) == play.mark:
                home.clearProperty(END)
                play.give_up()
                free()
                return None
    finally:
        threading.stack_size(before)
        play.over()
        if not play.gone and not abort():
            plugin.setResolvedUrl = play.real
    if 'error' in box:
        raise box['error']
    return box.get('answer')


def hand_over(home, wait, seconds=1.5):
    """For held_back.py: Back was pressed while Kodi waits. True when a Play of ours took it and has answered Kodi; False: nobody did, the Back is Kodi's."""
    mark = home.getProperty(RUNS)
    if not mark:
        return False
    home.setProperty(END, mark)
    for _ in range(int(seconds / LOOK)):
        if home.getProperty(RUNS) != mark:
            return True
        if wait(LOOK):
            break
    home.clearProperty(END)
    return False
