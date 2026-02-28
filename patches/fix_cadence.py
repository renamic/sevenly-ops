#!/usr/bin/env python3
"""Fix cadence query to bucket by ISO weeks, not daily dates."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

OLD = '''        cadence = qdf("""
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
        """, [end_week, end_week, end_week])'''

NEW = '''        cadence = qdf("""
        WITH week_buckets AS (
          SELECT DISTINCT CAST(date_trunc('week', week_start_date) AS DATE) AS wk
          FROM fct_weekly_usage
          WHERE week_start_date <= ?
          ORDER BY 1 DESC
          LIMIT 4
        ),
        current_wau AS (
          SELECT DISTINCT user_id FROM fct_weekly_usage
          WHERE (journaled=1 OR habit_completions>0) AND week_start_date = ?
        ),
        user_weeks AS (
          SELECT f.user_id, wb.wk
          FROM fct_weekly_usage f
          JOIN week_buckets wb ON CAST(date_trunc('week', f.week_start_date) AS DATE) = wb.wk
          WHERE f.journaled=1 OR f.habit_completions>0
        ),
        cadence AS (
          SELECT cw.user_id, COUNT(DISTINCT uw.wk) AS active_weeks
          FROM current_wau cw
          LEFT JOIN user_weeks uw ON cw.user_id = uw.user_id
          GROUP BY 1
        )
        SELECT
          active_weeks AS weeks_active_of_4,
          COUNT(*) AS users
        FROM cadence
        GROUP BY 1
        ORDER BY 1
        """, [end_week, end_week])'''

assert OLD in text, "Cadence anchor not found"
text = text.replace(OLD, NEW, 1)

with open(path, 'w') as f:
    f.write(text)
print("Cadence query fixed")
