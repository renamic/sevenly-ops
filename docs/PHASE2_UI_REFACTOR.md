# Phase 2: 4-Tab UI Refactor — Implementation Guide

Apply these changes on **a7** (e.g. `ssh mack@a7`) to `/data/apps/sevenly_analytics/app.py`. The goal is to collapse 6 tabs into 4 and add a top-bar segment filter.

**Quick apply (on a7):** From the repo or this directory, run:
```bash
python3 phase2_refactor_app.py --inplace /data/apps/sevenly_analytics/app.py
```
This replaces the 6-tab declaration with the segment filter + 4 tabs, renames Product Health to Overview, and aliases Engagement/Features/Segments to the "Product & Loops" tab so all three blocks render there. No block reordering required.

---

## 1. Add segment filter and change tab declaration

**Find (around line 475–480):**
```python
    # ==================== TABS ====================
    tab_health, tab_growth, tab_engagement, tab_features, tab_retention, tab_segments = st.tabs([
        "🏥 Product Health", "📈 Growth", "💪 Engagement", "🎯 Features", "🔁 Retention", "👥 Segments"
    ])
```

**Replace with:**
```python
    # Segment filter (applies to all tabs)
    segment_filter = st.selectbox(
        "Segment",
        ["All users", "New users (< 4 weeks)", "Established users (4+ weeks)", "7LY-connected"],
        index=0,
        key="segment_filter",
        help="Filter all metrics by user segment"
    )
    # Build segment CTE for queries: all | new <4w | established 4+w | has_friend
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
```

Any query that is user-scoped should add: `and user_id in (segment_sql)` or a CTE `filtered_users as (segment_sql)` and then `where user_id in (select user_id from filtered_users)`. For a first pass you can leave segment_sql unused and only add it to key queries (Overview WAU/MAU, Growth signups, etc.) so the filter actually applies.

---

## 2. Tab 1: Overview (new)

**Replace the entire `with tab_health:` block (Product Health tab) with Tab 1: Overview.**

Overview should include:
- **WAU, MAU(28d), WAU/MAU ratio** — from `fct_weekly_usage` / `fct_user_week` over the selected window; MAU = distinct users in last 28 days.
- **7-Day Activation rate** — reuse the metric from current Growth tab (signups who journaled or completed habit in signup week).
- **W1 Return, W4 Return, Rolling 4-Week Retention** — reuse from current Product Health and Retention tab.
- **Depth:** actions/WAU, Both-mode % — from current Engagement + Features (actions per WAU, % using both journal and habits).
- **Loop:** invites/WAU + accept rate — from current Product Health social row (invites created/WAU, invites accepted / invites created).
- **Insights panel** — carry forward the “Insights & Recommendations” block from current Product Health.

Keep the same queries and layout where possible; only change the tab name and header to “Overview” and ensure the segment filter is applied (e.g. join to `(segment_sql)` for user-level metrics).

---

## 3. Tab 2: Retention

**Keep the current `with tab_retention:` content** (Retention Analysis: cohort matrix, avg retention curve, Rolling 4-Week Retention). Add:
- **Rolling retention curves** — if not already present, add a chart of retention by cohort over weeks.
- **Return cadence** — “Active weeks out of last 4 per user”: for each user count how many of the last 4 weeks they had activity; show distribution (e.g. bar chart: 0/4, 1/4, 2/4, 3/4, 4/4).

Apply segment filter to retention queries (e.g. restrict to users in `segment_sql`).

---

## 4. Tab 3: Growth

**Keep the current `with tab_growth:` content** (Signups chart, 7-Day Activation, Cumulative users). Optionally enhance the “Activation funnel” (signups → activated → retained). Apply segment filter where relevant (e.g. signups can be filtered by signup cohort; for “All users” no filter).

---

## 5. Tab 4: Product and Loops

**Merge current Engagement + Features + Segments into one tab.**

- **Feature adoption table** — from current Features tab (feature usage last 4 weeks).
- **Journal prompt completion rates** — from Features tab.
- **Popular habits** — from Features tab.
- **Segment comparison** — from current Segments tab (simplified): e.g. New vs Established comparison table.
- **Friends / Archive viral loop metrics** — from current Product Health social/content (invites/WAU, accept rate, archives sent/opened).

So:
- **Remove** the old `with tab_engagement:` and `with tab_features:` and `with tab_segments:` blocks.
- **Single** `with tab_product:` block that contains the sections above in order.

---

## 6. Remove old tab blocks

- Delete the entire **Engagement** tab block (`with tab_engagement:` through the end of that tab).
- Delete the entire **Features** tab block (`with tab_features:` …).
- Delete the entire **Segments** tab block (`with tab_segments:` …).
- **Product Health** content has been moved into **Overview** (step 2).

Ensure no references to `tab_health`, `tab_growth`, `tab_engagement`, `tab_features`, `tab_segments` remain except where you have renamed them to the four new tabs.

---

## 7. Optional: apply segment to queries

For each of the main queries in Overview, Retention, Growth, and Product & Loops that compute user-level or cohort-level metrics, add a filter so that only users in the selected segment are included. Example pattern:

```sql
with filtered_users as (
  segment_sql   -- one of the 4 options above
)
select ...
from fct_weekly_usage w
where w.user_id in (select user_id from filtered_users)
...
```

You can inject `segment_sql` as a string into the query or build the full SQL in Python.

---

## Summary

| Old tab           | New tab / action                    |
|-------------------|-------------------------------------|
| Product Health    | → **Overview** (WAU, MAU, activation, retention, depth, loop, insights) |
| Retention         | → **Retention** (cohort matrix, curves, return cadence) |
| Growth            | → **Growth** (signups, activation, cumulative) |
| Engagement        | → merged into **Product & Loops**   |
| Features          | → merged into **Product & Loops**   |
| Segments          | → segment filter in top bar + Segment comparison in **Product & Loops** |

After editing, restart the Streamlit app (or let it reload) and verify all four tabs and the segment dropdown work.
