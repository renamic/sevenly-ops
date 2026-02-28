import duckdb
con = duckdb.connect("/data/analytics/duckdb/sevenly.duckdb", read_only=True)
cols = con.execute("SELECT column_name FROM information_schema.columns WHERE table_name='profiles' ORDER BY ordinal_position").df()
print(f"profiles columns ({len(cols)}):")
for c in cols['column_name']:
    print(f"  {c}")
print()
print(f"Row count: {con.execute('SELECT COUNT(*) FROM profiles').fetchone()[0]}")
