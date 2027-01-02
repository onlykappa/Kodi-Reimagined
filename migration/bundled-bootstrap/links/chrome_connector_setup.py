"""One-time Windows connector setup using an existing Python installation."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess

HOST = 'com.kodi_reimagined.uindex'


def extension_id(value):
    value = str(value or '').strip()
    if not re.fullmatch('[a-p]{32}', value):
        raise ValueError('Copy the 32-letter extension ID from Chrome')
    return value


def registered_python():
    import winreg
    candidates = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, 'Software\\Python\\PythonCore') as root:
                for index in range(winreg.QueryInfoKey(root)[0]):
                    version = winreg.EnumKey(root, index)
                    try:
                        with winreg.OpenKey(root, version + '\\InstallPath') as key:
                            try:
                                path = winreg.QueryValueEx(key, 'ExecutablePath')[0]
                            except FileNotFoundError:
                                path = str(Path(winreg.QueryValueEx(key, '')[0]) / 'python.exe')
                            if Path(path).is_file():
                                candidates.append(str(path))
                    except OSError:
                        pass
        except OSError:
            pass
    for candidate in reversed(candidates):
        try:
            result = subprocess.run([candidate, '-I', '-c', 'import sys,json;print(json.dumps(list(sys.version_info[:2])))'],
                capture_output=True, text=True, timeout=5, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if result.returncode == 0 and tuple(json.loads(result.stdout)) >= (3, 8):
                return candidate
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    return ''


def existing_registration(ident, profile):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software\\Google\\Chrome\\NativeMessagingHosts\\' + HOST) as key:
            filename = winreg.QueryValueEx(key, '')[0]
        value = json.loads(Path(filename).read_text(encoding='utf-8'))
        if value.get('name') == HOST and value.get('allowed_origins') == ['chrome-extension://' + ident + '/'] and Path(value.get('path', '')).is_file():
            config = json.loads((Path(filename).parent / 'bridge-config.json').read_text(encoding='utf-8'))
            if os.path.normcase(os.path.abspath(config.get('profile', ''))) != os.path.normcase(os.path.abspath(profile)):
                raise ValueError('This Chrome connection belongs to another Kodi profile')
            return True
        raise ValueError('A different Chrome connection is already registered')
    except FileNotFoundError:
        return False


def install(profile, ident, resources, cancel=None):
    ident = extension_id(ident)
    if os.name != 'nt':
        raise ValueError('Chrome connector setup is for Windows')
    if existing_registration(ident, profile):
        return {'registered': True, 'existing': True}
    python = registered_python()
    if not python:
        return {'registered': False, 'needs_python': True}
    script = Path(resources) / 'native-host/scripts/install_chrome_metadata_host.py'
    spec = importlib.util.spec_from_file_location('kodi_chrome_connector_installer', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    destination = Path(profile) / 'addon_data/service.kodi.ios.bootstrap/chrome-connector'
    return module.install(profile, ident, destination, python, register=True, cancel=cancel)
