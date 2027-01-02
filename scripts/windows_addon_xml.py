"""What a Windows build changes in the addon.xml of our three add-ons. One set of rules for the build (windows_initialize.py), the test copy loader and the test copy check."""
import xml.etree.ElementTree as ET

SOURCES = {'service.kodi.ios.bootstrap': 'migration/bundled-bootstrap/addon.xml', 'service.kodi.windows.bootstrap': 'migration/windows/service.kodi.windows.bootstrap/addon.xml',
           'plugin.video.kodi.ios.watch': 'migration/import-overlays/plugin.video.kodi.ios.watch/addon.xml'}
NEEDED = ('service.kodi.ios.bootstrap', 'plugin.googledrive', 'script.module.clouddrive.common', 'plugin.video.kodi.ios.watch', 'plugin.video.youtube')      # by the PC's add-on, once the app is in it


def without_service(root):
    """The shared add-on starts nothing by itself on the PC: the PC's own add-on does."""
    for extension in list(root.findall('extension')):
        if extension.get('point') == 'xbmc.service':
            root.remove(extension)


def with_needed(root):
    for name in NEEDED:
        ET.SubElement(root.find('requires'), 'import', addon=name)


CHANGES = {'service.kodi.ios.bootstrap': without_service, 'service.kodi.windows.bootstrap': with_needed}


def wanted(addon, source, held):
    """The addon.xml (bytes) a copy should hold: the source's text as the build changes it, with the version number the copy's own file (`held`) carries. The copy's own bytes when they
    say the same already. ValueError when one of the two cannot be read."""
    try:
        root, own = ET.fromstring(source), ET.fromstring(held)
    except ET.ParseError as error:
        raise ValueError('%s/addon.xml: %s' % (addon, error))
    CHANGES.get(addon, lambda root: None)(root)
    root.set('version', own.get('version', ''))
    return held if ET.canonicalize(ET.tostring(root)) == ET.canonicalize(ET.tostring(own)) else ET.tostring(root, encoding='utf-8', xml_declaration=True)
