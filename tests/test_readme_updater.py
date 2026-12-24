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
            updated_at_override="2026-12-24 12:00 IST",
        )
        snap = AccountSnapshot("main", "Main Account", True, False, "ok", public_handle="main-dev")
        return process_snapshots([snap], cfg)

    def test_updates_between_markers_idempotently(self) -> None:
        readme = (
            "# Hero\n\n"
            f"{START_MARKER}\nOLD CONTENT\n{END_MARKER}\n\n"
            "# Footer\n"
        )
        analytics = self._sample_analytics()
        once = update_readme_content(readme, analytics)
        self.assertIn("# Hero", once)
        self.assertIn("# Footer", once)
        self.assertNotIn("OLD CONTENT", once)
        self.assertIn("./assets/analytics/dashboard-overview.svg", once)
        self.assertIn("./assets/analytics/dashboard-forks.svg", once)
        self.assertIn("./assets/analytics/dashboard-activity.svg", once)
        self.assertIn("./assets/analytics/dashboard-accounts.svg", once)
        self.assertIn("./assets/analytics/dashboard-languages.svg", once)

        twice = update_readme_content(once, analytics)
        self.assertEqual(once, twice)


if __name__ == "__main__":
    unittest.main()
