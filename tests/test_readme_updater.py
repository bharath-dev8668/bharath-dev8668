"""Unit tests for idempotent README marker updates."""

from __future__ import annotations

import unittest

from analytics.collector import AccountSnapshot
from analytics.config import AccountConfig, EngineConfig
from analytics.processor import process_snapshots
from analytics.readme_updater import END_MARKER, START_MARKER, update_readme_content


class TestReadmeUpdater(unittest.TestCase):
    def _sample_analytics(self):
        cfg = EngineConfig(
            accounts=[AccountConfig("main", "Main Account", "T1", is_primary=True, hide_handle=False)],
            reference_date="2026-12-24",
        )
        snap = AccountSnapshot("main", "Main Account", True, False, "ok", public_handle="main-dev")
        return process_snapshots([snap], cfg)

    def test_replaces_legacy_section_and_is_idempotent(self) -> None:
        legacy = (
            "# Header\n\n"
            '<h2 align="center">📊 GITHUB ANALYTICS</h2>\n\n'
            '<div align="center">\nOLD STATS\n</div>\n\n'
            "---\n\n"
            "# Footer\n"
        )
        analytics = self._sample_analytics()
        once = update_readme_content(legacy, analytics)
        self.assertIn("# Header", once)
        self.assertIn("# Footer", once)
        self.assertIn(START_MARKER, once)
        self.assertIn(END_MARKER, once)
        self.assertNotIn("OLD STATS", once)
        self.assertIn("./assets/analytics/stats-overview.svg", once)

        twice = update_readme_content(once, analytics)
        self.assertEqual(once, twice)


if __name__ == "__main__":
    unittest.main()
