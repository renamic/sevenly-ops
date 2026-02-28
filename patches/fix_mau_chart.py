#!/usr/bin/env python3
"""Replace MAU chart with working query (no LATERAL)."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

OLD = '''        # MAU over time chart
        st.divider()
        st.subheader("MAU trend")
        st.caption("Monthly active users (trailing 28 days) by week — is the active user base growing?")
        mau_trend = qdf("""
            SELECT
              w.week_start_date AS week,
              COUNT(DISTINCT w2.user_id) AS mau_28d
            FROM (SELECT DISTINCT week_start_date FROM fct_weekly_usage WHERE week_start_date BETWEEN ? AND ?) w
            CROSS JOIN LATERAL (
              SELECT DISTINCT user_id FROM fct_weekly_usage
              WHERE week_start_date BETWEEN w.week_start_date - INTERVAL '27 days' AND w.week_start_date
                AND (journaled=1 OR habit_completions>0)
            ) w2
            GROUP BY 1 ORDER BY 1
        """, [start_week, end_week])
        if len(mau_trend) > 0:
            st.line_chart(mau_trend.set_index("week")["mau_28d"])
            if show_explanations:
                st.caption("Each point = distinct users active in the 28 days ending that week. Rising = growing active base; flat = acquisition balancing churn.")
        else:
            # Fallback: simpler MAU trend without LATERAL
            mau_trend2 = qdf("""
                SELECT week_start_date AS week, COUNT(DISTINCT user_id) AS wau
                FROM fct_weekly_usage
                WHERE week_start_date BETWEEN ? AND ?
                  AND (journaled=1 OR habit_completions>0)
                GROUP BY 1 ORDER BY 1
            """, [start_week, end_week])
            if len(mau_trend2) > 0:
                st.line_chart(mau_trend2.set_index("week")["wau"])
                st.caption("Showing WAU per week (MAU trend requires more data)")'''

NEW = '''        # MAU over time chart
        st.divider()
        st.subheader("MAU trend")
        st.caption("Monthly active users (trailing 28 days) by week — is the active user base growing?")
        mau_trend = qdf("""
            WITH weeks AS (
              SELECT DISTINCT week_start_date
              FROM fct_weekly_usage
              WHERE week_start_date BETWEEN ? AND ?
            )
            SELECT
              w.week_start_date AS week,
              COUNT(DISTINCT f.user_id) AS mau_28d
            FROM weeks w
            JOIN fct_weekly_usage f
              ON f.week_start_date BETWEEN w.week_start_date - INTERVAL '27 days' AND w.week_start_date
              AND (f.journaled=1 OR f.habit_completions>0)
            GROUP BY 1
            ORDER BY 1
        """, [start_week, end_week])
        if len(mau_trend) > 0:
            st.line_chart(mau_trend.set_index("week")["mau_28d"])
            if show_explanations:
                st.caption("Each point = distinct users active in the 28 days ending that week. Rising = growing active base; flat = acquisition balancing churn.")
        else:
            st.info("No MAU data for selected period.")'''

assert OLD in text, "Could not find MAU chart block to replace"
text = text.replace(OLD, NEW, 1)

with open(path, 'w') as f:
    f.write(text)
print("Done: MAU chart fixed")
