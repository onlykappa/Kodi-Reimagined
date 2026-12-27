import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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
        self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(232)])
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
        self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(12 * 232)])

    def test_other_pages_never_access_video_controls(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = False
        self.assertIsNone(episode_fit.fit_once(kodi, window, ('old', 1), Mock()))
        window.assert_not_called()

    def test_window_proxy_stays_alive_while_its_control_is_resized(self):
        alive = [False]
        sizes = []
        class Control:
            def setPosition(self, x, y):
                pass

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
        self.assertEqual(sizes, [232])

    def test_direct_season_page_sizes_its_native_episode_list(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.side_effect = lambda condition: condition != 'Container.Content(seasons)'
        kodi.getInfoLabel.side_effect = lambda label: '7' if label.endswith('NumItems') else 'anticipated'
        episode_fit.fit_once(kodi, window, None, Mock())
        self.assertEqual(window.return_value.getControl.call_args_list, [call(52), call(episode_fit.ROWS_AT)])
        window.return_value.getControl.return_value.setPosition.assert_called_once_with(0, 750 + 7 * 232)   # the rows, just under the last episode
        window.return_value.getControl.return_value.setHeight.assert_called_once_with(7 * 232)


class Wrapper(unittest.TestCase):
    def test_the_group_round_the_show_pages_list_is_sized_with_it(self):
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '3' if label.endswith('NumItems') else 'three'
        episode_fit.fit_once(kodi, window, None, Mock())
        self.assertEqual(window.return_value.getControl.call_args_list, [call(episode_fit.WRAP), call(episode_fit.ROWS_AT)])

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
            self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(rows * 232)])


class LongSeason(unittest.TestCase):
    def test_a_huge_season_is_laid_out_whole_so_only_the_page_scrolls(self):
        """Sir 2026-12-26: one page. A list shorter than its rows would scroll inside itself."""
        kodi, window = Mock(), Mock()
        kodi.getCondVisibility.return_value = True
        kodi.getInfoLabel.side_effect = lambda label: '830' if label.endswith('NumItems') else 'doraemon'
        episode_fit.fit_once(kodi, window, None, Mock())
        self.assertEqual(window.return_value.getControl.return_value.setHeight.call_args_list, [call(830 * 232)])

