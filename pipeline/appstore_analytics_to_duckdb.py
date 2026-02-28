#!/usr/bin/env python3
"""
App Store Connect Analytics Reports API → DuckDB ingest.

Pulls App Analytics data (Units, Impressions, Sessions, Crashes) from the
analyticsReportRequests flow, stores in raw_appstore_analytics_* tables.

Flow: GET app_id → ensure ONGOING report request → list reports →
  instances → segments → download zip → parse TSV → insert DuckDB.
"""
import os
import sys
import re
import time
import csv
import io
import zipfile
import traceback
from datetime import date, datetime

import jwt
import requests
import duckdb

BASE = "https://api.appstoreconnect.apple.com"
BUNDLE_ID = "com.sevenly.app"
DUCKDB_PATH = os.environ.get("A7_DUCKDB_PATH", "/data/analytics/duckdb/sevenly.duckdb")

# Reports we ingest: (API name substring, raw table name, primary metric column)
REPORTS_TO_INGEST = [
    ("App Store Downloads", "raw_appstore_analytics_downloads", "Units"),
    ("App Store Discovery", "raw_appstore_analytics_discovery", "Impressions"),
    ("App Sessions", "raw_appstore_analytics_sessions", "Sessions"),
    ("App Crashes", "raw_appstore_analytics_crashes", "Crashes"),
]


def token() -> str:
    key_id = os.environ["ASC_KEY_ID"]
    issuer = os.environ["ASC_ISSUER_ID"]
    with open(os.environ["ASC_PRIVATE_KEY_PATH"]) as f:
        pk = f.read()
    now = int(time.time())
    return jwt.encode(
        {"iss": issuer, "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
        pk,
        algorithm="ES256",
        headers={"alg": "ES256", "kid": key_id, "typ": "JWT"},
    )


def req(method: str, path: str, **kwargs) -> requests.Response:
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token()}"
    return requests.request(method, BASE + path, headers=headers, timeout=60, **kwargs)


def ensure_ongoing_request(app_id: str) -> str:
    """Ensure an ONGOING analytics report request exists; return its id."""
    r = req(
        "GET",
        f"/v1/apps/{app_id}/analyticsReportRequests",
        params={"filter[accessType]": "ONGOING,ONE_TIME_SNAPSHOT", "fields[analyticsReportRequests]": "accessType"},
    )
    r.raise_for_status()
    reqs = r.json().get("data", [])
    ongoing = [x for x in reqs if (x.get("attributes") or {}).get("accessType") == "ONGOING"]
    if ongoing:
        return ongoing[0]["id"]
    payload = {
        "data": {
            "type": "analyticsReportRequests",
            "attributes": {"accessType": "ONGOING"},
            "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
        }
    }
    cr = req("POST", "/v1/analyticsReportRequests", json=payload)
    cr.raise_for_status()
    return cr.json()["data"]["id"]


def get_app_id() -> str:
    r = req("GET", "/v1/apps", params={"filter[bundleId]": BUNDLE_ID, "fields[apps]": "name,bundleId", "limit": 50})
    r.raise_for_status()
    data = r.json().get("data", [])
    for a in data:
        attrs = a.get("attributes") or {}
        if attrs.get("bundleId") == BUNDLE_ID or attrs.get("bundleID") == BUNDLE_ID:
            return a["id"]
    raise SystemExit(f"App not found for bundleId={BUNDLE_ID}")


def normalize_col(name: str) -> str:
    """Convert column name to snake_case for DuckDB."""
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip())
    return s.strip("_").lower() or "col"


def create_table_from_headers(con, table: str, headers: list[str]) -> None:
    """Create table if not exists with columns derived from TSV headers."""
    seen = set()
    cols = []
    for h in headers:
        c = normalize_col(h)
        if c in seen:
            continue
        seen.add(c)
        cols.append(f'"{c}" VARCHAR')
    if "report_date" not in seen:
        cols.append('"report_date" DATE')
    cols.append('"_ingested_at" TIMESTAMP DEFAULT current_timestamp')
    con.execute(f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(cols)})")


def upsert_rows(con, table: str, headers: list[str], rows: list[list], report_date: date | None) -> int:
    """Insert rows. Dedupe by deleting on report_date from first row's Date col if present."""
    col_names = [normalize_col(h) for h in headers]
    date_idx = -1
    for i, h in enumerate(headers):
        if normalize_col(h) in ("date", "report_date"):
            date_idx = i
            break

    # If we have a date column, delete existing rows for dates we're about to insert
    if date_idx >= 0 and rows:
        dates_to_replace = set()
        for row in rows:
            if date_idx < len(row) and row[date_idx]:
                try:
                    d = row[date_idx].strip()
                    if re.match(r"\d{4}-\d{2}-\d{2}", d):
                        dates_to_replace.add(d)
                except Exception:
                    pass
        date_col = col_names[date_idx]
        for d in dates_to_replace:
            try:
                con.execute(f"DELETE FROM {table} WHERE \"{date_col}\" = ?", [d])
            except Exception:
                pass

    inserted = 0
    for row in rows:
        if len(row) < len(headers):
            row = row + [""] * (len(headers) - len(row))
        elif len(row) > len(headers):
            row = row[:len(headers)]
        vals = [v if v else "" for v in row]
        if "report_date" not in col_names and date_idx >= 0 and date_idx < len(vals):
            vals.append(vals[date_idx])
        elif "report_date" not in col_names and report_date:
            vals.append(str(report_date))
        all_cols = col_names + (["report_date"] if "report_date" not in col_names and len(vals) > len(col_names) else [])
        if len(all_cols) != len(vals):
            all_cols = col_names
            vals = row[:len(col_names)]
        try:
            ph = ", ".join(["?"] * len(vals))
            con.execute(f"INSERT INTO {table} ({', '.join(all_cols)}) VALUES ({ph})", vals)
            inserted += 1
        except Exception:
            pass
    return inserted


def parse_tsv_and_insert(con, table: str, raw: str, report_date: date | None) -> int:
    """Parse TSV content and insert into table. Returns rows inserted."""
    reader = csv.reader(io.StringIO(raw), delimiter="\t")
    rows = list(reader)
    if not rows:
        return 0
    headers = rows[0]
    data_rows = rows[1:]
    create_table_from_headers(con, table, headers)
    return upsert_rows(con, table, headers, data_rows, report_date)


def process_segment(con, url: str, table: str, report_date: date | None) -> int:
    """Download segment zip, extract TSV, parse and insert. Returns rows inserted."""
    zr = requests.get(url, timeout=60)
    zr.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(zr.content))
    total = 0
    for name in z.namelist():
        if name.endswith(".txt") or name.endswith(".tsv") or "." not in name:
            raw = z.read(name).decode("utf-8", errors="replace")
            n = parse_tsv_and_insert(con, table, raw, report_date)
            total += n
    return total


def ingest_report(con, report_id: str, report_name: str, table: str, report_date: date | None) -> int:
    """Ingest one report: get instances, segments, download and insert."""
    r = req("GET", f"/v1/analyticsReports/{report_id}/instances", params={"limit": 100})
    r.raise_for_status()
    instances = r.json().get("data", [])
    if not instances:
        return 0
    total = 0
    for inst in instances:
        inst_id = inst["id"]
        seg_r = req(
            "GET",
            f"/v1/analyticsReportInstances/{inst_id}/segments",
            params={"limit": 100, "fields[analyticsReportSegments]": "url,checksum,sizeInBytes"},
        )
        seg_r.raise_for_status()
        segs = seg_r.json().get("data", [])
        for seg in segs:
            url = (seg.get("attributes") or {}).get("url")
            if url:
                n = process_segment(con, url, table, report_date)
                total += n
        time.sleep(0.5)
    return total


def main() -> int:
    con = duckdb.connect(DUCKDB_PATH)
    try:
        app_id = get_app_id()
        rr_id = ensure_ongoing_request(app_id)

        r = req(
            "GET",
            f"/v1/analyticsReportRequests/{rr_id}/reports",
            params={"limit": 200, "fields[analyticsReports]": "name,category"},
        )
        r.raise_for_status()
        reports = r.json().get("data", [])

        total_all = 0
        for name_substr, table, _ in REPORTS_TO_INGEST:
            cand = [rep for rep in reports if name_substr in ((rep.get("attributes") or {}).get("name") or "")]
            if not cand:
                continue
            rep_id = cand[0]["id"]
            rep_name = (cand[0].get("attributes") or {}).get("name", "")
            n = ingest_report(con, rep_id, rep_name, table, None)
            total_all += n
            if n > 0:
                print(f"  {rep_name}: {n} rows -> {table}", flush=True)
            time.sleep(1)

        print(f"App Analytics ingest done: {total_all} total rows", flush=True)
        return 0
    except Exception as e:
        print(f"FATAL: {e}", flush=True)
        traceback.print_exc()
        return 1
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
