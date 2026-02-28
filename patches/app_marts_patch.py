#!/usr/bin/env python3
"""Replace raw-table social/content queries with mart-only queries in app.py."""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "/data/apps/sevenly_analytics/app.py"

with open(path) as f:
    content = f.read()

old_social = '''        # Get additional metrics: social, content, and feature usage
        social_metrics = qdf("""
        SELECT
          -- Add Friends Links
          COUNT(DISTINCT CASE 
            WHEN it.created_at >= ? AND it.created_at < ? 
            THEN it.id END) as invite_links_current,
          COUNT(DISTINCT CASE 
            WHEN it.created_at >= ? AND it.created_at < ? 
            THEN it.id END) as invite_links_previous,
          COUNT(DISTINCT CASE 
            WHEN it.accepted_at IS NOT NULL
            THEN it.id END) as invite_links_accepted,
          
          -- Mood Archives Sent
          COUNT(DISTINCT CASE 
            WHEN sr.sent_at >= ? AND sr.sent_at < ? AND sr.delivery_status = 'delivered'
            THEN sr.id END) as archives_current,
          COUNT(DISTINCT CASE 
            WHEN sr.sent_at >= ? AND sr.sent_at < ? AND sr.delivery_status = 'delivered'
            THEN sr.id END) as archives_previous,
          COUNT(DISTINCT CASE 
            WHEN sr.opened_at IS NOT NULL AND sr.sent_at >= ? AND sr.sent_at < ?
            THEN sr.id END) as archives_opened,
          
          -- Active Friendships
          COUNT(DISTINCT CASE 
            WHEN f.status = 'accepted'
            THEN f.id END) as active_friendships
          
        FROM invitation_tokens it
        FULL OUTER JOIN sent_reports sr ON 1=1
        FULL OUTER JOIN friendships f ON 1=1
        """, [start_week, end_week, prev_week, start_week, start_week, end_week, prev_week, start_week, start_week, end_week])'''

new_social = '''        # Get additional metrics: social, content (marts only)
        social_metrics = qdf("""
        WITH period AS (
          SELECT
            COALESCE(SUM(invites_created), 0) AS invite_links_current,
            COALESCE(SUM(archives_sent), 0) AS archives_current,
            COALESCE(SUM(archives_opened), 0) AS archives_opened
          FROM fct_user_week
          WHERE week_start_date >= ? AND week_start_date <= ?
        ),
        prev_period AS (
          SELECT
            COALESCE(SUM(invites_created), 0) AS invite_links_previous,
            COALESCE(SUM(archives_sent), 0) AS archives_previous
          FROM fct_user_week
          WHERE week_start_date >= ? AND week_start_date <= ?
        ),
        all_accepted AS (
          SELECT COALESCE(SUM(invites_accepted), 0) AS invite_links_accepted
          FROM fct_user_week
        ),
        friendships AS (
          SELECT COUNT(*) AS active_friendships FROM stg_friendships WHERE status = 'accepted'
        )
        SELECT
          p.invite_links_current,
          pp.invite_links_previous,
          a.invite_links_accepted,
          p.archives_current,
          pp.archives_previous,
          p.archives_opened,
          f.active_friendships
        FROM period p, prev_period pp, all_accepted a, friendships f
        """, [start_week, end_week, prev_start, prev_week])'''

old_content = '''        content_metrics = qdf("""
        WITH photo_counts AS (
          SELECT
            COUNT(DISTINCT CASE 
              WHEN created_at >= ? AND created_at < ?
              THEN id END) as photos_current,
            COUNT(DISTINCT CASE 
              WHEN created_at >= ? AND created_at < ?
              THEN id END) as photos_previous
          FROM journal_photos
        ),
        journal_content AS (
          SELECT
            COUNT(DISTINCT CASE 
              WHEN gratitude IS NOT NULL AND LENGTH(TRIM(gratitude)) > 0 AND week_start_date >= ? AND week_start_date < ?
              THEN journal_entry_id END) as gratitude_count,
            COUNT(DISTINCT CASE 
              WHEN mantra IS NOT NULL AND LENGTH(TRIM(mantra)) > 0 AND week_start_date >= ? AND week_start_date < ?
              THEN journal_entry_id END) as mantra_count,
            COUNT(DISTINCT CASE 
              WHEN mood IS NOT NULL AND week_start_date >= ? AND week_start_date < ?
              THEN journal_entry_id END) as mood_count
          FROM fct_journal_entries
        )
        SELECT 
          pc.photos_current,
          pc.photos_previous,
          jc.gratitude_count,
          jc.mantra_count,
          jc.mood_count
        FROM photo_counts pc
        CROSS JOIN journal_content jc
        """, [start_week, end_week, prev_start, start_week, start_week, end_week, start_week, end_week, start_week, end_week])'''

new_content = '''        content_metrics = qdf("""
        WITH photo_counts AS (
          SELECT
            COALESCE(SUM(CASE WHEN week_start_date >= ? AND week_start_date <= ? THEN photos_uploaded ELSE 0 END), 0) AS photos_current,
            COALESCE(SUM(CASE WHEN week_start_date >= ? AND week_start_date <= ? THEN photos_uploaded ELSE 0 END), 0) AS photos_previous
          FROM fct_user_week
        ),
        journal_content AS (
          SELECT
            COUNT(DISTINCT CASE WHEN gratitude IS NOT NULL AND LENGTH(TRIM(gratitude)) > 0 AND week_start_date >= ? AND week_start_date <= ? THEN journal_entry_id END) AS gratitude_count,
            COUNT(DISTINCT CASE WHEN mantra IS NOT NULL AND LENGTH(TRIM(mantra)) > 0 AND week_start_date >= ? AND week_start_date <= ? THEN journal_entry_id END) AS mantra_count,
            COUNT(DISTINCT CASE WHEN mood IS NOT NULL AND week_start_date >= ? AND week_start_date <= ? THEN journal_entry_id END) AS mood_count
          FROM fct_journal_entries
          WHERE deleted_at IS NULL
        )
        SELECT pc.photos_current, pc.photos_previous, jc.gratitude_count, jc.mantra_count, jc.mood_count
        FROM photo_counts pc
        CROSS JOIN journal_content jc
        """, [start_week, end_week, prev_start, prev_week, start_week, end_week, start_week, end_week, start_week, end_week])'''

if old_social not in content:
    print("social block not found")
    sys.exit(1)
if old_content not in content:
    print("content block not found")
    sys.exit(1)
content = content.replace(old_social, new_social, 1).replace(old_content, new_content, 1)
with open(path, "w") as f:
    f.write(content)
print("Replaced social and content metrics with mart-only queries")
sys.exit(0)
