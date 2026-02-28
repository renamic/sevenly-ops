#!/usr/bin/env python3
"""Apply filter UX replacement to app.py. Run on server: python3 filter_ux_patch.py /data/apps/sevenly_analytics/app.py"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "/data/apps/sevenly_analytics/app.py"

with open(path) as f:
    content = f.read()

old = '''    # Time period selector in main content area (top right)
    col_title, col_spacer, col_time = st.columns([2.5, 0.5, 1])
    with col_title:
        render_header("Product Analytics", "Comprehensive insights into user behavior and app performance", "📊")
    with col_time:
        time_period_options = {
            "Default": 0,
            "Last 7 Days": 7,
            "Last 30 Days": 30,
            "Last 90 Days": 90
        }
        selected_label = st.selectbox(
            "Time Period",
            options=list(time_period_options.keys()),
            index=0,
            help="Default uses natural date ranges for each tab",
            label_visibility="collapsed"
        )
        time_period = time_period_options[selected_label]
    
    st.divider()
    
    # Calculate date ranges based on selection
    if time_period == 0:
        # Default mode - let each tab use its natural logic
        # Set reasonable defaults for Product Health tab
        today = date.today()
        default_start = today - timedelta(days=7 * 12)  # 12 weeks
        
        date_minmax = qdf("""
        select min(week_start_date) as min_week, max(week_start_date) as max_week
        from fct_weekly_usage
        """)
        
        if len(date_minmax) == 0 or pd.isna(date_minmax["min_week"][0]):
            st.warning("No data available yet.")
            st.stop()
        
        min_week = date_minmax["min_week"][0]
        max_week = date_minmax["max_week"][0]
        min_week = min_week.date() if hasattr(min_week, 'date') else min_week
        max_week = max_week.date() if hasattr(max_week, 'date') else max_week
        
        start_week = max(default_start, min_week)
        end_week = max_week
        prev_week = end_week - timedelta(days=7)
        prev_start = prev_week - timedelta(days=7)
    else:
        # Override mode - use selected time period
        today = date.today()
        end_week = today
        start_week = today - timedelta(days=time_period)
        prev_week = start_week - timedelta(days=1)
        prev_start = prev_week - timedelta(days=time_period - 1)
'''

new = """    # Mode and window selector (Weekly vs Calendar)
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
    
    st.divider()
    
    # Load analytics_meta for time bounds
    meta = qdf("SELECT pipeline_run_ts, data_through_date, max_week_start_loaded, is_partial_current_calendar_week FROM analytics_meta LIMIT 1")
    if len(meta) == 0:
        date_minmax = qdf("SELECT MIN(week_start_date) AS min_week, MAX(week_start_date) AS max_week FROM fct_weekly_usage")
        if len(date_minmax) == 0 or pd.isna(date_minmax["min_week"][0]):
            st.warning("No data available yet.")
            st.stop()
        max_week_loaded = date_minmax["max_week"][0]
        data_through = date_minmax["max_week"][0]
        is_partial = False
    else:
        max_week_loaded = meta["max_week_start_loaded"].iloc[0]
        data_through = meta["data_through_date"].iloc[0]
        is_partial = meta["is_partial_current_calendar_week"].iloc[0] if "is_partial_current_calendar_week" in meta.columns else False
        if hasattr(max_week_loaded, "date"):
            max_week_loaded = max_week_loaded.date()
        if hasattr(data_through, "date"):
            data_through = data_through.date()
    
    date_minmax_fallback = qdf("SELECT MIN(week_start_date) AS min_week, MAX(week_start_date) AS max_week FROM fct_weekly_usage")
    if len(date_minmax_fallback) == 0 or pd.isna(date_minmax_fallback["min_week"][0]):
        st.warning("No data available yet.")
        st.stop()
    min_week = date_minmax_fallback["min_week"][0]
    max_week = date_minmax_fallback["max_week"][0]
    min_week = min_week.date() if hasattr(min_week, "date") else min_week
    max_week = max_week.date() if hasattr(max_week, "date") else max_week
    if max_week_loaded is None or pd.isna(max_week_loaded):
        max_week_loaded = max_week
    
    today = date.today()
    
    if time_mode == "Weekly":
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
        st.caption(f"Through {data_through} (partial)" if is_partial else f"Through {data_through} — last {window_days} days")
"""

if old not in content:
    print("OLD BLOCK NOT FOUND")
    sys.exit(1)
content = content.replace(old, new, 1)
with open(path, "w") as f:
    f.write(content)
print("Replaced filter UX")
sys.exit(0)
