"""Kodi's own debug logging starts switched off once per phone (owner, 2026-12-06: "turn off debugging ... it can be turned on and off manually").

The setting (System > Logging, debug.showloginfo) lives in the phone's profile, so an old install kept it on for ever and every log was 10-30k lines of
add-on noise. Turning it off happens ONCE, marked by a file, so the owner turning it back on later is never undone."""
import json

SETTING = 'debug.showloginfo'
MARKER = 'debug_default_off.done'


def reset_once(rpc, folder, log=lambda text: None):
    """rpc(dict) -> dict (xbmc.executeJSONRPC through json); folder: a pathlib.Path the add-on may write to. Returns 'off', 'already off' or 'skipped'."""
    marker = folder / MARKER
    try:
        if marker.exists():
            return 'skipped'
        answer = rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue', 'params': {'setting': SETTING}})
        on = bool(((answer or {}).get('result') or {}).get('value'))
        state = 'already off'
        if on:
            rpc({'jsonrpc': '2.0', 'id': 2, 'method': 'Settings.SetSettingValue', 'params': {'setting': SETTING, 'value': False}})
            state = 'off'
        folder.mkdir(parents=True, exist_ok=True)
        marker.write_text(state)
        log('Kodi iOS startup: debug logging %s (switch it on in System > Logging when needed; it stays as you leave it)' % state)
        return state
    except Exception as error:
        log('Kodi iOS startup: debug logging default not applied (%s)' % type(error).__name__)
        return 'skipped'


def kodi_rpc(xbmc):
    return lambda request: json.loads(xbmc.executeJSONRPC(json.dumps(request)))
