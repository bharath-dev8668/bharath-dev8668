"""Tests validating animated portfolio SVGs (dark & light variants)."""

from __future__ import annotations

import pathlib
import re
import unittest
import xml.etree.ElementTree as ET


PORTFOLIO_DIR = pathlib.Path(__file__).resolve().parent.parent / "assets" / "portfolio"
README_PATH = pathlib.Path(__file__).resolve().parent.parent / "README.md"


class TestPortfolioSVGs(unittest.TestCase):
    def test_all_eight_portfolio_svgs_valid_safe_and_namespaced(self) -> None:
        expected = {
            "hero-dark.svg",
            "hero-light.svg",
            "divider-dark.svg",
            "divider-light.svg",
            "tech-orbit-dark.svg",
            "tech-orbit-light.svg",
            "footer-dark.svg",
            "footer-light.svg",
        }
        actual = {p.name for p in PORTFOLIO_DIR.glob("*.svg")}
        self.assertEqual(actual, expected)

        seen_ids: dict[str, str] = {}
        for name in sorted(expected):
            path = PORTFOLIO_DIR / name
            raw = path.read_text(encoding="utf-8")
            # Strict XML validity
            root = ET.fromstring(raw)
            self.assertTrue(root.tag.endswith("svg"), msg=f"{name} root is not <svg>")
            self.assertIn("viewBox", root.attrib, msg=f"{name} missing viewBox")
            # GitHub safety: no JS, no iframes, no external URLs
            lower = raw.lower()
            self.assertNotIn("<script", lower, msg=f"{name} contains <script>")
            self.assertNotIn("<iframe", lower, msg=f"{name} contains <iframe>")
            self.assertNotIn("https://", lower, msg=f"{name} contains external URL")
            # Size optimization check (< 50 KB per SVG)
            self.assertLess(len(raw.encode("utf-8")), 50_000, msg=f"{name} too large")
            # Globally unique IDs across all portfolio SVGs
            for match in re.findall(r'\bid="([^"]+)"', raw):
                self.assertNotIn(
                    match,
                    seen_ids,
                    msg=f"Duplicate SVG ID '{match}' in {name} and {seen_ids.get(match)}",
                )
                seen_ids[match] = name

        # Reduced-motion accessibility rules present on CSS-animated SVGs
        for name in ("hero-dark.svg", "hero-light.svg", "tech-orbit-dark.svg", "tech-orbit-light.svg"):
            raw = (PORTFOLIO_DIR / name).read_text(encoding="utf-8")
            self.assertIn("prefers-reduced-motion", raw, msg=f"{name} missing reduced-motion rule")

    def test_readme_removed_sections_and_preserved_analytics(self) -> None:
        readme = README_PATH.read_text(encoding="utf-8")
        # Removed sections must not appear
        for removed in ("Sai Tirumala", "SL IT Solutions", "CERTIFICATIONS", "Beep Learning", "Simplilearn", "komarev.com", "github-readme-stats"):
            self.assertNotIn(removed, readme, msg=f"Removed item still in README: {removed}")
        # Preserved real projects, links, and analytics markers
        for kept in (
            "CVFolioX",
            "https://www.cvfoliox.in/",
            "ClipoTxt",
            "https://clipotxt.pages.dev/",
            "JNTUK Smart Calculator",
            "KORDEX AI",
            "FindTheBuilders",
            "F1 Portfolio",
            "UNIFIED-ANALYTICS:START",
            "UNIFIED-ANALYTICS:END",
            "profile-summary.svg",
            "dashboard-overview.svg",
            "dashboard-forks.svg",
            "dashboard-activity.svg",
            "dashboard-accounts.svg",
            "dashboard-languages.svg",
            "hero-dark.svg?v=1",
            "hero-light.svg?v=1",
            "tech-orbit-dark.svg?v=1",
            "tech-orbit-light.svg?v=1",
            "footer-dark.svg?v=1",
            "footer-light.svg?v=1",
        ):
            self.assertIn(kept, readme, msg=f"Expected item missing from README: {kept}")


if __name__ == "__main__":
    unittest.main()
