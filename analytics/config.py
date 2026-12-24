"""Configuration loading for the Unified GitHub Analytics Engine.

Account credentials are never hardcoded. Secondary account usernames are kept
out of the repository and resolved either via authenticated GitHub tokens
(`viewer` GraphQL query) or via a gitignored local config file.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TIMEZONE = "Asia/Kolkata"
DEFAULT_TIMEZONE_FALLBACK_OFFSET_MINUTES = 330  # UTC+05:30

# Midnight Aurora theme palette
THEME: Dict[str, str] = {
    "bg": "#070A12",
    "bg_elevated": "#0E1422",
    "bg_subtle": "#131B2E",
    "border": "#1E293B",
    "border_glow": "#312E81",
    "title": "#A78BFA",
    "accent_violet": "#8B5CF6",
    "accent_indigo": "#6366F1",
    "accent_cyan": "#22D3EE",
    "accent_blue": "#60A5FA",
    "accent_pink": "#E879F9",
    "accent_green": "#34D399",
    "accent_amber": "#FBBF24",
    "text": "#F8FAFC",
    "text_secondary": "#CBD5E1",
    "muted": "#94A3B8",
    "subtle": "#64748B",
    "track": "#111827",
    "heat_0": "#111827",
    "heat_1": "#2E1065",
    "heat_2": "#6D28D9",
    "heat_3": "#0284C7",
    "heat_4": "#22D3EE",
    "error": "#F87171",
    "warning": "#FBBF24",
    "ok": "#34D399",
}

DEFAULT_LANGUAGE_COLOR = "#94A3B8"


@dataclass(frozen=True)
class AccountConfig:
    """Configuration for a single GitHub account slot."""

    slot: str
    display_label: str
    token_env: str
    is_primary: bool = False
    hide_handle: bool = True
    gh_user: Optional[str] = None
    fallback_token_envs: tuple[str, ...] = ()


@dataclass
class EngineConfig:
    """Top-level configuration for collecting, processing, and rendering."""

    accounts: List[AccountConfig]
    timezone_name: str = DEFAULT_TIMEZONE
    include_bot_prs: bool = False
    include_repo_prs_in_owned_repos: bool = True
    collect_all_branches: bool = True
    max_languages: int = 8
    daily_window_days: int = 30
    weekly_window_weeks: int = 12
    heatmap_weeks: int = 53
    output_dir: Path = field(default_factory=lambda: Path("assets/analytics"))
    state_file: Path = field(default_factory=lambda: Path("assets/analytics/.state.json"))
    readme_path: Path = field(default_factory=lambda: Path("README.md"))
    reference_date: Optional[str] = None  # YYYY-MM-DD override for deterministic tests
    updated_at_override: Optional[str] = None  # ISO timestamp override for deterministic tests

    def get_tzinfo(self) -> tzinfo:
        """Return configured tzinfo, falling back cleanly if tzdata is missing."""
        try:
            return ZoneInfo(self.timezone_name)
        except (ZoneInfoNotFoundError, KeyError, ValueError):
            if self.timezone_name == "UTC":
                return timezone.utc
            if self.timezone_name in ("Asia/Kolkata", "IST"):
                return timezone(
                    timedelta(minutes=DEFAULT_TIMEZONE_FALLBACK_OFFSET_MINUTES),
                    name="IST",
                )
            return timezone.utc

    def now_local(self) -> datetime:
        """Current aware datetime in the configured timezone."""
        return datetime.now(tz=self.get_tzinfo())


DEFAULT_ACCOUNTS: List[AccountConfig] = [
    AccountConfig(
        slot="main",
        display_label="Main Account",
        token_env="GH_TOKEN_MAIN",
        fallback_token_envs=("ANALYTICS_TOKEN_MAIN", "GITHUB_TOKEN_MAIN"),
        is_primary=True,
        hide_handle=False,
    ),
    AccountConfig(
        slot="secondary_a",
        display_label="Secondary A",
        token_env="GH_TOKEN_SECONDARY_A",
        fallback_token_envs=("ANALYTICS_TOKEN_SECONDARY_A", "GITHUB_TOKEN_SECONDARY_A"),
        is_primary=False,
        hide_handle=True,
    ),
    AccountConfig(
        slot="secondary_b",
        display_label="Secondary B",
        token_env="GH_TOKEN_SECONDARY_B",
        fallback_token_envs=("ANALYTICS_TOKEN_SECONDARY_B", "GITHUB_TOKEN_SECONDARY_B"),
        is_primary=False,
        hide_handle=True,
    ),
]


def load_config(
    repo_root: Optional[Path] = None,
    config_path: Optional[Path] = None,
) -> EngineConfig:
    """Load engine configuration from optional JSON config and defaults."""
    root = repo_root or Path.cwd()
    cfg_data: Dict = {}

    candidate_paths: List[Path] = []
    if config_path is not None:
        candidate_paths.append(config_path)
    else:
        local_cfg = root / "accounts.local.json"
        if local_cfg.is_file():
            candidate_paths.append(local_cfg)

    for path in candidate_paths:
        if path.is_file():
            with path.open("r", encoding="utf-8") as fh:
                cfg_data = json.load(fh)
            break

    accounts: List[AccountConfig] = []
    raw_accounts = cfg_data.get("accounts")
    if isinstance(raw_accounts, list) and raw_accounts:
        for item in raw_accounts:
            fallbacks = tuple(item.get("fallback_token_envs", []))
            accounts.append(
                AccountConfig(
                    slot=str(item["slot"]),
                    display_label=str(item["display_label"]),
                    token_env=str(item["token_env"]),
                    is_primary=bool(item.get("is_primary", False)),
                    hide_handle=bool(item.get("hide_handle", not item.get("is_primary", False))),
                    gh_user=item.get("gh_user") or None,
                    fallback_token_envs=fallbacks,
                )
            )
    else:
        accounts = list(DEFAULT_ACCOUNTS)

    tz_name = os.environ.get("ANALYTICS_TIMEZONE") or cfg_data.get("timezone") or DEFAULT_TIMEZONE
    output_dir = Path(cfg_data.get("output_dir", "assets/analytics"))
    state_file = Path(cfg_data.get("state_file", str(output_dir / ".state.json")))
    readme_path = Path(cfg_data.get("readme_path", "README.md"))

    if not output_dir.is_absolute():
        output_dir = root / output_dir
    if not state_file.is_absolute():
        state_file = root / state_file
    if not readme_path.is_absolute():
        readme_path = root / readme_path

    return EngineConfig(
        accounts=accounts,
        timezone_name=str(tz_name),
        include_bot_prs=bool(cfg_data.get("include_bot_prs", False)),
        include_repo_prs_in_owned_repos=bool(cfg_data.get("include_repo_prs_in_owned_repos", True)),
        collect_all_branches=bool(cfg_data.get("collect_all_branches", True)),
        max_languages=int(cfg_data.get("max_languages", 8)),
        daily_window_days=int(cfg_data.get("daily_window_days", 30)),
        weekly_window_weeks=int(cfg_data.get("weekly_window_weeks", 12)),
        heatmap_weeks=int(cfg_data.get("heatmap_weeks", 53)),
        output_dir=output_dir,
        state_file=state_file,
        readme_path=readme_path,
    )
