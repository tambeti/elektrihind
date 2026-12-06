#!/usr/bin/env python3
"""Fetch Estonian Nord Pool prices from Elering and save one JSON file per Tallinn day.

Writes data/YYYY-MM-DD.json in Elering's own format ({"success":..,"data":{"ee":[...]}}),
keeping only the Estonian series. Fetches today and tomorrow by default; a day with
no published prices yet is skipped. Standard library only.

Usage: python3 scripts/fetch_prices.py [--days-back N]
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ELERING = "https://dashboard.elering.ee/api/nps/price"
TZ = ZoneInfo("Europe/Tallinn")
OUT = Path(__file__).resolve().parent.parent / "data"


def utc_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def fetch_day(day: date) -> list:
    start = datetime.combine(day, time(0), TZ)
    end = datetime.combine(day + timedelta(days=1), time(0), TZ) - timedelta(milliseconds=1)
    url = ELERING + "?" + urllib.parse.urlencode({"start": utc_iso(start), "end": utc_iso(end)})
    req = urllib.request.Request(url, headers={"User-Agent": "nordpool-ee-chart (GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    return payload.get("data", {}).get("ee", [])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days-back", type=int, default=0, help="also (re)fetch this many past days")
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    today = datetime.now(TZ).date()
    days = [today - timedelta(days=i) for i in range(args.days_back, 0, -1)] + [today, today + timedelta(days=1)]

    failed = False
    for day in days:
        try:
            series = fetch_day(day)
        except Exception as e:  # keep going with other days
            print(f"{day}: fetch failed: {e}", file=sys.stderr)
            failed = True
            continue
        if not series:
            print(f"{day}: no prices published yet")
            continue
        path = OUT / f"{day.isoformat()}.json"
        body = json.dumps({"success": True, "data": {"ee": series}}, separators=(",", ":"))
        if path.exists() and path.read_text() == body:
            print(f"{day}: unchanged ({len(series)} slots)")
        else:
            path.write_text(body)
            print(f"{day}: saved {len(series)} slots")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
