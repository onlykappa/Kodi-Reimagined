"""Windows: can the graphics card decode AV1 in hardware? Read once, beside the other start-up work (never on the play path), kept in the Home window property
KodiIOS.GpuAv1 ('1' / '0'; empty until it is known). The ranking (own_pipeline.codec_risk) treats an unknown answer as "no", the safe side: an AV1 file is then only
a tiebreak loser, never a stutter."""
import re
import subprocess

PROPERTY = 'KodiIOS.GpuAv1'
# Cards with AV1 hardware decode: Intel Xe / Iris Xe / Arc and the 7xx UHD of 12th gen, NVIDIA RTX 30 / 40 / 50 (and RTX A), AMD RX 6000 / 7000 / 9000.
CAPABLE = (
    re.compile(r'(?i)intel.*(\bxe\b|\barc\b|uhd graphics 7\d\d)'),
    re.compile(r'(?i)nvidia.*\brtx\b\s*(a\d{3,4}|[345]0\d\d)'),
    re.compile(r'(?i)(amd|radeon).*\brx\b\s*[679]\d{3}'),
)


def av1_capable(names):
    return any(pattern.search(name) for name in names for pattern in CAPABLE)


def adapter_names(timeout=20):
    """The adapter names Windows lists (virtual monitors included: they never match), or [] when it cannot be asked."""
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', '(Get-CimInstance Win32_VideoController).Name'], capture_output=True, text=True,
                             timeout=timeout, creationflags=0x08000000).stdout
    except Exception:
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


def run(xbmc, monitor, log, window=None, names=adapter_names, wait=8.0):
    """Start-up worker: after `wait` seconds (the first screens come first), read the adapters and set the property. Nothing is set when they cannot be read."""
    try:
        if monitor.waitForAbort(wait):
            return
        found = names()
        if not found:
            log('Kodi Windows gpu: adapters not readable, AV1 stays unknown')
            return
        if window is None:
            import xbmcgui
            window = xbmcgui.Window(10000)
        capable = av1_capable(found)
        window.setProperty(PROPERTY, '1' if capable else '0')
        log('Kodi Windows gpu: AV1 hardware decode %s (%d adapter(s) read)' % ('yes' if capable else 'no', len(found)))
    except Exception as error:
        log('Kodi Windows gpu: probe failed (%s)' % type(error).__name__)
