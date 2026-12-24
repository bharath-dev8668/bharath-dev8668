# Unified GitHub Analytics Engine — Setup & Architecture

This repository automatically aggregates development activity across **three GitHub accounts** (1 public main account + 2 private secondary accounts) into privacy-safe, pure-vector SVG cards embedded in `README.md`.

Zero external servers, databases, or third-party stats proxies are required — everything runs on Python's standard library inside GitHub Actions.

---

## 1. Required GitHub Repository Secrets

To enable automatic daily updates in GitHub Actions, create **three** repository secrets under:

**`Settings` → `Secrets and variables` → `Actions` → `New repository secret`**

| Secret Name | Account | Recommended Permissions |
|---|---|---|
| `ANALYTICS_TOKEN_MAIN` | Main public account | Private + public repo read |
| `ANALYTICS_TOKEN_SECONDARY_A` | Secondary account A (private) | Private + public repo read |
| `ANALYTICS_TOKEN_SECONDARY_B` | Secondary account B (private) | Private + public repo read |

### Recommended Token Type

- **Classic Personal Access Token (recommended for GraphQL private repo parity):**
  - Scopes: `repo` (read private & public repository metadata, commit history, languages, PRs/issues) and `read:org` (if you belong to organizations).
  - Set an expiration reminder (e.g., 90 days or 1 year) and rotate when needed.
- **Fine-grained Personal Access Token (alternative):**
  - Resource owner: the target account.
  - Repository access: **All repositories** (so future private/public repos are included automatically).
  - Repository permissions (read-only): `Contents: Read`, `Metadata: Read`, `Pull requests: Read`, `Issues: Read`.

> **Security:** Never commit tokens or `accounts.local.json`. Secondary account usernames are never stored in the public repository — GitHub Actions resolves each account automatically from its secret via the GraphQL `viewer` query.

---

## 2. Local Development & Testing

Local runs use `accounts.local.json` (gitignored) paired with your authenticated `gh` CLI sessions:

```powershell
# 1. Verify authentication for all 3 accounts independently
python -m analytics.main --auth-mode gh --validate-only

# 2. Run in-memory dry run + privacy audit
python -m analytics.main --auth-mode gh --dry-run

# 3. Generate SVGs and update README.md
python -m analytics.main --auth-mode gh --force

# 4. Run full automated test suite
python -m unittest discover -s tests -v
```

For environment-variable mode (identical to GitHub Actions):

```powershell
$env:GH_TOKEN_MAIN = "<token>"
$env:GH_TOKEN_SECONDARY_A = "<token>"
$env:GH_TOKEN_SECONDARY_B = "<token>"
python -m analytics.main --auth-mode env
```

---

## 3. Data Accuracy Rules & Known Limitations

| Metric | How It Is Calculated | Limitations / Notes |
|---|---|---|
| **Commits** | Paginated default-branch commit history (`oid`, `authoredDate`, `committedDate`) across **owned non-fork repositories**, deduplicated by commit SHA (`oid`). | Commits on unmerged feature branches are excluded to avoid double-counting. Upstream commits inside forks are excluded. |
| **Native Calendar vs Repo History** | GitHub's `contributionsCollection` calendar is queried as a reconciliation reference. | If a secondary account commits using an unlinked email address, GitHub's calendar reports `0`. Reading repo history directly recovers those commits accurately. |
| **Repositories** | Counts owned non-fork repositories (public + private combined, with aggregate pub/priv sublabel). Owned forks and total accessible repos are noted separately. | Collaborator/org repos are counted in the `accessible` footnote only (not mixed into owned commit/star/language totals). |
| **Stars & Forks** | Summed across deduplicated owned non-fork repositories (public + private). | Private repos normally have 0 external stars/forks. |
| **PRs & Issues** | Deduplicated by global GitHub node `id` across viewer-authored items and owned non-fork repo items. | Automated bot PRs/issues (e.g., Dependabot, `*[bot]`) are excluded by default (`bot_prs_excluded` shown in footer). |
| **Languages** | Combined GitHub Linguist byte counts across owned non-fork repositories (top 7 + `Other`). | Generated/vendored files follow GitHub's Linguist classification. |
| **Contribution Heatmap & Activity** | Bucketed in `Asia/Kolkata` (UTC+05:30) using `authoredDate` (falling back to `committedDate`). | Historical range covers full collected default-branch commit history; heatmap displays the last 53 weeks (Sunday-aligned). |
| **Contribution Streak** | Consecutive local-timezone days with ≥1 unique commit. Current streak stays active if today **or** yesterday has ≥1 commit. | Calculated from deduplicated repo history across all accounts. |
| **Unavailable vs Zero** | Each account has an explicit status (`ok`, `partial`, `auth_failed`, `unavailable`). | If any account fails auth or hits an API error, the engine refuses to overwrite existing SVGs (unless `--allow-partial` is passed) and marks missing metrics as `N/A`, never `0`. |

---

## 4. Privacy Guarantees

The generated SVGs, `.state.json`, and `README.md` **NEVER** contain:

- Private repository names or URLs
- Private commit messages or commit SHAs
- Private source code
- Private PR or issue titles, bodies, or URLs
- Secondary account usernames or profile URLs
- Access tokens or personal email addresses

Every run executes an automated in-memory and post-write privacy audit (`analytics/privacy.py`) that aborts with exit code `2` before writing if any sensitive substring is detected.

---

## 5. Generated Assets

| File | Description |
|---|---|
| `assets/analytics/stats-overview.svg` | Total commits, repos, stars, forks, PRs, issues, sync status pill |
| `assets/analytics/heatmap.svg` | 53-week combined contribution heatmap across all 3 accounts |
| `assets/analytics/languages.svg` | Combined programming language distribution bar + legend |
| `assets/analytics/streak-accounts.svg` | Current/longest streak + masked per-account breakdown |
| `assets/analytics/activity.svg` | Daily (30d), weekly (12w), monthly (12m), and yearly activity |
| `assets/analytics/.state.json` | Non-sensitive SHA-256 state hash for no-op commit suppression |
