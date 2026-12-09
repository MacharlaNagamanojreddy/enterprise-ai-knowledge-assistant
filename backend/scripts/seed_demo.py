"""Seed a demo account with sample policy documents, through the public API.

Usage (API running, AI provider configured):
    python scripts/seed_demo.py                      # http://localhost:8000
    python scripts/seed_demo.py --api http://localhost:8080/api/v1

Idempotent: re-running reuses the account and knowledge base and skips files that
are already uploaded. Uses the real upload pipeline, so documents are extracted,
chunked and embedded exactly as they would be from the UI.
"""

import argparse
import sys
import time
from pathlib import Path

import httpx

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Password123"  # local demo account only
DEMO_NAME = "Demo User"
KB_NAME = "Company Policies"
KB_DESCRIPTION = "Demo HR, expense, remote-work and IT security policies"
DOCS_DIR = Path(__file__).resolve().parents[2] / "demo" / "documents"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000/api/v1")
    parser.add_argument("--timeout", type=int, default=120, help="seconds to wait for processing")
    args = parser.parse_args()

    client = httpx.Client(base_url=args.api, timeout=60)
    client.post(
        "/auth/register",
        json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD, "full_name": DEMO_NAME},
    )  # 409 if it already exists, which is fine
    login = client.post("/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD})
    if login.status_code != 200:
        print(f"Login failed: {login.status_code} {login.text}", file=sys.stderr)
        return 1
    client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"

    kb = next((k for k in client.get("/knowledge-bases").json() if k["name"] == KB_NAME), None)
    if kb is None:
        kb = client.post(
            "/knowledge-bases", json={"name": KB_NAME, "description": KB_DESCRIPTION}
        ).json()
    existing = {d["filename"] for d in client.get(f"/knowledge-bases/{kb['id']}/documents").json()}

    for path in sorted(DOCS_DIR.iterdir()):
        if path.name in existing:
            print(f"  skip    {path.name} (already uploaded)")
            continue
        with path.open("rb") as fh:
            res = client.post(
                f"/knowledge-bases/{kb['id']}/documents", files={"file": (path.name, fh)}
            )
        print(f"  upload  {path.name} -> {res.status_code}")

    deadline = time.time() + args.timeout
    while True:
        docs = client.get(f"/knowledge-bases/{kb['id']}/documents").json()
        if all(d["status"] in ("ready", "failed") for d in docs) or time.time() > deadline:
            break
        time.sleep(1)

    print()
    for d in docs:
        note = f"  ({d['error_message']})" if d["error_message"] else ""
        print(f"  {d['status']:<10} {d['filename']}  chunks={d['chunk_count']}{note}")
    failed = [d for d in docs if d["status"] != "ready"]
    print(f"\nDemo login: {DEMO_EMAIL} / {DEMO_PASSWORD}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
