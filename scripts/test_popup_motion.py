"""Pop-ups of the Windows skin as Kodi moves them (Sir's 14 photos, 2026-12-23: a second Close, buttons over a choice, cards off the screen).

Kodi plays a conditional slide backwards when its condition ends and leaves the control at the slide's START value. A pop-up opens empty and is filled a moment
later, so a slide that starts anywhere but 0 stays behind and is added to the right one. The small model here follows that rule through every state."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import dpad  # noqa: E402
import holdmenu  # noqa: E402
import picklist  # noqa: E402
import setcontrols  # noqa: E402
import textreader  # noqa: E402

W, H = 1920, 1080
TOKEN = re.compile(r'\[|\]|\+|\||!|[A-Za-z][\w.]*(?:\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?(?:\.\w+)*')


def truth(text, atom):
    """Kodi's conditions: ! binds one term, + is and, | is or."""
    tokens = TOKEN.findall(text)
    at = [0]

    def take():
        at[0] += 1
        return tokens[at[0] - 1]

    def term():
        t = take()
        if t == '!':
            return not term()
        if t == '[':
            value = either()
            take()
            return value
        return atom(t)

    def chain(part, sign, join):
        value = part()
        while at[0] < len(tokens) and tokens[at[0]] == sign:
            take()
            other = part()
            value = join(value, other)
        return value

    def both():
        return chain(term, '+', lambda a, b: a and b)

    def either():
        return chain(both, '|', lambda a, b: a or b)
    return either()


class State:
    def __init__(self, props=None, rows=None, at=0, focus=None):
        self.props, self.rows, self.at, self.focus = props or {}, rows or {}, at, focus

    def value(self, name):
        m = re.match(r'Container\((\d+)\)\.(NumItems|Position)$', name)
        if m:
            return str(self.rows.get(m.group(1), 0) if m.group(2) == 'NumItems' else self.at)
        m = re.match(r'Window\(\)\.Property\((.*)\)$', name)
        return self.props.get(m.group(1), '') if m else ''

    def atom(self, a):
        if a.lower() in ('true', 'false'):
            return a.lower() == 'true'
        name, inner = re.match(r'([\w.]+)\((.*)\)$', a).groups()
        name = name.lower()
        if name == 'control.hasfocus':
            return inner == str(self.focus)
        if name == 'string.isempty':
            return not self.value(inner)
        left, right = inner.rsplit(',', 1)
        got = self.value(left)
        if name.startswith('integer.'):
            a, b = int(got or 0), int(right)
            return {'integer.isequal': a == b, 'integer.isgreater': a > b, 'integer.isless': a < b}[name]
        return {'string.isequal': got.lower() == right.lower(), 'string.contains': right.lower() in got.lower(), 'string.startswith': got.lower().startswith(right.lower())}[name]

    def on(self, text):
        return truth(text, self.atom)


def slides(node):
    for a in node.findall('animation'):
        if a.get('effect') == 'slide' and (a.text or '').strip() == 'Conditional':
            yield a


def pair(text):
    x, y = (text or '0,0').split(',')
    return float(x), float(y)


def placed(xml, states):
    """What is on screen in the last of these states, after the window went through all of them: [(control, left, top, width, height)]."""
    now, out = states[-1], []

    def walk(node, ox, oy, pw, ph):
        for c in node.findall('control'):
            if not all(now.on(v.text) for v in c.findall('visible') if v.text):
                continue
            w = float(c.findtext('width') or pw)
            h = float(c.findtext('height') or ph)
            x, y = ox + dpad.num(c, 'left'), oy + dpad.num(c, 'top')
            if c.findtext('centertop') == '50%':
                y = oy + ph / 2 - h / 2
            for a in slides(c):
                seen = [s.on(a.get('condition')) for s in states]
                if any(seen):
                    dx, dy = pair(a.get('end' if seen[-1] else 'start'))
                    x, y = x + dx, y + dy
            if c.get('type') == 'group':
                walk(c, x, y, w, h)
            else:
                out.append((c, x, y, w, h))
    walk(ET.fromstring(xml.encode('utf-8')).find('controls'), 0, 0, W, H)
    return out


def resting(root):
    """Conditional slides and zooms done at once that do not start where the control stands: they never come back."""
    for node in root.iter('control'):
        own = [node.findtext(k) or '0' for k in ('left', 'top', 'width', 'height')]
        for a in node.findall('animation'):
            if (a.text or '').strip().lower() != 'conditional' or (a.get('condition') or '').strip().lower() == 'true' or (a.get('time') or '0').strip() != '0':
                continue
            start = [s.strip() for s in (a.get('start') or '').split(',') if s.strip()]
            if a.get('effect') == 'slide' and any(float(s) for s in start):
                yield node, a
            if a.get('effect') == 'zoom' and start and any(s != '100' for s in start) and start != own:
                yield node, a


def ready(xml):
    return dpad.fix(xml) or xml


class Cards(unittest.TestCase):
    def check(self, name, xml, states, rows=None):
        things = placed(ready(xml), states)
        words = [(re.sub(r'\[/?B\]', '', states[-1].value(m.group(1)) if m else c.findtext('label') or ''), x, y, w, h)
                 for c, x, y, w, h in things for m in [re.match(r'\[B\]\$INFO\[(.*)\]\[/B\]$', c.findtext('label') or '')] if c.get('type') == 'label']
        card = max((t for t in things if t[0].get('type') == 'image' and not (t[3] >= W and t[4] >= H)), key=lambda t: t[3] * t[4])
        _, cx, cy, cw, ch = card
        self.assertTrue(0 <= cx and 0 <= cy and cx + cw <= W and cy + ch <= H, (name, 'card off the screen', card[1:]))
        self.assertLessEqual(abs(cy + ch / 2 - H / 2), 3, (name, 'card not in the middle', card[1:]))
        buttons = [t for t in things if t[0].get('type') == 'button' and t[0].get('id') not in dpad.SCRIMS]
        self.assertTrue(buttons, name)
        for c, x, y, w, h in buttons:
            self.assertTrue(cx <= x and cy <= y and x + w <= cx + cw and y + h <= cy + ch, (name, c.get('id'), 'button outside its card', (x, y, w, h), card[1:]))
            for d, a, b, e, f in buttons:
                self.assertTrue(d is c or x + w <= a or a + e <= x or y + h <= b or b + f <= y, (name, c.get('id'), d.get('id'), 'two buttons in one place'))
        ways = [w for w in words if w[0].lower() in ('close', 'cancel', 'done')]
        self.assertLessEqual(len(ways), 1, (name, 'more than one Close', ways))
        body = [(x, y, w, min(h, rows[1]) if rows else h) for c, x, y, w, h in things if c.get('type') in ('list', 'textbox')]
        for x, y, w, h in body:
            self.assertLessEqual(y + h, cy + ch, (name, 'content below its card'))
            for c, a, b, e, f in buttons:
                self.assertTrue(b >= y + h or b + f <= y, (name, c.get('id'), 'button over the content'))
        return things

    def test_choices_from_empty_to_filled(self):
        for wide in (750, 900):
            xml = setcontrols.choice(wide)
            for mode in ('one', 'several'):
                for n in range(1, 8):
                    # as Kodi sees it: nothing, then the words, then the rows one by one
                    states = [State()] + [State({'sc.title': 't', 'sc.mode': mode}, {'9300': k}) for k in range(0, n + 1)]
                    with self.subTest(wide=wide, mode=mode, rows=n):
                        self.check('choice %s %d' % (mode, n), xml, states, ('rows', min(n, 6) * setcontrols.ROW_H))

    def test_questions_from_empty_to_filled(self):
        for n in range(1, 8):
            for second, danger in (('', ''), ('Go', ''), ('Go', 'true')):
                props = {'sa.title': 't', 'sa.text': 'x', 'sa.lines': str(n), 'sa.b1': 'Cancel', 'sa.b2': second, 'sa.danger': danger}
                keys = list(props)
                states = [State()] + [State({k: props[k] for k in keys[:i + 1]}) for i in range(len(keys))]
                with self.subTest(lines=n, second=second, danger=danger):
                    self.check('ask %d' % n, setcontrols.ask(), states)

    def test_the_other_cards(self):
        for lines, n in picklist.SHAPES:
            with self.subTest(pick=(lines, n)):
                self.check('pick', picklist.page(), [State(), State({'pl.shape': '0_1'}), State({'pl.shape': '%d_%d' % (lines, n)})], ('rows', n * picklist.PITCH[lines] - 8))
        for n in range(1, holdmenu.MAX + 1):
            with self.subTest(hold=n):
                self.check('hold', holdmenu.page(), [State(), State({'hm.count': '1'}), State({'hm.count': str(n)})])
        for n in range(1, textreader.MAX_LINES + 1):
            with self.subTest(text=n):
                self.check('text', textreader.page(), [State(), State({'tr.lines': '1'}), State({'tr.lines': str(n)})], ('text', n * textreader.LINE))

    def test_the_model_sees_the_old_fault(self):
        bad = setcontrols.choice().replace('start="0,0" end="0,-450"', 'start="0,-450" end="0,-450"')
        self.assertNotEqual(bad, setcontrols.choice())
        with self.assertRaises(AssertionError):
            self.check('old', bad, [State(), State({'sc.mode': 'one'}, {'9300': 6})], ('rows', 540))


class OneClose(unittest.TestCase):
    def test_a_page_with_its_own_way_out_gets_no_second_one(self):
        pages = {n: x for n, x in zip(setcontrols.FILES, (setcontrols.choice(), setcontrols.number(), setcontrols.ask(), setcontrols.choice(900)))}
        pages.update({'IOSPickList.xml': picklist.page(), 'IOSHoldMenu.xml': holdmenu.page(), 'IOSTextReader.xml': textreader.page()})
        for name, xml in pages.items():
            out = ready(xml)
            self.assertNotIn('id="9097"', out, name)
            self.assertNotIn('id="9001"', out, name)

    def test_a_page_without_one_still_gets_it(self):
        xml = ('<window><defaultcontrol>5</defaultcontrol><controls><control type="button" id="5"><left>700</left><top>300</top><width>300</width><height>80</height>'
               '<label>Play</label></control></controls></window>')
        self.assertIn('id="9097"', dpad.fix(xml))


class Slides(unittest.TestCase):
    def test_every_slide_in_our_pages_starts_at_rest(self):
        import addonbrowse
        import kodiconfirm
        import stdlists
        self.assertIn('start="0,0"', stdlists._slides([(40, 'true')]))
        self.assertIn('start="0,0"', kodiconfirm._slide(40, 'x'))
        for source in (ROOT / 'migration/windows/ui').glob('*.py'):
            text = source.read_text(encoding='utf-8')
            for m in re.finditer(r'effect="slide"[^>]*?start="([^"]*)" end="([^"]*)" time="0"', text):
                self.assertEqual(m.group(1), '0,0', source.name)
        self.assertTrue(addonbrowse)

    def test_the_built_skin(self):
        import os
        skin = os.environ.get('KODI_BUILT_SKIN')
        if not skin:
            self.skipTest('KODI_BUILT_SKIN not set')
        for path in sorted((Path(skin) / '1080i').glob('*.xml')):
            self.assertEqual([a.attrib for _, a in resting(ET.parse(path).getroot())], [], path.name)


if __name__ == '__main__':
    unittest.main()
