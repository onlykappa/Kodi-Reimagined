"""What was seen working in 1.5 and must stay so (Sir, 31 December 2026), each with the tests that guard it.
python -B -X utf8 scripts/must_keep.py    runs them all, four at a time; before every package and after every join.
python -B -X utf8 scripts/must_keep.py 2/3    only the second third, so that three machines (or calls) share the work.
A test file that is red runs once more, alone, after the others: a busy PC makes some red. Green then is "ok at the second look", with the name of the test that was red; red again is LOST.
A thing that is seen working for the first time gets its line here, with a test that is red without it."""
import os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = {
    'Subtitles on the TV, readable, in time': 'airplay_subs airplay_subtitles airplay_subtitle_sync',
    'A film starts on the TV at your place': 'airplay_flow airplay_send_speed windows_airplay',
    'A slow web film keeps going on the TV': 'airplay_relay_wait relay_tail airplay_source_stall',
    'The TV plays the sound track picked here, also after a change': 'airplay_subs windows_airplay',
    'English subtitles once, on by themselves, Off stays off': 'auto_subtitles subtitle_choice subtitle_twice subtitle_off',
    'What is tapped is what plays': 'quality_choice hosted_quality hosted_opening',
    'Free hosted films are found and play': 'hosted_sources hosted_backend stremio_hosted_pipeline',
    '111477 rests until the time on the page, asked only for a Play': 'hosted_page hosted_transport next_ahead',
    'It says why nothing plays': 'why_not',
    'Stop, Back and a second film never hang': 'stop_cut watch_dialog open_first',
    'The place in a film is kept': 'resume resume_cache resume_now',
    'Continue Watching is whole and right': 'continue_watch continue_file continue_guard',
    'The next episode comes quickly': 'watch_next',
    'Skip intro': 'skip_intro',
    'Anime: the right episode': 'anime_match',
    'Debrid: only stored files, a pack gives the right episode': 'debrid_ready pack_rule pack_episode',
    'Downloads go on after a break': 'pc_downloads download_resume download_fallback hosted_download',
    'Simkl': 'simkl_api simkl_sync',
    'Report a problem, quick and without private details': 'report_windows',
    'Safe updates': 'safe_update safe_update_win',
    'Arrow keys reach everything': 'pc_dpad_reach',
    'Clean start on a PC': 'windows_initialize windows_payload python38_compat undefined_names',
}

def run(name):
    path = os.path.join(HERE, 'test_%s.py' % name)
    if not os.path.isfile(path):
        return name, 'THERE IS NO SUCH TEST', 0
    began = time.time()
    try:
        done = subprocess.run([sys.executable, '-B', '-X', 'utf8', path], cwd=os.path.dirname(HERE), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=240)
        text = done.stdout.decode('utf-8', 'replace').strip()
        return name, '' if done.returncode == 0 else text or 'exit %d' % done.returncode, time.time() - began
    except subprocess.TimeoutExpired:
        return name, 'no end after 240 s', 240

def first_red(why):
    """The name of the first red test in a file's output, else its last line (no end, no such test, an error before the first test)."""
    found = re.search(r'^(?:FAIL|ERROR): (\w+)', why, re.M)
    return found.group(1) if found else why.strip().split('\n')[-1][:120]

def main(part='1/1'):
    which, of = (int(n) for n in part.split('/'))
    KEEP_NOW = dict(list(KEEP.items())[which - 1::of])
    names = list(dict.fromkeys(' '.join(KEEP_NOW.values()).split()))
    with ThreadPoolExecutor(4) as pool:
        out = {n: (why, sec) for n, why, sec in pool.map(run, names)}
    shaky = {}      # red once, green alone: {file: (first red test, its output)}
    for name in [n for n in names if out[n][0] and os.path.isfile(os.path.join(HERE, 'test_%s.py' % n))]:
        before = out[name][0]
        _, why, sec = run(name)
        out[name] = why, sec
        if not why:
            shaky[name] = first_red(before), before
    red = second = 0
    for what, tests in KEEP_NOW.items():
        bad = ['%s (%s)' % (t, first_red(out[t][0])) for t in tests.split() if out[t][0]]
        again = ['%s (red at first: %s)' % (t, shaky[t][0]) for t in tests.split() if t in shaky]
        red += bool(bad)
        second += bool(again and not bad)
        print('%s  %s%s' % ('LOST' if bad else 'ok at the second look' if again else 'ok  ', what, ': ' + ', '.join(bad + again) if bad or again else ''))
    for name, (why, sec) in out.items():
        if why:
            print('\n== test_%s.py (%.0f s)%s\n%s' % (name, sec, ', red twice' if sec else '', why[-1500:]))
    for name, (_, before) in shaky.items():
        print('\n== test_%s.py, the first look (the second was green)\n%s' % (name, before[-1500:]))
    slow = sorted(out, key=lambda n: -out[n][1])[:3]
    print('\nslowest: ' + ', '.join('%s %.0f s' % (n, out[n][1]) for n in slow))
    print('%d of %d still work%s, %d test files' % (len(KEEP_NOW) - red, len(KEEP_NOW), ', %d of them only at the second look' % second if second else '', len(names)))
    return 1 if red else 0

if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:2]))
