#!/usr/bin/env python3
"""
Phase 2 UI refactor: collapse 6 tabs to 4 and add segment filter.
Run on a7: python3 phase2_refactor_app.py < /data/apps/sevenly_analytics/app.py > /data/apps/sevenly_analytics/app_new.py
Then: mv /data/apps/sevenly_analytics/app_new.py /data/apps/sevenly_analytics/app.py
Or run with --inplace to edit file in place (pass path as second arg).
"""
import re
import sys

def main():
    path = None
    inplace = False
    if "--inplace" in sys.argv:
        inplace = True
        sys.argv = [a for a in sys.argv if a != "--inplace"]
    if len(sys.argv) > 1:
        path = sys.argv[1]

    if path and inplace:
        with open(path, "r") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    # 1) Replace 6-tab declaration with segment filter + 4 tabs
    old_tabs = r'''    # ==================== TABS ====================
    tab_health, tab_growth, tab_engagement, tab_features, tab_retention, tab_segments = st\.tabs\(\[
        "🏥 Product Health", "📈 Growth", "💪 Engagement", "🎯 Features", "🔁 Retention", "👥 Segments"
    \]\)'''

    new_tabs = '''    # Segment filter (applies to all tabs)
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

    # ==================== TABS (4 tabs) ====================
    tab_overview, tab_retention, tab_growth, tab_product = st.tabs([
        "📊 Overview", "🔁 Retention", "📈 Growth", "🎯 Product & Loops"
    ])
    # Map old tab names so Engagement, Features, Segments all render into Product & Loops
    tab_engagement = tab_features = tab_segments = tab_product'''

    text = re.sub(old_tabs, new_tabs, text, count=1)

    # 2) Rename tab_health -> tab_overview and header to Overview
    text = text.replace("with tab_health:", "with tab_overview:", 1)
    text = text.replace('st.header("Product Health Dashboard")', 'st.header("Overview")', 1)
    # Expandable title for Overview
    text = text.replace(
        '"📚 **What is Product Health?**"',
        '"📚 **What is the Overview?**"',
        1
    )
    first_ph = text.find("**Product Health** is a quick snapshot")
    if first_ph != -1:
        text = text[:first_ph] + "**Overview** gives a single-screen snapshot" + text[first_ph + len("**Product Health** is a quick snapshot"):]

    if path and inplace:
        with open(path, "w") as f:
            f.write(text)
    else:
        print(text, end="")

if __name__ == "__main__":
    main()
