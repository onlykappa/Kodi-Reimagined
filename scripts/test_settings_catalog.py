"""Kodi's settings categories as portrait pages (owner-approved docs/design/settings-redesign-mockups.html boards D, E, K): the catalog that turns Kodi's settings.xml and JSON-RPC into rows. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import settings_catalog as cat  # noqa: E402
import settings_page  # noqa: E402,F401  (imports cleanly)
import portrait  # noqa: E402

XML = """<settings version="1"><section id="player" label="14200">
<category id="subtitles" label="287"><group id="1" label="39186"><setting id="subtitles.fontname" label="14089"/><setting id="subtitles.fontsize" label="14093"/>
<setting id="subtitles.colorpick" label="737"/><setting id="subtitles.bgopacity" label="746"/></group><group id="2"><setting id="subtitles.parsecaptions" label="39188"/></group>
<group id="3" label="14235"><setting id="subtitles.missing"/></group></category>
<category id="empty" label="0"></category></section>
<section id="system" label="13000"><category id="display" label="14220"><group id="1" label="16000"><setting id="videoscreen.monitor" label="1"/></group></category></section></settings>"""


def s(**kw):
    base = {'id': 'x', 'label': 'X', 'type': 'boolean', 'value': False, 'enabled': True, 'control': {'type': 'toggle'}, 'help': ''}
    base.update(kw)
    return base


class Parse(unittest.TestCase):
    def test_groups_keep_kodis_order_and_titles(self):
        groups = cat.parse_groups(XML, 'player', 'subtitles')
        self.assertEqual([g[0] for g in groups], [39186, None, 14235])
        self.assertEqual(groups[0][1], ['subtitles.fontname', 'subtitles.fontsize', 'subtitles.colorpick', 'subtitles.bgopacity'])
        self.assertEqual(cat.parse_groups(XML, 'player', 'nothing'), [])
        self.assertEqual(cat.category_title(XML, 'player', 'subtitles'), 287)
        self.assertEqual(cat.setting_labels(XML, 'player', 'subtitles')['subtitles.colorpick'], 737)


class Kinds(unittest.TestCase):
    def test_what_a_tap_does(self):
        self.assertEqual(cat.kind_of(s()), 'switch')
        self.assertEqual(cat.kind_of(s(type='integer', control={'type': 'list'}, options=[{'label': 'a', 'value': 1}])), 'choice')
        self.assertEqual(cat.kind_of(s(type='integer', minimum=12, maximum=74, step=2, control={'type': 'spinner'})), 'number')
        self.assertEqual(cat.kind_of(s(type='string', control={'type': 'edit'})), 'text')
        for native in ('action', 'path', 'addon', 'list'):
            self.assertEqual(cat.kind_of(s(type=native)), 'native')
        self.assertEqual(cat.kind_of(s(type='string', options=[{'label': 'a', 'value': 'a'}], control={'type': 'list', 'multiselect': True})), 'native')

    def test_values_are_one_grey_line(self):
        choice = s(type='integer', value=2, options=[{'label': 'Bottom of screen', 'value': 2}], control={'type': 'list'})
        self.assertEqual(cat.value_text(choice), 'Bottom of screen')
        self.assertEqual(cat.value_text(s(type='string', value='Default DejaVu Sans', options=[{'label': 'Default DejaVu Sans', 'value': 'Default DejaVu Sans'}])), 'DejaVu Sans')
        self.assertEqual(cat.value_text(s(type='integer', value=75, minimum=0, maximum=0, control={'type': 'slider', 'format': 'percentage'})), '75 %')
        self.assertEqual(cat.value_text(s(type='number', value=4.95, minimum=0.0, maximum=50.0, control={'type': 'slider'})), '4.95')
        self.assertEqual(cat.value_text(s()), '')
        self.assertEqual(cat.value_text(s(type='string', value='secret', control={'type': 'edit', 'hidden': True})), '•' * 6)

    def test_long_labels_are_shortened_where_known(self):
        self.assertEqual(cat.short_label('Allow hardware acceleration - VTBox'), 'Hardware acceleration (VTBox)')
        self.assertEqual(cat.short_label('Brightness'), 'Brightness')


class Numbers(unittest.TestCase):
    def test_ranges_and_steps(self):
        size = s(type='integer', value=42, minimum=12, maximum=74, step=2, control={'type': 'spinner'})
        self.assertEqual(cat.number_range(size), (12, 74, 2))
        self.assertEqual(cat.step_value(size, 1), 44)
        size['value'] = 74
        self.assertIsNone(cat.step_value(size, 1))
        percent = s(type='integer', value=100, minimum=0, maximum=0, control={'type': 'slider', 'format': 'percentage'})
        self.assertEqual(cat.number_range(percent), (0, 100, 5))   # Kodi reports a percent slider as 0 to 0
        self.assertEqual(cat.step_value(percent, -1), 95)


class Rows(unittest.TestCase):
    def test_rows_follow_the_groups_and_skip_what_this_kodi_lacks(self):
        settings = {'subtitles.fontname': s(id='subtitles.fontname', label='Font', type='string', value='DEFAULT', options=[{'label': 'Default DejaVu Sans', 'value': 'DEFAULT'}], control={'type': 'list'}),
                    'subtitles.parsecaptions': s(id='subtitles.parsecaptions', label='Enable parsing for closed captions', value=True)}
        out = cat.rows(cat.parse_groups(XML, 'player', 'subtitles'), settings, lambda i: {39186: 'Styles', 14235: 'Download'}.get(i, ''))
        self.assertEqual([(r['type'], r.get('label')) for r in out], [('title', 'Styles'), ('row', 'Font'), ('title', ''), ('row', 'Enable parsing for closed captions')])   # the empty third group is not shown
        self.assertEqual((out[1]['kind'], out[1]['value']), ('choice', 'DejaVu Sans'))
        self.assertEqual((out[3]['kind'], out[3]['on']), ('switch', True))

    def test_options_for_the_picker(self):
        self.assertEqual(cat.option_rows(s(options=[{'label': 'A', 'value': 1}, {'label': 'B', 'value': 2}])), [('A', 1), ('B', 2)])


class Synthesized(unittest.TestCase):
    def test_colour_pickers_and_opacity_kodi_does_not_list_are_read_by_name(self):
        values = {'subtitles.colorpick': 'FFFFD60A', 'subtitles.bgopacity': 70, 'subtitles.bordercolorpick': 'FF123456'}
        got = cat.synthesize(list(values) + ['subtitles.other'], {'subtitles.colorpick': 737}, values.get, lambda i: 'Colour')
        self.assertEqual(sorted(got), ['subtitles.bgopacity', 'subtitles.bordercolorpick', 'subtitles.colorpick'])
        self.assertEqual((cat.kind_of(got['subtitles.colorpick']), cat.value_text(got['subtitles.colorpick'])), ('choice', 'Yellow'))
        self.assertEqual(cat.value_text(got['subtitles.bordercolorpick']), '#FF123456')
        self.assertEqual((cat.kind_of(got['subtitles.bgopacity']), cat.value_text(got['subtitles.bgopacity'])), ('number', '70 %'))

    def test_dependencies_apply_as_in_kodis_own_page(self):
        settings = {'subtitles.bordersize': {'value': 0}, 'subtitles.backgroundtype': {'value': 0}}
        synth = cat.synthesize(['subtitles.bordercolorpick', 'subtitles.bgcolorpick', 'subtitles.bgopacity'], {}, lambda sid: 'FF000000' if 'color' in sid else 80, lambda i: 'x')
        cat.apply_dependencies(synth, settings)
        self.assertEqual([synth[k]['enabled'] for k in ('subtitles.bordercolorpick', 'subtitles.bgcolorpick', 'subtitles.bgopacity')], [False, False, False])
        settings['subtitles.backgroundtype']['value'] = 2
        settings['subtitles.bordersize']['value'] = 25
        cat.apply_dependencies(synth, settings)
        self.assertEqual([synth[k]['enabled'] for k in ('subtitles.bordercolorpick', 'subtitles.bgcolorpick', 'subtitles.bgopacity')], [True, True, True])


class Hidden(unittest.TestCase):
    def test_skip_delay_is_left_out_and_skip_steps_stays(self):
        import settings_catalog as c
        settings = {i: {'id': i, 'label': i, 'type': 'integer', 'value': 1, 'enabled': True} for i in ('videoplayer.seeksteps', 'videoplayer.seekdelay')}
        rows = c.rows([(None, ['videoplayer.seeksteps', 'videoplayer.seekdelay'])], settings, str)
        self.assertEqual([r['id'] for r in rows if r['type'] == 'row'], ['videoplayer.seeksteps'])


class Units(unittest.TestCase):
    def test_a_number_shows_kodis_unit_and_its_word_for_the_bottom_of_the_range(self):
        import settings_catalog as c
        delay = {'type': 'integer', 'value': 750, 'minimum': 0, 'maximum': 3000, 'step': 250, 'control': {'type': 'spinner', 'formatlabel': '{0:d} ms', 'minimumlabel': 'None'}}
        self.assertEqual(c.value_text(delay), '750 ms')
        self.assertEqual(c.value_text(dict(delay, value=0)), 'None')

    def test_a_multi_choice_says_how_many_are_on(self):
        import settings_catalog as c
        steps = {'type': 'list', 'value': [-10, 10, 30], 'control': {'type': 'list', 'multiselect': True}}
        self.assertEqual(c.value_text(steps), '3 selected')
        self.assertEqual(c.value_text(dict(steps, value=[])), 'None')


class OneLine(unittest.TestCase):
    def test_a_unit_after_a_comma_moves_to_the_value(self):
        import settings_catalog as c
        self.assertEqual(c.tidy('button', 'Library update delay on startup, seconds', '300'), ('Library update delay on startup', '300 s'))

    def test_a_parenthetical_goes_before_anything_is_cut(self):
        import settings_catalog as c
        self.assertEqual(c.tidy('button', 'Language and country', 'English (United States of America)'), ('Language and country', 'English'))
        self.assertEqual(c.tidy('button', 'Language', 'English (United States)'), ('Language', 'English (United States)'))      # it fits, so it stays

    def test_a_cut_never_ends_on_a_small_word(self):
        import settings_catalog as c
        label, _ = c.tidy('button', 'Get additional details from the local Kodi library database when it is needed', 'Disabled')
        self.assertFalse(label.split()[-1].lower() in c.STOP)

    def test_nothing_ever_ends_in_dots_or_scrolls(self):
        import settings_catalog as c
        for kind, label, value in (('button', 'Remove Elementum duplicates from the library and the local copy of every season', 'Yes'), ('switch', 'Use fallback English plot translations for every movie in the library', ''),
                                   ('button', 'Short', 'A very long value that goes on and on and on and on and on and on')):
            l, v = c.tidy(kind, label, value)
            self.assertNotIn('...', l + v)
            self.assertLessEqual(c.plan(kind, l, v)[1:], (2, 2))      # fits at a real size, not the scrolling tier


class SkinList(unittest.TestCase):
    def test_the_shared_list_rounds_groups_and_keeps_the_flat_slab_for_pages_without_pos(self):
        import xml.etree.ElementTree as ET
        xml = portrait.settings_page.skin_list_page(portrait)
        ET.fromstring(xml.split('\n', 2)[2])
        for name in ('row_only.png', 'row_first.png', 'row_last.png'):
            self.assertIn(name, xml)
        self.assertIn('String.IsEmpty(ListItem.Property(pos))', xml)      # the AI Upscale pages set no pos and stay flat
        sys.path.insert(0, str(BOOT))
        import skin_settings_page as k
        self.assertEqual(k.plain('- Customise highlight colour'), 'Highlight colour')
        self.assertEqual(k.plain('Colour scheme'), 'Colour scheme')


class Levels(unittest.TestCase):
    def test_every_level_has_a_name_and_a_line_for_the_picker(self):
        import settings_catalog as c
        self.assertEqual(set(c.LEVELS), set(c.LEVEL_NAMES))
        self.assertEqual(set(c.LEVELS), set(c.LEVEL_HELP))
        self.assertEqual(set(c.LEVELS), set(c.LEVEL_NOTE))
        self.assertTrue(all(len(t) <= 34 for t in c.LEVEL_HELP.values()))       # one short line each, as in board L

    def test_the_level_row_opens_a_picker_not_a_yes_no_question(self):
        source = (BOOT / 'settings_category.py').read_text()
        self.assertIn("'Settings level'", source)
        self.assertNotIn('Show Expert', source)


class Stepper(unittest.TestCase):
    def test_the_number_stepper_window_is_registered_and_valid(self):
        import settings_category_page as page
        import xml.etree.ElementTree as ET
        files = page.files(portrait)
        name = [k for k in files if k.endswith('IOSNumberStepper.xml')]
        self.assertEqual(len(name), 1)
        root = ET.fromstring(files[name[0]].decode().split('\n', 2)[2])
        ids = {c.get('id') for c in root.iter('control') if c.get('id')}
        self.assertEqual(ids, {str(i) for i in (page.S_CLOSE, page.S_MINUS, page.S_PLUS)})       # no Cancel or Done (owner, 2026-11-29): each tap saves, tap outside closes
        text = files[name[0]].decode()
        self.assertIn('minus.png', text)       # a minus and a plus, as approved
        self.assertIn('plus.png', text)


class Wiring(unittest.TestCase):
    def test_section_rows_open_our_page_and_it_is_registered(self):
        self.assertIn('settings_category', (BOOT / 'section_page.py').read_text())
        self.assertIn("'settings_category'", (BOOT / 'default.py').read_text())
        text = (BOOT / 'settings_category.py').read_text()
        self.assertIn('IOSSettingsCategory.xml', text)
        self.assertIn('ActivateWindow', text)   # a setting this page cannot edit opens Kodi's own page

    def test_the_list_page_uses_the_smaller_one_line_text(self):
        xml = portrait.settings_page.skin_list_page(portrait) if hasattr(portrait, 'settings_page') else ''
        self.assertNotIn('p_body', xml)
        self.assertNotIn('…', xml)


if __name__ == '__main__':
    unittest.main()
