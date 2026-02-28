#!/usr/bin/env python3
"""
Patch all 7 retention primitives into app.py:
1) Growth accounting (New/Retained/Resurrected/Churned)
2) WoW WAU retention %
3) Cohort size (n) + volatility cues
4) Return cadence histogram
5) Activation quality → retention linkage
6) Time-range labels on fixed-window widgets
7) Week-based churn windows
"""
import sys

path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

changes = 0

# ============================================================
# 1) GROWTH ACCOUNTING — insert after insights, before MAU trend
# ============================================================
ANCHOR_1 = '''        # MAU over time chart
        st.divider()
        st.subheader("MAU trend")'''

INSERT_1 = '''        # ========== GROWTH ACCOUNTING ==========
        st.divider()
        st.subheader("WAU decomposition")
        st.caption("Why did WAU move? Break it into New / Retained / Resurrected / Churned.")
        
        growth_acct = qdf("""
        WITH active_weeks AS (
          SELECT user_id, week_start_date,
                 MIN(week_start_date) OVER (PARTITION BY user_id) AS first_active_week
          FROM fct_weekly_usage
          WHERE journaled=1 OR habit_completions>0
        ),
        this_week AS (SELECT DISTINCT user_id FROM active_weeks WHERE week_start_date = ?),
        last_week AS (SELECT DISTINCT user_id FROM active_weeks WHERE week_start_date = ?),
        classified AS (
          SELECT
            COALESCE(tw.user_id, lw.user_id) AS user_id,
            CASE
              WHEN tw.user_id IS NOT NULL AND aw.first_active_week = ? THEN 'New'
              WHEN tw.user_id IS NOT NULL AND lw.user_id IS NOT NULL THEN 'Retained'
              WHEN tw.user_id IS NOT NULL AND lw.user_id IS NULL THEN 'Resurrected'
              WHEN tw.user_id IS NULL AND lw.user_id IS NOT NULL THEN 'Churned'
            END AS bucket
          FROM this_week tw
          FULL OUTER JOIN last_week lw ON tw.user_id = lw.user_id
          LEFT JOIN (SELECT user_id, MIN(week_start_date) AS first_active_week FROM active_weeks GROUP BY 1) aw
            ON COALESCE(tw.user_id, lw.user_id) = aw.user_id
        )
        SELECT bucket, COUNT(*) AS users FROM classified WHERE bucket IS NOT NULL GROUP BY 1
        """, [end_week, end_week - timedelta(days=7), end_week])
        
        if len(growth_acct) > 0:
            ga = dict(zip(growth_acct['bucket'], growth_acct['users']))
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("New", ga.get('New', 0), help="First-ever active week is this week")
            c2.metric("Retained", ga.get('Retained', 0), help="Active last week AND this week")
            c3.metric("Resurrected", ga.get('Resurrected', 0), help="Inactive last week, active this week")
            c4.metric("Churned", f"-{ga.get('Churned', 0)}", help="Active last week, inactive this week")
            
            if show_explanations:
                st.caption("New + Retained + Resurrected = this week's WAU. Churned = lost from last week. Net change = New + Resurrected - Churned.")
            
            # Stacked bar over time (last 8 weeks)
            growth_acct_trend = qdf("""
            WITH active_weeks AS (
              SELECT user_id, week_start_date,
                     MIN(week_start_date) OVER (PARTITION BY user_id) AS first_active_week
              FROM fct_weekly_usage
              WHERE journaled=1 OR habit_completions>0
            ),
            week_pairs AS (
              SELECT DISTINCT w.week_start_date AS this_wk,
                     w.week_start_date - INTERVAL '7 days' AS prev_wk
              FROM fct_weekly_usage w
              WHERE w.week_start_date BETWEEN ? - INTERVAL '49 days' AND ?
            ),
            classified AS (
              SELECT
                wp.this_wk AS week,
                CASE
                  WHEN tw.user_id IS NOT NULL AND aw.first_active_week = wp.this_wk THEN 'New'
                  WHEN tw.user_id IS NOT NULL AND lw.user_id IS NOT NULL THEN 'Retained'
                  WHEN tw.user_id IS NOT NULL AND lw.user_id IS NULL THEN 'Resurrected'
                END AS bucket
              FROM week_pairs wp
              LEFT JOIN active_weeks tw ON tw.week_start_date = wp.this_wk
              LEFT JOIN active_weeks lw ON lw.week_start_date = wp.prev_wk AND lw.user_id = tw.user_id
              LEFT JOIN (SELECT user_id, MIN(week_start_date) AS first_active_week FROM active_weeks GROUP BY 1) aw
                ON tw.user_id = aw.user_id
              WHERE tw.user_id IS NOT NULL
            )
            SELECT week, bucket, COUNT(*) AS users
            FROM classified
            GROUP BY 1, 2
            ORDER BY 1, 2
            """, [end_week, end_week])
            
            if len(growth_acct_trend) > 0:
                ga_pivot = growth_acct_trend.pivot(index='week', columns='bucket', values='users').fillna(0)
                for col in ['New', 'Retained', 'Resurrected']:
                    if col not in ga_pivot.columns:
                        ga_pivot[col] = 0
                st.bar_chart(ga_pivot[['New', 'Retained', 'Resurrected']])
                if show_explanations:
                    st.caption("Stacked: the composition of WAU each week. Healthy = growing 'Retained' bar. Red flag = relying on 'Resurrected' or 'New' to keep WAU flat.")
        else:
            st.info("Not enough data for growth accounting (need 2+ weeks).")
        
        # ========== 2) WoW WAU RETENTION ==========
        st.divider()
        st.subheader("WoW WAU retention")
        st.caption("Of last week's active users, what % are active again this week?")
        
        wow_ret = qdf("""
        WITH weekly_active AS (
          SELECT DISTINCT user_id, week_start_date
          FROM fct_weekly_usage
          WHERE journaled=1 OR habit_completions>0
        ),
        paired AS (
          SELECT
            w1.week_start_date AS week,
            COUNT(DISTINCT w1.user_id) AS prev_wau,
            COUNT(DISTINCT w2.user_id) AS retained
          FROM weekly_active w1
          LEFT JOIN weekly_active w2
            ON w1.user_id = w2.user_id
            AND w2.week_start_date = w1.week_start_date + INTERVAL '7 days'
          WHERE w1.week_start_date BETWEEN ? AND ?
          GROUP BY 1
        )
        SELECT week,
               prev_wau,
               retained,
               ROUND(retained * 100.0 / NULLIF(prev_wau, 0), 1) AS wow_retention_pct
        FROM paired ORDER BY 1
        """, [start_week, end_week])
        
        if len(wow_ret) > 0:
            latest = wow_ret.iloc[-1]
            avg_wow = wow_ret['wow_retention_pct'].mean()
            c1, c2 = st.columns([1, 2])
            with c1:
                st.metric("This week", f"{safe_float(latest['wow_retention_pct'])}%",
                          help="% of last week's WAU who are active this week")
                st.metric("Period avg", f"{avg_wow:.1f}%")
            with c2:
                st.line_chart(wow_ret.set_index("week")["wow_retention_pct"])
            if show_explanations:
                st.caption("This is your weekly heartbeat. Benchmark: 50-60% is good for a weekly consumer app. <40% means the weekly habit isn't forming.")
        else:
            st.info("Need 2+ weeks of data.")

        # MAU over time chart
        st.divider()
        st.subheader("MAU trend")'''

if ANCHOR_1 in text:
    text = text.replace(ANCHOR_1, INSERT_1, 1)
    changes += 1
    print("[1+2] Growth accounting + WoW WAU retention inserted")
else:
    print("[1+2] ANCHOR NOT FOUND - skipping", file=sys.stderr)

# ============================================================
# 3) COHORT SIZE (n) + volatility cues in retention table
# ============================================================
OLD_COHORT = '''            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.subheader("Cohort Retention (%)")
                st.dataframe(pivot_pct, use_container_width=True)
                
                if show_explanations:
                    st.caption("📊 *Each row = users who first engaged that week. Columns = % still active N weeks later.*")'''

NEW_COHORT = '''            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.subheader("Cohort Retention (%)")
                
                # Add cohort size column and style small cohorts
                display_df = pivot_pct.copy()
                if 0 in pivot.columns:
                    display_df.insert(0, 'n', pivot[0])
                
                def style_retention(val, col_name):
                    if col_name == 'n':
                        if isinstance(val, (int, float)) and val < 5:
                            return 'color: #999; font-style: italic'
                        return 'font-weight: bold'
                    return ''
                
                st.dataframe(display_df, use_container_width=True)
                
                # Warn about small cohorts
                if 0 in pivot.columns:
                    small_cohorts = (pivot[0] < 5).sum()
                    if small_cohorts > 0:
                        st.caption(f"⚠️ {small_cohorts} cohort(s) have n < 5 — retention % is noisy for small groups.")
                
                if show_explanations:
                    st.caption("📊 *'n' = cohort size (users). Columns = % still active N weeks later. Small cohorts (n<5) are noisy — don't overreact.*")'''

if OLD_COHORT in text:
    text = text.replace(OLD_COHORT, NEW_COHORT, 1)
    changes += 1
    print("[3] Cohort size + volatility cues added")
else:
    print("[3] ANCHOR NOT FOUND", file=sys.stderr)

# ============================================================
# 4) RETURN CADENCE HISTOGRAM + 5) ACTIVATION QUALITY
# Insert after the retention tab's rolling retention, before segments tab
# ============================================================
OLD_AFTER_RETENTION = '''    # ==================== SEGMENTS TAB ====================
    with tab_segments:
        st.divider()
        st.header("User Segments")'''

NEW_AFTER_RETENTION = '''        # ========== 4) RETURN CADENCE ==========
        st.divider()
        st.subheader("Return cadence")
        st.caption("Are active users forming a weekly ritual, or checking in randomly?")
        
        cadence = qdf("""
        WITH recent AS (
          SELECT user_id, week_start_date
          FROM fct_weekly_usage
          WHERE (journaled=1 OR habit_completions>0)
            AND week_start_date BETWEEN ? - INTERVAL '21 days' AND ?
        ),
        current_wau AS (
          SELECT DISTINCT user_id FROM fct_weekly_usage
          WHERE (journaled=1 OR habit_completions>0) AND week_start_date = ?
        ),
        cadence AS (
          SELECT cw.user_id, COUNT(DISTINCT r.week_start_date) AS active_weeks
          FROM current_wau cw
          LEFT JOIN recent r ON cw.user_id = r.user_id
          GROUP BY 1
        )
        SELECT
          active_weeks AS weeks_active_of_4,
          COUNT(*) AS users
        FROM cadence
        GROUP BY 1
        ORDER BY 1
        """, [end_week, end_week, end_week])
        
        if len(cadence) > 0:
            cadence['label'] = cadence['weeks_active_of_4'].astype(str) + ' of 4 weeks'
            st.bar_chart(cadence.set_index("label")["users"])
            
            total_cw = cadence['users'].sum()
            habitual = cadence[cadence['weeks_active_of_4'] >= 3]['users'].sum() if len(cadence[cadence['weeks_active_of_4'] >= 3]) > 0 else 0
            pct_habitual = round(100.0 * habitual / total_cw, 1) if total_cw > 0 else 0
            st.metric("Habitual users (3-4 of last 4 weeks)", f"{pct_habitual}%",
                      help="Users active in at least 3 of the last 4 weeks — they've formed a weekly ritual")
            if show_explanations:
                st.caption("4/4 = loyal weekly user. 1/4 = random check-in. Growing the 3-4/4 cohort is how you build a habit-forming product.")
        else:
            st.info("Need 4+ weeks of data for cadence analysis.")
        
        # ========== 5) ACTIVATION QUALITY → RETENTION LINKAGE ==========
        st.divider()
        st.subheader("Activation quality → retention")
        st.caption("Do users who engage deeply in week 0 retain better?")
        
        aq = qdf("""
        WITH first_week AS (
          SELECT user_id, MIN(week_start_date) AS cohort_week
          FROM fct_weekly_usage
          WHERE journaled=1 OR habit_completions>0
          GROUP BY 1
        ),
        week0_quality AS (
          SELECT
            fw.user_id,
            fw.cohort_week,
            COALESCE(w.journaled, 0) AS did_journal,
            COALESCE(w.habit_completions, 0) AS habits,
            COALESCE(w.journaled, 0) + COALESCE(w.habit_completions, 0) AS total_actions,
            CASE WHEN COALESCE(w.journaled, 0) = 1 AND COALESCE(w.habit_completions, 0) > 0 THEN 1 ELSE 0 END AS did_both
          FROM first_week fw
          LEFT JOIN fct_weekly_usage w ON fw.user_id = w.user_id AND w.week_start_date = fw.cohort_week
          WHERE fw.cohort_week BETWEEN ? AND ?
        ),
        week1_active AS (
          SELECT DISTINCT user_id, week_start_date
          FROM fct_weekly_usage
          WHERE journaled=1 OR habit_completions>0
        ),
        enriched AS (
          SELECT
            q.*,
            CASE WHEN w1.user_id IS NOT NULL THEN 1 ELSE 0 END AS retained_w1,
            CASE WHEN w4.user_id IS NOT NULL THEN 1 ELSE 0 END AS retained_w4
          FROM week0_quality q
          LEFT JOIN week1_active w1 ON q.user_id = w1.user_id AND w1.week_start_date = q.cohort_week + INTERVAL '7 days'
          LEFT JOIN week1_active w4 ON q.user_id = w4.user_id AND w4.week_start_date = q.cohort_week + INTERVAL '28 days'
        )
        SELECT
          CASE WHEN total_actions >= 3 THEN 'High (3+ actions)' ELSE 'Low (0-2 actions)' END AS week0_segment,
          COUNT(*) AS users,
          ROUND(SUM(did_both) * 100.0 / NULLIF(COUNT(*), 0), 1) AS pct_did_both,
          ROUND(AVG(total_actions), 1) AS median_actions,
          ROUND(SUM(retained_w1) * 100.0 / NULLIF(COUNT(*), 0), 1) AS w1_retention,
          ROUND(SUM(retained_w4) * 100.0 / NULLIF(COUNT(*), 0), 1) AS w4_retention
        FROM enriched
        GROUP BY 1
        ORDER BY 1
        """, [start_week, end_week])
        
        if len(aq) > 0:
            col_q1, col_q2 = st.columns(2)
            with col_q1:
                st.markdown("**Week 0 quality breakdown**")
                st.dataframe(
                    aq.rename(columns={
                        'week0_segment': 'Week 0 Segment',
                        'users': 'Users',
                        'pct_did_both': '% Did Both',
                        'median_actions': 'Avg Actions',
                        'w1_retention': 'W1 Retention',
                        'w4_retention': 'W4 Retention'
                    }),
                    use_container_width=True,
                    hide_index=True
                )
            with col_q2:
                st.markdown("**Retention lift: High vs Low week 0 activity**")
                high = aq[aq['week0_segment'].str.startswith('High')]
                low = aq[aq['week0_segment'].str.startswith('Low')]
                if len(high) > 0 and len(low) > 0:
                    h_w1 = safe_float(high.iloc[0]['w1_retention'])
                    l_w1 = safe_float(low.iloc[0]['w1_retention'])
                    h_w4 = safe_float(high.iloc[0]['w4_retention'])
                    l_w4 = safe_float(low.iloc[0]['w4_retention'])
                    st.metric("W1 retention — High activity", f"{h_w1}%")
                    st.metric("W1 retention — Low activity", f"{l_w1}%")
                    lift = round(h_w1 - l_w1, 1)
                    st.metric("Retention lift", f"+{lift}pp" if lift > 0 else f"{lift}pp",
                              help="Difference in W1 retention between high and low activity users")
                    if show_explanations:
                        if lift > 10:
                            st.caption(f"✅ +{lift}pp lift — strong signal that deeper week 0 engagement predicts retention. Push users toward the 'aha moment'.")
                        elif lift > 0:
                            st.caption(f"📊 +{lift}pp lift — modest signal. Look for a better 'aha' threshold.")
                        else:
                            st.caption("⚠️ No retention lift from deeper engagement. The activation actions may not map to real value.")
                else:
                    st.caption("Need both high and low activity segments to compare.")
            
            if show_explanations:
                st.caption("This is how you turn retention into product decisions: find the week 0 actions that predict coming back, then optimize onboarding to get every user there.")
        else:
            st.info("Not enough new-user data in range.")

    # ==================== SEGMENTS TAB ====================
    with tab_segments:
        st.divider()
        st.header("User Segments")'''

if OLD_AFTER_RETENTION in text:
    text = text.replace(OLD_AFTER_RETENTION, NEW_AFTER_RETENTION, 1)
    changes += 1
    print("[4+5] Cadence + Activation quality inserted")
else:
    print("[4+5] ANCHOR NOT FOUND", file=sys.stderr)

# ============================================================
# 6) TIME-RANGE LABELS on fixed-window widgets
# ============================================================

# 6a) Feature Usage — already says "Last 4 Weeks" but add explicit tag
OLD_FEATURE_USAGE = '''            st.subheader("Feature Usage (Last 4 Weeks)")'''
NEW_FEATURE_USAGE = '''            st.subheader("Feature Usage")
            st.caption("🏷️ **Fixed window: last 28 days** — not affected by time selector")'''
if OLD_FEATURE_USAGE in text:
    text = text.replace(OLD_FEATURE_USAGE, NEW_FEATURE_USAGE, 1)
    changes += 1
    print("[6a] Feature usage label added")

# 6b) Tenure chart
OLD_TENURE = '''            st.subheader("Users by Tenure")'''
NEW_TENURE = '''            st.subheader("Users by Tenure")
            st.caption("🏷️ **As of today** — not affected by time selector")'''
if OLD_TENURE in text:
    text = text.replace(OLD_TENURE, NEW_TENURE, 1)
    changes += 1
    print("[6b] Tenure label added")

# 6c) Cumulative users
OLD_CUMULATIVE = '''        st.subheader("Cumulative Users")
        cumulative = qdf("""
        select
          cast(date_trunc('week', created_at) as date) as week,'''
NEW_CUMULATIVE = '''        st.subheader("Cumulative Users")
        st.caption("🏷️ **All-time** — not affected by time selector")
        cumulative = qdf("""
        select
          cast(date_trunc('week', created_at) as date) as week,'''
if OLD_CUMULATIVE in text:
    text = text.replace(OLD_CUMULATIVE, NEW_CUMULATIVE, 1)
    changes += 1
    print("[6c] Cumulative users label added")

# 6d) Retention cohort — label that the selector filters cohorts, not activity
OLD_RET_CAPTION = '''        st.caption("The most important metric — are users coming back after their first week?")'''
NEW_RET_CAPTION = '''        st.caption("The most important metric — are users coming back after their first week?  🏷️ Time selector filters **which cohorts** appear (by first-active week), not activity window.")'''
if OLD_RET_CAPTION in text:
    text = text.replace(OLD_RET_CAPTION, NEW_RET_CAPTION, 1)
    changes += 1
    print("[6d] Retention cohort label added")

# ============================================================
# 7) WEEK-BASED CHURN WINDOWS instead of day-based
# ============================================================
OLD_CHURN = '''            churn = qdf("""
            with last_activity as (
              select 
                user_id,
                max(week_start_date) as last_active
              from fct_weekly_usage
              where journaled=1 or habit_completions>0
              group by 1
            )
            select
              case
                when la.last_active is null then '1 - Never Active'
                when la.last_active >= current_date - interval '14 days' then '4 - Active'
                when la.last_active >= current_date - interval '30 days' then '3 - At Risk'
                else '2 - Churned'
              end as status,
              count(*) as users
            from dim_users u
            left join last_activity la on u.user_id = la.user_id
            group by 1
            order by 1
            """)'''

NEW_CHURN = '''            st.caption("🏷️ **As of today** — week-based windows matching Sevenly's weekly rhythm")
            churn = qdf("""
            WITH last_activity AS (
              SELECT user_id, MAX(week_start_date) AS last_active
              FROM fct_weekly_usage
              WHERE journaled=1 OR habit_completions>0
              GROUP BY 1
            ),
            latest_week AS (
              SELECT MAX(week_start_date) AS current_week FROM fct_weekly_usage
            )
            SELECT
              CASE
                WHEN la.last_active IS NULL THEN '1 - Never Active'
                WHEN la.last_active >= lw.current_week THEN '4 - Active (this week)'
                WHEN la.last_active >= lw.current_week - INTERVAL '14 days' THEN '3 - At Risk (1-2 weeks)'
                ELSE '2 - Churned (3+ weeks)'
              END AS status,
              COUNT(*) AS users
            FROM dim_users u
            LEFT JOIN last_activity la ON u.user_id = la.user_id
            CROSS JOIN latest_week lw
            GROUP BY 1
            ORDER BY 1
            """)'''

if OLD_CHURN in text:
    text = text.replace(OLD_CHURN, NEW_CHURN, 1)
    changes += 1
    print("[7] Week-based churn windows applied")
else:
    print("[7] ANCHOR NOT FOUND", file=sys.stderr)

# Also fix the at_risk caption to use week language
OLD_ATRISK = '''                if show_explanations and at_risk > 0:
                    st.caption(f"⚠️ {at_risk} users at risk — haven't engaged in 2-4 weeks. Send a re-engagement nudge?")'''
NEW_ATRISK = '''                if show_explanations and at_risk > 0:
                    st.caption(f"⚠️ {at_risk} users at risk — missed 1-2 weekly cycles. Best re-engagement window before they churn.")'''
if OLD_ATRISK in text:
    text = text.replace(OLD_ATRISK, NEW_ATRISK, 1)
    changes += 1
    print("[7b] At-risk caption updated")

# Update Active vs Churned header to reflect week-based framing
OLD_AVC_HEADER = '''            st.subheader("Active vs Churned")'''
NEW_AVC_HEADER = '''            st.subheader("Active vs Churned (weekly)")'''
if OLD_AVC_HEADER in text:
    text = text.replace(OLD_AVC_HEADER, NEW_AVC_HEADER, 1)
    changes += 1
    print("[7c] Active vs Churned header updated")

# Write back
with open(path, 'w') as f:
    f.write(text)

print(f"\nDone: {changes} patches applied")
