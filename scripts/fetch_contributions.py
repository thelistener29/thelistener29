#!/usr/bin/env python3
"""Refresh scripts/data/contributions.json with the latest GitHub activity.

Tries the public contributions API first (no token needed) and falls back to
GitHub's GraphQL API when GH_TOKEN / GITHUB_TOKEN is available.  If neither
works, an existing data file is kept so the cards can still be rendered.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scripts" / "data" / "contributions.json"
USER = os.environ.get("GH_USERNAME", "thelistener29")


def level(count: int) -> int:
    """GitHub-style 0..4 intensity bucket."""
    if count <= 0:
        return 0
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 8:
        return 3
    return 4


def from_public_api() -> list[dict]:
    url = f"https://github-contributions-api.jogruber.de/v4/{USER}?y=last"
    with urllib.request.urlopen(url, timeout=30) as resp:
        payload = json.load(resp)
    days = payload.get("contributions", [])
    if not days:
        raise ValueError("empty contribution calendar")
    return [
        {
            "date": d["date"],
            "count": int(d["count"]),
            "level": int(d.get("level", level(int(d["count"])))),
        }
        for d in days
    ]


def from_graphql(token: str) -> list[dict]:
    now = datetime.now(timezone.utc)
    query = """
    query($user:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$user) {
        contributionsCollection(from:$from, to:$to) {
          contributionCalendar {
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }
    """
    body = json.dumps(
        {
            "query": query,
            "variables": {
                "user": USER,
                "from": (now - timedelta(days=365)).isoformat(),
                "to": now.isoformat(),
            },
        }
    ).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-cards",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise ValueError(payload["errors"][0].get("message", "GraphQL error"))
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = []
    for week in weeks:
        for day in week["contributionDays"]:
            count = int(day["contributionCount"])
            days.append(
                {"date": day["date"], "count": count, "level": level(count)}
            )
    return days


def main() -> int:
    days: list[dict] | None = None
    source = ""
    try:
        days = from_public_api()
        source = "github-contributions-api"
    except Exception as exc:  # noqa: BLE001 - network fallback is intentional
        print(f"public API unavailable: {exc}", file=sys.stderr)
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if token:
            try:
                days = from_graphql(token)
                source = "github-graphql"
            except Exception as exc2:  # noqa: BLE001
                print(f"GraphQL unavailable: {exc2}", file=sys.stderr)

    if not days:
        if OUT.exists():
            print(f"keeping existing {OUT.relative_to(ROOT)}", file=sys.stderr)
            return 0
        print("no contribution data available", file=sys.stderr)
        return 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "username": USER,
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": source,
                "contributions": days,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(days)} days to {OUT.relative_to(ROOT)} ({source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
