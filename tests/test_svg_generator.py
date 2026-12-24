"""Unit tests for Midnight Aurora SVG suite validity, completeness, and self-containment."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from analytics.collector import AccountSnapshot, CommitRecord, ContributionYearData, LanguageByteEntry, RepoRecord
from analytics.config import AccountConfig, EngineConfig
from analytics.processor import process_snapshots
from analytics.svg_generator import generate_all_svgs


class TestSVGGenerator(unittest.TestCase):
    def test_all_eight_midnight_aurora_svgs_valid_xml(self) -> None:
        cfg = EngineConfig(
            accounts=[
                AccountConfig("main", "Main Account", "T1", is_primary=True, hide_handle=False),
                AccountConfig("secondary_a", "Secondary A", "T2"),
                AccountConfig("secondary_b", "Secondary B", "T3"),
            ],
            reference_date="2026-12-24",
            updated_at_override="2026-12-24 12:00 IST",
        )
        snaps = [
            AccountSnapshot(
                slot="main",
                display_label="Main Account",
                is_primary=True,
                hide_handle=False,
                public_handle="main-dev",
                status="ok",
                accessible_repo_count=4,
                owned_repos=[
                    RepoRecord(
                        node_id="R1",
                        is_private=False,
                        is_fork=False,
                        is_empty=False,
                        stars=5,
                        forks=2,
                        watchers=1,
                        releases=2,
                        branch_count=3,
                        created_at="2026-04-01T00:00:00Z",
                        languages=[LanguageByteEntry("Python", 1000, "#3572A5")],
                        commits=[
                            CommitRecord("sha1", "2026-12-24T05:00:00Z", "2026-12-24T05:00:00Z", False, True, "self", "github_web_flow"),
                            CommitRecord("sha2", "2026-12-23T05:00:00Z", "2026-12-23T05:00:00Z", False, False, "external_human", "self"),
                        ],
                    )
                ],
                calendar_days={"2026-12-24": 1},
                calendar_total_contributions=1,
                contribution_indexed=True,
                contribution_years=[ContributionYearData(year=2026, has_any_contributions=True, calendar_total=1)],
            ),
            AccountSnapshot(
                slot="secondary_a",
                display_label="Secondary A",
                is_primary=False,
                hide_handle=True,
                status="ok",
                accessible_repo_count=2,
                owned_repos=[
                    RepoRecord(
                        node_id="R2",
                        is_private=True,
                        is_fork=False,
                        is_empty=False,
                        stars=1,
                        forks=0,
                        releases=1,
                        branch_count=1,
                        created_at="2026-05-01T00:00:00Z",
                        languages=[LanguageByteEntry("TypeScript", 500, "#3178c6")],
                        commits=[
                            CommitRecord("sha3", "2026-12-22T05:00:00Z", "2026-12-22T05:00:00Z", True, True, "self", "self"),
                        ],
                    )
                ],
                calendar_total_contributions=0,
                contribution_indexed=False,
            ),
            AccountSnapshot(
                slot="secondary_b",
                display_label="Secondary B",
                is_primary=False,
                hide_handle=True,
                status="auth_failed",
                error_reason="Unauthorized",
            ),
        ]
        analytics = process_snapshots(snaps, cfg)
        svgs = generate_all_svgs(analytics)

        expected = {
            "hero.svg",
            "divider.svg",
            "stats-overview.svg",
            "heatmap.svg",
            "activity-timeline.svg",
            "account-breakdown.svg",
            "repo-insights.svg",
            "consistency.svg",
        }
        self.assertEqual(set(svgs.keys()), expected)

        for name, content in svgs.items():
            root = ET.fromstring(content)
            self.assertTrue(root.tag.endswith("svg"), msg=f"{name} invalid root")
            self.assertIn("viewBox", root.attrib, msg=f"{name} missing viewBox")
            self.assertNotIn("<script", content.lower(), msg=f"{name} contains script")
            self.assertNotIn("https://", content.lower(), msg=f"{name} contains external URL")

        self.assertIn("PARTIAL", svgs["stats-overview.svg"])
        self.assertIn("CONTRIBUTIONS", svgs["stats-overview.svg"])
        self.assertIn("UNIQUE COMMITS", svgs["stats-overview.svg"])
        self.assertIn("N/A", svgs["account-breakdown.svg"])
        self.assertIn("0*", svgs["account-breakdown.svg"])
        self.assertIn("Combined", svgs["account-breakdown.svg"])
        self.assertIn("Python", svgs["repo-insights.svg"])
        self.assertIn("TypeScript", svgs["repo-insights.svg"])
        self.assertIn("PEAK YEAR", svgs["consistency.svg"])
        self.assertIn("Self-authored", svgs["consistency.svg"])


if __name__ == "__main__":
    unittest.main()
