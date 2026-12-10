#!/usr/bin/env python3
"""Fetch refereed article count and total citations from a SciX / NASA ADS library.

Updates data/metrics.json using only the Python standard library.

Authentication:
  The NASA ADS / SciX REST API requires an API token for all endpoints
  (including public libraries). Provide it via:
    - Environment variable ADS_API_TOKEN, or
    - File ~/.ads_token (first non-empty line).

Usage:
  python3 scripts/update_metrics.py
  python3 scripts/update_metrics.py --rebuild
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "data" / "metrics.json"
API_BASE = os.environ.get("ADS_API_BASE", "https://api.scixplorer.org/v1").rstrip("/")


def build_ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore[import-not-found]

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for ca_bundle in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):
        if Path(ca_bundle).is_file():
            return ssl.create_default_context(cafile=ca_bundle)
    return ssl.create_default_context()


SSL_CONTEXT = build_ssl_context()


def get_token() -> str:
    token = os.environ.get("ADS_API_TOKEN", "").strip()
    if token:
        return token
    token_file = Path.home() / ".ads_token"
    if token_file.is_file():
        for line in token_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    raise SystemExit(
        "Error: ADS_API_TOKEN is not set and ~/.ads_token was not found.\n"
        "Get a free token at https://scixplorer.org/user/settings/token"
    )


def api_request(url: str, token: str, payload: dict | None = None) -> dict:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"ADS API HTTP {exc.code} for {url}:\n{body}") from exc


def fetch_library_bibcodes(library_id: str, token: str) -> list[str]:
    bibcodes: list[str] = []
    start = 0
    rows = 200
    while True:
        qs = urllib.parse.urlencode({"start": start, "rows": rows})
        url = f"{API_BASE}/biblib/libraries/{urllib.parse.quote(library_id)}?{qs}"
        data = api_request(url, token)
        batch = data.get("documents", [])
        bibcodes.extend(batch)
        total = int(data.get("metadata", {}).get("num_documents", len(bibcodes)))
        if len(bibcodes) >= total or not batch:
            break
        start += len(batch)
    return bibcodes


def fetch_total_citations(bibcodes: list[str], token: str) -> int:
    if not bibcodes:
        return 0
    url = f"{API_BASE}/metrics"
    data = api_request(url, token, payload={"bibcodes": bibcodes, "types": ["citations"]})
    citation_stats = data.get("citation stats", {})
    return int(citation_stats.get("total number of citations", 0))


def main() -> None:
    parser = argparse.ArgumentParser(description="Update data/metrics.json from SciX/ADS library.")
    parser.add_argument("--rebuild", action="store_true", help="Also rebuild index.html after updating metrics.")
    args = parser.parse_args()

    existing = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    library_id = existing["library_id"]
    token = get_token()

    bibcodes = fetch_library_bibcodes(library_id, token)
    citations = fetch_total_citations(bibcodes, token)

    updated = {
        "library_id": library_id,
        "library_url": existing.get(
            "library_url", f"https://scixplorer.org/public-libraries/{library_id}"
        ),
        "refereed_count": len(bibcodes),
        "citations": citations,
        "citations_display": "",
        "updated_at": dt.date.today().isoformat(),
    }

    METRICS_PATH.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
    print(
        f"Updated {METRICS_PATH.relative_to(ROOT)}: "
        f"{updated['refereed_count']} refereed articles, {updated['citations']:,} citations"
    )

    if args.rebuild:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import build  # noqa: PLC0415

        build.main()


if __name__ == "__main__":
    main()
