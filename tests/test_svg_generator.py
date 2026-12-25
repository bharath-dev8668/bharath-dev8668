"""Unit tests for the 4-card Bento analytics SVG suite validity & completeness."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from analytics.collector import AccountSnapshot, CommitRecord, ContributionYearData, LanguageByteEntry, RepoRecord
from analytics.config import AccountConfig, EngineConfig
from analytics.processor import process_snapshots
from analytics.svg_generator import generate_all_svgs


class TestSVGGenerator(unittest.TestCase):
    def test_all_four_bento_svgs_valid_xml(self) -> None:
        cfg = EngineConfig(
            accounts=[
                AccountConfig("main", "Main Account", "T1", is_primary=True, hide_handle=False),
                AccountConfig("secondary_a", "Secondary A", "T2"),
                AccountConfig("secondary_b", "Secondary B", "T3"),
            ],
            reference_date="2026-12-24",
            updated_at_override="2026-12-24 12:25 IST",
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
                    ),
                    RepoRecord(
                        node_id="R_FORK",
                        is_private=False,
                        is_fork=True,
                        is_empty=False,
                        stars=9999,
                        forks=5000,
                        upstream_history_count=90629,
                        commits=[
                            CommitRecord("fork_own_1", "2026-09-10T05:00:00Z", "2026-09-10T05:00:00Z", False, True, "self", "github_web_flow", from_fork=True),
                        ],
                    ),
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
        self.assertEqual(analytics.fork_self_authored_commits, 1)
        self.assertEqual(analytics.upstream_fork_commits_excluded, 90629)
        self.assertEqual(analytics.commits_self_authored, 3)

        svgs = generate_all_svgs(analytics)
        expected = {
            "profile-summary.svg",
            "dashboard-overview.svg",
            "dashboard-forks.svg",
            "dashboard-activity.svg",
            "dashboard-accounts.svg",
            "dashboard-languages.svg",
        }
        self.assertEqual(set(svgs.keys()), expected)

        for name, content in svgs.items():
            root = ET.fromstring(content)
            self.assertTrue(root.tag.endswith("svg"), msg=f"{name} invalid root")
            self.assertIn("viewBox", root.attrib, msg=f"{name} missing viewBox")
            self.assertNotIn("<script", content.lower(), msg=f"{name} contains script")
            self.assertNotIn("https://", content.lower(), msg=f"{name} contains external URL")

        self.assertIn("PARTIAL", svgs["dashboard-overview.svg"])
        self.assertNotIn("90,629", svgs["dashboard-overview.svg"])
        self.assertIn("90,629", svgs["dashboard-forks.svg"])
        self.assertIn("NOT PERSONAL WORK", svgs["dashboard-forks.svg"])
        self.assertIn("already in 3", svgs["dashboard-forks.svg"])
        self.assertIn("+1 in forks", svgs["dashboard-overview.svg"])
        self.assertIn("GITHUB CONTRIBUTIONS", svgs["dashboard-overview.svg"])
        self.assertIn("N/A", svgs["dashboard-accounts.svg"])
        self.assertIn("0*", svgs["dashboard-accounts.svg"])
        self.assertIn("Python", svgs["dashboard-languages.svg"])
        self.assertIn("TypeScript", svgs["dashboard-languages.svg"])
        # Single source of truth: top profile-summary card must match exact combined totals
        summary_svg = svgs["profile-summary.svg"]
        self.assertIn("GITHUB STATS", summary_svg)
        self.assertNotIn("UNIFIED", summary_svg.upper())
        self.assertNotIn("UNIFIED", svgs["dashboard-overview.svg"].upper())
        self.assertIn(f">{analytics.commits_self_authored:,}<", summary_svg)
        self.assertIn(f">{analytics.total_repos_non_fork:,}<", summary_svg)
        self.assertIn(f">{analytics.total_stars:,}<", summary_svg)
        self.assertIn(f">{analytics.total_prs:,}<", summary_svg)
        self.assertIn(f">{analytics.prs_merged:,}<", summary_svg)


if __name__ == "__main__":
    unittest.main()
