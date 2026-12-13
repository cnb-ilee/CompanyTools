"""Shared Clover REST API v3 client, .env loader, and retry/backoff utilities."""

from __future__ import annotations

import getpass
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REGION_BASE_URLS: dict[str, str] = {
    "us": "https://api.clover.com",
    "ca": "https://api.clover.com",
    "eu": "https://api.eu.clover.com",
    "la": "https://api.la.clover.com",
    "sandbox": "https://apisandbox.dev.clover.com",
}


class CloverAPIError(RuntimeError):
    """Raised when the Clover REST API returns a non-recoverable error."""

    def __init__(self, status: int, message: str, body: str = "") -> None:
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.message = message
        self.body = body


def load_dotenv(dotenv_path: str | Path = ".env") -> dict[str, str]:
    """Load key=value pairs from a local .env file into os.environ (without overwriting existing vars)."""
    loaded: dict[str, str] = {}
    path = Path(dotenv_path)
    if not path.is_file():
        return loaded

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
        if key:
            loaded[key] = value
    return loaded


def resolve_base_url(region: str | None = None, base_url: str | None = None) -> str:
    """Resolve the Clover API base URL from explicit URL, region shortcut, or environment."""
    if base_url:
        return base_url.rstrip("/")
    env_url = os.environ.get("CLOVER_BASE_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    region_key = (region or os.environ.get("CLOVER_REGION") or "us").strip().lower()
    if region_key not in REGION_BASE_URLS:
        valid = ", ".join(sorted(REGION_BASE_URLS))
        raise ValueError(f"Unknown Clover region '{region_key}'. Choose one of: {valid}")
    return REGION_BASE_URLS[region_key]


def resolve_credential(
    cli_value: str | None,
    env_var: str,
    prompt_label: str,
    *,
    secret: bool = False,
    default_value: str | None = None,
) -> str:
    """Resolve a required input from CLI arg -> env var -> interactive prompt."""
    if cli_value and cli_value.strip():
        return cli_value.strip()

    env_val = os.environ.get(env_var, "").strip()
    if env_val:
        return env_val

    if secret:
        val = getpass.getpass(f"{prompt_label}: ").strip()
    else:
        suffix = f" [{default_value}]" if default_value else ""
        val = input(f"{prompt_label}{suffix}: ").strip()
        if not val and default_value:
            val = default_value

    if not val:
        raise ValueError(f"Missing required value for {prompt_label} (env: {env_var}).")
    return val


class CloverClient:
    """Minimal, dependency-free Clover REST API v3 client with 429/5xx retry backoff."""

    def __init__(
        self,
        merchant_id: str,
        api_token: str,
        base_url: str = "https://api.clover.com",
        *,
        timeout: int = 30,
        max_retries: int = 6,
        min_delay: float = 0.15,
    ) -> None:
        self.merchant_id = merchant_id.strip()
        self.api_token = api_token.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.min_delay = min_delay
        self._last_request_ts = 0.0

    def _pace(self) -> None:
        if self.min_delay <= 0:
            return
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.min_delay:
            time.sleep(self.min_delay - elapsed)

    def request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an authenticated JSON request against Clover API v3 with retry/backoff."""
        url = f"{self.base_url}{path}"
        if params:
            filtered = {k: v for k, v in params.items() if v is not None and v != ""}
            if filtered:
                url = f"{url}?{urllib.parse.urlencode(filtered)}"

        data_bytes: bytes | None = None
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Accept": "application/json",
            "User-Agent": "CloverCustomerExport/1.0",
        }
        if payload is not None:
            data_bytes = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        attempt = 0
        while True:
            attempt += 1
            self._pace()
            req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
            self._last_request_ts = time.monotonic()

            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw else {}

            except urllib.error.HTTPError as err:
                body = ""
                try:
                    body = err.read().decode("utf-8", errors="replace")
                except Exception:  # noqa: BLE001, S110 - error body is best-effort context only
                    pass

                # Retry on 429 (Rate Limit) or transient 5xx errors
                if err.code in (429, 500, 502, 503, 504) and attempt <= self.max_retries:
                    retry_after = err.headers.get("Retry-After") if err.headers else None
                    if retry_after and retry_after.isdigit():
                        wait_s = max(float(retry_after), 1.0)
                    else:
                        wait_s = min(2.0 ** attempt, 60.0)
                    print(
                        f"  [HTTP {err.code}] Retrying in {wait_s:.1f}s "
                        f"(attempt {attempt}/{self.max_retries})..."
                    )
                    time.sleep(wait_s)
                    continue

                raise CloverAPIError(err.code, err.reason or "HTTP Error", body) from err

            except (urllib.error.URLError, TimeoutError, OSError) as err:
                if attempt <= self.max_retries:
                    wait_s = min(2.0 ** attempt, 60.0)
                    print(
                        f"  [Network error: {err}] Retrying in {wait_s:.1f}s "
                        f"(attempt {attempt}/{self.max_retries})..."
                    )
                    time.sleep(wait_s)
                    continue
                raise CloverAPIError(0, f"Network error after {self.max_retries} retries: {err}") from err

    def get_customers_page(
        self,
        *,
        limit: int = 1000,
        offset: int = 0,
        expand: str = "addresses,emailAddresses,phoneNumbers,metadata",
    ) -> dict[str, Any]:
        """Fetch a single paginated page of customers for the configured merchant."""
        return self.request_json(
            "GET",
            f"/v3/merchants/{self.merchant_id}/customers",
            params={"limit": limit, "offset": offset, "expand": expand},
        )

    def create_customer(self, customer_payload: dict[str, Any]) -> dict[str, Any]:
        """Create a customer on the configured merchant."""
        return self.request_json(
            "POST",
            f"/v3/merchants/{self.merchant_id}/customers",
            payload=customer_payload,
        )
