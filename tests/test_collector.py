"""Unit tests for token resolution, API error handling, and privacy-safe records."""

from __future__ import annotations

import os
import unittest
from dataclasses import fields
from unittest.mock import patch

from analytics.collector import CommitRecord, RepoRecord, WorkItemRecord
from analytics.config import AccountConfig
from analytics.github_client import GitHubClient, resolve_token


class TestCollectorSafety(unittest.TestCase):
    def test_data_records_cannot_hold_private_text(self) -> None:
        repo_fields = {f.name for f in fields(RepoRecord)}
        self.assertNotIn("name", repo_fields)
        self.assertNotIn("url", repo_fields)
        self.assertNotIn("full_name", repo_fields)

        commit_fields = {f.name for f in fields(CommitRecord)}
        self.assertNotIn("message", commit_fields)
        self.assertNotIn("email", commit_fields)
        self.assertNotIn("author_email", commit_fields)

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
        import urllib.error

        secret_tok = "ghp_SUPERSECRETTOKEN999999999999999"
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


if __name__ == "__main__":
    unittest.main()
