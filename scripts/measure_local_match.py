"""How well Live > Local finds channels for an area, on a small hand-labelled sample of names typical of IPTV playlists (invented here, not from a real provider).
Run: python3 -B scripts/measure_local_match.py. This is a measurement of the name-matching rule only; real playlists differ and the number must be re-taken on the owner's own list."""
import sys
from pathlib import Path
import shared_files
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import live_view as lv

# (area, channel name, group, truly local to that area?)
SAMPLE = [
 ('New York', 'US| ABC 7 New York HD', 'US Locals', True), ('New York', 'WABC 7 NYC', 'US Locals', True), ('New York', 'NY1 News', 'News', True),
 ('New York', 'CBS 2 New York', 'US Locals', True), ('New York', 'NBC 4 New York', 'US Locals', True), ('New York', 'FOX 5 New York', 'US Locals', True),
 ('New York', 'WNBC', 'US Locals', True), ('New York', 'ABC News Live', 'News', False), ('New York', 'New York Times Video', 'News', False),
 ('New York', 'Yankees Network YES', 'Sports', False), ('New York', 'ABC 7 Chicago', 'US Locals', False), ('New York', 'NBC 5 Dallas', 'US Locals', False),
 ('Chicago', 'ABC 7 Chicago HD', 'US Locals', True), ('Chicago', 'WGN Chicago', 'US Locals', True), ('Chicago', 'CBS 2 Chicago', 'US Locals', True),
 ('Chicago', 'WLS', 'US Locals', True), ('Chicago', 'CNN', 'News', False), ('Chicago', 'Chicago Fire', 'Series', False),
 ('Los Angeles', 'KABC Los Angeles', 'US Locals', True), ('Los Angeles', 'NBC 4 LA', 'US Locals', True), ('Los Angeles', 'KTLA 5', 'US Locals', True),
 ('Los Angeles', 'FOX 11 Los Angeles', 'US Locals', True), ('Los Angeles', 'LA Lakers Network', 'Sports', False),
 ('Houston', 'ABC 13 Houston', 'US Locals', True), ('Houston', 'KHOU 11', 'US Locals', True), ('Houston', 'NBC 2 Houston', 'US Locals', True),
 ('Houston', 'Houston Rockets TV', 'Sports', False), ('Boston', 'WCVB Boston', 'US Locals', True), ('Boston', 'NBC Boston', 'US Locals', True),
 ('Boston', 'Boston Legal', 'Series', False), ('Miami', 'WSVN 7 Miami', 'US Locals', True), ('Miami', 'NBC 6 South Florida', 'US Locals', True),
 ('Miami', 'Miami Vice Marathon', 'Series', False), ('Dallas', 'KDFW FOX 4 Dallas', 'US Locals', True), ('Dallas', 'WFAA ABC 8', 'US Locals', True),
 ('Dallas', 'Dallas Cowboys TV', 'Sports', False), ('Atlanta', '11Alive Atlanta', 'US Locals', True), ('Atlanta', 'WSB-TV 2 Atlanta', 'US Locals', True),
 ('Seattle', 'KING 5 Seattle', 'US Locals', True), ('Seattle', 'KOMO 4', 'US Locals', True), ('Denver', 'Denver7 ABC', 'US Locals', True),
]


def main():
    hit = miss = false = 0
    for area, name, group, truth in SAMPLE:
        got = lv.local_match({'name': name, 'group': group}, area)
        if got and truth: hit += 1
        elif truth and not got: miss += 1; print('missed :', area, '|', name)
        elif got and not truth: false += 1; print('wrong  :', area, '|', name)
    local = hit + miss
    print('\nlocal channels %d: found %d (%.0f%%), missed %d; wrong matches %d' % (local, hit, 100.0 * hit / local, miss, false))
    print('precision %.0f%% on this sample' % (100.0 * hit / max(1, hit + false)))

main()
