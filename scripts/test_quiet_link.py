"""Kodi's paused player gives up its connection to the film's server while the film goes to a TV (tv/quiet_link.py; Sir's log 32bb906a, 2027-01-01). Real connections on this machine, one
process as on the phone; where Python cannot see a program's own sockets by number (Windows) the same with stand-ins."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, socket, sys, types, unittest
from pathlib import Path
from unittest import mock
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import quiet_link  # noqa: E402


class Real(unittest.TestCase):
    def pair(self, server):
        near = socket.create_connection(server.getsockname()); far, _ = server.accept(); near.settimeout(2); far.settimeout(2)
        for one in (near, far): self.addCleanup(one.close)
        return near, far
    def server(self):
        server = socket.create_server(('127.0.0.1', 0)); self.addCleanup(server.close); return server

    @unittest.skipIf(sys.platform == 'win32', 'sockets have no file numbers on Windows')
    def test_only_the_player_s_connection_to_this_server_is_closed(self):
        film, other = self.server(), self.server(); player, its = self.pair(film); ours, mine = self.pair(film); drive, far = self.pair(other)
        host, port = film.getsockname()
        self.assertEqual(quiet_link.shut(quiet_link.addresses([(host, port)]), {ours.getsockname()}), 1)
        self.assertEqual(its.recv(1), b''); self.assertEqual(player.recv(1), b'')      # both sides see its end; the player's own number stays valid until it closes it
        for a, b in ((ours, mine), (drive, far)): a.sendall(b'x'); self.assertEqual(b.recv(1), b'x')
        self.assertGreaterEqual(player.fileno(), 0)


class Stand(unittest.TestCase):
    def test_it_picks_by_address_and_port_and_leaves_ours(self):
        row = {3: None, 4: (('::ffff:10.0.0.9', 443, 0, 0), ('::ffff:10.0.0.2', 5001, 0, 0)), 5: (('10.0.0.9', 443), ('10.0.0.2', 5002)), 6: (('10.0.0.8', 443), ('10.0.0.2', 5003)),
               7: (('10.0.0.9', 80), ('10.0.0.2', 5004)), 8: ('/a/unix/socket', ''), 9: OSError}
        ended, closed = [], []
        class Link:
            def __init__(self, fileno): self.n = fileno - 100
            def __enter__(self): return self
            def __exit__(self, *a): closed.append(self.n)
            def getpeername(self):
                if row[self.n] is OSError: raise OSError('not connected')
                return row[self.n][0]
            def getsockname(self): return row[self.n][1]
            def shutdown(self, how): ended.append(self.n)
        def fstat(n):
            if n not in row: raise OSError('no such number')
            return types.SimpleNamespace(st_mode=0o100644 if row[n] is None else 0o140000)
        with mock.patch.multiple(quiet_link.os, fstat=fstat, dup=lambda n: n + 100), mock.patch.object(quiet_link.socket, 'socket', Link), \
                mock.patch.object(quiet_link.stat, 'S_ISSOCK', lambda mode: mode == 0o140000):
            self.assertEqual(quiet_link.shut({('10.0.0.9', 443)}, {('10.0.0.2', 5002)}, 20), 1)
        self.assertEqual((ended, closed), ([4], [4, 5, 6, 7, 8, 9]))      # every copy is closed again

    def test_only_a_paused_player_with_film_in_its_memory_on_an_iphone(self):
        for where, paused, level, want in (('ios', True, '35', 2), ('ios', True, '0', None), ('ios', False, '35', None), ('ios', True, '', 2), ('linux', True, '35', None), ('win32', True, '35', None)):
            xbmc = types.SimpleNamespace(getCondVisibility=lambda what: paused, getInfoLabel=lambda what: level)
            with mock.patch.dict(sys.modules, xbmc=xbmc), mock.patch.object(quiet_link.sys, 'platform', where), mock.patch.object(quiet_link, 'shut', lambda *a: 2), \
                    mock.patch.object(quiet_link, 'addresses', lambda places: places):
                self.assertEqual(quiet_link.cut({('a', 443)}), want, (where, paused, level))

        xbmc = types.SimpleNamespace(getCondVisibility=lambda what: True, getInfoLabel=lambda what: '0')      # 0 is also what Kodi says of a slow server
        with mock.patch.dict(sys.modules, xbmc=xbmc), mock.patch.object(quiet_link.sys, 'platform', 'ios'), mock.patch.object(quiet_link, 'shut', lambda *a: 1):
            self.assertEqual(quiet_link.cut(set(), surely=True), 1)

    def test_a_name_that_is_not_found_is_no_error(self):
        def lookup(*a): raise OSError('no such name')
        self.assertEqual(quiet_link.addresses([('a', 443)], lookup), set())

    def test_the_stream_cache_names_the_film_s_server_and_its_own_connections(self):
        import remote_media
        source = remote_media.Foreground('https://node.alldebrid.com/dl/abc/film.mkv', open_url=None); self.addCleanup(source.close); asked = []
        own = types.SimpleNamespace(getsockname=lambda: ('10.0.0.2', 5002), shutdown=lambda how: None); response = types.SimpleNamespace(url='https://led.example:8443/x', fp=types.SimpleNamespace(raw=types.SimpleNamespace(_sock=own)), close=lambda: None)
        source.responses.add(remote_media._Response(types.SimpleNamespace(cancelled=source.cancelled, response_lock=source.response_lock, responses=source.responses, pieces=types.SimpleNamespace(release=lambda: None)), response))
        said = []; source._say = said.append
        with mock.patch.object(quiet_link, 'cut', lambda places, mine, surely: asked.append((places, mine)) or 1):
            source.others(); self.assertEqual(asked, [])      # Kodi's own playing through this cache: never
            source.for_tv(10); source.others()
        self.assertEqual(asked, [({('node.alldebrid.com', 443), ('led.example', 8443)}, {('10.0.0.2', 5002)})]); self.assertEqual(len(said), 1); self.assertNotIn('example', said[0])


if __name__ == '__main__': unittest.main()
