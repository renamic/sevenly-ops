# Sevenly Data Architecture

## Pipeline Overview

```
┌──────────────┐     ┌─────────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Supabase   │     │  supabase_to_duckdb  │     │     DuckDB       │     │   Streamlit     │
│  (Postgres)  │────▶│      .py             │────▶│   sevenly.duckdb │────▶│   app.py        │
│              │     │                      │     │                  │     │                 │
│  32 tables   │     │  postgres_scan()     │     │  Base tables     │     │  4 tabs:        │
│  (source of  │     │  → DuckDB tables     │     │  + dbt views     │     │  Overview       │
│   truth)     │     │  → Parquet snapshots  │     │  + analytics_meta│     │  Retention      │
└──────────────┘     └─────────────────────┘     └──────────────────┘     │  Growth         │
                              │                          ▲                │  Product & Loops│
                              │                          │                └─────────────────┘
                              │                   ┌──────┴───────┐
                              │                   │   dbt run     │
                              ▼                   │   dbt test    │
                     ┌─────────────────┐          │               │
                     │  Parquet        │          │  11 models    │
                     │  Snapshots      │          │  20 tests     │
                     │  /data/analytics│          │  4 singular   │
                     │  /parquet/raw/  │          └───────────────┘
                     │  snapshots/     │                  ▲
                     │  dt=YYYY-MM-DD/ │                  │
                     └─────────────────┘          ┌──────┴───────┐
                                                  │ write_        │
                                                  │ analytics_    │
                                                  │ meta.py       │
                                                  └───────────────┘
```

## Schedule

```
sevenly-pipeline.timer
├── Runs daily at 06:05 MST
├── Triggers sevenly-pipeline.service
│   ├── ExecStartPre:  stop sevenly-analytics (Streamlit)
│   ├── ExecStart:     run_pipeline.sh
│   │   ├── 1. supabase_to_duckdb.py (ingest 32 tables)
│   │   ├── 2. dbt run  (build 11 staging + mart models)
│   │   ├── 3. dbt test (20 schema + 4 business-rule tests)
│   │   └── 4. write_analytics_meta.py (timestamp + metadata)
│   └── ExecStartPost: start sevenly-analytics (Streamlit)
└── Result: fresh data available by ~06:10 MST
```

## Data Layer (DuckDB)

### Source (32 base tables from Supabase)

```
profiles              → user accounts, settings, themes
journal_entries       → daily journal content
habit_logs            → habit completion records
habits                → habit definitions
goals                 → user goals
friendships           → friend connections
invitation_tokens     → invite links generated
sent_reports          → weekly mood archive emails
journal_photos        → photos attached to journals
journal_sections      → structured journal sections
week_reports          → weekly summary data
+ 21 other tables (device_tokens, sync_metadata, etc.)
```

### Staging Layer (11 dbt views: `stg_*`)

```
stg_profiles          → cleaned user profiles (→ dim_users)
stg_journal_entries   → cleaned journals with week_start_date
stg_habit_logs        → cleaned habit logs with week bucketing
stg_habits            → habit definitions
stg_goals             → goal definitions
stg_friendships       → friend connections with status
stg_invitation_tokens → invite link data
stg_sent_reports      → archive email delivery
stg_journal_photos    → photo metadata
stg_journal_sections  → section content
stg_week_reports      → weekly report data
```

### Marts Layer (8 dbt views: `dim_*` + `fct_*`)

```
dim_users             → user dimension (id, name, created_at, timezone)
dim_habits            → habit dimension (name, user, created_at)
dim_goals             → goal dimension (title, user, created_at)

fct_activity_events   → unified event stream (journal, habit, invite, friendship, archive, photo)
                        grain: one row per user × event × date
                        columns: user_id, event_type, event_ts, event_date, week_start_date

fct_user_week         → weekly user-level aggregates from fct_activity_events
                        grain: one row per user × week
                        columns: user_id, week_start_date, journaled, habit_completions,
                                 invites_created, invites_accepted, archives_sent,
                                 archives_opened, photos_uploaded

fct_weekly_usage      → backward-compatible view pointing to fct_user_week

fct_journal_entries   → enriched journal entries (gratitude, mantra, mood, word_count)
fct_habit_logs        → enriched habit logs (is_completed, week bucketing)
```

### Metadata

```
analytics_meta        → single-row table written after each pipeline run
                        columns: run_id, pipeline_run_ts (UTC), data_through_date,
                                 max_week_start_loaded, is_partial_current_calendar_week

_ingest_runs          → append-only log of every table ingestion
                        columns: ts, run_id, snapshot_date, host, db, table_name,
                                 row_count, duration_ms, parquet_path, sha256, schema_fp
```

## dbt Tests

### Schema Tests (20)
```
unique + not_null on all primary keys:
  stg_profiles.user_id, stg_journal_entries.journal_entry_id,
  stg_habit_logs.habit_log_id, stg_habits.habit_id, stg_goals.goal_id

not_null on:
  stg_journal_entries.week_start_date, stg_habit_logs.user_id

relationships:
  stg_habit_logs.user_id → stg_profiles.user_id
  stg_journal_entries.user_id → stg_profiles.user_id
```

### Singular Business-Rule Tests (4)
```
assert_activity_events_week_start_consistent  (severity: warn)
  → event_date within 0-6 days of week_start_date

assert_invites_accepted_lte_created
  → invites_accepted never exceeds invites_created per user-week

assert_no_future_dated_events
  → no events with event_date > current_date

assert_wau_reconciliation
  → WAU from fct_user_week matches WAU from fct_activity_events
```

## File Locations

```
/data/pipelines/
├── run_pipeline.sh              ← orchestrator (called by systemd)
├── supabase_to_duckdb.py        ← ingestion: Supabase → DuckDB + Parquet
├── write_analytics_meta.py      ← writes analytics_meta after dbt
└── dbt/sevenly_analytics/
    ├── profiles.yml             ← dbt config (DuckDB path, threads)
    ├── dbt_project.yml
    ├── models/
    │   ├── schema.yml           ← staging model tests
    │   ├── staging/             ← 11 stg_*.sql views
    │   └── marts/
    │       ├── schema_marts.yml ← mart model tests
    │       ├── dim_*.sql        ← 3 dimension views
    │       └── fct_*.sql        ← 5 fact views
    └── tests/                   ← 4 singular business-rule tests

/data/analytics/
├── duckdb/
│   └── sevenly.duckdb           ← the production database (read by Streamlit)
├── parquet/raw/snapshots/
│   └── dt=YYYY-MM-DD/           ← daily Parquet snapshots (30-day retention)
│       ├── profiles.parquet
│       ├── journal_entries.parquet
│       └── ...
└── manifests/
    └── manifest_YYYY-MM-DD_*.json  ← run metadata + error log

/data/apps/sevenly_analytics/
├── app.py                       ← Streamlit dashboard (2100+ lines)
├── venv/                        ← Python virtualenv
└── semantic_layer/              ← DuckDuckSeek schema catalog + examples

/etc/systemd/system/
├── sevenly-pipeline.service     ← one-shot pipeline service
├── sevenly-pipeline.timer       ← daily 06:05 MST trigger
└── sevenly-analytics.service    ← Streamlit long-running service
```

## Dashboard Tabs → Data Sources

```
Overview
├── Key Metrics      → fct_weekly_usage (selected period)
├── MAU / WAU/MAU    → fct_weekly_usage (trailing 28d)
├── Social           → fct_user_week, stg_friendships, stg_invitation_tokens
├── Content          → fct_user_week, fct_journal_entries
├── WAU Decomposition→ fct_weekly_usage (New/Retained/Resurrected/Churned)
├── WoW Retention    → fct_weekly_usage (week-over-week)
└── MAU Trend        → fct_weekly_usage (trailing 28d per week)

Retention
├── Cohort Table     → fct_weekly_usage (cohorts in selected range)
├── Retention Curve  → fct_weekly_usage (averaged across cohorts)
├── Return Cadence   → fct_weekly_usage (last 4 ISO weeks)
└── Activation Quality → fct_weekly_usage (week 0 depth → W1/W4 retention)

Growth
├── Signups          → dim_users (selected period)
├── 7-Day Activation → dim_users × fct_weekly_usage (selected period)
└── Cumulative Users → dim_users (all-time)

Product & Loops
├── Activity Trends  → fct_weekly_usage (selected period)
├── Distribution     → fct_weekly_usage (selected period)
├── Actions/User     → fct_weekly_usage (selected period)
├── Feature Adoption → fct_weekly_usage (fixed: last 28 days)
├── Journal Prompts  → fct_journal_entries (selected period)
├── Popular Habits   → fct_habit_logs × dim_habits (selected period)
├── Tenure           → dim_users (as of today)
├── Active/Churned   → dim_users × fct_weekly_usage (as of today, weekly windows)
└── Segment Compare  → dim_users × fct_weekly_usage (selected period)
```
