#!/usr/bin/env python3
"""Patch qdf to always apply segment filter (current_segment) and optionally exclude_me."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

old = """def qdf(sql: str, params=None) -> pd.DataFrame:
    try:
        q = sql
        if exclude_me:
            import re
            _kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\b'
            tables_to_filter = [
                'fct_weekly_usage', 'fct_user_week', 'fct_activity_events',
                'fct_journal_entries', 'fct_habit_logs', 'dim_users',
                'stg_journal_entries', 'stg_habit_logs', 'stg_friendships',
                'stg_invitation_tokens', 'stg_sent_reports', 'stg_journal_photos',
            ]
            eid = EXCLUDED_USER_ID
            for tbl in tables_to_filter:
                escaped = re.escape(tbl)
                # Match optional alias; do not treat SQL keywords as alias
                def from_repl(m):
                    alias = m.group(1) if m.lastindex and m.group(1) else tbl
                    return f"FROM (SELECT * FROM {tbl} WHERE user_id != '{eid}') {alias}"
                def join_repl(m):
                    alias = m.group(1) if m.lastindex and m.group(1) else tbl
                    return f"JOIN (SELECT * FROM {tbl} WHERE user_id != '{eid}') {alias}"
                q = re.sub(r'(?i)\bFROM\s+' + escaped + r'\s*(?:AS\s+)?(?!' + _kw + r')(\w+)?\b', from_repl, q)
                q = re.sub(r'(?i)\bJOIN\s+' + escaped + r'\s*(?:AS\s+)?(?!' + _kw + r')(\w+)?\b', join_repl, q)
        if params is None:
            return con.execute(q).df()
        return con.execute(q, params).df()
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()"""

new = """def qdf(sql: str, params=None) -> pd.DataFrame:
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
            q = re.sub(r'(?i)\bFROM\s+' + escaped + r'\s*(?:AS\s+)?(?!' + _kw + r')(\w+)?\b', from_repl, q)
            q = re.sub(r'(?i)\bJOIN\s+' + escaped + r'\s*(?:AS\s+)?(?!' + _kw + r')(\w+)?\b', join_repl, q)
        if params is None:
            return con.execute(q).df()
        return con.execute(q, params).df()
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()"""

if old not in text:
    print("qdf block not found")
    exit(1)
text = text.replace(old, new, 1)
with open(path, "w") as f:
    f.write(text)
print("qdf updated to apply segment + exclude_me")
