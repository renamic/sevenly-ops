#!/usr/bin/env python3
"""Fix qdf: use _kw and fix _kw definition."""
import sys
path = '/data/apps/sevenly_analytics/app.py' if len(sys.argv) < 2 else sys.argv[1]
lines = open(path).readlines()

# Find the qdf function start and end
start = None
end = None
for i, line in enumerate(lines):
    if line.strip() == 'def qdf(sql: str, params=None) -> pd.DataFrame:':
        start = i
    elif start is not None and line.strip().startswith('def ') and i > start + 1:
        end = i
        break

if start is None:
    print("Could not find qdf function")
    exit(1)

print(f"Found qdf at lines {start+1}-{end}")

# New qdf function
new_qdf = '''def qdf(sql: str, params=None) -> pd.DataFrame:
    try:
        q = sql
        if exclude_me:
            import re
            tables_to_filter = [
                'fct_weekly_usage', 'fct_user_week', 'fct_activity_events',
                'fct_journal_entries', 'fct_habit_logs', 'dim_users',
                'stg_journal_entries', 'stg_habit_logs', 'stg_friendships',
                'stg_invitation_tokens', 'stg_sent_reports', 'stg_journal_photos',
            ]
            eid = EXCLUDED_USER_ID
            for tbl in tables_to_filter:
                subq = f"(SELECT * FROM {tbl} WHERE user_id != '{eid}') {tbl}"
                escaped = re.escape(tbl)
                q = re.sub(r'(?i)\\bFROM\\s+' + escaped + r'\\b', 'FROM ' + subq, q)
                q = re.sub(r'(?i)\\bJOIN\\s+' + escaped + r'\\b', 'JOIN ' + subq, q)
        if params is None:
            return con.execute(q).df()
        return con.execute(q, params).df()
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()

'''

lines[start:end] = [new_qdf]
open('/data/apps/sevenly_analytics/app.py', 'w').writelines(lines)
print("Replaced qdf function successfully")
