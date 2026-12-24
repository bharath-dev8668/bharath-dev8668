"""Pure-stdlib GitHub GraphQL & REST API client with retry and rate-limit safety."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .config import AccountConfig
from .privacy import sanitize_message

GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"
GITHUB_REST_BASE = "https://api.github.com"
USER_AGENT = "Unified-GitHub-Analytics-Engine/2.0"


class GitHubAPIError(RuntimeError):
    """Sanitized error raised on unrecoverable GitHub API failure."""

    def __init__(self, message: str, status_code: Optional[int] = None, is_auth_error: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.is_auth_error = is_auth_error


@dataclass
class RateLimitState:
    """Tracks latest API rate-limit status for an authenticated account."""

    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset_at: Optional[int] = None


@dataclass
class TokenResolution:
    """Outcome of locating a token for an account slot."""

    token: Optional[str]
    source: str  # env:<NAME>, gh:keyring, or missing
    error: Optional[str] = None


def resolve_token(account: AccountConfig, mode: str = "auto") -> TokenResolution:
    """Resolve an access token without ever printing or persisting it."""
    if mode in ("env", "auto"):
        for var_name in (account.token_env, *account.fallback_token_envs):
            val = os.environ.get(var_name, "").strip()
            if val:
                return TokenResolution(token=val, source=f"env:{var_name}")

    if mode in ("gh", "auto") and account.gh_user:
        try:
            proc = subprocess.run(
                ["gh", "auth", "token", "--user", account.gh_user],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            tok = proc.stdout.strip()
            if proc.returncode == 0 and tok:
                return TokenResolution(token=tok, source="gh:keyring")
            return TokenResolution(
                token=None,
                source="missing",
                error=f"gh auth token failed for slot '{account.slot}' (exit {proc.returncode})",
            )
        except FileNotFoundError:
            return TokenResolution(
                token=None,
                source="missing",
                error="GitHub CLI (gh) is not installed on PATH",
            )
        except subprocess.TimeoutExpired:
            return TokenResolution(
                token=None,
                source="missing",
                error=f"gh auth token timed out for slot '{account.slot}'",
            )

    if account.gh_user is None and mode == "gh":
        return TokenResolution(
            token=None,
            source="missing",
            error=f"No local gh_user mapping configured for slot '{account.slot}'",
        )
    return TokenResolution(
        token=None,
        source="missing",
        error=f"Missing token environment variable {account.token_env} for slot '{account.slot}'",
    )


@dataclass
class GitHubClient:
    """Minimal, resilient GitHub API client bound to a single account token."""

    token: str
    slot: str
    timeout_seconds: int = 30
    max_retries: int = 4
    rate_limit_floor: int = 25
    rate_limit: RateLimitState = field(default_factory=RateLimitState)
    _scopes: List[str] = field(default_factory=list)

    def _headers(self, accept: str = "application/vnd.github+json") -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": accept,
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _update_headers_meta(self, headers: Any) -> None:
        if not headers:
            return
        rem = headers.get("X-RateLimit-Remaining")
        lim = headers.get("X-RateLimit-Limit")
        rst = headers.get("X-RateLimit-Reset")
        scopes_raw = headers.get("X-OAuth-Scopes")
        if rem is not None and str(rem).isdigit():
            self.rate_limit.remaining = int(rem)
        if lim is not None and str(lim).isdigit():
            self.rate_limit.limit = int(lim)
        if rst is not None and str(rst).isdigit():
            self.rate_limit.reset_at = int(rst)
        if scopes_raw is not None:
            self._scopes = [s.strip() for s in str(scopes_raw).split(",") if s.strip()]

    def _wait_if_rate_limit_low(self) -> None:
        """Pause gracefully if remaining quota drops below threshold."""
        if (
            self.rate_limit.remaining is not None
            and self.rate_limit.remaining <= self.rate_limit_floor
            and self.rate_limit.reset_at is not None
        ):
            delay = max(1, min(self.rate_limit.reset_at - int(time.time()) + 2, 120))
            time.sleep(delay)

    def _sleep_for_rate_limit(self, headers: Any, attempt: int) -> None:
        retry_after = headers.get("Retry-After") if headers else None
        if retry_after and str(retry_after).isdigit():
            delay = min(int(retry_after), 90)
        elif self.rate_limit.remaining == 0 and self.rate_limit.reset_at:
            delay = max(1, min(self.rate_limit.reset_at - int(time.time()) + 2, 120))
        else:
            delay = min(2 ** attempt, 24)
        time.sleep(delay)

    def _request_json(
        self,
        url: str,
        method: str = "GET",
        payload: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Any, Any]:
        self._wait_if_rate_limit_low()
        body = json.dumps(payload).encode("utf-8") if payload is not None else None

        for attempt in range(1, self.max_retries + 2):
            req = urllib.request.Request(url, data=body, headers=self._headers(), method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    self._update_headers_meta(resp.headers)
                    raw = resp.read().decode("utf-8")
                    return (json.loads(raw) if raw else {}), resp.headers
            except urllib.error.HTTPError as exc:
                self._update_headers_meta(exc.headers)
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="ignore")
                except Exception:
                    err_body = ""

                if exc.code == 401:
                    raise GitHubAPIError(
                        sanitize_message(f"[{self.slot}] HTTP 401 unauthorized token", (self.token,)),
                        status_code=401,
                        is_auth_error=True,
                    ) from None

                if exc.code == 403 and self.rate_limit.remaining == 0 and attempt <= self.max_retries:
                    self._sleep_for_rate_limit(exc.headers, attempt)
                    continue

                if exc.code == 403 and "secondary rate limit" in err_body.lower() and attempt <= self.max_retries:
                    self._sleep_for_rate_limit(exc.headers, attempt)
                    continue

                if exc.code in (429, 500, 502, 503, 504) and attempt <= self.max_retries:
                    self._sleep_for_rate_limit(exc.headers, attempt)
                    continue

                msg = f"[{self.slot}] HTTP {exc.code} from GitHub API"
                if exc.code == 403 and "secondary rate limit" in err_body.lower():
                    msg += " (secondary rate limit)"
                elif exc.code == 403:
                    msg += " (forbidden or insufficient scope)"
                raise GitHubAPIError(
                    sanitize_message(msg, (self.token,)),
                    status_code=exc.code,
                    is_auth_error=False,
                ) from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if attempt <= self.max_retries:
                    time.sleep(min(2 ** attempt, 12))
                    continue
                raise GitHubAPIError(
                    sanitize_message(
                        f"[{self.slot}] Network error reaching GitHub API: {type(exc).__name__}",
                        (self.token,),
                    )
                ) from None

        raise GitHubAPIError(f"[{self.slot}] Exhausted API retries")

    def graphql(
        self,
        query: str,
        variables: Optional[Dict[str, Any]] = None,
        allow_partial_errors: bool = False,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Execute a GraphQL query and return (data, errors)."""
        payload: Dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables

        resp, _ = self._request_json(GITHUB_GRAPHQL_URL, method="POST", payload=payload)
        errors = resp.get("errors") or []
        data = resp.get("data") or {}

        if errors and not allow_partial_errors:
            first_msg = sanitize_message(str(errors[0].get("message", "GraphQL error")), (self.token,))
            is_auth = "bad credentials" in first_msg.lower() or "unauthorized" in first_msg.lower()
            raise GitHubAPIError(
                f"[{self.slot}] GraphQL error: {first_msg[:180]}",
                is_auth_error=is_auth,
            )
        return data, errors

    def rest_get(self, path: str) -> Any:
        """Execute a REST GET request against api.github.com."""
        url = path if path.startswith("https://") else f"{GITHUB_REST_BASE}/{path.lstrip('/')}"
        data, _ = self._request_json(url, method="GET")
        return data

    def get_scopes(self) -> List[str]:
        """Fetch token OAuth scopes via REST /user response headers."""
        try:
            self.rest_get("user")
        except GitHubAPIError:
            pass
        return list(self._scopes)
