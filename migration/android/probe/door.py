"""Rig only, never shipped: Android's own download service (DownloadManager) from Kodi's Python, for the trial of android_downloads.py.

Door has the four calls android_downloads.Hands needs. The way to Java is android_java.py, which the rig lays beside this file with android_notices.py."""
import json
import os
import urllib.parse

from android_java import Java, application, kodis_env

STATES = {1: 'waiting', 2: 'running', 4: 'waiting', 8: 'done', 16: 'failed'}      # DownloadManager.STATUS_*
MANAGER, REQUEST, QUERY = 'android/app/DownloadManager', 'android/app/DownloadManager$Request', 'android/app/DownloadManager$Query'


class Door:
    def __init__(self, env=kodis_env):
        self.env = env      # asked for each time: it belongs to the thread

    def _manager(self, java):
        return java.call(application(java), 'getSystemService', '(Ljava/lang/String;)Ljava/lang/Object;', 'download')

    def start(self, url, headers, part, title, wifi):
        gives = ')L%s;' % REQUEST
        with Java(self.env()) as java:
            manager = self._manager(java)
            request = java.new(REQUEST, '(Landroid/net/Uri;)V', java.static('android/net/Uri', 'parse', '(Ljava/lang/String;)Landroid/net/Uri;', url))
            place = java.static('android/net/Uri', 'fromFile', '(Ljava/io/File;)Landroid/net/Uri;', java.new('java/io/File', '(Ljava/lang/String;)V', part))
            java.call(request, 'setDestinationUri', '(Landroid/net/Uri;' + gives, place)
            java.call(request, 'setTitle', '(Ljava/lang/CharSequence;' + gives, title)
            java.call(request, 'setNotificationVisibility', '(I' + gives, 1)      # while it runs and when it is done
            for name, value in headers.items():
                java.call(request, 'addRequestHeader', '(Ljava/lang/String;Ljava/lang/String;' + gives, name, value)
            if wifi:
                java.call(request, 'setAllowedNetworkTypes', '(I' + gives, 2)
            return java.call(manager, 'enqueue', '(L%s;)J' % REQUEST, request)

    def _rows(self, java, *numbers):
        query = java.new(QUERY)
        if numbers:
            java.call(query, 'setFilterById', '([J)L%s;' % QUERY, java.longs(*numbers))
        cursor = java.call(self._manager(java), 'query', '(L%s;)Landroid/database/Cursor;' % QUERY, query)
        if not cursor.at:
            raise RuntimeError('Android does not answer')
        column = lambda name: java.call(cursor, 'getColumnIndexOrThrow', '(Ljava/lang/String;)I', name)
        number = lambda name: java.call(cursor, 'getLong', '(I)J', column(name))
        rows = []
        try:
            while java.call(cursor, 'moveToNext', '()Z'):
                where = java.text(java.call(cursor, 'getString', '(I)Ljava/lang/String;', column('local_uri')))
                rows.append({'id': number('_id'), 'state': STATES.get(number('status'), 'waiting'), 'sent': number('bytes_so_far'), 'size': number('total_size'),
                             'reason': number('reason'), 'file': urllib.parse.unquote(where)})
        finally:
            java.call(cursor, 'close', '()V')
        return rows

    def ask(self, number):
        with Java(self.env()) as java:
            return next(iter(self._rows(java, number)), None)

    def find(self, part):
        with Java(self.env()) as java:
            return [row['id'] for row in self._rows(java) if row['file'] == 'file://' + part]

    def remove(self, number):
        with Java(self.env()) as java:
            return java.call(self._manager(java), 'remove', '([J)I', java.longs(number))


def answer(asked, path, door=None):
    """asked: [what, values ...] from android_rig.door. The answer is a file, because the rig sits outside."""
    try:
        what, values = asked[0], asked[1:]
        if what == 'rename':
            os.rename(*values)
            out = os.path.getsize(values[1])
        elif what == 'opened_by':
            import android_notices
            out = android_notices.Phone().opened_by()
        elif what in ('start', 'ask', 'find', 'remove'):
            out = getattr(door or Door(), what)(*values)
        else:
            raise ValueError('no such question')
        out = {'answer': out}
    except Exception as error:      # noqa: BLE001 - the rig wants to read it
        out = {'error': '%s: %s' % (type(error).__name__, str(error)[:300])}
    with open(path + '.new', 'w', encoding='utf-8') as stream:
        json.dump(out, stream)
    os.replace(path + '.new', path)
