"""AirPlay sender helper: runs in its OWN Python 3.11 (shipped in lib_airplay/python311), never in Kodi's Python.

Kodi's Python on Windows is built with the DLL name python3.8.dll, so the compiled parts of pyatv (cp38 wheels, linked to python38.dll) cannot load in it (PC #125). This file is started by
airplay_client.py as `python.exe airplay_helper.py`; they talk in JSON lines over stdin / stdout (no network port, no firewall question). One message per line.

Requests  {"cmd": "scan", "timeout": 6}
          {"cmd": "play", "id": "...", "url": "...", "credentials": "..." | null, "seconds": 20}
          {"cmd": "pair_begin", "id": "..."}      {"cmd": "pair_pin", "pin": 1234}      {"cmd": "quit"}
Replies   {"event": "ready", "pyatv": "...", "python": "3.11.9"}  once, then one {"ok": true|false, ...} per request (and {"event": "log", "text": ...} lines in between).
Errors    {"ok": false, "error": "<exception name>", "text": "<first 160 characters>"}. Nothing private is logged: no addresses, names or keys go in log events.
"""
import asyncio
import json
import os
import sys
import time


def own_folder_on_path():
    """The embeddable Python 3.11 runs this file without its folder on sys.path (PC #137), so sibling modules (airplay_tvos26) would not import. Returns the folder."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    return here


def send(message):
    sys.stdout.write(json.dumps(message) + '\n')
    sys.stdout.flush()


def say(text):
    send({'event': 'log', 'text': text})


def where(error):
    """The last frames of an error as file:line function (pyatv's own files and ours; no data): PC #132 said only "GET failed with code 500", not which step."""
    import traceback
    try:
        frames = traceback.extract_tb(error.__traceback__)[-6:]
        return ' <- '.join('%s:%s %s' % (frame.filename.replace('\\', '/').split('/')[-1], frame.lineno, frame.name) for frame in reversed(frames))
    except Exception:
        return ''


def failure(error):
    say('failed in: ' + where(error))
    return {'ok': False, 'error': type(error).__name__, 'text': str(error)[:160]}


def trace_http():
    """What the TV is asked and what it answers during a send (PC #133: it answers HTTP 500 at once): the first words of pyatv's http and player log lines, at most 160 lines, never a body
    (pairing keys travel in bodies, so a line that mentions one is dropped)."""
    import logging
    count = [0]

    class Tap(logging.Handler):
        def emit(self, record):
            try:
                text = record.getMessage().replace('\r', ' ').replace('\n', ' ')
                low = text.lower()
                if count[0] >= 160 or any(word in low for word in ('credential', 'password', 'key', 'token', 'pin', 'secret')):
                    return
                count[0] += 1
                say('trace %s: %s' % (record.name.rsplit('.', 1)[-1], text[:110]))
            except Exception:
                pass
    for name in ('pyatv.support.http', 'pyatv.protocols.airplay.player', 'pyatv.protocols.airplay.airplayv2'):
        logger = logging.getLogger(name)
        logger.setLevel(logging.DEBUG)
        logger.addHandler(Tap())


def patch_poll():
    """The TV answers HTTP 500 to the first GET /playback-info right after it accepted the video (PC #134), and pyatv gives up on it. Retry that poll for up to 60 s (the TV started the video but answered 500 for 20 s, PC #134), saying what it answers."""
    from pyatv.support import http
    from pyatv import exceptions
    original = http.HttpConnection.get

    shown = [False]

    async def get(self, path, allow_error=False):
        tries = 0
        while True:
            try:
                reply = await original(self, path, allow_error)
                if 'playback-info' in str(path) and not shown[0]:
                    shown[0] = True
                    keys = ''
                    try:
                        import plistlib
                        parsed = plistlib.loads(reply.body) if reply.body else {}
                        keys = ' ' + ', '.join('%s=%s' % (k, str(parsed[k])[:24]) for k in sorted(parsed) if k in ('duration', 'rate', 'error', 'readyToPlay', 'playbackBufferEmpty', 'position'))
                    except Exception:
                        keys = ' (body not a plist)'
                    say('poll: first answer after %d tries: %s, body %d bytes%s' % (tries, reply.code, len(reply.body or b''), keys))
                return reply
            except exceptions.HttpError as error:
                tries += 1
                if 'playback-info' not in str(path) or getattr(error, 'status_code', 500) != 500:
                    raise
                # The TV answers 500 to this poll for as long as it loads or plays the video (PC #134 retest: the video loaded on the TV while the PC reported failure): that is not an error. Ask again
                # gently until the send is stopped (cancelled) or the TV answers differently.
                if tries <= 5 or tries % 10 == 0:
                    say('poll %d: the TV answers 500 (it is loading or playing), asking again' % tries)
                await asyncio.sleep(2.5)
    http.HttpConnection.get = get
    original_post = http.HttpConnection.post

    async def post(self, path, headers=None, body=None, allow_error=False):
        """What the TV answers to POST /play (PC #134: nothing ever reached the screen and no answer to the play request was in the trace): code, message, body size and the plist's keys."""
        reply = await original_post(self, path, headers, body, allow_error)
        if str(path).startswith('/play'):
            keys = ''
            try:
                import plistlib
                if reply.body:
                    parsed = plistlib.loads(reply.body if isinstance(reply.body, bytes) else str(reply.body).encode('latin-1'))
                    keys = ' keys ' + ','.join(sorted(str(k) for k in parsed)[:12]) if isinstance(parsed, dict) else ' plist ' + type(parsed).__name__
            except Exception:
                keys = ' (body not a plist)'
            say('poll: POST %s answered %s %s, body %d bytes%s' % (str(path)[:20], reply.code, str(reply.message)[:30], len(reply.body or b''), keys))
        return reply
    http.HttpConnection.post = post


async def main():
    try:
        import pyatv
        from pyatv.const import Protocol
    except Exception as error:   # the whole point: say which module would not load
        send({'event': 'ready', 'ok': False, 'error': type(error).__name__, 'text': str(error)[:200], 'python': sys.version.split()[0]})
        return
    trace_http()
    try:
        own_folder_on_path()
        import airplay_tvos26
        airplay_tvos26.apply(say)
        tvos26 = airplay_tvos26
    except Exception as error:   # the old way still works for older TVs
        tvos26 = None
        say('tvos26 flow not applied: %s %s' % (type(error).__name__, str(error)[:80]))
    try:
        patch_poll()
    except Exception as error:
        say('poll patch not applied: %s' % type(error).__name__)
    loop = asyncio.get_running_loop()
    send({'event': 'ready', 'ok': True, 'pyatv': getattr(pyatv, '__version__', '?'), 'python': sys.version.split()[0]})
    found = {}
    pairing = None
    session = None   # the connection of a video that is playing (start .. end)
    play_task = None
    paired_at = time.monotonic()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        try:
            message = json.loads(line)
        except ValueError:
            continue
        cmd = message.get('cmd')
        try:
            if cmd == 'quit':
                break
            elif cmd == 'scan':
                began = time.monotonic()
                devices = await pyatv.scan(loop, timeout=float(message.get('timeout') or 6), protocol={Protocol.AirPlay})
                found = {str(c.identifier): c for c in devices}
                say('scan: %d AirPlay devices in %.1f s' % (len(devices), time.monotonic() - began))
                send({'ok': True, 'devices': [{'id': str(c.identifier), 'address': str(getattr(c, 'address', None) or ''), 'name': str(c.name), 'model': str(getattr(getattr(c, 'device_info', None), 'model', '') or ''), 'raw': str(getattr(getattr(c, 'device_info', None), 'raw_model', '') or '')} for c in devices]})
            elif cmd == 'play':
                conf = found.get(str(message.get('id')))
                if conf is None:
                    send({'ok': False, 'error': 'UnknownDevice', 'text': 'scan again'})
                    continue
                if message.get('credentials'):
                    conf.set_credentials(Protocol.AirPlay, message['credentials'])
                atv = await pyatv.connect(conf, loop)
                try:
                    began = time.monotonic()
                    await atv.stream.play_url(str(message['url']))
                    say('play_url sent')
                    await asyncio.sleep(float(20 if message.get('seconds') is None else message['seconds']))
                    try:
                        await atv.remote_control.stop()
                    except Exception as error:
                        say('stop: %s' % type(error).__name__)
                    send({'ok': True, 'seconds': round(time.monotonic() - began, 1)})
                finally:
                    atv.close()
            elif cmd == 'start':   # send the video and keep the connection, for the Play on TV page (state, remote, end)
                conf = found.get(str(message.get('id')))
                if conf is None:
                    send({'ok': False, 'error': 'UnknownDevice', 'text': 'scan again'})
                    continue
                if session is not None:
                    session.close()
                    session = None
                if message.get('credentials'):
                    conf.set_credentials(Protocol.AirPlay, message['credentials'])
                session = await pyatv.connect(conf, loop)
                # pyatv's play_url() returns only when the video has ENDED (it polls the TV's playback info), so it runs as a task: the page must not wait for the end of the film. A failure inside
                # the first seconds is the TV refusing or dropping the stream (PC #132: the poll got HTTP 500 0.3 s after pairing); after that the video is playing.
                if tvos26 is not None:
                    tvos26.reset()   # nothing of an earlier video may answer this start
                    tvos26.LENGTH[0] = float(message.get('length') or 0) or None
                    tvos26.PRESSED[0] = time.monotonic() - float(message.get('since') or 0)   # Kodi knows the film's length; the TV does not say it
                at = int(float(message.get('position') or 0))      # where Kodi is in the film; the TV starts there
                if tvos26 is not None:
                    tvos26.BEGIN[0] = float(at)
                playing = asyncio.ensure_future(session.stream.play_url(str(message['url']), **({'position': at} if at else {})))
                waited = 0.0
                if tvos26 is not None:
                    # tvOS 26 flow: answer at the first loading / playing event of the TV (about 0.3 s), at once on a refused command or a stop, else after the fallback time
                    limit = float(message.get('settle') or tvos26.FALLBACK_SECONDS)
                    verdict = 'wait'
                    while not playing.done():
                        verdict = tvos26.start_decision(tvos26.ACTIVE.get('state'), tvos26.ACTIVE.get('command_error'), waited, limit)
                        if verdict != 'wait':
                            break
                        await asyncio.sleep(0.1)
                        waited += 0.1
                    if verdict == 'failed' and not playing.done():
                        playing.cancel()
                        say('start: the TV refused (%s)' % (tvos26.ACTIVE.get('command_error') or tvos26.ACTIVE.get('state')))
                        session.close()
                        session = None
                        send({'ok': False, 'error': 'TvRefused', 'text': str(tvos26.ACTIVE.get('command_error') or tvos26.ACTIVE.get('state'))[:60]})
                        continue
                    if verdict != 'wait':
                        say('start: answered after %.1f s (%s, state %s)' % (waited, verdict, tvos26.ACTIVE.get('state')))
                    if verdict in ('playing', 'fallback') and message.get('link') and not playing.done():
                        grace = 0.0   # a web link: the TV may ask this PC to fetch it for it right after 'loading' (not supported yet), so it is given 3 s to say so
                        while grace < 3.0 and not tvos26.ACTIVE.get('unhandled_url') and not playing.done():
                            await asyncio.sleep(0.1)
                            grace += 0.1
                        if tvos26.ACTIVE.get('unhandled_url'):
                            playing.cancel()
                            say('start: the TV asked for the web link to be fetched (unsupported)')
                            try:
                                await tvos26.remote('stop')
                            except Exception:
                                pass
                            session.close()
                            session = None
                            send({'ok': False, 'error': 'WebLink', 'text': ''})
                            continue
                else:
                    while not playing.done() and waited < float(message.get('settle') or 6):
                        await asyncio.sleep(0.25)
                        waited += 0.25
                if playing.done():
                    error = playing.exception()
                    if error is not None:
                        say('start: the TV stopped the stream after %.1f s' % waited)
                        try:   # what does the TV say it is doing? (PC #133: it answers HTTP 500 to the poll at once; is anything playing, paused or idle?)
                            seen = await asyncio.wait_for(session.metadata.playing(), 4)
                            say('start: the TV reports %s, position %s of %s' % (str(getattr(seen, 'device_state', '?')), getattr(seen, 'position', None), getattr(seen, 'total_time', None)))
                        except Exception as probe:
                            say('start: the TV could not say what it is doing (%s)' % type(probe).__name__)
                        session.close()
                        session = None
                        send(failure(error))
                        continue
                    say('start: the video ended after %.1f s' % waited)
                else:
                    say('start: play_url sent, still playing after %.1f s' % waited)
                play_task = playing
                send({'ok': True})
            elif cmd == 'state':
                if session is None:
                    send({'ok': False, 'error': 'NotPlaying', 'text': ''})
                    continue
                if play_task is not None and play_task.done():   # the video ended, or the TV stopped it: the page closes
                    send({'ok': True, 'ended': True, 'position': None, 'total': None, 'device_state': 'ended'})
                    continue
                if tvos26 is not None and tvos26.ACTIVE.get('protocol') is not None:   # tvOS 26 flow: what the TV said on the event channel
                    position, total = tvos26.progress(tvos26.ACTIVE, time.monotonic())
                    shown = 'failed' if tvos26.ACTIVE.get('tv_error') is not None and tvos26.ACTIVE.get('state') != 'playing' else str(tvos26.ACTIVE.get('state') or 'loading')
                    send({'ok': True, 'position': position, 'total': total, 'device_state': shown})
                    continue
                now = await session.metadata.playing()
                send({'ok': True, 'position': getattr(now, 'position', None), 'total': getattr(now, 'total_time', None), 'device_state': str(getattr(now, 'device_state', ''))})
            elif cmd == 'remote':
                if session is None:
                    send({'ok': False, 'error': 'NotPlaying', 'text': ''})
                    continue
                action = str(message.get('action'))
                if action not in ('pause', 'play', 'toggle', 'skip_forward', 'skip_backward', 'stop'):
                    send({'ok': False, 'error': 'UnknownAction', 'text': action[:20]})
                    continue
                try:
                    handled = tvos26 is not None and await tvos26.remote(action)
                except Exception as error:
                    say('remote %s: %s' % (action, type(error).__name__))
                    handled = False
                if not handled:
                    await getattr(session.remote_control, 'play_pause' if action == 'toggle' else action)()
                send({'ok': True, 'did': handled or action})
            elif cmd == 'seek':   # the Now page's bar and its 10 s steps: move the video on the TV to this many seconds
                if session is None:
                    send({'ok': False, 'error': 'NotPlaying', 'text': ''})
                    continue
                try:
                    moved = tvos26.seek(float(message.get('position') or 0), quick=bool(message.get('quick'))) if tvos26 is not None else None
                    moved = await asyncio.wait_for(moved, 14) if moved is not None else None
                except Exception as error:
                    say('seek: %s' % type(error).__name__)
                    moved = None
                send({'ok': moved is not None, 'error': '' if moved is not None else 'SeekRefused', 'position': moved})
            elif cmd == 'end':
                began = time.monotonic()
                if play_task is not None and not play_task.done():
                    play_task.cancel()
                play_task = None
                if session is not None:
                    try:   # the TV gets 2.5 s to answer the stop; the page never waits longer than 3 s in all (PC #138: Stop looked dead for seconds)
                        if not (tvos26 is not None and await asyncio.wait_for(tvos26.remote('stop'), 2.5)):
                            await asyncio.wait_for(session.remote_control.stop(), 2.5)
                    except Exception as error:
                        say('end: stop %s' % type(error).__name__)
                    answered = time.monotonic() - began
                    session.close()
                    session = None
                    say('end: the TV answered the stop in %.1f s, closed in %.1f s' % (answered, time.monotonic() - began))
                send({'ok': True})
            elif cmd == 'pair_begin':
                conf = found.get(str(message.get('id')))
                if conf is None:
                    send({'ok': False, 'error': 'UnknownDevice', 'text': 'scan again'})
                    continue
                if pairing is not None:
                    await pairing.close()
                    pairing = None
                try:
                    service = conf.get_service(Protocol.AirPlay)
                    info = getattr(conf, 'device_info', None)
                    say('pair: model %s, os %s, airplay port service %s, properties %s' % (getattr(info, 'raw_model', '') or getattr(info, 'model', ''), getattr(info, 'version', '') or '?', 'yes' if service else 'no',
                        ','.join(sorted(k for k in (service.properties if service else {}) if k in ('acl', 'features', 'flags', 'pk', 'pi', 'am', 'osvers')))))
                except Exception as error:   # diagnostics only; never stop a pairing for them
                    say('pair: details unavailable (%s)' % type(error).__name__)
                pairing = await pyatv.pair(conf, Protocol.AirPlay, loop)
                say('pair: airplay version %s' % getattr(pairing, 'airplay_version', '?'))
                await pairing.begin()
                paired_at = time.monotonic()
                send({'ok': True})
            elif cmd == 'pair_pin':
                if pairing is None:
                    send({'ok': False, 'error': 'NotPairing', 'text': ''})
                    continue
                pairing.pin(int(message['pin']))
                say('pair: PIN given %.0f s after the TV showed it' % (time.monotonic() - paired_at))
                try:
                    await pairing.finish()
                except Exception as error:
                    say('pair: finish failed with %s (%s), cause %s' % (type(error).__name__, str(error)[:120], type(error.__cause__).__name__ if error.__cause__ else 'none'))
                    await pairing.close()
                    pairing = None
                    raise
                paired = bool(pairing.has_paired)
                credentials = pairing.service.credentials if paired else None
                await pairing.close()
                pairing = None
                send({'ok': True, 'paired': paired, 'credentials': credentials})
            elif cmd == 'pair_cancel':
                if pairing is not None:
                    await pairing.close()
                    pairing = None
                send({'ok': True})
            else:
                send({'ok': False, 'error': 'UnknownCommand', 'text': str(cmd)[:40]})
        except Exception as error:
            send(failure(error))


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
