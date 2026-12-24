"""Unit tests for analytics.processor (all aggregation & accuracy rules)."""

from __future__ import annotations

import unittest
from datetime import date

from analytics.collector import (
    AccountSnapshot,
    CommitRecord,
    LanguageByteEntry,
    RepoRecord,
    WorkItemRecord,
)
from analytics.config import AccountConfig, EngineConfig
from analytics.processor import compute_streaks, process_snapshots


def _make_config(ref_date: str = "2026-12-24") -> EngineConfig:
    return EngineConfig(
        accounts=[
            AccountConfig("main", "Main Account", "GH_TOKEN_MAIN", is_primary=True, hide_handle=False),
            AccountConfig("secondary_a", "Secondary Account A", "GH_TOKEN_SECONDARY_A"),
            AccountConfig("secondary_b", "Secondary Account B", "GH_TOKEN_SECONDARY_B"),
        ],
        timezone_name="Asia/Kolkata",
        reference_date=ref_date,
    )


class TestStreaks(unittest.TestCase):
    def test_empty_history(self) -> None:
        s = compute_streaks({}, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 0)
        self.assertEqual(s.longest_streak, 0)
        self.assertEqual(s.active_days_total, 0)
        self.assertIsNone(s.current_start)

    def test_active_today_and_longest(self) -> None:
        daily = {
            "2026-12-01": 2,
            "2026-12-02": 1,
            "2026-12-03": 4,
            "2026-12-04": 1,
            "2026-12-05": 3,
            # gap
            "2026-12-22": 1,
            "2026-12-23": 2,
            "2026-12-24": 1,
        }
        s = compute_streaks(daily, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 3)
        self.assertEqual(s.current_start, "2026-12-22")
        self.assertEqual(s.current_end, "2026-12-24")
        self.assertEqual(s.longest_streak, 5)
        self.assertEqual(s.longest_start, "2026-12-01")
        self.assertEqual(s.longest_end, "2026-12-05")
        self.assertEqual(s.active_days_total, 8)

    def test_alive_when_only_yesterday_active(self) -> None:
        daily = {"2026-12-22": 1, "2026-12-23": 2}
        s = compute_streaks(daily, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 2)
        self.assertEqual(s.current_end, "2026-12-23")

    def test_broken_when_last_commit_two_days_ago(self) -> None:
        daily = {"2026-12-21": 1, "2026-12-22": 2}
        s = compute_streaks(daily, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 0)
        self.assertEqual(s.longest_streak, 2)


class TestProcessor(unittest.TestCase):
    def test_dedup_forks_bots_timezone_and_aggregation(self) -> None:
        cfg = _make_config("2026-12-24")
        # 2026-12-23T20:00:00Z == 2026-12-24 01:30 IST (+05:30)
        ist_midnight_commit = CommitRecord(
            oid="shared_sha_001",
            committed_date="2026-12-23T20:00:00Z",
            authored_date="2026-12-23T20:00:00Z",
            is_private_repo=False,
        )
        snap_main = AccountSnapshot(
            slot="main",
            display_label="Main Account",
            is_primary=True,
            hide_handle=False,
            public_handle="main-dev",
            status="ok",
            accessible_repo_count=5,
            owned_repos=[
                RepoRecord(
                    node_id="R1",
                    is_private=False,
                    is_fork=False,
                    is_empty=False,
                    stars=10,
                    forks=3,
                    languages=[LanguageByteEntry("TypeScript", 600, "#3178c6")],
                    commits=[ist_midnight_commit],
                    pull_requests=[
                        WorkItemRecord("PR_BOT_1", "OPEN", "2026-12-20T10:00:00Z", True, False, "owned_repo"),
                        WorkItemRecord("PR_SHARED", "MERGED", "2026-12-21T10:00:00Z", False, False, "owned_repo"),
                    ],
                    issues=[
                        WorkItemRecord("ISS_1", "OPEN", "2026-12-21T10:00:00Z", False, False, "owned_repo"),
                    ],
                ),
                # Fork should be excluded from owned non-fork aggregates
                RepoRecord(
                    node_id="R_FORK",
                    is_private=False,
                    is_fork=True,
                    is_empty=False,
                    stars=9999,
                    forks=5000,
                    languages=[LanguageByteEntry("C", 999999, "#555555")],
                    commits=[CommitRecord("upstream_sha", "2026-12-24T01:00:00Z", "2026-12-24T01:00:00Z", False)],
                ),
            ],
            authored_issues=[
                WorkItemRecord("ISS_1", "OPEN", "2026-12-21T10:00:00Z", False, False, "authored"),
            ],
            calendar_total_contributions=1,
        )

        snap_sec_a = AccountSnapshot(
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
                    stars=2,
                    forks=1,
                    languages=[
                        LanguageByteEntry("Python", 300, "#3572A5"),
                        LanguageByteEntry("TypeScript", 100, "#3178c6"),
                    ],
                    commits=[
                        # Duplicate SHA across accounts -> must be removed!
                        ist_midnight_commit,
                        CommitRecord("uniq_a_1", "2026-12-23T10:00:00Z", "2026-12-23T10:00:00Z", True),
                    ],
                ),
                # Duplicate repo node_id -> ignored
                RepoRecord(
                    node_id="R1",
                    is_private=False,
                    is_fork=False,
                    is_empty=False,
                    stars=10,
                    forks=3,
                ),
            ],
            authored_prs=[
                WorkItemRecord("PR_SHARED", "MERGED", "2026-12-21T10:00:00Z", False, False, "authored"),
                WorkItemRecord("PR_A_2", "OPEN", "2026-12-22T10:00:00Z", False, False, "authored"),
            ],
            calendar_total_contributions=0,
        )

        snap_sec_b = AccountSnapshot(
            slot="secondary_b",
            display_label="Secondary Account B",
            is_primary=False,
            hide_handle=True,
            status="auth_failed",
            error_reason="Missing token",
        )

        res = process_snapshots([snap_main, snap_sec_a, snap_sec_b], cfg)

        self.assertEqual(res.overall_status, "partial")
        self.assertEqual(res.accounts_ok, 2)
        self.assertEqual(res.accounts_total, 3)

        # Repos: R1 + R2 (R_FORK excluded, dup R1 ignored)
        self.assertEqual(res.total_repos_non_fork, 2)
        self.assertEqual(res.total_repos_public, 1)
        self.assertEqual(res.total_repos_private, 1)
        self.assertEqual(res.total_repos_forks_excluded, 1)
        self.assertEqual(res.total_repos_accessible, 7)

        # Stars/Forks exclude upstream fork
        self.assertEqual(res.total_stars, 12)
        self.assertEqual(res.total_forks, 4)

        # Commits deduplicated
        self.assertEqual(res.total_commits, 2)
        self.assertEqual(res.duplicate_commits_removed, 1)

        # IST timezone check: 2026-12-23T20:00:00Z bucketed into 2026-12-24
        daily_map = {p.key: p.count for p in res.daily_activity}
        self.assertEqual(daily_map["2026-12-24"], 1)
        self.assertEqual(daily_map["2026-12-23"], 1)
        self.assertEqual(res.streak.current_streak, 2)

        # PRs/Issues deduplicated and bot excluded
        self.assertEqual(res.total_prs, 2)
        self.assertEqual(res.prs_merged, 1)
        self.assertEqual(res.prs_open, 1)
        self.assertEqual(res.bot_prs_excluded, 1)
        self.assertEqual(res.total_issues, 1)

        # Languages exclude fork's C bytes: TS=700 (70%), Python=300 (30%)
        self.assertEqual([l.name for l in res.languages], ["TypeScript", "Python"])
        self.assertAlmostEqual(res.languages[0].percentage, 70.0)
        self.assertAlmostEqual(res.languages[1].percentage, 30.0)

        # Unavailable account MUST have None metrics, NOT 0
        acc_b = res.accounts[2]
        self.assertEqual(acc_b.status, "auth_failed")
        self.assertIsNone(acc_b.commits)
        self.assertIsNone(acc_b.owned_non_fork_repos)
        self.assertIsNone(acc_b.stars)
        self.assertIsNotNone(res.accounts[1].calendar_note)

        # Yearly / monthly / weekly populated
        self.assertEqual(len(res.daily_activity), 30)
        self.assertEqual(len(res.weekly_activity), 12)
        self.assertEqual(len(res.monthly_activity), 12)
        self.assertEqual(sum(y.count for y in res.yearly_activity), 2)

        # Deterministic state hash
        res2 = process_snapshots([snap_main, snap_sec_a, snap_sec_b], cfg)
        self.assertEqual(res.state_hash, res2.state_hash)


if __name__ == "__main__":
    unittest.main()
