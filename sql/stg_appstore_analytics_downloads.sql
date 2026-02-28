-- staging/stg_appstore_analytics_downloads.sql
-- Clean App Analytics "App Store Downloads" report data.
-- Columns vary by Apple; we map common names (units=downloads total).

with source as (
    select * from raw_appstore_analytics_downloads
)

select
    coalesce(
        try_cast(report_date as date),
        try_cast("date" as date)
    ) as report_date,
    coalesce("app_name", '') as app_name,
    coalesce("app_apple_identifier", '') as app_apple_identifier,
    coalesce("app_version", '') as app_version,
    coalesce("device", '') as device,
    coalesce("platform_version", '') as platform_version,
    coalesce(try_cast("units" as integer), try_cast("Units" as integer), 0) as units,
    _ingested_at

from source
