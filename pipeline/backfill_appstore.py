#!/usr/bin/env python3
"""One-time backfill: pull all available App Store history into DuckDB."""
import sys, os, time, gzip, io, csv, duckdb, jwt, requests
from datetime import date, timedelta

DUCKDB_PATH = os.environ.get("A7_DUCKDB_PATH", "/data/analytics/duckdb/sevenly.duckdb")
KEY_ID = os.environ["ASC_KEY_ID"]
ISSUER_ID = os.environ["ASC_ISSUER_ID"]
VENDOR_NUMBER = os.environ["ASC_VENDOR_NUMBER"]
PRIVATE_KEY_PATH = os.environ["ASC_PRIVATE_KEY_PATH"]

with open(PRIVATE_KEY_PATH) as f:
    PRIVATE_KEY = f.read()

def token():
    now = int(time.time())
    return jwt.encode(
        {"iss": ISSUER_ID, "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
        PRIVATE_KEY, algorithm="ES256",
        headers={"alg": "ES256", "kid": KEY_ID, "typ": "JWT"}
    )

COLUMN_MAP = [
    ("Provider", "provider"), ("Provider Country", "provider_country"),
    ("SKU", "sku"), ("Developer", "developer"), ("Title", "title"),
    ("Version", "version"), ("Product Type Identifier", "product_type_id"),
    ("Units", "units"), ("Developer Proceeds", "developer_proceeds"),
    ("Begin Date", "begin_date"), ("End Date", "end_date"),
    ("Customer Currency", "customer_currency"), ("Country Code", "country_code"),
    ("Currency of Proceeds", "currency_of_proceeds"),
    ("Apple Identifier", "apple_identifier"), ("Customer Price", "customer_price"),
    ("Promo Code", "promo_code"), ("Parent Identifier", "parent_identifier"),
    ("Subscription", "subscription"), ("Period", "period"),
    ("Category", "category"), ("CMB", "cmb"), ("Device", "device"),
    ("Supported Platforms", "supported_platforms"),
    ("Proceeds Reason", "proceeds_reason"),
    ("Preserved Pricing", "preserved_pricing"),
    ("Client", "client"), ("Order Type", "order_type"),
]

FLOAT_COLS = {"units", "developer_proceeds", "customer_price"}
DB_COLS = [c[1] for c in COLUMN_MAP]
INSERT_SQL = (
    "INSERT INTO raw_appstore_sales (report_date, "
    + ", ".join(DB_COLS)
    + ") VALUES (?, "
    + ", ".join(["?"] * len(DB_COLS))
    + ")"
)

def main():
    print("=== App Store Backfill ===")
    sys.stdout.flush()

    con = duckdb.connect(DUCKDB_PATH)
    today = date.today()
    total_rows = 0
    days_with_data = 0

    for days_ago in range(1, 371):
        d = today - timedelta(days=days_ago)
        ds = d.strftime("%Y-%m-%d")

        existing = con.execute(
            "SELECT COUNT(*) FROM raw_appstore_sales WHERE report_date = ?", [ds]
        ).fetchone()[0]
        if existing > 0:
            days_with_data += 1
            continue

        resp = requests.get(
            "https://api.appstoreconnect.apple.com/v1/salesReports",
            headers={"Authorization": f"Bearer {token()}"},
            params={
                "filter[reportType]": "SALES",
                "filter[reportSubType]": "SUMMARY",
                "filter[frequency]": "DAILY",
                "filter[vendorNumber]": VENDOR_NUMBER,
                "filter[reportDate]": ds,
            },
            timeout=30,
        )

        if resp.status_code == 200:
            raw = gzip.decompress(resp.content).decode("utf-8")
            reader = csv.DictReader(io.StringIO(raw), delimiter="\t")
            rows = list(reader)

            con.execute("DELETE FROM raw_appstore_sales WHERE report_date = ?", [ds])
            for row in rows:
                vals = [ds]
                for apple_name, db_name in COLUMN_MAP:
                    v = (row.get(apple_name) or "").strip()
                    if db_name in FLOAT_COLS:
                        try:
                            v = float(v) if v else None
                        except ValueError:
                            v = None
                    vals.append(v)
                con.execute(INSERT_SQL, vals)

            total_rows += len(rows)
            days_with_data += 1
            print(f"  {ds}: {len(rows)} rows")
            sys.stdout.flush()

        elif resp.status_code == 410:
            print(f"  {ds}: 410 GONE — end of available history")
            sys.stdout.flush()
            break

        elif resp.status_code != 404:
            print(f"  {ds}: HTTP {resp.status_code}")
            sys.stdout.flush()

        # 404 = zero downloads, normal for small apps
        time.sleep(0.3)

    con.close()
    print(f"\nBackfill complete: {days_with_data} days with data, {total_rows} new rows")
    sys.stdout.flush()

if __name__ == "__main__":
    main()
