"""Windows only: a real VPN check before a stream from peers (board 40 Design/windows-p2p-board/vpn-home-network.png; owner, 2026-12-19).

The phone's vpn_hint can only read the interface list; on a PC that says nothing, so the PC learns its HOME internet address once (with the VPN off, one online address check,
saved on this PC only) and later compares. Before a stream three things must hold: a VPN adapter carries the internet traffic, the internet address is not the saved home one,
and the peer engine (Elementum) is bound to that adapter, so its traffic stops if the VPN drops. Every address stays on this PC: it is shown on the cards and saved in one local
file, never written to a log, uploaded or sent anywhere except to the address service that is asked for it. Nothing here changes a VPN or a network setting.

assess() is pure: the readers (adapters, address, engine settings) are passed in, so tests run with made-up addresses.
"""
import json
import os
import re
import time

STORE = 'home-network.json'
ADDRESS_URL = 'https://api.ipify.org'
VPN_WORDS = re.compile(r'wireguard|wintun|openvpn|tap-windows|\btap\b|\btun\b|vpn|proton|nord|mullvad|surfshark|expressvpn|cyberghost|windscribe|anyconnect|fortinet|pulse secure|globalprotect|ivpn|pia ', re.I)
ON, OFF, UNBOUND, UNSAVED, CANNOT = 'on', 'off', 'unbound', 'unsaved', 'cannot'


def is_vpn(adapter):
    """True for an adapter whose description says it is a VPN (or a tunnel interface type)."""
    return bool(VPN_WORDS.search(' '.join(str(adapter.get(k) or '') for k in ('name', 'description')))) or int(adapter.get('type') or 0) in (53, 131)


def adapters_ps():
    """[{'name', 'description', 'type', 'ip', 'default': bool}] of the adapters that are up, the one carrying the default route flagged. PowerShell, no admin needed."""
    import subprocess
    script = ("$r = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | Sort-Object { $_.RouteMetric + $_.InterfaceMetric } | Select-Object -First 1; "
              "$d = if ($r) { $r.ifIndex } else { -1 }; "
              "Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Up' } | ForEach-Object { "
              "$ip = (Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress; "
              "[pscustomobject]@{name=$_.Name; description=$_.InterfaceDescription; type=[int]$_.InterfaceType; ip=$ip; default=($_.ifIndex -eq $d)} } | ConvertTo-Json -Compress")
    out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, text=True, timeout=20,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout.strip()
    data = json.loads(out) if out else []
    return [data] if isinstance(data, dict) else data


def public_address(get=None, timeout=8):
    """The internet address a web service sees for this PC ('' when it cannot be asked). One request; the answer is never logged."""
    try:
        if get is None:
            import urllib.request
            with urllib.request.urlopen(ADDRESS_URL, timeout=timeout) as response:
                text = response.read(64).decode('ascii', 'ignore').strip()
        else:
            text = str(get(ADDRESS_URL) or '').strip()
        return text if re.fullmatch(r'[0-9a-fA-F:.]{7,45}', text) else ''
    except Exception:
        return ''


def engine_binding(read):
    """The adapter name or address the peer engine is bound to ('' when it follows the system). `read(id)` reads one Elementum setting."""
    if str(read('listen_autodetect_ip') or 'true').lower() == 'true':
        return ''     # follows the system's own route
    return ' '.join(str(read(k) or '') for k in ('listen_interfaces', 'outgoing_interfaces')).strip()


def bound_to(binding, adapter):
    text = binding.lower()
    return bool(text) and any(x and x.lower() in text for x in (adapter.get('name'), adapter.get('ip')))


def assess(home, address, table, binding):
    """-> {'state', 'checks': [(words, True | False | None)], 'adapter': name, 'home', 'now'}.
    home: the saved home address or ''. address: what a web service sees now ('' when it could not be asked). table: adapters_ps()'s list. binding: engine_binding()'s text."""
    route = next((a for a in table if a.get('default')), None)
    vpn = route if route and is_vpn(route) else next((a for a in table if is_vpn(a) and a.get('default')), None)
    in_use = vpn is not None
    out = {'adapter': (vpn or route or {}).get('name') or '', 'ip': (vpn or {}).get('ip') or '', 'home': home, 'now': address, 'checks': [], 'vpn': in_use}
    out['checks'].append(('VPN adapter in use' if in_use else 'No VPN adapter in use', in_use))
    if not home:
        out['checks'].append(('Home network not saved', None))
        out['state'] = UNSAVED
        return out
    if not address:
        out['checks'].append(('Could not check the internet address', None))
        out['state'] = CANNOT
        return out
    different = address != home
    out['checks'].append(('Not your home address' if different else 'This is your home address', different))
    if not (in_use and different):
        out['state'] = OFF
        return out
    tied = bound_to(binding, vpn)      # the engine must be bound to the VPN adapter, so its traffic stops if the VPN drops (owner, 2026-12-19: bind Elementum to the VPN)
    out['checks'].append(('Peer traffic stays on the VPN' if tied else 'Peer engine not on a VPN adapter', tied))
    out['state'] = ON if tied else UNBOUND
    return out


def bind_engine(write, adapter):
    """Point the peer engine at the VPN adapter (Elementum's own interface settings): it listens and connects only through it, so nothing leaves on another adapter while the VPN is down."""
    name = str(adapter or '').strip()
    if not name:
        return False
    write('listen_autodetect_ip', 'false')
    write('listen_interfaces', name)
    write('outgoing_interfaces', name)
    return True


BOUND = 'engine-binding.json'


def bound_by_app(profile):
    """The adapter name the app last bound the engine to ('' if never): only a binding the app made itself is moved to a new VPN adapter, never one the person chose."""
    try:
        with open(os.path.join(profile, BOUND), encoding='utf-8') as handle:
            return str(json.load(handle).get('adapter') or '')
    except Exception:
        return ''


def note_bound(profile, adapter):
    os.makedirs(profile, exist_ok=True)
    with open(os.path.join(profile, BOUND), 'w', encoding='utf-8', newline='\n') as handle:
        json.dump({'adapter': adapter}, handle)


def store_path(profile):
    return os.path.join(profile, STORE)


def load_home(profile):
    try:
        with open(store_path(profile), encoding='utf-8') as handle:
            data = json.load(handle)
        return str(data.get('address') or ''), float(data.get('saved') or 0)
    except Exception:
        return '', 0.0


def save_home(profile, address, now=None):
    os.makedirs(profile, exist_ok=True)
    with open(store_path(profile), 'w', encoding='utf-8') as handle:
        json.dump({'address': address, 'saved': now or time.time()}, handle)


def forget_home(profile):
    try:
        os.remove(store_path(profile))
    except OSError:
        pass


def learn(profile, table, address):
    """The home-network step with the VPN off: -> ('saved' | 'still_on' | 'failed', detail). Saves only when no VPN adapter carries the traffic and an address came back."""
    if not address:
        return 'failed', ''
    route = next((a for a in table if a.get('default')), None)
    if route is not None and is_vpn(route):
        return 'still_on', route.get('name') or ''
    save_home(profile, address)
    return 'saved', ''
