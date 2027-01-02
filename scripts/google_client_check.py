"""Before a build: does Google accept the id and secret of this app's Drive sign-in? Android build 1406 was made with another secret: everybody could sign in at Google, and then the app
got nothing (HTTP 401 invalid_client).

Google's token address is asked with a made-up code. invalid_grant: it knows the app and refuses only the code, so the build goes on. invalid_client: red. Anything else, or no
answer: a warning, because Google being away is no reason to stop. Without both values nothing is asked. Only the error's own short word is ever printed."""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN = 'https://oauth2.googleapis.com/token'
REFUSED = ('invalid_client', 'unauthorized_client', 'deleted_client', 'disabled_client')


def ask(client, secret, address=TOKEN, timeout=20):
    """Google's error word for a made-up code, or '' when no such word came back."""
    fields = {'grant_type': 'authorization_code', 'code': 'made-up-before-a-build', 'client_id': client, 'client_secret': secret,
              'redirect_uri': 'http://127.0.0.1:1', 'code_verifier': 'made-up-' * 6}
    request = urllib.request.Request(address, data=urllib.parse.urlencode(fields).encode(), headers={'User-Agent': 'KodiReimagined', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            body = reply.read(65536)
    except urllib.error.HTTPError as error:
        body = error.read(65536)
    answer = json.loads(body.decode('utf-8', 'replace'))
    word = answer.get('error') if isinstance(answer, dict) else ''
    return word if isinstance(word, str) and re.fullmatch('[a-z_]{1,40}', word) and word not in (client, secret) else ''


def check(client, secret, asked=ask):
    """(exit code, line for the build's log)"""
    client, secret = (client or '').strip(), (secret or '').strip()      # the app strips them too (google_direct.config)
    if not client or not secret:
        return 0, 'Google Drive: no id and secret here, so nothing is asked.'
    word = ''
    for _ in range(2):
        try:
            word = asked(client, secret)
        except Exception:      # no answer, or not one of Google's; its text is never shown
            continue
        break
    if word == 'invalid_grant':
        return 0, 'Google Drive: Google accepts this app.'
    if word in REFUSED:
        return 1, "::error::Google does not accept this app's secret (%s). Nobody could sign in to Google Drive." % word
    return 0, '::warning::Google Drive: not checked, Google gave no clear answer%s.' % (' (%s)' % word if word else '')


if __name__ == '__main__':
    code, line = check(os.environ.get('GOOGLE_DESKTOP_CLIENT_ID'), os.environ.get('GOOGLE_DESKTOP_CLIENT_SECRET'))
    print(line)
    sys.exit(code)
