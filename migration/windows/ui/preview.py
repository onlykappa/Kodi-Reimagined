"""Rig-only metadata adapter. No searching, streaming or account implementation."""
import json
from pathlib import Path
import sys
import urllib.parse
import xbmcgui
import xbmcplugin

handle = int(sys.argv[1])
row = urllib.parse.parse_qs(sys.argv[2].lstrip('?')).get('row', ['popular'])[0]
data = json.loads((Path(__file__).parent / 'fixtures.json').read_text(encoding='utf-8'))
items = data[:1] if row == 'hero' else data[:3] if row == 'continue' else data
xbmcplugin.setContent(handle, 'movies')
for index, movie in enumerate(items):
    item = xbmcgui.ListItem(label=movie['title'])
    item.setInfo('video', {'title': movie['title'], 'year': movie['year'], 'genre': movie.get('genre', 'Drama'), 'mpaa': movie.get('mpaa', 'PG-13'), 'plot': movie.get('plot', ''), 'mediatype': 'movie'})
    item.setArt({'poster': movie['poster'], 'landscape': movie.get('backdrop', movie['poster']), 'fanart': movie.get('backdrop', movie['poster']), 'thumb': movie['poster']})
    item.setProperty('IsPlayable', 'true')
    if row == 'continue':
        item.setProperty('TotalTime', '100');item.setProperty('ResumeTime', str(34 + index * 19))
    # Preserve the real title-detail route; this adapter never plays a fake file.
    url = 'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=movie&tmdb_id=' + str(movie['tmdb'])
    xbmcplugin.addDirectoryItem(handle, url, item, isFolder=True)
xbmcplugin.endOfDirectory(handle, cacheToDisc=False)
