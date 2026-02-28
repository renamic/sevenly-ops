#!/usr/bin/env python3
"""
Implement segment filter:
1. Move segment UI + create current_segment view to right after compare_previous (before meta).
2. Update qdf to wrap user tables with segment filter (and combine with exclude_me).
3. Remove "Metrics currently show all users" caption.
"""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

# ---- 1) Remove the "Metrics currently show all users" caption ----
text = text.replace(
    '    st.caption("Metrics currently show all users; segment filter is not yet applied.")\n    st.divider()',
    '    st.divider()',
    1
)

# ---- 2) Move segment block to after compare_previous and add CREATE VIEW ----
# Remove segment block from current position (keep one st.divider before TABS)
old_segment_block = '''    # Segment filter (applies to all tabs)
    segment_filter = st.selectbox(
        "Segment",
        ["All users", "New users (< 4 weeks)", "Established users (4+ weeks)", "7LY-connected"],
        index=0,
        key="segment_filter",
        help="Filter all metrics by user segment"
    )
    if segment_filter == "All users":
        segment_sql = "select user_id from dim_users"
    elif segment_filter == "New users (< 4 weeks)":
        segment_sql = "select user_id from dim_users where datediff('day', created_at, current_date) < 28"
    elif segment_filter == "Established users (4+ weeks)":
        segment_sql = "select user_id from dim_users where datediff('day', created_at, current_date) >= 28"
    else:
        segment_sql = """
        select distinct user_id from (
          select user_id from stg_friendships
          union
          select friend_id as user_id from stg_friendships
        ) f
        """
    st.caption(f"Showing: **{segment_filter}**")
    st.divider()

    # ==================== TABS'''

new_after_tabs = """    # ==================== TABS"""

if old_segment_block in text:
    text = text.replace(old_segment_block, new_after_tabs, 1)
    print("[1] Removed segment block from old position")
else:
    print("[1] Old segment block not found")

# Insert segment block + create view right after compare_previous, before st.divider and Load analytics_meta
insert_after = """        compare_previous = st.checkbox("Compare to previous period", value=True, key="compare_previous")
    
    st.divider()
    
    # Load analytics_meta"""

insert_block = """        compare_previous = st.checkbox("Compare to previous period", value=True, key="compare_previous")
    
    # Segment filter (applies to all tabs)
    segment_filter = st.selectbox(
        "Segment",
        ["All users", "New users (< 4 weeks)", "Established users (4+ weeks)", "7LY-connected"],
        index=0,
        key="segment_filter",
        help="Filter all metrics by user segment"
    )
    if segment_filter == "All users":
        segment_sql = "select user_id from dim_users"
    elif segment_filter == "New users (< 4 weeks)":
        segment_sql = "select user_id from dim_users where datediff('day', created_at, current_date) < 28"
    elif segment_filter == "Established users (4+ weeks)":
        segment_sql = "select user_id from dim_users where datediff('day', created_at, current_date) >= 28"
    else:
        segment_sql = "select distinct user_id from ( select user_id from stg_friendships union select friend_id as user_id from stg_friendships ) f"
    try:
        con.execute("CREATE OR REPLACE TEMP VIEW current_segment AS " + segment_sql)
    except Exception as e:
        st.warning(f"Segment view failed: {e}")
    st.caption(f"Showing: **{segment_filter}**")
    st.divider()
    
    # Load analytics_meta"""

if insert_after in text and insert_block not in text:
    text = text.replace(insert_after, insert_block, 1)
    print("[2] Inserted segment block + CREATE VIEW before meta")
else:
    print("[2] Insert block skip (already present or pattern not found)")

# ---- 3) Update qdf to apply segment filter ----
old_qdf = """def qdf(sql: str, params=None) -> pd.DataFrame:
    try:
        q = sql
        if exclude_me:
            import re
            _kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\\b'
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
                q = re.sub(r'(?i)\\bFROM\\s+' + escaped + r'\\s*(?:AS\\s+)?(?!' + _kw + r')(\\w+)?\\b', from_repl, q)
                q = re.sub(r'(?i)\\bJOIN\\s+' + escaped + r'\\s*(?:AS\\s+)?(?!' + _kw + r')(\\w+)?\\b', join_repl, q)
        if params is None:
            return con.execute(q).df()
        return con.execute(q, params).df()
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()"""

new_qdf = """def qdf(sql: str, params=None) -> pd.DataFrame:
    try:
        q = sql
        import re
        _kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\\b'
        tables_to_filter = [
            'fct_weekly_usage', 'fct_user_week', 'fct_activity_events',
            'fct_journal_entries', 'fct_habit_logs', 'dim_users',
            'stg_journal_entries', 'stg_habit_logs', 'stg_friendships',
            'stg_invitation_tokens', 'stg_sent_reports', 'stg_journal_photos',
        ]
        # Build predicate: segment + optional exclude_me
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
        return pd.DataFrame()"""

# Use raw strings and exact match - the backslashes in the regex might differ
old_qdf_alt = '''def qdf(sql: str, params=None) -> pd.DataFrame:
    try:
        q = sql
        if exclude_me:
            import re
            _kw = r'(?:WHERE|AND|ON|JOIN|GROUP|ORDER|LIMIT|HAVING|LEFT|RIGHT|INNER|OUTER|CROSS)\\b'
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
                q = re.sub(r'(?i)\\bFROM\\s+' + escaped + r'\\s*(?:AS\\s+)?(?!' + _kw + r')(\\w+)?\\b', from_repl, q)
                q = re.sub(r'(?i)\\bJOIN\\s+' + escaped + r'\\s*(?:AS\\s+)?(?!' + _kw + r')(\\w+)?\\b', join_repl, q)
        if params is None:
            return con.execute(q).df()
        return con.execute(q, params).df()
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()'''

# In the file we have \b not \\b - single backslash in source
old_qdf_src = """def qdf(sql: str, params=None) -> pd.DataFrame:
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

new_qdf_src = """def qdf(sql: str, params=None) -> pd.DataFrame:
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

if old_qdf_src in text:
    text = text.replace(old_qdf_src, new_qdf_src, 1)
    print("[3] Updated qdf to apply segment + exclude_me")
else:
    print("[3] qdf block not found (check backslash/whitespace)")

with open(path, "w") as f:
    f.write(text)
print("Done.")
