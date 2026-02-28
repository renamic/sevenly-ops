#!/usr/bin/env python3
"""Patch app.py: simplify time selector, add range_label, MAU/WAU, downloads/ad spend placeholders."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

# 1) Replace Mode + Window + caption block with single Time range dropdown and one caption
OLD_FILTERS = """    # Mode and window selector (Weekly vs Calendar)
    col_title, col_spacer, col_filters = st.columns([2.5, 0.5, 1.5])
    with col_title:
        render_header("Product Analytics", "Comprehensive insights into user behavior and app performance", "📊")
    with col_filters:
        time_mode = st.radio("Mode", ["Weekly", "Calendar"], index=0, horizontal=True, label_visibility="collapsed")
        if time_mode == "Weekly":
            window_weeks = st.selectbox("Window", [4, 12, 26, 52], index=1, format_func=lambda x: f"Last {x} weeks", label_visibility="collapsed")
        else:
            window_days = st.selectbox("Window", [7, 14, 28, 90], index=2, format_func=lambda x: f"Last {x} days", label_visibility="collapsed")
        compare_previous = st.checkbox("Compare to previous period", value=True, label_visibility="collapsed")
    
    st.divider()"""

NEW_FILTERS = """    # Time range: single dropdown (no Weekly/Calendar mode)
    col_title, col_spacer, col_filters = st.columns([2.5, 0.5, 1.5])
    with col_title:
        render_header("Product Analytics", "Comprehensive insights into user behavior and app performance", "📊")
    with col_filters:
        time_range_option = st.selectbox(
            "Time range",
            [
                "Last 4 weeks", "Last 12 weeks", "Last 26 weeks", "Last 52 weeks",
                "Last 7 days", "Last 28 days", "Last 90 days"
            ],
            index=1,
            key="time_range",
            help="All metrics below use this period"
        )
        compare_previous = st.checkbox("Compare to previous period", value=True, key="compare_previous")
    
    st.divider()"""

text = text.replace(OLD_FILTERS, NEW_FILTERS, 1)

# 2) Replace the time logic (if time_mode == Weekly / else) and two captions with unified logic + range_label + one caption
OLD_TIME = """    if time_mode == "Weekly":
        end_week = max_week_loaded
        start_week = end_week - timedelta(days=7 * window_weeks)
        start_week = max(start_week, min_week)
        if compare_previous:
            prev_week = end_week - timedelta(days=7)
            prev_start = start_week - timedelta(days=7)
        else:
            prev_week = end_week
            prev_start = start_week
        st.caption(f"Week of {end_week} (last loaded)" if not is_partial else f"Week of {end_week} — data through {data_through}")
    else:
        end_date = data_through if data_through else today
        start_date = end_date - timedelta(days=window_days)
        start_week = (start_date - timedelta(days=start_date.weekday()))
        end_week = (end_date - timedelta(days=end_date.weekday()))
        start_week = max(start_week, min_week)
        if end_week > max_week:
            end_week = max_week
        if compare_previous:
            prev_end = start_date - timedelta(days=1)
            prev_start_date = prev_end - timedelta(days=window_days)
            prev_start = (prev_start_date - timedelta(days=prev_start_date.weekday()))
            prev_week = (prev_end - timedelta(days=prev_end.weekday()))
        else:
            prev_week = end_week
            prev_start = start_week
        st.caption(f"Through {data_through} (partial)" if is_partial else f"Through {data_through} — last {window_days} days")"""

NEW_TIME = """    # Derive start_week, end_week, prev_*, range_label from single selection
    range_label = time_range_option  # e.g. "Last 12 weeks"
    if time_range_option == "Last 4 weeks":
        window_weeks, window_days = 4, None
    elif time_range_option == "Last 12 weeks":
        window_weeks, window_days = 12, None
    elif time_range_option == "Last 26 weeks":
        window_weeks, window_days = 26, None
    elif time_range_option == "Last 52 weeks":
        window_weeks, window_days = 52, None
    elif time_range_option == "Last 7 days":
        window_weeks, window_days = None, 7
    elif time_range_option == "Last 28 days":
        window_weeks, window_days = None, 28
    elif time_range_option == "Last 90 days":
        window_weeks, window_days = None, 90
    else:
        window_weeks, window_days = 12, None
    
    if window_days is None:
        end_week = max_week_loaded
        start_week = end_week - timedelta(days=7 * window_weeks)
        start_week = max(start_week, min_week)
        if compare_previous:
            prev_week = end_week - timedelta(days=7)
            prev_start = start_week - timedelta(days=7)
        else:
            prev_week = end_week
            prev_start = start_week
        through_caption = f"Through week of {end_week}" + (" (partial)" if is_partial else "")
    else:
        end_date = data_through if data_through else today
        start_date = end_date - timedelta(days=window_days)
        start_week = (start_date - timedelta(days=start_date.weekday()))
        end_week = (end_date - timedelta(days=end_date.weekday()))
        start_week = max(start_week, min_week)
        if end_week > max_week:
            end_week = max_week
        if compare_previous:
            prev_end = start_date - timedelta(days=1)
            prev_start_date = prev_end - timedelta(days=window_days)
            prev_start = (prev_start_date - timedelta(days=prev_start_date.weekday()))
            prev_week = (prev_end - timedelta(days=prev_end.weekday()))
        else:
            prev_week = end_week
            prev_start = start_week
        through_caption = f"Through {data_through}" + (" (partial)" if is_partial else f" — {time_range_option}")
    st.caption(through_caption)"""

text = text.replace(OLD_TIME, NEW_TIME, 1)

# 2b) Health query: aggregate over period (not single week) so metrics match range_label
OLD_HEALTH_QUERY = '''        health_data = qdf("""
        with current_week as (
          select
            count(distinct user_id) as wau,
            count(distinct case when journaled=1 then user_id end) as journalers,
            count(distinct case when habit_completions>0 then user_id end) as habit_users,
            sum(journaled) as journals,
            sum(habit_completions) as habits
          from fct_weekly_usage
          where week_start_date = ?
        ),
        prev_week as (
          select
            count(distinct user_id) as wau,
            sum(journaled) as journals,
            sum(habit_completions) as habits
          from fct_weekly_usage
          where week_start_date = ?
        ),'''
NEW_HEALTH_QUERY = '''        health_data = qdf("""
        with current_week as (
          select
            count(distinct user_id) as wau,
            count(distinct case when journaled=1 then user_id end) as journalers,
            count(distinct case when habit_completions>0 then user_id end) as habit_users,
            sum(journaled) as journals,
            sum(habit_completions) as habits
          from fct_weekly_usage
          where week_start_date >= ? and week_start_date <= ?
        ),
        prev_week as (
          select
            count(distinct user_id) as wau,
            sum(journaled) as journals,
            sum(habit_completions) as habits
          from fct_weekly_usage
          where week_start_date >= ? and week_start_date <= ?
        ),'''
text = text.replace(OLD_HEALTH_QUERY, NEW_HEALTH_QUERY, 1)
OLD_HEALTH_PARAMS = ' [end_week, prev_week])'
NEW_HEALTH_PARAMS = ' [start_week, end_week, prev_start, prev_week])'
text = text.replace(OLD_HEALTH_PARAMS, NEW_HEALTH_PARAMS, 1)

# 3) Change "Key Metrics This Week" to use range_label
text = text.replace(
    'st.subheader("Key Metrics This Week")',
    'st.subheader(f"Key metrics — {range_label}")',
    1
)

# 4) Add MAU/WAU column: add a new row after the first metric row with WAU, MAU, Downloads (placeholder), Ad spend (placeholder)
# Find the first row (col1..col4) and add a row above or after with MAU/WAU and placeholders.
# Actually "MAU/WAU column" might mean add WAU and MAU as two metrics. So add a row: [WAU (we have it), MAU (new), Downloads placeholder, Ad spend placeholder]
# Or add one more column to the first row. User said "MAU/WAU column" - so one column showing both? Like "WAU / MAU" or two metrics. I'll add a row: first row stays 4 cols (WAU, Journals, Habits, W1 Return). New row: MAU, WAU (repeat for consistency?), Downloads, Ad spend. Or: add MAU next to WAU and add Downloads and Ad spend. So row 1: WAU, MAU, Journals, Habits, W1 Return (5 cols) or keep 4 and add second row with MAU, Downloads, Ad spend, and one more. Simpler: add a small row with 4 items: MAU, WAU (for period), Downloads (placeholder), Ad spend (placeholder).
# Re-read: "add a MAU/WAU column" - likely one column that shows both numbers, e.g. "WAU 12 / MAU 45". So I'll add one metric that shows "WAU / MAU" and then add Downloads and Ad spend placeholders. So new row: [ MAU/WAU column (e.g. "WAU 2  MAU 5"), Downloads (—), Ad spend (—) ]. I need to compute MAU. So add a query for MAU (distinct users in last 28 days from fct_weekly_usage) and then add a row with three columns: MAU & WAU, Downloads placeholder, Ad spend placeholder.
# Implementation: after the "First row of metrics" (col1..col4), add a query for MAU and a new row: col_mau_wau, col_dl, col_ad with metric/placeholder.
OLD_FIRST_ROW_END = """            retention = safe_float(h['week1_retention'])
            col4.metric(
                f"{health_indicator(retention, 50, 25)} W1 Return (first active week)",
                f"{retention}%",
                help="% of newly active users who returned in their second active week"
            )
            
            # Second row of metrics - social and content highlights"""

NEW_FIRST_ROW_END = """            retention = safe_float(h['week1_retention'])
            col4.metric(
                f"{health_indicator(retention, 50, 25)} W1 Return (first active week)",
                f"{retention}%",
                help="% of newly active users who returned in their second active week"
            )
            
            # MAU/WAU + placeholders row
            mau_result = qdf(\"\"\"
                SELECT COUNT(DISTINCT user_id) AS mau
                FROM fct_weekly_usage
                WHERE week_start_date >= ? AND week_start_date <= ?
            \"\"\", [end_week - timedelta(days=28), end_week])
            mau = safe_int(mau_result['mau'].iloc[0]) if len(mau_result) > 0 else 0
            col_mau, col_dl, col_ad = st.columns(3)
            col_mau.metric("WAU / MAU", f"{wau} / {mau}", help="Weekly and monthly (28d) active users")
            col_dl.metric("Downloads", "—", help="App downloads in this period (add data source)")
            col_ad.metric("Ad spend", "—", help="Ad spend in this period (add data source)")
            
            # Second row of metrics - social and content highlights"""

text = text.replace(OLD_FIRST_ROW_END, NEW_FIRST_ROW_END, 1)

with open(path, "w") as f:
    f.write(text)
print("Patched: time selector, range_label, caption, Key metrics header, MAU/WAU + downloads/ad spend row")
