"""Where does the first-run set-up spend its time? (owner, 2026-12-06, fresh iPhone 7: 72.6 s; skin_preferences 18.8 s, portrait_files 29 s, skin copy 13.8 s.)
run(label, fn, log, on) calls fn; when `on` it is profiled and the six calls that took longest (cumulative) are logged as one line each. Never changes fn's result or error. Only for steps that wait on Kodi (builtin calls): cProfile slows pure-Python work many times over on a phone (portrait_files hung the iPhone 7 at 92 %).""" 
import cProfile
import pstats


def run(label, fn, log, on=True):
    if not on:
        return fn()
    profile = cProfile.Profile()
    try:
        return profile.runcall(fn)
    finally:
        try:
            stats = pstats.Stats(profile)
            rows = sorted(stats.stats.items(), key=lambda item: -item[1][3])[:6]
            for (path, line, name), (calls, _, own, total, _) in rows:
                log('setup profile %s: %.1f s in %s:%s %s (%d calls, %.1f s itself)' % (label, total, path.replace('\\', '/').rsplit('/', 1)[-1], line, name, calls, own))
        except Exception:
            pass
