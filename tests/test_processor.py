"""Unit tests for analytics.processor (all v2 aggregation & accuracy rules)."""

from __future__ import annotations

import unittest
from datetime import date

from analytics.collector import (
    AccountSnapshot,
    CommitRecord,
    ContributionYearData,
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
            AccountConfig("secondary_a", "Secondary A", "GH_TOKEN_SECONDARY_A"),
            AccountConfig("secondary_b", "Secondary B", "GH_TOKEN_SECONDARY_B"),
        ],
        timezone_name="Asia/Kolkata",
        reference_date=ref_date,
        updated_at_override="2026-12-24 12:00 IST",
    )


class TestStreaks(unittest.TestCase):
    def test_empty_history(self) -> None:
        s = compute_streaks({}, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 0)
        self.assertEqual(s.longest_streak, 0)
        self.assertEqual(s.active_days_total, 0)
        self.assertIsNone(s.most_active_year)

    def test_active_today_longest_and_peaks(self) -> None:
        daily = {
            "2025-11-01": 10,
            "2026-12-01": 2,
            "2026-12-02": 1,
            "2026-12-03": 4,
            "2026-12-04": 1,
            "2026-12-05": 3,
            "2026-12-22": 1,
            "2026-12-23": 2,
            "2026-12-24": 1,
        }
        s = compute_streaks(daily, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 3)
        self.assertEqual(s.longest_streak, 5)
        self.assertEqual(s.active_days_total, 9)
        self.assertEqual(s.most_active_year, "2026")
        self.assertEqual(s.most_active_year_count, 15)
        self.assertEqual(s.most_active_month, "Dec 2026")
        self.assertEqual(s.most_active_month_count, 15)

    def test_alive_when_only_yesterday_active(self) -> None:
        s = compute_streaks({"2026-12-22": 1, "2026-12-23": 2}, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 2)
        self.assertEqual(s.current_end, "2026-12-23")

    def test_broken_when_gap(self) -> None:
        s = compute_streaks({"2026-12-21": 1, "2026-12-22": 2}, date(2026, 12, 24))
        self.assertEqual(s.current_streak, 0)
        self.assertEqual(s.longest_streak, 2)


class TestProcessorV2(unittest.TestCase):
    def test_full_v2_distinctions_and_dedup(self) -> None:
        cfg = _make_config("2026-12-24")
        shared_commit = CommitRecord(
            oid="shared_sha_001",
            committed_date="2026-12-23T20:00:00Z",  # 2026-12-24 01:30 IST
            authored_date="2026-12-23T20:00:00Z",
            is_private_repo=False,
            is_default_branch=True,
            author_kind="self",
            committer_kind="github_web_flow",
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
                    watchers=2,
                    releases=1,
                    branch_count=2,
                    created_at="2026-03-01T00:00:00Z",
                    languages=[LanguageByteEntry("TypeScript", 600, "#3178c6")],
                    commits=[
                        shared_commit,
                        CommitRecord("nondef_1", "2026-12-22T10:00:00Z", "2026-12-22T10:00:00Z", False, False, "external_human", "self"),
                    ],
                    pull_requests=[
                        WorkItemRecord("PR_BOT", "OPEN", "2026-12-20T10:00:00Z", True, False, "owned_repo", 0),
                        WorkItemRecord("PR_1", "MERGED", "2026-12-21T10:00:00Z", False, False, "owned_repo", 2),
                    ],
                    issues=[WorkItemRecord("ISS_1", "OPEN", "2026-12-21T10:00:00Z", False, False, "owned_repo")],
                ),
                RepoRecord(
                    node_id="R_FORK",
                    is_private=False,
                    is_fork=True,
                    is_empty=False,
                    stars=9999,
                    forks=5000,
                    upstream_history_count=90000,
                    commits=[CommitRecord("up_1", "2026-12-24T01:00:00Z", "2026-12-24T01:00:00Z", False)],
                ),
            ],
            authored_issues=[WorkItemRecord("ISS_1", "OPEN", "2026-12-21T10:00:00Z", False, False, "authored")],
            calendar_days={"2026-12-24": 5, "2026-12-23": 2},
            calendar_total_contributions=7,
            contribution_indexed=True,
            contribution_years=[ContributionYearData(year=2026, has_any_contributions=True, calendar_total=7)],
        )
        snap_sec_a = AccountSnapshot(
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
                    stars=2,
                    forks=1,
                    watchers=0,
                    releases=3,
                    branch_count=1,
                    created_at="2025-11-01T00:00:00Z",
                    languages=[LanguageByteEntry("Python", 400, "#3572A5")],
                    commits=[
                        shared_commit,  # duplicate SHA across accounts!
                        CommitRecord("bot_1", "2026-12-21T10:00:00Z", "2026-12-21T10:00:00Z", True, True, "bot", "bot"),
                        CommitRecord("unlinked_1", "2026-12-20T10:00:00Z", "2026-12-20T10:00:00Z", True, True, "unlinked", "unlinked"),
                    ],
                )
            ],
            authored_prs=[
                WorkItemRecord("PR_1", "MERGED", "2026-12-21T10:00:00Z", False, False, "authored", 2),
                WorkItemRecord("PR_2", "OPEN", "2026-12-22T10:00:00Z", False, False, "authored", 1),
            ],
            calendar_total_contributions=0,
            contribution_indexed=False,  # suppressed by GitHub despite linked commits!
            contribution_years=[ContributionYearData(year=2026, has_any_contributions=False, calendar_total=0)],
        )
        snap_sec_b = AccountSnapshot(
            slot="secondary_b",
            display_label="Secondary B",
            is_primary=False,
            hide_handle=True,
            status="auth_failed",
            error_reason="Unauthorized",
        )

        res = process_snapshots([snap_main, snap_sec_a, snap_sec_b], cfg)

        self.assertEqual(res.overall_status, "partial")
        self.assertEqual(res.total_commits, 4)
        self.assertEqual(res.total_default_branch_commits, 3)
        self.assertEqual(res.non_default_branch_commits, 1)
        self.assertEqual(res.duplicate_commits_removed, 1)
        self.assertEqual(res.commits_self_authored, 1)
        self.assertEqual(res.commits_external_human, 1)
        self.assertEqual(res.commits_bot, 1)
        self.assertEqual(res.commits_unlinked, 1)
        self.assertEqual(res.commits_web_flow_committed, 1)
        self.assertEqual(res.commits_direct_committed, 3)

        # Native contributions kept STRICTLY separate from raw commits!
        self.assertEqual(res.contributions_total, 7)
        self.assertEqual(res.contributions_indexed_accounts, 1)
        self.assertEqual(res.contributions_suppressed_accounts, 1)
        self.assertEqual(res.contributions_active_days, 2)
        self.assertIn("never replaced with raw commits", res.contributions_note)

        # Repo extras
        self.assertEqual(res.total_watchers, 2)
        self.assertEqual(res.total_releases, 4)
        self.assertEqual(res.total_branches, 3)
        self.assertEqual([(p.key, p.count) for p in res.repos_created_by_year], [("2025", 1), ("2026", 1)])

        # PRs & Issues (strictly separate, bot excluded, reviews aggregated)
        self.assertEqual(res.total_prs, 2)
        self.assertEqual(res.prs_merged, 1)
        self.assertEqual(res.prs_open, 1)
        self.assertEqual(res.pr_reviews_total, 3)
        self.assertEqual(res.bot_prs_excluded, 1)
        self.assertEqual(res.total_issues, 1)

        # Failed account MUST report None, NOT 0
        self.assertIsNone(res.accounts[2].commits_total)
        self.assertIsNone(res.accounts[2].contributions_total)

        # Deterministic state hash
        res2 = process_snapshots([snap_main, snap_sec_a, snap_sec_b], cfg)
        self.assertEqual(res.state_hash, res2.state_hash)


if __name__ == "__main__":
    unittest.main()
