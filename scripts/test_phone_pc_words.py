"""No page of a phone says "PC" or "Windows": every such sentence of the shared code goes through device_words.here(), stands in a Windows-only branch, or is listed here with its reason."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a real engine
import ast
import re
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.dont_write_bytecode = True
import device_words

NAMED = re.compile(r'\bPCs?\b|\bWindows\b(?! NT)')
LOGGED = ('log', 'self.log', 'xbmc.log', 'self.xbmc.log', 'write', '_say', 'line')
# whole files a phone never opens: P2P, its engine and VPN, the converter and Windows' own file picker
WINDOWS_ONLY = re.compile(r'^(p2p_|vpn_|engine_|elementum_|peer_|win_|windows_|swarm_|torrent_|tool_windows|port_pad|proton_port|dht_|file_picker|chrome_connector_setup)')
# sentence -> why a phone never shows it
UNSEEN = {
    'For downloads to This PC': 'Change folder is drawn on Windows only (download_route_page.wide)', 'Folder for downloads to This PC': 'the same',
    'This PC saves to %s': 'the same', 'New downloads to this PC go there.': 'the same',
    'AllDebrid is not signed in on this PC. Sign in, or download it directly from peers.': 'debrid_drive._pc_no_account is True on Windows only',
    'Trakt needs you to link this PC.': 'sub_pc, read by the Windows sheet only',
    'quality card: not opened (no streaming account on this PC, peers only)': 'a line of the log',
    'converting is off on this PC': 'a line of the log', 'PC download: %s': 'a line of the log', 'PC download %s: %s': 'a line of the log',
    'PC download: not started, the folder is %s': 'a line of the log',
    'PC download: %s failed at %s: %s (%s, file %d of %d, %d of %d bytes, dropped before %d)': 'a line of the log',
    'Windows does not let Kodi save in %s. Choose another folder in Where downloads go, or allow Kodi in Windows Security.': 'folder_check.words has the phone words before it',
}


def windows_branch(node, above):
    while node in above:
        parent = above[node]
        if isinstance(parent, (ast.If, ast.IfExp)) and node is not parent.test:
            test, yes = ast.unparse(parent.test), node in parent.body if isinstance(parent, ast.If) else node is parent.body
            if "== 'nt'" in test and yes or "!= 'nt'" in test and not yes:
                return True
        node = parent
    return False


def sentences(name, text):
    """What a page of this file could say about a PC: every string handed to t() or a dialog, not a key, a log line or a comment."""
    tree = ast.parse(text)
    above = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    notes = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)) or id(node) in notes or ' ' not in node.value or not NAMED.search(node.value):
            continue
        said, parent = node.value, above.get(node)
        called = ast.unparse(parent.func) if isinstance(parent, ast.Call) else ''
        if said.startswith(('Kodi Windows', 'Kodi iOS', 'Mozilla')) or called in LOGGED or said in UNSEEN or windows_branch(node, above):
            continue
        if said in device_words.PHONE and called != 't':      # a table or a comparison: the words are changed where they are shown
            continue
        yield '%s: %s' % (name, said[:100])


class Words(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        files = [(path.name, path.read_text(encoding='utf-8')) for path in sorted(BOOT.rglob('*.py')) if not WINDOWS_ONLY.match(path.name)]
        cls.said = [line for name, text in files if NAMED.search(text) for line in sentences(name, text)]

    def test_a_phone_page_never_says_pc(self):
        self.assertEqual(self.said, [])

    def test_the_check_sees_a_new_one(self):
        self.assertTrue(list(sentences('x.py', "box(t('Look on this PC'))")))
        self.assertTrue(list(sentences('x.py', "box(t('Saved to this PC'))")), 'in the table, but not passed through here()')
        self.assertFalse(list(sentences('x.py', "box(t(device_words.here('Saved to this PC')))")))
        self.assertFalse(list(sentences('x.py', "import os\nif os.name == 'nt':\n    box(t('Look on this PC'))")))
        self.assertTrue(list(sentences('x.py', "import os\nif os.name == 'nt':\n    pass\nelse:\n    box(t('Look on this PC'))")))


if __name__ == '__main__':
    unittest.main()
