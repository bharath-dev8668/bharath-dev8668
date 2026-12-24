# Unified GitHub Analytics Engine — Setup & Methodology (v2 Midnight Aurora)

Aggregates development activity across **three GitHub accounts** (1 public main + 2 private secondary accounts) into privacy-safe, pure-vector **Midnight Aurora** SVG cards embedded in `README.md`.

Zero external servers, databases, or third-party stats proxies are required — runs entirely on Python's standard library inside GitHub Actions.

---

## 1. GitHub Actions Repository Secrets

Configured under **`Settings` → `Secrets and variables` → `Actions`**:

| Secret Name | Account | Minimum Fine-Grained PAT Permissions (Read-Only) |
|---|---|---|
| `ANALYTICS_TOKEN_MAIN` | Main public account | **All repositories** · `Metadata`, `Contents`, `Pull requests`, `Issues` (Read) |
| `ANALYTICS_TOKEN_SECONDARY_A` | Secondary account A (private) | **All repositories** · `Metadata`, `Contents`, `Pull requests`, `Issues` (Read) |
| `ANALYTICS_TOKEN_SECONDARY_B` | Secondary account B (private) | **All repositories** · `Metadata`, `Contents`, `Pull requests`, `Issues` (Read) |

*(Classic PAT alternative: `repo` scope, plus `read:org` only if you belong to organizations.)*

---

## 2. Counting Methodology & API Limitations

| Metric | Methodology | Known Scope / Limitations |
|---|---|---|
| **Unique Commits** | Exhaustively paginates **all branches (`refs/heads/*`)** of **owned non-fork repositories** via per-repo GraphQL queries, deduplicating by commit SHA (`oid`) both within repos and across accounts. | Upstream commits inside forks are excluded. External collaborator repos are reported in the `accessible` count only. |
| **Authorship Attribution** | Each commit's `author.user` is classified in memory (using a per-run random salt SHA-256 hash so secondary handles never leave `collector.py`) into: `Self-authored (3 accounts)`, `External collaborator`, `Bot`, or `Unlinked email`. | `committer.user` separates GitHub web/API (`web-flow`) commits from direct Git commits. |
| **GitHub Native Contributions** | Queried separately year-by-year via `contributionsCollection` from account creation through today — **never substituted with raw commit counts**. | On `Secondary A` and `Secondary B`, GitHub returns `hasAnyContributions: false` (`0`) across commits, PRs, and repositories despite linked commit authorship. Those accounts are explicitly marked `0*` / unindexed rather than silently fabricated or replaced with commits. |
| **Repositories** | Owned non-fork repos (public + private combined). Also tracks `watchers`, `releases`, `branches`, `discussions`, and repository creation year. | Private repository names, URLs, and descriptions are never published. |
| **Pull Requests & Reviews** | Exhaustively paginated across `viewer.pullRequests` and owned non-fork repo PRs, deduplicated by global node ID. Bot PRs (`*[bot]`) excluded by default. Tracks `OPEN`, `MERGED`, `CLOSED`, authored counts, and review counts. | Only accessible PRs/reviews are visible to each account's token scope. |
| **Issues** | Collected strictly from GraphQL `issues` connections (never includes PRs), deduplicated by global node ID, bot-filtered. | — |
| **Languages** | Combined GitHub Linguist byte counts across owned non-fork repositories (top 7 + `Other`). | Generated/vendored files follow Linguist classification. |
| **Streaks & Timelines** | Computed from deduplicated unique commits bucketed to authored date in `Asia/Kolkata` (UTC+05:30). Current streak stays active if today or yesterday has ≥1 commit. | Native contribution streak is calculated separately from the contribution calendar. |
| **Partial / Unavailable Handling** | Accounts failing auth or API calls report explicit `N/A` and abort updates (unless `--allow-partial`). | Never silently converts unavailable data to `0`. |

---

## 3. Privacy Guarantees

Every run executes both an **in-memory** and **post-write** privacy scan (`analytics/privacy.py`) verifying **zero** leakage of:
- Private repository names, URLs, or descriptions
- Private commit messages, source code, or SHA prefixes
- Private PR/issue titles, bodies, or URLs
- Secondary account handles or collaborator usernames
- Access tokens or email addresses

---

## 4. Dashboard Assets (`960px` Midnight Aurora Grid)

| File | Size | Purpose |
|---|---|---|
| `assets/analytics/hero.svg` | `960 × 196` | Minimal Midnight Aurora profile hero |
| `assets/analytics/divider.svg` | `960 × 4` | Subtle aurora hairline section divider |
| `assets/analytics/stats-overview.svg` | `960 × 228` | 7 KPI overview tiles + telemetry ribbon + timestamp |
| `assets/analytics/heatmap.svg` | `960 × 214` | 53-week commit heatmap (Midnight Aurora ramp) |
| `assets/analytics/activity-timeline.svg` | `960 × 276` | Yearly, monthly (12m), weekly (12w), and daily (30d) |
| `assets/analytics/account-breakdown.svg` | `472 × 326` | Masked 3-account breakdown + combined row |
| `assets/analytics/repo-insights.svg` | `472 × 326` | Public/private split, chips, and language distribution |
| `assets/analytics/consistency.svg` | `960 × 186` | Streaks, peak year/month, authorship & committer bar |
| `assets/analytics/.state.json` | JSON | Non-sensitive metrics snapshot & deterministic SHA-256 hash |

---

## 5. Local Commands

```powershell
# Validate auth independently for all 3 accounts
python -m analytics.main --auth-mode gh --validate-only

# Run full collection + privacy audit (in-memory only)
python -m analytics.main --auth-mode gh --dry-run

# Regenerate SVGs and update README
python -m analytics.main --auth-mode gh --force

# Run test suite
python -m unittest discover -s tests -v
```
