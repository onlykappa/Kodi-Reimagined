"""Windows only: a real VPN check before a stream from peers (board 40 Design/windows-p2p-board/vpn-home-network.png; owner, 2026-12-19).

The phone's vpn_hint can only read the interface list; on a PC that says nothing, so the PC learns its HOME internet address once (with the VPN off, one online address check,
saved on this PC only) and later compares. Before a stream three things must hold: a VPN adapter carries the internet traffic, the internet address is not the saved home one,
and the peer engine (Elementum) is bound to that adapter, so its traffic stops if the VPN drops. Every address stays on this PC: it is shown on the cards and saved in one local
file, never written to a log, uploaded or sent anywhere except to the address service that is asked for it. Nothing here changes a VPN or a network setting.

assess() is pure: the readers (adapters, address, engine settings) are passed in, so tests run with made-up addresses.
"""
import ctypes
import json
import os
import re
import time
from reimagined_words import t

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


# The same list asked of Windows directly (PowerShell takes seconds to start). Plain ctypes types only, so this module still loads off Windows.
class _Sockaddr(ctypes.Structure):      # SOCKADDR_INET: 28 bytes; `ip` holds the IPv4 address
    _fields_ = [('family', ctypes.c_uint16), ('port', ctypes.c_uint16), ('ip', ctypes.c_ubyte * 4), ('rest', ctypes.c_uint32 * 5)]


class _Route(ctypes.Structure):      # MIB_IPFORWARD_ROW2
    _fields_ = [('luid', ctypes.c_uint64), ('index', ctypes.c_uint32), ('prefix', _Sockaddr), ('length', ctypes.c_uint8), ('next_hop', _Sockaddr), ('site_length', ctypes.c_uint8),
                ('valid', ctypes.c_uint32), ('preferred', ctypes.c_uint32), ('metric', ctypes.c_uint32), ('protocol', ctypes.c_int32), ('flags', ctypes.c_uint8 * 4),
                ('age', ctypes.c_uint32), ('origin', ctypes.c_int32)]


class _Unicast(ctypes.Structure):      # IP_ADAPTER_UNICAST_ADDRESS, as far as the address
    pass


_Unicast._fields_ = [('length', ctypes.c_uint32), ('flags', ctypes.c_uint32), ('next', ctypes.POINTER(_Unicast)), ('address', ctypes.c_void_p), ('address_length', ctypes.c_int32)]


class _Adapter(ctypes.Structure):      # IP_ADAPTER_ADDRESSES, as far as the IPv4 metric
    pass


_Adapter._fields_ = [('length', ctypes.c_uint32), ('index', ctypes.c_uint32), ('next', ctypes.POINTER(_Adapter)), ('guid', ctypes.c_char_p), ('unicast', ctypes.POINTER(_Unicast)),
                     ('anycast', ctypes.c_void_p), ('multicast', ctypes.c_void_p), ('dns', ctypes.c_void_p), ('suffix', ctypes.c_wchar_p), ('description', ctypes.c_wchar_p),
                     ('name', ctypes.c_wchar_p), ('mac', ctypes.c_ubyte * 8), ('mac_length', ctypes.c_uint32), ('flags', ctypes.c_uint32), ('mtu', ctypes.c_uint32),
                     ('type', ctypes.c_uint32), ('status', ctypes.c_int32), ('index6', ctypes.c_uint32), ('zones', ctypes.c_uint32 * 16), ('prefixes', ctypes.c_void_p),
                     ('send_speed', ctypes.c_uint64), ('receive_speed', ctypes.c_uint64), ('wins', ctypes.c_void_p), ('gateways', ctypes.c_void_p), ('metric', ctypes.c_uint32)]

NET_CLASS = r'SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}'


def _interfaces():
    """Every network interface Windows has: [{'index', 'guid', 'name', 'description', 'type', 'up', 'ip', 'metric'}] (GetAdaptersAddresses)."""
    get = ctypes.WinDLL('iphlpapi').GetAdaptersAddresses
    get.argtypes, get.restype = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)], ctypes.c_uint32
    size = ctypes.c_uint32(32768)
    for _ in range(4):      # the list can grow between two calls
        buffer = ctypes.create_string_buffer(size.value)
        error = get(0, 0x10E, None, buffer, ctypes.byref(size))      # both families; no anycast, multicast or DNS lists; interfaces without an address too
        if error != 111:      # ERROR_BUFFER_OVERFLOW
            break
    if error:
        raise OSError('GetAdaptersAddresses %d' % error)
    out, node = [], ctypes.cast(buffer, ctypes.POINTER(_Adapter))
    while node:
        row, ip = node.contents, None
        entry = row.unicast
        while entry and ip is None:
            address = ctypes.cast(entry.contents.address, ctypes.POINTER(_Sockaddr))
            if address and address.contents.family == 2:
                ip = '.'.join(str(part) for part in address.contents.ip)
            entry = entry.contents.next
        out.append({'index': row.index, 'guid': (row.guid or b'').decode('ascii', 'replace'), 'name': row.name, 'description': row.description, 'type': row.type,
                    'up': row.status == 1, 'ip': ip, 'metric': row.metric})
        node = row.next
    return out


def _default_routes():
    """[(interface index, route metric)] of the 0.0.0.0/0 routes (GetIpForwardTable2)."""
    library = ctypes.WinDLL('iphlpapi')
    get, free = library.GetIpForwardTable2, library.FreeMibTable
    get.argtypes, get.restype = [ctypes.c_uint16, ctypes.POINTER(ctypes.c_void_p)], ctypes.c_uint32
    free.argtypes, free.restype = [ctypes.c_void_p], None
    table = ctypes.c_void_p()
    error = get(2, ctypes.byref(table))
    if error:
        raise OSError('GetIpForwardTable2 %d' % error)
    try:
        count = ctypes.c_uint32.from_address(table.value).value
        rows = (_Route * count).from_address(table.value + ctypes.alignment(_Route))
        return [(row.index, row.metric) for row in rows if row.prefix.family == 2 and row.length == 0 and not any(row.prefix.ip)]
    finally:
        free(table)


def _shown_adapters():
    """The interface ids Get-NetAdapter lists: network adapters Windows does not mark hidden. Loopback, tunnel helpers, WAN miniports and dial-up connections are not among them."""
    import winreg
    out = set()
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, NET_CLASS) as root:
        for number in range(winreg.QueryInfoKey(root)[0]):
            name = winreg.EnumKey(root, number)
            if not name.isdigit():
                continue
            try:
                with winreg.OpenKey(root, name) as key:
                    if not winreg.QueryValueEx(key, 'Characteristics')[0] & 0x8:      # NCF_HIDDEN
                        out.add(str(winreg.QueryValueEx(key, 'NetCfgInstanceId')[0]).lower())
            except OSError:
                pass      # one without these values is no adapter; if it carried the traffic the read counts as incomplete
    return out


def pick(interfaces, routes, shown):
    """adapters_ps()'s list from the direct tables. Raises ValueError whenever the answer could differ from PowerShell's: no default route, a route on an interface nothing is
    known about, two interfaces equally good, or the best route on an adapter that is not listed as up."""
    metrics = {row['index']: row['metric'] for row in interfaces}
    if not routes or any(index not in metrics for index, _ in routes):
        raise ValueError('no default route, or one without its interface')
    costs = [(metric + metrics[index], index) for index, metric in routes]
    best = {index for cost, index in costs if cost == min(costs)[0]}
    listed = [row for row in interfaces if row['up'] and row['guid'].lower() in shown]
    chosen = [row for row in listed if row['index'] in best]
    if len(best) != 1 or len(chosen) != 1 or not chosen[0]['ip'] or not all(row['name'] and row['description'] for row in listed):
        raise ValueError('the adapter that carries the traffic is not clear')
    return [{'name': row['name'], 'description': row['description'], 'type': row['type'], 'ip': row['ip'], 'default': row is chosen[0]} for row in listed]


def adapters_direct():
    return pick(_interfaces(), _default_routes(), _shown_adapters())


def adapters():
    """The adapters that are up, as adapters_ps(): asked of Windows directly, and of PowerShell whenever that fails or is not complete. Read anew every time."""
    try:
        return adapters_direct()
    except Exception:
        return adapters_ps()


def public_address(get=None, timeout=8):
    """The internet address a web service sees for this PC ('' when it cannot be asked). One request; the answer is never logged."""
    try:
        if get is None:
            import urllib.request
            import web_name
            with web_name.urlopen(ADDRESS_URL, timeout=timeout) as response:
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
    out['checks'].append((t('VPN adapter in use') if in_use else t('No VPN adapter in use'), in_use))
    if not home:
        out['checks'].append((t('Home network not saved'), None))
        out['state'] = UNSAVED
        return out
    if not address:
        out['checks'].append((t('Could not check the internet address'), None))
        out['state'] = CANNOT
        return out
    different = address != home
    out['checks'].append((t('Not your home address') if different else t('This is your home address'), different))
    if not (in_use and different):
        out['state'] = OFF
        return out
    tied = bound_to(binding, vpn)      # the engine must be bound to the VPN adapter, so its traffic stops if the VPN drops (owner, 2026-12-19: bind Elementum to the VPN)
    out['checks'].append((t('Peer traffic stays on the VPN') if tied else t('Peer engine not on a VPN adapter'), tied))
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
