"""Privacy enforcement, token sanitization, and artifact leak auditing."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Set

TOKEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"gho_[A-Za-z0-9]{20,}"),
    re.compile(r"ghu_[A-Za-z0-9]{20,}"),
    re.compile(r"ghs_[A-Za-z0-9]{20,}"),
    re.compile(r"ghr_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}", re.IGNORECASE),
)

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

# Minimum length for repo-name substring matching to avoid false positives
# on generic single-word names like "api", "app", "web", "docs".
MIN_PRIVATE_NAME_LEN = 5


def sanitize_message(text: str, secrets: Iterable[str] = ()) -> str:
    """Remove tokens and secret substrings from any error or log string."""
    cleaned = str(text or "")
    for secret in secrets:
        if secret and len(secret) >= 6:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    for pat in TOKEN_PATTERNS:
        cleaned = pat.sub("[REDACTED_TOKEN]", cleaned)
    return cleaned


@dataclass
class PrivacyBlocklist:
    """In-memory-only blocklist gathered during collection to verify outputs.

    NEVER write this structure to disk or include it in logs.
    """

    tokens: Set[str] = field(default_factory=set)
    secondary_handles: Set[str] = field(default_factory=set)
    private_repo_names: Set[str] = field(default_factory=set)
    private_repo_full_names: Set[str] = field(default_factory=set)
    private_repo_urls: Set[str] = field(default_factory=set)
    private_commit_shas: Set[str] = field(default_factory=set)

    def add_token(self, token: str) -> None:
        if token and len(token) >= 8:
            self.tokens.add(token)

    def add_secondary_handle(self, handle: str) -> None:
        if handle and len(handle) >= 3:
            self.secondary_handles.add(handle)

    def add_private_repo(self, owner: str, name: str, url: str = "") -> None:
        if owner and name:
            self.private_repo_full_names.add(f"{owner}/{name}")
        if name:
            self.private_repo_names.add(name)
        if url:
            self.private_repo_urls.add(url)

    def add_commit_sha(self, sha: str) -> None:
        if sha and len(sha) >= 12:
            self.private_commit_shas.add(sha[:12])


@dataclass(frozen=True)
class PrivacyViolation:
    """Represents a detected leak without echoing the leaked secret value."""

    file_path: str
    category: str
    detail: str


def scan_text_for_leaks(
    text: str,
    blocklist: PrivacyBlocklist,
    file_path: str = "<memory>",
    check_emails: bool = True,
) -> List[PrivacyViolation]:
    """Scan a generated text artifact (SVG/JSON/MD) for sensitive leakage."""
    violations: List[PrivacyViolation] = []
    lower_text = text.lower()

    for pat in TOKEN_PATTERNS:
        if pat.search(text):
            violations.append(
                PrivacyViolation(
                    file_path=file_path,
                    category="token_pattern",
                    detail="Matched GitHub token or bearer credential pattern",
                )
            )
            break

    for tok in blocklist.tokens:
        if tok in text or tok[:16] in text:
            violations.append(
                PrivacyViolation(
                    file_path=file_path,
                    category="raw_token",
                    detail="Matched exact authenticated token substring",
                )
            )
            break

    for handle in blocklist.secondary_handles:
        if handle.lower() in lower_text:
            violations.append(
                PrivacyViolation(
                    file_path=file_path,
                    category="secondary_handle",
                    detail="Exposed a secondary (private) GitHub account handle",
                )
            )

    for full_name in blocklist.private_repo_full_names:
        if full_name.lower() in lower_text:
            violations.append(
                PrivacyViolation(
                    file_path=file_path,
                    category="private_repo_full_name",
                    detail="Exposed a private repository owner/name",
                )
            )

    for repo_url in blocklist.private_repo_urls:
        if repo_url.lower() in lower_text:
            violations.append(
                PrivacyViolation(
                    file_path=file_path,
                    category="private_repo_url",
                    detail="Exposed a private repository URL",
                )
            )

    for name in blocklist.private_repo_names:
        if len(name) >= MIN_PRIVATE_NAME_LEN:
            pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", re.IGNORECASE)
            if pattern.search(text):
                violations.append(
                    PrivacyViolation(
                        file_path=file_path,
                        category="private_repo_name",
                        detail="Exposed a private repository name token",
                    )
                )

    for sha_prefix in blocklist.private_commit_shas:
        if sha_prefix.lower() in lower_text:
            violations.append(
                PrivacyViolation(
                    file_path=file_path,
                    category="private_commit_sha",
                    detail="Exposed a private commit SHA prefix",
                )
            )
            break

    if check_emails and EMAIL_PATTERN.search(text):
        violations.append(
            PrivacyViolation(
                file_path=file_path,
                category="email",
                detail="Unexpected email address found in generated artifact",
            )
        )

    return violations


def audit_directory(
    output_dir: Path,
    blocklist: PrivacyBlocklist,
    extra_files: Iterable[Path] = (),
) -> List[PrivacyViolation]:
    """Audit all generated files in output_dir (and extra_files) for leaks."""
    violations: List[PrivacyViolation] = []
    targets: List[Path] = []
    if output_dir.exists():
        for p in sorted(output_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".svg", ".json", ".md", ".txt"}:
                targets.append(p)
    for extra in extra_files:
        if extra.is_file():
            targets.append(extra)

    for target in targets:
        content = target.read_text(encoding="utf-8", errors="ignore")
        # Public profile README already legitimately contains the owner's public mailto link
        check_emails = target.name.lower() != "readme.md"
        violations.extend(
            scan_text_for_leaks(
                content,
                blocklist,
                file_path=str(target.name),
                check_emails=check_emails,
            )
        )
    return violations
