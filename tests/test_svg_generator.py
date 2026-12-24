"""Unit tests for SVG generation, XML validity, escaping, and zero external links."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from analytics.collector import AccountSnapshot, CommitRecord, LanguageByteEntry, RepoRecord
from analytics.config import AccountConfig, EngineConfig
from analytics.processor import process_snapshots
from analytics.svg_generator import generate_all_svgs


class TestSVGGenerator(unittest.TestCase):
    def test_all_five_svgs_valid_xml_and_self_contained(self) -> None:
        cfg = EngineConfig(
            accounts=[
                AccountConfig("main", "Main Account", "T1", is_primary=True, hide_handle=False),
                AccountConfig("secondary_a", "Secondary Account A", "T2"),
                AccountConfig("secondary_b", "Secondary Account B", "T3"),
            ],
            reference_date="2026-12-24",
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
                        languages=[LanguageByteEntry("Python", 1000, "#3572A5")],
                        commits=[
                            CommitRecord("sha1", "2026-12-24T05:00:00Z", "2026-12-24T05:00:00Z", False),
                            CommitRecord("sha2", "2026-12-23T05:00:00Z", "2026-12-23T05:00:00Z", False),
                        ],
                    )
                ],
                calendar_total_contributions=2,
            ),
            AccountSnapshot(
                slot="secondary_a",
                display_label="Secondary Account A",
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
                        languages=[LanguageByteEntry("TypeScript", 500, "#3178c6")],
                        commits=[
                            CommitRecord("sha3", "2026-12-22T05:00:00Z", "2026-12-22T05:00:00Z", True),
                        ],
                    )
                ],
                calendar_total_contributions=0,
            ),
            AccountSnapshot(
                slot="secondary_b",
                display_label="Secondary Account B",
                is_primary=False,
                hide_handle=True,
                status="auth_failed",
                error_reason="Unauthorized",
            ),
        ]

        analytics = process_snapshots(snaps, cfg)
        svgs = generate_all_svgs(analytics)

        expected_files = {
            "stats-overview.svg",
            "heatmap.svg",
            "languages.svg",
            "streak-accounts.svg",
            "activity.svg",
        }
        self.assertEqual(set(svgs.keys()), expected_files)

        for name, content in svgs.items():
            # Must parse cleanly as strict XML
            root = ET.fromstring(content)
            self.assertTrue(root.tag.endswith("svg"), msg=f"{name} root is not <svg>")
            self.assertIn("viewBox", root.attrib, msg=f"{name} missing viewBox")
            # Must be completely self-contained (no scripts or external asset fetches)
            self.assertNotIn("<script", content.lower(), msg=f"{name} contains script")
            self.assertNotIn("https://", content.lower(), msg=f"{name} contains external URL")
            self.assertNotIn("http://api.", content.lower(), msg=f"{name} contains API URL")

        # Partial status & N/A must appear rather than turning failed account into 0
        self.assertIn("PARTIAL", svgs["stats-overview.svg"])
        self.assertIn("N/A", svgs["streak-accounts.svg"])
        self.assertIn("Python", svgs["languages.svg"])
        self.assertIn("TypeScript", svgs["languages.svg"])
        self.assertIn("CURRENT", svgs["streak-accounts.svg"])
        self.assertIn("DAILY (30D)", svgs["activity.svg"])
        self.assertIn("WEEKLY (12W)", svgs["activity.svg"])
        self.assertIn("YEARLY", svgs["activity.svg"])


if __name__ == "__main__":
    unittest.main()
