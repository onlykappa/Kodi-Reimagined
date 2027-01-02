"""On a Windows PC the app's modules take the PC's own branches. A test of what the PHONE does gives them a phone's `os` (vault: Tests all green): what
the PC does has its own tests (test_windows_*). Nothing changes on GitHub's Linux and macOS, where os.name is 'posix' already."""
import os
import posixpath
import types
from unittest import mock


def phone_os(paths=False):
    """`os` as a module on a phone sees it: not Windows. `paths`: also a phone's / paths, for code that only takes paths apart and opens none."""
    phone = types.ModuleType('os')
    phone.__dict__.update(os.__dict__)
    phone.name = 'posix'
    if paths:
        phone.path, phone.sep = posixpath, '/'
    return phone


def for_module(unittest_module, *modules):
    """Call from setUpModule: `modules` see a phone until the file's tests are over."""
    for module in modules:
        patcher = mock.patch.object(module, 'os', phone_os())
        patcher.start()
        unittest_module.addModuleCleanup(patcher.stop)
        if hasattr(module, 'wide_page'):        # and asks for a phone's upright page, until a test gives this module a PC's name
            patcher = mock.patch.object(module, 'wide_page', types.SimpleNamespace(wide=lambda module=module: module.os.name == 'nt'))
            patcher.start()
            unittest_module.addModuleCleanup(patcher.stop)
