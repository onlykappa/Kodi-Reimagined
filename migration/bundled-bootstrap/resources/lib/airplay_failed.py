"""A send that fails because of the stream (its version or quality), not the connection, cannot be fixed by trying the same stream again (owner via the advisor, 2026-12-20).

What this module keeps, in a window property so it lasts for the app session and no longer:
- the title and quality last started by the own pipeline (own_play.announce), so that a failed send knows which version it was;
- the qualities that did not play on the TV for a title, so the chooser marks them and does not lead with them again.
Nothing is written to disk. Pure functions take the window object, so they are tested without Kodi.
"""
import json,time

LAST='KodiIOS.OwnPlay.Last'              # {'v': values, 'quality': '1080p', 'at': seconds}
FAILED='KodiIOS.AirPlay.FailedVersions'  # {'<title key>|<tv>': ['4K', ...]}
KEEP=24
FINDING='Finding another version…'
LAST_FOR=12*3600                         # a last-played note older than this is not what is on the screen

def title_key(values):
 """'episode:1234:2:5' or 'movie:603', or '' when the title has no TMDb id."""
 values=values or {}
 tmdb=str(values.get('tmdb') or '')
 if not tmdb.isdigit():return ''
 kind='episode' if values.get('type')=='episode' else 'movie'
 if kind=='movie':return 'movie:%s'%tmdb
 return 'episode:%s:%s:%s'%(tmdb,values.get('season') or '',values.get('episode') or '')

def _read(window,name):
 try:data=json.loads(window.getProperty(name) or '{}')
 except (ValueError,TypeError,AttributeError):return {}
 return data if isinstance(data,dict) else {}

def note_played(window,values,quality,now=None):
 """own_play.announce: this title started at this quality."""
 if not title_key(values) or not quality:return False
 keep={k:str(values.get(k) or '') for k in ('type','tmdb','season','episode','title')}
 try:window.setProperty(LAST,json.dumps({'v':keep,'quality':str(quality),'at':int(time.time() if now is None else now)},separators=(',',':')));return True
 except Exception:return False

def last_played(window,now=None):
 """(values, quality) of the title last started, or None when there is none or it is old."""
 data=_read(window,LAST);values=data.get('v')
 if not isinstance(values,dict) or not title_key(values) or not data.get('quality'):return None
 if (time.time() if now is None else now)-float(data.get('at') or 0)>LAST_FOR:return None
 return values,str(data['quality'])

def remember_failed(window,values,quality,tv='',now=None):
 """This quality of this title did not play on this TV (for the session)."""
 key=title_key(values)
 if not key or not quality:return False
 data=_read(window,FAILED);name='%s|%s'%(key,tv);have=[q for q in data.get(name,[]) if q!=quality]+[str(quality)]
 data[name]=have
 for old in list(data)[:max(0,len(data)-KEEP)]:del data[old]
 try:window.setProperty(FAILED,json.dumps(data,separators=(',',':')));return True
 except Exception:return False

def failed_for(window,values,tv=''):
 """The qualities that did not play for this title on this TV, as a set."""
 key=title_key(values)
 return set(_read(window,FAILED).get('%s|%s'%(key,tv),[])) if key else set()

def demote(ranked,failed,bucket_of):
 """The pipeline's order with the failed qualities moved behind the others (only when something else exists): the same one is not offered first again."""
 if not failed:return list(ranked)
 good=[r for r in ranked if bucket_of(r.get('quality')) not in failed]
 return good+[r for r in ranked if bucket_of(r.get('quality')) in failed] if good else list(ranked)

def choose_source_action(values):
 """The plugin action that asks for this title's source again (default.py choose_source, by TMDb ids), or ''."""
 if not title_key(values):return ''
 from urllib.parse import urlencode
 query={'action':'choose_source','tmdb_type':'tv' if values.get('type')=='episode' else 'movie','tmdb_id':str(values['tmdb'])}
 if values.get('type')=='episode':query.update(season=str(values.get('season') or ''),episode=str(values.get('episode') or ''))
 return 'RunPlugin(plugin://plugin.video.kodi.ios.watch/?%s)'%urlencode(query)
