from __future__ import annotations

from pathlib import Path
import csv
import json
import sys
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_core import load_csv


OUT = ROOT / "data" / "nyc_311_housing_sample.csv"


def fetch(limit: int = 5000) -> list[dict]:
    fields = [
        "unique_key",
        "created_date",
        "closed_date",
        "complaint_type",
        "descriptor",
        "borough",
        "status",
        "resolution_description",
    ]
    complaint_filter = [
        "Heat/Hot Water",
        "PLUMBING",
        "ELECTRIC",
        "DOOR/WINDOW",
        "ELEVATOR",
        "UNSANITARY CONDITION",
        "WATER LEAK",
        "APPLIANCE",
        "SAFETY",
        "Indoor Air Quality",
    ]
    where = " OR ".join([f"upper(complaint_type)='{c.upper()}'" for c in complaint_filter])
    params = {
        "$limit": str(limit),
        "$select": ",".join(fields),
        "$where": f"created_date >= '2025-01-01T00:00:00' AND ({where})",
        "$order": "created_date DESC",
    }
    url = "https://data.cityofnewyork.us/resource/erm2-nwe9.json?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def normalize(rows: list[dict]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "ticket_id",
                "created_date",
                "closed_date",
                "complaint_type",
                "descriptor",
                "borough",
                "status",
                "resolution_description",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "ticket_id": row.get("unique_key", ""),
                    "created_date": row.get("created_date", ""),
                    "closed_date": row.get("closed_date", ""),
                    "complaint_type": row.get("complaint_type", ""),
                    "descriptor": row.get("descriptor", ""),
                    "borough": row.get("borough", ""),
                    "status": row.get("status", ""),
                    "resolution_description": row.get("resolution_description", ""),
                }
            )


if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    rows = fetch(limit)
    normalize(rows)
    count = load_csv(OUT)
    print(f"Fetched and loaded {count} NYC 311 tickets: {OUT}")
