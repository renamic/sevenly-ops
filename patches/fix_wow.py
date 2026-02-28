#!/usr/bin/env python3
"""Fix WoW retention to aggregate by ISO week, not daily."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

OLD = '''        wow_ret = qdf("""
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
        """, [start_week, end_week])'''

NEW = '''        wow_ret = qdf("""
        WITH weekly_active AS (
          SELECT DISTINCT user_id,
                 CAST(date_trunc('week', week_start_date) AS DATE) AS wk
          FROM fct_weekly_usage
          WHERE journaled=1 OR habit_completions>0
        ),
        paired AS (
          SELECT
            w1.wk AS week,
            COUNT(DISTINCT w1.user_id) AS prev_wau,
            COUNT(DISTINCT w2.user_id) AS retained
          FROM weekly_active w1
          LEFT JOIN weekly_active w2
            ON w1.user_id = w2.user_id
            AND w2.wk = w1.wk + INTERVAL '7 days'
          WHERE w1.wk BETWEEN ? AND ?
          GROUP BY 1
        )
        SELECT week,
               prev_wau,
               retained,
               ROUND(retained * 100.0 / NULLIF(prev_wau, 0), 1) AS wow_retention_pct
        FROM paired ORDER BY 1
        """, [start_week, end_week])'''

assert OLD in text, "WoW anchor not found"
text = text.replace(OLD, NEW, 1)

with open(path, 'w') as f:
    f.write(text)
print("WoW retention fixed to use weekly buckets")
