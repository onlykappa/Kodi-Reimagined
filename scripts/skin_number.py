"""The skin's own version number stays 3.4.8 in every package, for as long as base/bootstrap.stage_skins is as it is.

A phone keeps the skin it already has, and stops its set-up with "Existing writable skin version conflicts" when a package brings another number: everyone who updates would
see "Setup could not finish". Changed pages do not need a new number, the app draws them again itself (portrait.fingerprint). Whoever wants to raise it changes stage_skins first."""
from pathlib import Path
import xml.etree.ElementTree as ET

NUMBER = '3.4.8'


def check(skin):
    """Called by both builders on the skin that goes into the package."""
    found = ET.parse(Path(skin) / 'addon.xml').getroot().get('version')
    if found != NUMBER:
        raise ValueError('The skin in this package is number %s, not %s: every phone that updates would stop in its set-up (see skin_number.py)' % (found, NUMBER))
