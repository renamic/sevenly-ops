#!/usr/bin/env python3
"""Replace qdf function by line range to avoid escape issues."""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    lines = f.readlines()

# Find def qdf and the end of the function (next "def " at same indent)
start = None
for i, line in enumerate(lines):
    if line.strip().startswith("def qdf(sql:"):
        start = i
        break
if start is None:
    print("def qdf not found")
    exit(1)
# Find end: next line that is "def " at column 0 or same indent
end = None
for i in range(start + 1, len(lines)):
    if lines[i].startswith("def ") and not lines[i].strip().startswith("def from_repl") and not lines[i].strip().startswith("def join_repl"):
        end = i
        break
    # Also end at next top-level def (no indent)
    if lines[i].strip() and not lines[i].startswith(" ") and lines[i].strip().startswith("def "):
        end = i
        break
if end is None:
    # Fallback: find "return pd.DataFrame()" and then the closing except + "def safe_int"
    for i in range(start + 1, len(lines)):
        if "return pd.DataFrame()" in lines[i] and "def safe_int" in "".join(lines[i:i+5]):
            # Find the line with "def safe_int"
            for j in range(i+1, min(i+10, len(lines))):
                if "def safe_int" in lines[j]:
                    end = j
                    break
            break
    for i in range(start + 1, len(lines)):
        if "def safe_int" in lines[i]:
            end = i
            break
if end is None:
    print("End of qdf not found")
    exit(1)

new_func = """def qdf(sql: str, params=None) -> pd.DataFrame:
    try:
        q = sql
        import re
        _kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\b'
        tables_to_filter = [
            'fct_weekly_usage', 'fct_user_week', 'fct_activity_events',
            'fct_journal_entries', 'fct_habit_logs', 'dim_users',
            'stg_journal_entries', 'stg_habit_logs', 'stg_friendships',
            'stg_invitation_tokens', 'stg_sent_reports', 'stg_journal_photos',
        ]
        pred_parts = ["user_id IN (SELECT user_id FROM current_segment)"]
        if exclude_me:
            pred_parts.append(f"user_id != '{EXCLUDED_USER_ID}'")
        where_clause = " AND ".join(pred_parts)
        for tbl in tables_to_filter:
            escaped = re.escape(tbl)
            def from_repl(m):
                alias = m.group(1) if m.lastindex and m.group(1) else tbl
                return f"FROM (SELECT * FROM {tbl} WHERE {where_clause}) {alias}"
            def join_repl(m):
                alias = m.group(1) if m.lastindex and m.group(1) else tbl
                return f"JOIN (SELECT * FROM {tbl} WHERE {where_clause}) {alias}"
            q = re.sub(r'(?i)\\bFROM\\s+' + escaped + r'\\s*(?:AS\\s+)?(?!' + _kw + r')(\\w+)?\\b', from_repl, q)
            q = re.sub(r'(?i)\\bJOIN\\s+' + escaped + r'\\s*(?:AS\\s+)?(?!' + _kw + r')(\\w+)?\\b', join_repl, q)
        if params is None:
            return con.execute(q).df()
        return con.execute(q, params).df()
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()
"""

out = lines[:start] + [new_func + "\n"] + lines[end:]
with open(path, "w") as f:
    f.writelines(out)
print(f"Replaced lines {start+1}-{end} with new qdf")
print("Done")
