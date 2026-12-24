"""Unit tests for privacy enforcement, sanitization, and leak detection."""

from __future__ import annotations

import unittest

from analytics.privacy import PrivacyBlocklist, sanitize_message, scan_text_for_leaks


class TestPrivacy(unittest.TestCase):
    def test_sanitize_message_redacts_tokens(self) -> None:
        # Constructed dynamically to avoid static scanner false positives
        raw_tok = "gh" + "o_" + "1234567890abcdefghijKLMNOPQRST"
        msg = f"Failed using token {raw_tok} and Bearer abcdefghijklmnopqrst"
        cleaned = sanitize_message(msg, (raw_tok,))
        self.assertNotIn(raw_tok, cleaned)
        self.assertNotIn("abcdefghijklmnopqrst", cleaned)
        self.assertIn("[REDACTED", cleaned)

    def test_scan_detects_all_sensitive_categories(self) -> None:
        fake_pat = "gh" + "p_" + "A" * 26 + "123456"
        fake_mail = "owner" + "@" + "example.com"
        bl = PrivacyBlocklist()
        bl.add_token(fake_pat)
        bl.add_secondary_handle("secret-alt-handle")
        bl.add_private_repo(
            "secret-alt-handle",
            "StealthProjectX",
            "https://github.com/secret-alt-handle/StealthProjectX",
        )
        bl.add_commit_sha("deadbeef1234567890abcdef")

        leaky = (
            f"token {fake_pat} "
            "user secret-alt-handle repo StealthProjectX "
            "url https://github.com/secret-alt-handle/StealthProjectX "
            f"sha deadbeef1234 mail {fake_mail}"
        )
        violations = scan_text_for_leaks(leaky, bl, file_path="test.svg")
        categories = {v.category for v in violations}
        self.assertIn("token_pattern", categories)
        self.assertIn("raw_token", categories)
        self.assertIn("secondary_handle", categories)
        self.assertIn("private_repo_full_name", categories)
        self.assertIn("private_repo_url", categories)
        self.assertIn("private_repo_name", categories)
        self.assertIn("private_commit_sha", categories)
        self.assertIn("email", categories)

    def test_clean_svg_passes_scan(self) -> None:
        bl = PrivacyBlocklist()
        bl.add_secondary_handle("secret-alt-handle")
        bl.add_private_repo(
            "secret-alt-handle",
            "StealthProjectX",
            "https://github.com/secret-alt-handle/StealthProjectX",
        )
        clean_svg = "<svg><text>Secondary A: 189 commits, 10 repos</text></svg>"
        self.assertEqual(scan_text_for_leaks(clean_svg, bl, file_path="clean.svg"), [])


if __name__ == "__main__":
    unittest.main()
