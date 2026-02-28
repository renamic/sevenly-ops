-- marts/fct_appstore_analytics_daily.sql
-- Daily App Analytics: Units (downloads), by date and device.
-- Used for dashboard Downloads metric aligned with App Store Connect App Analytics.

with downloads as (
    select * from {{ ref('stg_appstore_analytics_downloads') }}
)

select
    report_date,
    device,
    sum(units) as units,
    count(*) as row_count

from downloads
where report_date is not null
group by report_date, device
