"""Unit tests for token resolution, exhaustive pagination, retries, and privacy-safe records."""

from __future__ import annotations

import os
import urllib.error
import unittest
from dataclasses import fields
from unittest.mock import MagicMock, patch

from analytics.collector import (
    CommitRecord,
    RepoRecord,
    WorkItemRecord,
    _classify_git_actor,
    _fetch_branch_commits,
    _fetch_repo_branch_names,
    _hash_login,
)
from analytics.config import AccountConfig
from analytics.github_client import GitHubClient, resolve_token
from analytics.privacy import PrivacyBlocklist


class TestCollectorSafety(unittest.TestCase):
    def test_data_records_cannot_hold_private_text(self) -> None:
        repo_fields = {f.name for f in fields(RepoRecord)}
        self.assertNotIn("name", repo_fields)
        self.assertNotIn("url", repo_fields)
        self.assertNotIn("full_name", repo_fields)
        self.assertNotIn("description", repo_fields)

        commit_fields = {f.name for f in fields(CommitRecord)}
        self.assertNotIn("message", commit_fields)
        self.assertNotIn("email", commit_fields)
        self.assertNotIn("author_login", commit_fields)

        work_fields = {f.name for f in fields(WorkItemRecord)}
        self.assertNotIn("title", work_fields)
        self.assertNotIn("body", work_fields)
        self.assertNotIn("url", work_fields)

    def test_resolve_token_env_and_missing(self) -> None:
        acc = AccountConfig(
            slot="main",
            display_label="Main Account",
            token_env="TEST_GH_TOKEN_PRIMARY",
            fallback_token_envs=("TEST_GH_TOKEN_ALT",),
        )
        with patch.dict(os.environ, {}, clear=True):
            res = resolve_token(acc, mode="env")
            self.assertIsNone(res.token)
            self.assertEqual(res.source, "missing")

        with patch.dict(os.environ, {"TEST_GH_TOKEN_ALT": "dummy_value_123456"}, clear=True):
            res = resolve_token(acc, mode="env")
            self.assertEqual(res.token, "dummy_value_123456")
            self.assertEqual(res.source, "env:TEST_GH_TOKEN_ALT")

    def test_401_error_never_echoes_token(self) -> None:
        secret_tok = "gh" + "p_" + "X" * 32
        client = GitHubClient(token=secret_tok, slot="secondary_a")
        http_err = urllib.error.HTTPError(
            url="https://api.github.com/graphql",
            code=401,
            msg="Unauthorized",
            hdrs={},
            fp=None,
        )
        with patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(Exception) as ctx:
                client.graphql("query { viewer { login } }")
        self.assertNotIn(secret_tok, str(ctx.exception))
        self.assertTrue(getattr(ctx.exception, "is_auth_error", False))

    def test_rate_limit_429_retries_then_succeeds(self) -> None:
        client = GitHubClient(token="dummy_tok_12345678", slot="main", max_retries=2)
        err_429 = urllib.error.HTTPError(
            url="https://api.github.com/graphql",
            code=429,
            msg="Too Many Requests",
            hdrs={"Retry-After": "1"},
            fp=None,
        )
        ok_resp = MagicMock()
        ok_resp.headers = {"X-RateLimit-Remaining": "4999", "X-RateLimit-Limit": "5000"}
        ok_resp.read.return_value = b'{"data": {"viewer": {"login": "ok"}}}'
        ok_resp.__enter__.return_value = ok_resp
        ok_resp.__exit__.return_value = False

        with patch("urllib.request.urlopen", side_effect=[err_429, ok_resp]), patch("time.sleep") as sleep_mock:
            data, errs = client.graphql("query { viewer { login } }")
        self.assertEqual(errs, [])
        self.assertEqual(data["viewer"]["login"], "ok")
        self.assertEqual(client.rate_limit.remaining, 4999)
        sleep_mock.assert_called_once()

    def test_exhaustive_branch_and_commit_pagination_and_promotion(self) -> None:
        client = MagicMock()
        # Branch pagination: 2 pages
        client.graphql.side_effect = [
            (
                {
                    "node": {
                        "defaultBranchRef": {"name": "main"},
                        "refs": {
                            "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                            "nodes": [{"name": "main", "target": {"__typename": "Commit", "oid": "1"}}],
                        },
                    }
                },
                [],
            ),
            (
                {
                    "node": {
                        "defaultBranchRef": {"name": "main"},
                        "refs": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"name": "feat/x", "target": {"__typename": "Commit", "oid": "2"}}],
                        },
                    }
                },
                [],
            ),
        ]
        default_br, branches = _fetch_repo_branch_names(client, "R1")
        self.assertEqual(default_br, "main")
        self.assertEqual(branches, ["main", "feat/x"])

        # Commit pagination across 2 pages on feature branch, then promotion on default branch
        salt = "test_salt"
        owned_hashes = {_hash_login("alice", salt), _hash_login("bob", salt)}
        seen = {}
        bl = PrivacyBlocklist()

        client.graphql.side_effect = [
            (
                {
                    "node": {
                        "ref": {
                            "target": {
                                "history": {
                                    "pageInfo": {"hasNextPage": True, "endCursor": "p1"},
                                    "nodes": [
                                        {
                                            "oid": "sha_shared_123456",
                                            "committedDate": "2026-12-01T10:00:00Z",
                                            "authoredDate": "2026-12-01T09:00:00Z",
                                            "author": {"user": {"__typename": "User", "login": "bob"}},
                                            "committer": {"user": {"__typename": "User", "login": "web-flow"}},
                                        }
                                    ],
                                }
                            }
                        }
                    }
                },
                [],
            ),
            (
                {
                    "node": {
                        "ref": {
                            "target": {
                                "history": {
                                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                                    "nodes": [
                                        {
                                            "oid": "sha_feat_only_123",
                                            "committedDate": "2026-12-02T10:00:00Z",
                                            "authoredDate": "2026-12-02T09:00:00Z",
                                            "author": {"user": {"__typename": "Bot", "login": "dependabot[bot]"}},
                                            "committer": {"user": {"__typename": "User", "login": "web-flow"}},
                                        }
                                    ],
                                }
                            }
                        }
                    }
                },
                [],
            ),
            # Default branch discovers sha_shared_123456 -> must promote is_default_branch=True
            (
                {
                    "node": {
                        "ref": {
                            "target": {
                                "history": {
                                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                                    "nodes": [
                                        {
                                            "oid": "sha_shared_123456",
                                            "committedDate": "2026-12-01T10:00:00Z",
                                            "authoredDate": "2026-12-01T09:00:00Z",
                                            "author": {"user": {"__typename": "User", "login": "bob"}},
                                            "committer": {"user": {"__typename": "User", "login": "web-flow"}},
                                        }
                                    ],
                                }
                            }
                        }
                    }
                },
                [],
            ),
        ]

        _fetch_branch_commits(client, "R1", "feat/x", False, True, "alice", owned_hashes, salt, bl, seen)
        self.assertFalse(seen["sha_shared_123456"].is_default_branch)
        self.assertEqual(seen["sha_shared_123456"].author_kind, "other_owned_account")
        self.assertEqual(seen["sha_shared_123456"].committer_kind, "github_web_flow")
        self.assertEqual(seen["sha_feat_only_123"].author_kind, "bot")

        _fetch_branch_commits(client, "R1", "main", True, True, "alice", owned_hashes, salt, bl, seen)
        self.assertTrue(seen["sha_shared_123456"].is_default_branch)
        self.assertFalse(seen["sha_feat_only_123"].is_default_branch)
        self.assertIn("sha_shared_1", bl.private_commit_shas)

    def test_classify_git_actor_categories(self) -> None:
        salt = "s1"
        hashes = {_hash_login("me", salt), _hash_login("alt", salt)}
        self.assertEqual(_classify_git_actor({"user": {"__typename": "User", "login": "me"}}, "me", hashes, salt), "self")
        self.assertEqual(_classify_git_actor({"user": {"__typename": "User", "login": "alt"}}, "me", hashes, salt), "other_owned_account")
        self.assertEqual(_classify_git_actor({"user": {"__typename": "User", "login": "other"}}, "me", hashes, salt), "external_human")
        self.assertEqual(_classify_git_actor({"user": {"__typename": "User", "login": "web-flow"}}, "me", hashes, salt, allow_web_flow=True), "github_web_flow")
        self.assertEqual(_classify_git_actor({"user": {"__typename": "Bot", "login": "renovate[bot]"}}, "me", hashes, salt), "bot")
        self.assertEqual(_classify_git_actor({}, "me", hashes, salt), "unlinked")


if __name__ == "__main__":
    unittest.main()
