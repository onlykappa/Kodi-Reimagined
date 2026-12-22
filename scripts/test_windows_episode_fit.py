import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, call

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import episode_fit


class Fit(unittest.TestCase):
    def test_empty_loading_list_is_left_alone(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.return_value = '0'
        self.assertIsNone(episode_fit.fit_once(kodi, window, None, Mock()))
        window.assert_not_called()

    def test_one_episode_has_one_rows_space_and_does_not_resize_each_poll(self):
        kodi, window, log = Mock(), Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '1' if label.endswith('NumItems') else 'season-one'
        key = episode_fit.fit_once(kodi, window, None, log)
        self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(232)] * 2)
        episode_fit.fit_once(kodi, window, key, log)
        self.assertEqual(window.call_count, 1)

    def test_a_fitted_list_is_marked_so_the_page_bar_can_wait_for_it(self):
        """Owner 2026-12-20 (#196): the drag bar still changed length after a show opened."""
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '8' if label.endswith('NumItems') else 'plugin://show/season-1'
        episode_fit.fit_once(kodi, window, None, Mock())
        window.return_value.setProperty.assert_called_once_with(episode_fit.FITTED, 'plugin://show/season-1')

    def test_changing_season_recalculates_the_scroll_extent(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '12' if label.endswith('NumItems') else 'season-two'
        episode_fit.fit_once(kodi, window, ('season-one', 1), Mock())
        self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(min(12 * 232, episode_fit.TALL_LIST))] * 2)

    def test_other_pages_never_access_video_controls(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = False
        self.assertIsNone(episode_fit.fit_once(kodi, window, ('old', 1), Mock()))
        window.assert_not_called()

    def test_window_proxy_stays_alive_while_its_control_is_resized(self):
        alive = [False]
        sizes = []
        class Control:
            def setHeight(self, height):
                if not alive[0]:
                    raise RuntimeError('Window proxy was released before its control')
                sizes.append(height)
        class Window:
            def __init__(self):
                alive[0] = True
            def getControl(self, ident):
                return Control()
            def setProperty(self, key, value):
                pass
            def __del__(self):
                alive[0] = False
        kodi = Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '1' if label.endswith('NumItems') else 'season'
        episode_fit.fit_once(kodi, Window, None, Mock())
        self.assertEqual(sizes, [232, 232])

    def test_direct_season_page_sizes_its_native_episode_list(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.side_effect = lambda condition: condition != 'Container.Content(seasons)'
        kodi.getInfoLabel.side_effect = lambda label: '7' if label.endswith('NumItems') else 'anticipated'
        episode_fit.fit_once(kodi, window, None, Mock())
        window.return_value.getControl.assert_called_once_with(52)
        window.return_value.getControl.return_value.setHeight.assert_called_once_with(min(7 * 232, episode_fit.TALL_LIST))


class Wrapper(unittest.TestCase):
    def test_the_group_round_the_show_pages_list_is_sized_with_it(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '3' if label.endswith('NumItems') else 'three'
        episode_fit.fit_once(kodi, window, None, Mock())
        self.assertEqual(window.return_value.getControl.call_args_list, [call(60), call(episode_fit.WRAP)])

    def test_the_wrapper_id_matches_the_generated_page(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/ui'))
        import show
        self.assertEqual(episode_fit.WRAP, show.EPISODES_GROUP)


class ShortSeason(unittest.TestCase):
    def test_a_short_season_is_exactly_its_rows_with_no_gap(self):
        for rows in (1, 2, 3, 4):
            kodi, window = Mock(), Mock()
            kodi.getCondVisibility.return_value = True
            kodi.getInfoLabel.side_effect = lambda label, rows=rows: str(rows) if label.endswith('NumItems') else 'short-%d' % rows
            episode_fit.fit_once(kodi, window, None, Mock())
            self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(rows * 232)] * 2)


class Cap(unittest.TestCase):
    def test_a_huge_season_is_capped_at_the_page_list_height(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '830' if label.endswith('NumItems') else 'doraemon'
        episode_fit.fit_once(kodi, window, None, Mock())
        self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(episode_fit.TALL_LIST)] * 2)

    def test_the_cap_matches_the_generated_page(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/ui'))
        import show
        self.assertEqual(episode_fit.TALL_LIST, show.TALL_LIST)
