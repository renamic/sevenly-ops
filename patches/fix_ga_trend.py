#!/usr/bin/env python3
"""Fix growth accounting to use weekly buckets for trend chart."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

# Fix the single-week growth accounting too — use end of the ISO week containing end_week
OLD_GA_SINGLE = '''        growth_acct = qdf("""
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
        """, [end_week, end_week - timedelta(days=7), end_week])'''

NEW_GA_SINGLE = '''        growth_acct = qdf("""
        WITH active_weeks AS (
          SELECT user_id,
                 CAST(date_trunc('week', week_start_date) AS DATE) AS wk
          FROM fct_weekly_usage
          WHERE journaled=1 OR habit_completions>0
        ),
        first_active AS (
          SELECT user_id, MIN(wk) AS first_wk FROM active_weeks GROUP BY 1
        ),
        latest_2 AS (
          SELECT DISTINCT wk FROM active_weeks ORDER BY wk DESC LIMIT 2
        ),
        this_wk AS (SELECT MAX(wk) AS wk FROM latest_2),
        prev_wk AS (SELECT MIN(wk) AS wk FROM latest_2),
        tw AS (SELECT DISTINCT user_id FROM active_weeks WHERE wk = (SELECT wk FROM this_wk)),
        lw AS (SELECT DISTINCT user_id FROM active_weeks WHERE wk = (SELECT wk FROM prev_wk)),
        classified AS (
          SELECT
            COALESCE(tw.user_id, lw.user_id) AS user_id,
            CASE
              WHEN tw.user_id IS NOT NULL AND fa.first_wk = (SELECT wk FROM this_wk) THEN 'New'
              WHEN tw.user_id IS NOT NULL AND lw.user_id IS NOT NULL THEN 'Retained'
              WHEN tw.user_id IS NOT NULL AND lw.user_id IS NULL THEN 'Resurrected'
              WHEN tw.user_id IS NULL AND lw.user_id IS NOT NULL THEN 'Churned'
            END AS bucket
          FROM tw
          FULL OUTER JOIN lw ON tw.user_id = lw.user_id
          LEFT JOIN first_active fa ON COALESCE(tw.user_id, lw.user_id) = fa.user_id
        )
        SELECT bucket, COUNT(*) AS users FROM classified WHERE bucket IS NOT NULL GROUP BY 1
        """)'''

assert OLD_GA_SINGLE in text, "GA single anchor not found"
text = text.replace(OLD_GA_SINGLE, NEW_GA_SINGLE, 1)

# Fix the trend chart too
OLD_GA_TREND = '''            growth_acct_trend = qdf("""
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
            """, [end_week, end_week])'''

NEW_GA_TREND = '''            growth_acct_trend = qdf("""
            WITH active_weeks AS (
              SELECT DISTINCT user_id,
                     CAST(date_trunc('week', week_start_date) AS DATE) AS wk
              FROM fct_weekly_usage
              WHERE journaled=1 OR habit_completions>0
            ),
            first_active AS (
              SELECT user_id, MIN(wk) AS first_wk FROM active_weeks GROUP BY 1
            ),
            all_weeks AS (
              SELECT DISTINCT wk FROM active_weeks
              WHERE wk BETWEEN (SELECT MAX(wk) FROM active_weeks) - INTERVAL '56 days'
                AND (SELECT MAX(wk) FROM active_weeks)
            ),
            week_pairs AS (
              SELECT wk AS this_wk, wk - INTERVAL '7 days' AS prev_wk FROM all_weeks
            ),
            classified AS (
              SELECT
                wp.this_wk AS week,
                CASE
                  WHEN tw.user_id IS NOT NULL AND fa.first_wk = wp.this_wk THEN 'New'
                  WHEN tw.user_id IS NOT NULL AND lw.user_id IS NOT NULL THEN 'Retained'
                  WHEN tw.user_id IS NOT NULL AND lw.user_id IS NULL THEN 'Resurrected'
                END AS bucket
              FROM week_pairs wp
              LEFT JOIN active_weeks tw ON tw.wk = wp.this_wk
              LEFT JOIN active_weeks lw ON lw.wk = wp.prev_wk AND lw.user_id = tw.user_id
              LEFT JOIN first_active fa ON tw.user_id = fa.user_id
              WHERE tw.user_id IS NOT NULL
            )
            SELECT week, bucket, COUNT(*) AS users
            FROM classified
            GROUP BY 1, 2
            ORDER BY 1, 2
            """)'''

assert OLD_GA_TREND in text, "GA trend anchor not found"
text = text.replace(OLD_GA_TREND, NEW_GA_TREND, 1)

with open(path, 'w') as f:
    f.write(text)
print("Growth accounting queries fixed to weekly buckets")
