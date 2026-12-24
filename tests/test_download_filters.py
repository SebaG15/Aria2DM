import unittest

from desktop.download_filters import matches_status_filter


class DownloadFilterTests(unittest.TestCase):
    def test_active_filter_includes_in_progress_and_queued_downloads(self):
        for status in ("active", "waiting", "paused"):
            with self.subTest(status=status):
                self.assertTrue(matches_status_filter("Activas", status))

    def test_active_filter_hides_completed_failed_and_removed_downloads(self):
        for status in ("complete", "error", "removed"):
            with self.subTest(status=status):
                self.assertFalse(matches_status_filter("Activas", status))

    def test_history_filters_still_select_their_status(self):
        self.assertTrue(matches_status_filter("Completadas", "complete"))
        self.assertTrue(matches_status_filter("Con error", "error"))
        self.assertFalse(matches_status_filter("Completadas", "error"))
