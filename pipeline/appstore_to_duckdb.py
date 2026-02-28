#!/usr/bin/env python3
"""
App Store Connect → DuckDB ingest.

Pulls daily Sales Reports (SALES/SUMMARY) via the App Store Connect API
and loads them into raw_appstore_sales in the sevenly DuckDB warehouse.

Modes:
  --backfill     Pull all available history (~365 days back)
  (default)      Pull yesterday's data (incremental daily)

Requires:
  ASC_KEY_ID, ASC_ISSUER_ID, ASC_VENDOR_NUMBER, ASC_PRIVATE_KEY_PATH
  (set in appstore.env or as environment variables)
"""
import os
import sys
import gzip
import io
import csv
import time
import json
import traceback
from datetime import datetime, date, timedelta

import jwt       # PyJWT
import requests
import duckdb

# ── Config ──────────────────────────────────────────────────────────────
DUCKDB_PATH   = os.environ.get("A7_DUCKDB_PATH", "/data/analytics/duckdb/sevenly.duckdb")
KEY_ID        = os.environ["ASC_KEY_ID"]
ISSUER_ID     = os.environ["ASC_ISSUER_ID"]
VENDOR_NUMBER = os.environ["ASC_VENDOR_NUMBER"]
PRIVATE_KEY_PATH = os.environ["ASC_PRIVATE_KEY_PATH"]

BASE_URL = "https://api.appstoreconnect.apple.com"
SALES_ENDPOINT = f"{BASE_URL}/v1/salesReports"

# How far back to attempt on backfill (Apple keeps ~365 days)
BACKFILL_DAYS = 370

# ── JWT ─────────────────────────────────────────────────────────────────
def generate_token() -> str:
    """Generate a short-lived ES256 JWT for App Store Connect API."""
    with open(PRIVATE_KEY_PATH, "r") as f:
        private_key = f.read()

    now = int(time.time())
    payload = {
        "iss": ISSUER_ID,
        "iat": now,
        "exp": now + 1200,   # 20 minutes max
        "aud": "appstoreconnect-v1",
    }
    headers = {
        "alg": "ES256",
        "kid": KEY_ID,
        "typ": "JWT",
    }
    return jwt.encode(payload, private_key, algorithm="ES256", headers=headers)


def auth_headers() -> dict:
    return {"Authorization": f"Bearer {generate_token()}"}


# ── Sales Report Download ──────────────────────────────────────────────
def fetch_sales_report(report_date: str) -> tuple[list[dict] | None, int]:
    """
    Fetch a single day's SALES SUMMARY report.
    Returns (rows, http_status).
    rows is list of dicts on success, None on error/no-data.
    """
    params = {
        "filter[reportType]":    "SALES",
        "filter[reportSubType]": "SUMMARY",
        "filter[frequency]":     "DAILY",
        "filter[vendorNumber]":  VENDOR_NUMBER,
        "filter[reportDate]":    report_date,
    }

    resp = requests.get(SALES_ENDPOINT, headers=auth_headers(), params=params)

    if resp.status_code == 200:
        # Response is gzip-compressed TSV
        try:
            raw = gzip.decompress(resp.content).decode("utf-8")
        except gzip.BadGzipFile:
            raw = resp.text

        reader = csv.DictReader(io.StringIO(raw), delimiter="\t")
        rows = list(reader)
        return rows, 200

    elif resp.status_code == 404:
        # No sales on this date (zero downloads) — normal for small apps
        return None, 404

    elif resp.status_code == 410:
        # Report expired (>365 days old) — signals end of available history
        return None, 410

    else:
        # Log but don't crash for transient errors
        print(f"  WARN: {report_date} → HTTP {resp.status_code}: {resp.text[:200]}")
        return None, resp.status_code


# ── DuckDB Table Setup ─────────────────────────────────────────────────
DDL = """
CREATE TABLE IF NOT EXISTS raw_appstore_sales (
    report_date         DATE,
    provider            VARCHAR,
    provider_country    VARCHAR,
    sku                 VARCHAR,
    developer           VARCHAR,
    title               VARCHAR,
    version             VARCHAR,
    product_type_id     VARCHAR,
    units               DOUBLE,
    developer_proceeds  DOUBLE,
    begin_date          VARCHAR,
    end_date            VARCHAR,
    customer_currency   VARCHAR,
    country_code        VARCHAR,
    currency_of_proceeds VARCHAR,
    apple_identifier    VARCHAR,
    customer_price      DOUBLE,
    promo_code          VARCHAR,
    parent_identifier   VARCHAR,
    subscription        VARCHAR,
    period              VARCHAR,
    category            VARCHAR,
    cmb                 VARCHAR,
    device              VARCHAR,
    supported_platforms VARCHAR,
    proceeds_reason     VARCHAR,
    preserved_pricing   VARCHAR,
    client              VARCHAR,
    order_type          VARCHAR,
    _ingested_at        TIMESTAMP DEFAULT current_timestamp
)
"""

# Map from Apple's TSV header names → our column names
COLUMN_MAP = {
    "Provider":              "provider",
    "Provider Country":      "provider_country",
    "SKU":                   "sku",
    "Developer":             "developer",
    "Title":                 "title",
    "Version":               "version",
    "Product Type Identifier": "product_type_id",
    "Units":                 "units",
    "Developer Proceeds":    "developer_proceeds",
    "Begin Date":            "begin_date",
    "End Date":              "end_date",
    "Customer Currency":     "customer_currency",
    "Country Code":          "country_code",
    "Currency of Proceeds":  "currency_of_proceeds",
    "Apple Identifier":      "apple_identifier",
    "Customer Price":        "customer_price",
    "Promo Code":            "promo_code",
    "Parent Identifier":     "parent_identifier",
    "Subscription":          "subscription",
    "Period":                "period",
    "Category":              "category",
    "CMB":                   "cmb",
    "Device":                "device",
    "Supported Platforms":   "supported_platforms",
    "Proceeds Reason":       "proceeds_reason",
    "Preserved Pricing":     "preserved_pricing",
    "Client":                "client",
    "Order Type":            "order_type",
}


def safe_float(val):
    try:
        return float(val) if val and val.strip() else None
    except (ValueError, TypeError):
        return None


def insert_rows(con, report_date: str, rows: list[dict]):
    """Insert parsed sales rows into DuckDB, deduplicating by report_date."""
    if not rows:
        return 0

    # Delete any existing data for this date (idempotent re-runs)
    con.execute("DELETE FROM raw_appstore_sales WHERE report_date = ?", [report_date])

    inserted = 0
    for row in rows:
        mapped = {}
        for apple_name, col_name in COLUMN_MAP.items():
            mapped[col_name] = row.get(apple_name, "").strip() if row.get(apple_name) else None

        # Convert numeric fields
        mapped["units"] = safe_float(mapped.get("units"))
        mapped["developer_proceeds"] = safe_float(mapped.get("developer_proceeds"))
        mapped["customer_price"] = safe_float(mapped.get("customer_price"))

        cols = list(mapped.keys()) + ["report_date"]
        vals = list(mapped.values()) + [report_date]
        placeholders = ", ".join(["?"] * len(cols))
        col_names = ", ".join(cols)

        con.execute(f"INSERT INTO raw_appstore_sales ({col_names}) VALUES ({placeholders})", vals)
        inserted += 1

    return inserted


# ── Main ────────────────────────────────────────────────────────────────
def main():
    backfill = "--backfill" in sys.argv

    con = duckdb.connect(DUCKDB_PATH)
    con.execute(DDL)

    if backfill:
        print("=== BACKFILL MODE: pulling up to 365 days of history ===")
        today = date.today()
        total_rows = 0
        days_ok = 0
        days_404 = 0  # days with zero downloads (normal)

        for days_ago in range(1, BACKFILL_DAYS + 1):
            d = today - timedelta(days=days_ago)
            ds = d.strftime("%Y-%m-%d")

            # Skip if we already have data for this date
            existing = con.execute(
                "SELECT COUNT(*) FROM raw_appstore_sales WHERE report_date = ?", [ds]
            ).fetchone()[0]
            if existing > 0:
                days_ok += 1
                continue

            rows, status = fetch_sales_report(ds)

            if status == 410:
                # Report expired — we've reached the end of available history
                print(f"  {ds}: 410 GONE — reached end of available history")
                break

            if rows:
                n = insert_rows(con, ds, rows)
                total_rows += n
                days_ok += 1
                print(f"  {ds}: {n} rows")
            else:
                days_404 += 1
                # 404 = zero downloads that day, totally normal for a small app

            # Rate limit: be nice to Apple
            time.sleep(0.3)

        print(f"Backfill complete: {days_ok} days with data, {days_404} days with zero downloads, {total_rows} total rows")
    else:
        # Incremental: pull yesterday (and day before, in case yesterday wasn't ready)
        today = date.today()
        total_rows = 0
        for days_ago in [2, 1]:
            d = today - timedelta(days=days_ago)
            ds = d.strftime("%Y-%m-%d")

            # For day-before-yesterday: skip if already loaded
            if days_ago == 2:
                existing = con.execute(
                    "SELECT COUNT(*) FROM raw_appstore_sales WHERE report_date = ?", [ds]
                ).fetchone()[0]
                if existing > 0:
                    continue

            rows, status = fetch_sales_report(ds)
            if rows:
                n = insert_rows(con, ds, rows)
                total_rows += n
                print(f"  {ds}: {n} rows")
            else:
                print(f"  {ds}: no data (HTTP {status})")

        print(f"Daily pull complete: {total_rows} rows")

    con.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"FATAL: {e}")
        traceback.print_exc()
        sys.exit(1)
