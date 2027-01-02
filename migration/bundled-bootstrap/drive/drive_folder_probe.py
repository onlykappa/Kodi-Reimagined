"""Read-only, name/ID-free comparison of selected movie and TV sections.

Use fresh Drive queries, never the uploader's folder-ID cache. Counts describe
only entries visible to this grant; zero results do not prove a folder is absent.
"""
import json
import hashlib
import hmac
import os
import time
import urllib.parse

import drivelibrary
import driveupload

MAX_ROOTS = 3
MAX_PAGES = 3
BUDGET = 10
_SALT = os.urandom(32)


def reference(ident):
    """Process-local correlation only: never expose reusable Drive IDs or plain hashes."""
    return hmac.new(_SALT, str(ident).encode(), hashlib.sha256).hexdigest()[:16]


def _match(name, expected):
    if name == expected:
        return 'exact'
    if name.casefold() == expected.casefold():
        return 'case_only'
    spaced = ' '.join(name.split())
    if spaced == expected:
        return 'spacing_only'
    if spaced.casefold() == expected.casefold():
        return 'case_and_spacing'
    return None


def inspect(drive, keep_going=lambda: True, clock=time.monotonic, selected=None):
    """At most three parent-list pages, plus fresh top-folder lookup; no file writes.

    Budget is checked between calls; an in-flight call retains the Drive transport's
    existing timeout/retry policy. Exceptions never expose response text or IDs.
    """
    result = {'status': 'ok', 'complete': True, 'roots': 0, 'sampled_roots': 0,
              'pages': 0, 'folders': 0, 'tv_exact': 0, 'tv_case_only': 0,
              'tv_spacing_only': 0, 'tv_case_and_spacing': 0,
              'tv_nonfolder': 0, 'movies_exact': 0, 'preparation': 0, 'other_folders': 0,
              'movies_case_only': 0, 'movies_spacing_only': 0, 'movies_case_and_spacing': 0,
              'movies_nonfolder': 0, 'candidates': [], 'candidate_overflow': 0,
              'lookup': 'fresh_exact_name_and_parent', 'visibility': 'current_grant_only'}
    began = clock()

    def check():
        if not keep_going():
            raise driveupload.Stop()
        return clock() - began < BUDGET

    try:
        if not check():
            result.update(status='limited', complete=False)
            return result
        roots = drivelibrary.find_folders(drive, [drivelibrary.TOP], strict=True)
        result['roots'] = len(roots)
        if len(roots) > MAX_ROOTS:
            result.update(status='limited', complete=False)
        for root in roots[:MAX_ROOTS]:
            token = None
            while True:
                if not check() or result['pages'] >= MAX_PAGES:
                    result.update(status='limited', complete=False)
                    return result
                query = {'q': "'%s' in parents and trashed=false" % drivelibrary._escape(root),
                         'fields': 'nextPageToken,files(id,name,mimeType)', 'pageSize': '1000', 'spaces': 'drive'}
                if token:
                    query['pageToken'] = token
                status, _, body = drive.call('GET', drivelibrary.API + '?' + urllib.parse.urlencode(query))
                result['pages'] += 1
                if token is None:
                    result['sampled_roots'] += 1
                if not keep_going():
                    raise driveupload.Stop()
                if status != 200:
                    result.update(status='http_error', http_status=int(status), complete=False)
                    return result
                data = json.loads(body)
                for item in data.get('files', []):
                    name = str(item.get('name') or '')
                    match = _match(name, 'TV Shows')
                    movie_match = _match(name, 'Movies')
                    if item.get('mimeType') != drivelibrary.FOLDER:
                        if match:
                            result['tv_nonfolder'] += 1
                        if movie_match:
                            result['movies_nonfolder'] += 1
                        continue
                    result['folders'] += 1
                    if match or movie_match:
                        if len(result['candidates']) < 24:
                            ident = item.get('id')
                            section = 'TV Shows' if match else 'Movies'
                            result['candidates'].append({
                                'section': 'tv' if match else 'movies',
                                'match': match or movie_match, 'parent_ref': reference(root),
                                'ref': reference(ident) if ident else None,
                                'selected': bool(ident and ident in (selected or {}).get(section, []))
                                            if selected is not None else None})
                        else:
                            result['candidate_overflow'] += 1
                    if match:
                        result['tv_' + match] += 1
                    elif movie_match:
                        result['movies_' + movie_match] += 1
                    elif name == '.Preparation':
                        result['preparation'] += 1
                    else:
                        result['other_folders'] += 1
                token = data.get('nextPageToken')
                if not token:
                    break
    except driveupload.Stop:
        raise
    except Exception:
        result.update(status='probe_failed', complete=False)
    return result
