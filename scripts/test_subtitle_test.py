"""Settings > Player > Test subtitles (owner-approved docs/design/settings-redesign-mockups.html, board J): the style model, the sheet and the row that opens it. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import subtitle_style as st  # noqa: E402
import subtitle_test as test  # noqa: E402
import subtitle_test_page as page  # noqa: E402
import subtitle_clip  # noqa: E402
import section_rows as sr  # noqa: E402
import portrait  # noqa: E402


def meta():
    return {'subtitles.fontsize': {'type': 'integer', 'value': 42, 'min': 12, 'max': 74, 'step': 2, 'options': [], 'enabled': True},
            'subtitles.fontname': {'type': 'string', 'value': 'DEFAULT', 'options': [('DEFAULT', 'Default DejaVu Sans')], 'enabled': True},
            'subtitles.align': {'type': 'integer', 'value': 2, 'options': [(0, 'Manual'), (1, 'Bottom of video'), (2, 'Bottom of screen'), (3, 'Top of video')], 'enabled': True},
            'subtitles.colorpick': {'type': 'string', 'value': 'FFFFFFFF', 'options': [], 'enabled': True},
            'subtitles.opacity': {'type': 'integer', 'value': 100, 'min': 0, 'max': 0, 'step': 1, 'options': [], 'enabled': True},
            'subtitles.bordersize': {'type': 'integer', 'value': 25, 'min': 0, 'max': 0, 'step': 1, 'options': [], 'enabled': True},
            'subtitles.backgroundtype': {'type': 'integer', 'value': 0, 'options': [(0, 'No background'), (1, 'Shadow'), (2, 'Box')], 'enabled': True},
            'subtitles.bgcolorpick': {'type': 'string', 'value': 'FF000000', 'options': [], 'enabled': False}}


class Model(unittest.TestCase):
    def test_tabs_group_the_settings_as_the_owner_asked(self):
        self.assertEqual([k for k, _ in st.tabs(meta())], ['text', 'colour', 'background'])
        self.assertEqual([r['label'] for r in st.rows('text', meta())], ['Size', 'Font', 'Position'])
        self.assertEqual([r['label'] for r in st.rows('colour', meta())], ['Colour', 'Opacity', 'Border size'])
        self.assertEqual(len(st.TABS), 3)

    def test_a_setting_this_kodi_does_not_have_is_not_offered(self):
        only = {'subtitles.fontsize': meta()['subtitles.fontsize']}
        self.assertEqual(st.tabs(only), [('text', 'Text')])
        self.assertEqual(st.rows('colour', only), [])

    def test_steps_stay_inside_their_range(self):
        m = meta()
        self.assertEqual(st.step('number', m['subtitles.fontsize'], 1), 44)
        m['subtitles.fontsize']['value'] = 74
        self.assertIsNone(st.step('number', m['subtitles.fontsize'], 1))
        self.assertEqual(st.step('percent', m['subtitles.opacity'], -1), 95)   # Kodi reports a percent slider as 0..0: it is 0..100 in fives
        m['subtitles.opacity']['value'] = 0
        self.assertIsNone(st.step('percent', m['subtitles.opacity'], -1))
        self.assertEqual(st.step('choice', m['subtitles.align'], 1), 3)
        self.assertEqual(st.step('color', m['subtitles.colorpick'], 1), 'FFFFD60A')
        self.assertIsNone(st.step('color', m['subtitles.colorpick'], -1))

    def test_values_read_as_words(self):
        m = meta()
        self.assertEqual(st.value_text('color', m['subtitles.colorpick']), 'White')
        self.assertEqual(st.value_text('color', {'value': 'FF123456'}), '#FF123456')
        self.assertEqual(st.value_text('choice', m['subtitles.align']), 'Bottom')       # short enough for one line, never cut with dots
        self.assertEqual(st.value_text('percent', m['subtitles.opacity']), '100 %')

    def test_change_writes_through_kodi_and_remembers(self):
        sent = []
        execute = lambda text: sent.append(json.loads(text)) or json.dumps({'result': 'OK'})
        m = meta()
        self.assertEqual(st.change(execute, m, 'subtitles.fontsize', 1), 44)
        self.assertEqual((sent[0]['method'], sent[0]['params']), ('Settings.SetSettingValue', {'setting': 'subtitles.fontsize', 'value': 44}))
        self.assertEqual(m['subtitles.fontsize']['value'], 44)
        self.assertIsNone(st.change(execute, m, 'subtitles.nothing', 1))
        self.assertEqual(len(sent), 1)

    def test_colour_settings_kodi_does_not_list_are_read_by_name_and_dependencies_applied(self):
        calls = []

        def execute(text):
            req = json.loads(text)
            calls.append(req['method'])
            if req['method'] == 'Settings.GetSettings':
                return json.dumps({'result': {'settings': [{'id': 'subtitles.backgroundtype', 'type': 'integer', 'value': 0, 'options': [{'value': 0, 'label': 'No background'}, {'value': 2, 'label': 'Box'}]},
                                                           {'id': 'subtitles.bordersize', 'type': 'integer', 'value': 0}]}})
            return json.dumps({'result': {'value': 'FFFFD60A' if 'color' in req['params']['setting'] else 80}})
        meta_ = st.fetch(execute)
        self.assertEqual(meta_['subtitles.colorpick']['value'], 'FFFFD60A')
        self.assertFalse(meta_['subtitles.bordercolorpick']['enabled'])   # no border: no border colour
        self.assertFalse(meta_['subtitles.bgcolorpick']['enabled'])       # no box: no background colour
        meta_['subtitles.backgroundtype']['value'] = 2
        st.depend(meta_)
        self.assertTrue(meta_['subtitles.bgcolorpick']['enabled'])
        self.assertTrue(meta_['subtitles.bgopacity']['enabled'])

    def test_stopping_with_a_box_background_switches_it_off_for_the_stop_and_back(self):
        sent, order = [], []

        def execute(text):
            req = json.loads(text)
            sent.append((req['method'], req['params'].get('value')))
            return json.dumps({'result': {'value': 2}})
        st.safe_stop(execute, lambda: order.append('stop'), lambda seconds: order.append('wait'))
        self.assertEqual([v for m, v in sent if m == 'Settings.SetSettingValue'], [0, 2])   # none, then the box again
        self.assertEqual(order, ['wait', 'stop', 'wait'])
        sent.clear()
        order.clear()
        st.safe_stop(lambda text: json.dumps({'result': {'value': 0}}), lambda: order.append('stop'), lambda seconds: order.append('wait'))
        self.assertEqual(order, ['stop'])   # no box: nothing is touched

    def test_the_test_never_changes_whether_subtitles_show(self):
        self.assertNotIn('showSubtitles(False)', (BOOT / 'subtitle_test.py').read_text())

    def test_cancel_restores_every_value(self):
        sent = []
        original = st.snapshot(meta())
        st.restore(lambda text: sent.append(json.loads(text)) or '{}', original)
        self.assertEqual({s['params']['setting']: s['params']['value'] for s in sent}, original)

    def test_the_sample_subtitle_file_covers_the_clip(self):
        text = st.srt(600)
        self.assertIn('00:00:00,000 --> 00:09:59,000', text)
        self.assertIn('This is how subtitles look.', text)


class AutoStyle(unittest.TestCase):
    def fake(self, override):
        state = {'subtitles.overridestyles': override, 'subtitles.style': 0}

        def execute(text):
            q = json.loads(text)
            p = q['params']
            if q['method'] == 'Settings.GetSettingValue':
                return json.dumps({'result': {'value': state[p['setting']]}} if p['setting'] in state else {'error': 'unknown'})
            if q['method'] == 'Settings.SetSettingValue':
                state[p['setting']] = p['value']
                return json.dumps({'result': True})
            return json.dumps({'result': {'settings': [{'id': 'subtitles.style', 'type': 'integer', 'value': state['subtitles.style'],
                                                        'options': [{'value': 0, 'label': 'Normal'}, {'value': 2, 'label': 'Italics'}]}]}})
        return execute, state

    def test_auto_leads_the_style_choices_and_is_on_while_kodi_keeps_the_files_styles(self):
        execute, state = self.fake(0)
        m = st.fetch(execute)['subtitles.style']
        self.assertEqual([label for _, label in m['options']], ['Auto', 'Normal', 'Italics'])
        self.assertEqual(st.value_text('choice', m), 'Auto')
        state['subtitles.overridestyles'] = 2
        self.assertEqual(st.fetch(execute)['subtitles.style']['value'], 0)

    def test_picking_a_style_turns_the_override_on_and_auto_turns_it_off(self):
        execute, state = self.fake(0)
        st.write(execute, 'subtitles.style', 2)
        self.assertEqual((state['subtitles.style'], state['subtitles.overridestyles']), (2, 2))
        st.write(execute, 'subtitles.style', st.AUTO)
        self.assertEqual((state['subtitles.style'], state['subtitles.overridestyles']), (2, 0))   # the style value itself is not touched

    def test_a_kodi_without_the_override_setting_is_left_alone(self):
        def execute(text):
            q = json.loads(text)
            if q['method'] == 'Settings.GetSettingValue':
                return json.dumps({'error': 'x'})
            return json.dumps({'result': {'settings': [{'id': 'subtitles.style', 'type': 'integer', 'value': 0, 'options': [{'value': 0, 'label': 'Normal'}]}]}})
        self.assertEqual([l for _, l in st.fetch(execute)['subtitles.style']['options']], ['Normal'])


class Sheet(unittest.TestCase):
    def test_properties_for_a_tab(self):
        props, tab, shown = test.properties(meta(), 'colour')
        self.assertEqual((props['tab'], props['rows']), ('colour', '3'))
        self.assertEqual((props['tab.1.on'], props['tab.0.on'], props['tab.2.label']), ('true', '', 'Background'))
        self.assertEqual((props['row.0.label'], props['row.0.value'], props['row.0.swatch']), ('Colour', 'White', 'FFFFFFFF'))
        self.assertEqual((props['row.0.dec'], props['row.0.inc']), ('', 'true'))
        self.assertEqual(props['row.3.label'], '')

    def test_numbers_step_with_plus_minus_and_choices_switch_with_arrows(self):
        text, _, _ = test.properties(meta(), 'text')
        self.assertEqual([text['row.%d.arrows' % n] for n in range(3)], ['', 'true', 'true'])   # Size: minus plus; Font and Position: arrows
        colour, _, _ = test.properties(meta(), 'colour')
        self.assertEqual([colour['row.%d.arrows' % n] for n in range(3)], ['true', '', ''])      # Colour: arrows; Opacity and Border size: minus plus
        background, _, _ = test.properties(meta(), 'background')
        self.assertEqual((background['row.0.arrows'], background['row.1.arrows']), ('true', 'true'))
        xml = page.page(portrait)
        for icon in ('chevron-left.png', 'chevron-right.png', 'minus.png', 'plus.png'):     # the symbols are icons, exactly centred in the circle (owner: text glyphs sat off-centre)
            self.assertIn(icon, xml)
        # every button is the same dark grey circle (an end of the range only dims the symbol)
        self.assertEqual(xml.count('colordiffuse="33FFFFFF"'), 0)
        self.assertEqual((page.CIRCLE - page.GLYPH) % 2, 0)       # the symbol sits exactly in the middle

    def test_a_dependent_row_is_shown_but_off(self):
        props, _, _ = test.properties(meta(), 'background')
        self.assertEqual((props['row.1.label'], props['row.1.off'], props['row.1.inc']), ('Colour', 'true', ''))

    def test_the_box_colour_rows_appear_once_a_box_is_chosen(self):
        # rig 2026-11-29: Kodi will not read the box's colour and opacity while the background is none, so they were never offered; the sheet's refresh adds them
        source = (BOOT / 'subtitle_test.py').read_text()
        self.assertIn('meta[sid] = m', source)
        m = meta()
        for sid in ('subtitles.bgcolorpick', 'subtitles.bgopacity'):
            m.pop(sid, None)
        self.assertEqual([r['label'] for r in st.rows('background', m)], ['Background'])
        m['subtitles.backgroundtype']['value'] = 2
        m['subtitles.bgcolorpick'] = {'type': 'string', 'value': 'FF000000', 'min': None, 'max': None, 'step': None, 'options': [], 'enabled': True}
        m['subtitles.bgopacity'] = {'type': 'integer', 'value': 80, 'min': None, 'max': None, 'step': None, 'options': [], 'enabled': True}
        st.depend(m)
        self.assertEqual([r['label'] for r in st.rows('background', m)], ['Background', 'Colour', 'Opacity'])

    def test_an_unknown_tab_falls_back_to_the_first(self):
        self.assertEqual(test.properties(meta(), 'nothing')[1], 'text')

    def test_the_page_is_well_formed_and_every_button_is_44_pt(self):
        xml = page.page(portrait)
        root = ET.fromstring(xml.split('\n', 2)[2])
        buttons = [c for c in root.iter('control') if c.get('type') == 'button']
        ids = [c.get('id') for c in buttons]
        self.assertEqual(len(ids), len(set(ids)))
        for c in buttons:
            if c.findtext('height'):
                self.assertGreaterEqual(int(c.findtext('height')), 118, c.get('id'))
        for ident in [page.CANCEL, page.APPLY, page.PREVIEW] + [page.TAB + n for n in range(page.TABS_MAX)] + [page.MINUS + n for n in range(page.ROWS_MAX)] + [page.PLUS + n for n in range(page.ROWS_MAX)]:
            self.assertIn(str(ident), ids)
        self.assertNotIn('flipy', xml)   # Kodi 21 crashes on <flipy> in an image (rig)
        self.assertNotIn('…', xml)

    def test_the_tabs_fit_inside_the_row(self):
        w = portrait.WIDTH - 2 * portrait.SIDE
        self.assertLessEqual(sum(page.TAB_W[:page.TABS_MAX]) + 16 * (page.TABS_MAX - 1), w)   # owner: the Background tab looked clipped

    def test_the_sheet_is_registered_with_the_portrait_files(self):
        text = (BOOT / 'resources/lib/portrait.py').read_text()
        self.assertIn('subtitle_test_page.files(ns)', text)
        self.assertIn("'subtitle_test'", (BOOT / 'default.py').read_text())


class Entry(unittest.TestCase):
    def test_the_player_section_no_longer_has_the_row_it_is_in_the_subtitles_page(self):
        rows = sr.with_extra('player', [{'id': 'videoplayer', 'name': 'Videos'}])
        self.assertEqual([r['id'] for r in rows], ['videoplayer', sr.LEVEL_ROW])      # the Settings level row is last on every section (board F2)
        self.assertIn("'__test'", (BOOT / 'settings_category.py').read_text())   # Test subtitles is the first row of Player > Subtitles (board J)
        self.assertEqual([r['id'] for r in sr.with_extra('system', [{'id': 'display'}])], ['display', sr.LEVEL_ROW])
        self.assertLessEqual(len(sr.with_extra('player', [{'id': str(n)} for n in range(9)])), sr.MAX_ROWS)

    def test_the_subtitles_page_opens_the_test(self):
        self.assertIn('subtitle_test', (BOOT / 'settings_category.py').read_text())

    def test_the_sample_clip_is_a_real_mp4(self):
        data = subtitle_clip.data()
        self.assertEqual(data[4:8], b'ftyp')
        self.assertLess(len(data), 120000)   # 12 pictures a second: the phone's decoder gave up on one a second (log 0f810a5e)


if __name__ == '__main__':
    unittest.main()
