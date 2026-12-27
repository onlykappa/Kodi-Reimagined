"""No test may reach the real torrent engine on this PC. Importing this refuses every connection from this Python process to the engine's port, whatever makes it (urllib,
http.client, a bare socket, another thread). Nothing can take the hook away again. Sir's P2P round of 2026-12-26 14:46 was very likely broken by two tests that paused the engine."""
import sys

PORT = 18220


def _refuse(event, args):
    if event == 'socket.connect':
        address = args[1]
        if isinstance(address, tuple) and len(address) > 1 and address[1] == PORT:
            raise ConnectionRefusedError('a test may not reach the engine on this PC (scripts/engine_fence.py)')


if not getattr(sys, '_engine_fence', False):
    sys._engine_fence = True
    sys.addaudithook(_refuse)
