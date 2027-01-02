"""Settings > How it works (DEC-076, boards K1-K4): a page of rows (portrait/IOSSection.xml, the Settings category page), and for
each row a page of numbered steps (portrait/IOSHowSteps.xml). Watching has a Stream / Download switch.
RunScript(service.kodi.ios.bootstrap,how_it_works_page[,<page key>]). The words are in resources/lib/how_it_works_rows.py."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import how_it_works_rows as hw
from reimagined_words import t

BACK = (9, 10, 92, 110)
ROW_BASE = 9600     # IOSSection.xml: row n is button 9600+n
SWITCH_BASE = 9020  # IOSHowSteps.xml: the Stream / Download switch


def show_steps(xbmcgui, key):
    """One page of steps. Returns when it is closed."""
    class Steps(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.variant = hw.SWITCH[0][0]
            self.fill()

        def fill(self):
            for name, value in hw.properties(key, self.variant).items():
                self.setProperty(name, t(value))

        def onAction(self, action):
            if action.getId() in BACK:
                self.close()

        def onClick(self, control):
            if control == 9001:
                self.close()
            elif SWITCH_BASE <= control < SWITCH_BASE + len(hw.SWITCH):
                self.variant = hw.SWITCH[control - SWITCH_BASE][0]
                self.fill()

    page = Steps('IOSHowSteps.xml', HERE, 'Default', '1080i')
    page.doModal()
    del page


def show_list(xbmcgui):
    class Rows(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for name, value in hw.list_properties().items():
                self.setProperty(name, t(value))

        def onAction(self, action):
            if action.getId() in BACK:
                self.close()

        def onClick(self, control):
            if control == 9001:
                self.close()
            elif ROW_BASE < control <= ROW_BASE + len(hw.ROWS):
                key = hw.ROWS[control - ROW_BASE - 1][0]
                if key in hw.COMING_LATER or key not in hw.PAGES:
                    return      # Sports: "Coming later", nothing to open
                show_steps(xbmcgui, key)

    page = Rows('IOSSection.xml', HERE, 'Default', '1080i')
    page.doModal()
    del page


def run(key=''):
    import xbmcgui
    if key in hw.PAGES:
        show_steps(xbmcgui, key)
    else:
        show_list(xbmcgui)


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '')
