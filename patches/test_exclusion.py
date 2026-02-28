#!/usr/bin/env python3
import re
import duckdb

EXCLUDED_USER_ID = '56f1e05b-2401-4ea5-9bc0-07bcc8b571a6'
con = duckdb.connect('/data/analytics/duckdb/sevenly.duckdb', read_only=True)

sql = "select count(distinct user_id) as wau from fct_weekly_usage where week_start_date = '2026-02-09'"

tables_to_filter = ['fct_weekly_usage', 'fct_user_week', 'dim_users']
q = sql
for tbl in tables_to_filter:
    subq = f"(SELECT * FROM {tbl} WHERE user_id != '{EXCLUDED_USER_ID}') {tbl}"
    escaped = re.escape(tbl)
    q = re.sub(r'(?i)\bFROM\s+' + escaped + r'\b', 'FROM ' + subq, q)
    q = re.sub(r'(?i)\bJOIN\s+' + escaped + r'\b', 'JOIN ' + subq, q)

print("Original:", sql)
print("Rewritten:", q)
print()
print("Without exclusion:", con.execute(sql).fetchone())
print("With exclusion:", con.execute(q).fetchone())
