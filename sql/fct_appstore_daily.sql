-- marts/fct_appstore_daily.sql
-- Daily App Store metrics: downloads, updates, proceeds, by country & device

with sales as (
    select * from {{ ref('stg_appstore_sales') }}
)

select
    report_date,
    country_code,
    device,

    -- Downloads (first-time installs)
    sum(case when transaction_type = 'download' and units > 0 then units else 0 end)
        as downloads,
    -- Re-downloads / updates
    sum(case when transaction_type = 'update' and units > 0 then units else 0 end)
        as updates,
    -- IAP units
    sum(case when transaction_type = 'iap' and units > 0 then units else 0 end)
        as iap_units,

    -- Revenue
    sum(case when units > 0 then developer_proceeds else 0 end)
        as total_proceeds,
    sum(case when transaction_type = 'download' then developer_proceeds else 0 end)
        as download_proceeds,
    sum(case when transaction_type = 'iap' then developer_proceeds else 0 end)
        as iap_proceeds,

    -- Total positive units (all types)
    sum(case when units > 0 then units else 0 end)
        as total_units,
    -- Refunds / returns (negative units)
    sum(case when units < 0 then abs(units) else 0 end)
        as refund_units

from sales
group by report_date, country_code, device
