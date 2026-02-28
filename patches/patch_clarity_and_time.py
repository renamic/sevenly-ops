#!/usr/bin/env python3
"""
1) Clean up time selector: remove Last 28 days, Last 90 days.
2) Add all 6 clarity improvements to Key metrics.
"""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

# ---- 1) Time range options: remove redundant 28 days and 90 days ----
old_opts = '''        time_range_option = st.selectbox(
            "Time range",
            [
                "Last 4 weeks", "Last 12 weeks", "Last 26 weeks", "Last 52 weeks",
                "Last 7 days", "Last 28 days", "Last 90 days"
            ],
            index=0,'''

new_opts = '''        time_range_option = st.selectbox(
            "Time range",
            [
                "Last 7 days",
                "Last 4 weeks", "Last 12 weeks", "Last 26 weeks", "Last 52 weeks",
            ],
            index=1,'''

if old_opts in text:
    text = text.replace(old_opts, new_opts, 1)
    print("[1] Time range options: removed Last 28 days, Last 90 days; default index=1 (Last 4 weeks)")
else:
    print("[1] Time opts not found, skip")

# ---- 2) Fix week-based previous period: non-overlapping block (same length) before current ----
old_prev_week_logic = """        if compare_previous:
            prev_week = end_week - timedelta(days=7)
            prev_start = start_week - timedelta(days=7)
        else:
            prev_week = end_week
            prev_start = start_week
        through_caption = f"Through week of {end_week}" """

new_prev_week_logic = """        if compare_previous:
            prev_week = start_week - timedelta(days=7)
            prev_start = start_week - timedelta(days=7 * window_weeks)
        else:
            prev_week = end_week
            prev_start = start_week
        through_caption = f"Through week of {end_week}" """

if old_prev_week_logic in text:
    text = text.replace(old_prev_week_logic, new_prev_week_logic, 1)
    print("[2] Fixed week-based prev_week/prev_start to non-overlapping block")
else:
    print("[2] prev_week logic not found")

# ---- 2b) Remove elif branches for Last 28 days and Last 90 days (if still present) ----
old_28_90 = """    elif time_range_option == "Last 28 days":
        window_weeks, window_days = None, 28
    elif time_range_option == "Last 90 days":
        window_weeks, window_days = None, 90
    else:"""

new_else = """    else:"""

if "elif time_range_option == \"Last 28 days\":" in text and "elif time_range_option == \"Last 90 days\":" in text:
    text = text.replace(
        """    elif time_range_option == "Last 28 days":
        window_weeks, window_days = None, 28
    elif time_range_option == "Last 90 days":
        window_weeks, window_days = None, 90
    else:""",
        "    else:",
        1
    )
    print("[2] Removed 28d and 90d branches")
else:
    print("[2] 28/90 branches not found, skip")

# ---- 3) Add period_comparison_label after the window_weeks/window_days else ----
old_else = """    else:
        window_weeks, window_days = 12, None
    
    if window_days is None:"""

new_else_block = """    else:
        window_weeks, window_days = 12, None

    period_comparison_label = f"previous {window_days} days" if window_days else f"previous {window_weeks} weeks"

    if window_days is None:"""

if old_else in text:
    text = text.replace(old_else, new_else_block, 1)
    print("[3] Added period_comparison_label")
else:
    print("[3] period_comparison_label anchor not found")

# ---- 4) Key metrics block: header, caption, date range, row labels, help text ----
old_header = '''            st.subheader(f"Key metrics — {range_label}")
            
            # First row of metrics
            col1, col2, col3, col4 = st.columns(4)
            
            wau = safe_int(h['wau_current'])
            wau_prev = safe_int(h['wau_previous'])
            wau_delta = wow_delta(wau, wau_prev)
            col1.metric(
                f"{health_indicator(wau, 5, 2)} Weekly Active Users",
                wau,
                delta=wau_delta,
                help="Users who journaled or completed a habit this week"
            )
            
            journals = safe_int(h['journals_current'])
            journals_prev = safe_int(h['journals_previous'])
            col2.metric(
                f"{health_indicator(journals, 10, 3)} Journal Entries",
                journals,
                delta=wow_delta(journals, journals_prev)
            )
            
            habits = safe_int(h['habits_current'])
            habits_prev = safe_int(h['habits_previous'])
            col3.metric(
                f"{health_indicator(habits, 50, 10)} Habit Completions",
                habits,
                delta=wow_delta(habits, habits_prev)
            )
            
            retention = safe_float(h['week1_retention'])
            col4.metric(
                f"{health_indicator(retention, 50, 25)} W1 Return (first active week)",
                f"{retention}%",
                help="% of newly active users who returned in their second active week"
            )
            
            # MAU (own box) + WAU/MAU % + placeholders row
            mau_result = qdf("""
                SELECT COUNT(DISTINCT user_id) AS mau
                FROM fct_weekly_usage
                WHERE week_start_date >= ? AND week_start_date <= ?
            """, [end_week - timedelta(days=28), end_week])
            mau = safe_int(mau_result['mau'].iloc[0]) if len(mau_result) > 0 else 0
            wau_mau_pct = round(100.0 * wau / mau, 1) if mau > 0 else None
            col_mau, col_wau_mau, col_dl, col_ad = st.columns(4)
            col_mau.metric("MAU (28d)", mau, help="Monthly active users: distinct users in last 28 days")
            col_wau_mau.metric("WAU / MAU", f"{wau_mau_pct}%" if wau_mau_pct is not None else "—", help="% of monthly actives who were active in the selected period")
            col_dl.metric("Downloads", "—", help="App downloads in this period (add data source)")
            col_ad.metric("Ad spend", "—", help="Ad spend in this period (add data source)")
            
            # Second row of metrics - social and content highlights
            col5, col6, col7, col8 = st.columns(4)
            
            if sm is not None:
                invite_links = safe_int(sm['invite_links_current'])
                invite_links_prev = safe_int(sm['invite_links_previous'])
                col5.metric(
                    "🤝 Add Friends Links",
                    invite_links,
                    delta=wow_delta(invite_links, invite_links_prev),
                    help="Invitation links generated in period"
                )
            else:
                col5.metric("🤝 Add Friends Links", "N/A")
            
            if cm is not None:
                photos = safe_int(cm['photos_current'])
                photos_prev = safe_int(cm['photos_previous'])
                col6.metric(
                    "📸 Photos Uploaded",
                    photos,
                    delta=wow_delta(photos, photos_prev),
                    help="Journal photos added in period"
                )
                
                gratitude = safe_int(cm['gratitude_count'])
                col7.metric(
                    "🙏 Gratitude Entries",
                    gratitude,
                    help="Journals with gratitude filled"
                )
            else:
                col6.metric("📸 Photos Uploaded", "N/A")
                col7.metric("🙏 Gratitude Entries", "N/A")
            
            if sm is not None:
                active_friendships = safe_int(sm['active_friendships'])
                col8.metric(
                    "👥 Active Friendships",
                    active_friendships,
                    help="Total accepted friendships"
                )
            else:
                col8.metric("👥 Active Friendships", "N/A")'''

# Build help strings that reference period_comparison_label and prev values
new_header = '''            # Header reflects compare checkbox; one-line context and optional date ranges
            if compare_previous:
                st.subheader(f"Key metrics — {range_label} (compared to {period_comparison_label})")
                st.caption(f"Deltas (↑/↓) = change vs the {period_comparison_label}.")
                try:
                    st.caption(f"**Current:** {start_week.strftime('%b %d')} – {end_week.strftime('%b %d')}  •  **Previous:** {prev_start.strftime('%b %d')} – {prev_week.strftime('%b %d')}")
                except Exception:
                    pass
            else:
                st.subheader(f"Key metrics — {range_label} (no comparison)")
                st.caption("Turn on **Compare to previous period** to see period-over-period deltas.")

            # Row 1: Period comparison
            st.caption("**Period comparison** — deltas vs previous period")
            col1, col2, col3, col4 = st.columns(4)

            wau = safe_int(h['wau_current'])
            wau_prev = safe_int(h['wau_previous'])
            wau_delta = wow_delta(wau, wau_prev)
            _wau_help = f"{wau} in this period ({wau_prev} in the {period_comparison_label})." if compare_previous else "Users who journaled or completed a habit in this period."
            col1.metric(
                f"{health_indicator(wau, 5, 2)} Weekly Active Users",
                wau,
                delta=wau_delta if compare_previous else None,
                help=_wau_help
            )

            journals = safe_int(h['journals_current'])
            journals_prev = safe_int(h['journals_previous'])
            _journals_help = f"{journals} in this period ({journals_prev} in the {period_comparison_label})." if compare_previous else "Total journal entries in this period."
            col2.metric(
                f"{health_indicator(journals, 10, 3)} Journal Entries",
                journals,
                delta=wow_delta(journals, journals_prev) if compare_previous else None,
                help=_journals_help
            )

            habits = safe_int(h['habits_current'])
            habits_prev = safe_int(h['habits_previous'])
            _habits_help = f"{habits} in this period ({habits_prev} in the {period_comparison_label})." if compare_previous else "Total habit completions in this period."
            col3.metric(
                f"{health_indicator(habits, 50, 10)} Habit Completions",
                habits,
                delta=wow_delta(habits, habits_prev) if compare_previous else None,
                help=_habits_help
            )

            retention = safe_float(h['week1_retention'])
            col4.metric(
                f"{health_indicator(retention, 50, 25)} W1 Return (first active week)",
                f"{retention}%",
                help="% of newly active users who returned the next week. Cohort rate — no period delta."
            )

            # Row 2: Scale & placeholders
            st.caption("**Scale & placeholders**")
            mau_result = qdf(
                "SELECT COUNT(DISTINCT user_id) AS mau FROM fct_weekly_usage "
                "WHERE week_start_date >= ? AND week_start_date <= ?",
                [end_week - timedelta(days=28), end_week])
            mau = safe_int(mau_result['mau'].iloc[0]) if len(mau_result) > 0 else 0
            wau_mau_pct = round(100.0 * wau / mau, 1) if mau > 0 else None
            col_mau, col_wau_mau, col_dl, col_ad = st.columns(4)
            col_mau.metric("MAU (28d)", mau, help="Rolling 28 days — no period comparison.")
            col_wau_mau.metric("WAU / MAU", f"{wau_mau_pct}%" if wau_mau_pct is not None else "—", help="Stickiness: share of MAU active in this period — no prior-period delta.")
            col_dl.metric("Downloads", "—", help="Placeholder — add data source.")
            col_ad.metric("Ad spend", "—", help="Placeholder — add data source.")

            # Row 3: Social & content (this period)
            st.caption("**Social & content** (this period)")
            col5, col6, col7, col8 = st.columns(4)

            if sm is not None:
                invite_links = safe_int(sm['invite_links_current'])
                invite_links_prev = safe_int(sm['invite_links_previous'])
                _inv_help = f"{invite_links} in this period ({invite_links_prev} in the {period_comparison_label})." if compare_previous else "Invitation links generated in this period."
                col5.metric(
                    "🤝 Add Friends Links",
                    invite_links,
                    delta=wow_delta(invite_links, invite_links_prev) if compare_previous else None,
                    help=_inv_help
                )
            else:
                col5.metric("🤝 Add Friends Links", "N/A")

            if cm is not None:
                photos = safe_int(cm['photos_current'])
                photos_prev = safe_int(cm['photos_previous'])
                _photos_help = f"{photos} in this period ({photos_prev} in the {period_comparison_label})." if compare_previous else "Journal photos added in this period."
                col6.metric(
                    "📸 Photos Uploaded",
                    photos,
                    delta=wow_delta(photos, photos_prev) if compare_previous else None,
                    help=_photos_help
                )

                gratitude = safe_int(cm['gratitude_count'])
                col7.metric(
                    "🙏 Gratitude Entries",
                    gratitude,
                    help="Journals with gratitude filled in this period (no comparison)."
                )
            else:
                col6.metric("📸 Photos Uploaded", "N/A")
                col7.metric("🙏 Gratitude Entries", "N/A")

            if sm is not None:
                active_friendships = safe_int(sm['active_friendships'])
                col8.metric(
                    "👥 Active Friendships",
                    active_friendships,
                    help="As of latest data (point-in-time; no period comparison)."
                )
            else:
                col8.metric("👥 Active Friendships", "N/A")'''

if old_header in text:
    text = text.replace(old_header, new_header, 1)
    print("[4] Key metrics block: header, captions, row labels, help text applied")
else:
    print("[4] Key metrics block NOT FOUND (check exact match)")
    # Try without the trailing part to see what we have
    if "st.subheader(f\"Key metrics — {range_label}\")" in text:
        print("    Found subheader line; block may have drifted.")

with open(path, "w") as f:
    f.write(text)
print("Done.")
