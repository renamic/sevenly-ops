#!/usr/bin/env python3
"""Write dbt models for App Store data directly to the filesystem."""

stg_path = "/data/pipelines/dbt/sevenly_analytics/models/staging/stg_appstore_sales.sql"
fct_path = "/data/pipelines/dbt/sevenly_analytics/models/marts/fct_appstore_daily.sql"

stg_sql = """-- staging/stg_appstore_sales.sql
-- Clean + type-cast raw App Store sales data

with source as (
    select * from raw_appstore_sales
)

select
    report_date,
    coalesce(provider, '')            as provider,
    coalesce(provider_country, '')    as provider_country,
    coalesce(sku, '')                 as sku,
    coalesce(title, '')               as title,
    coalesce(version, '')             as app_version,
    coalesce(product_type_id, '')     as product_type_id,

    -- Classify the transaction type
    case
        when product_type_id in ('1', '1F', '1T', 'F1')  then 'download'
        when product_type_id in ('7', '7F', '7T', 'F7')  then 'update'
        when product_type_id in ('3', '3F', '3T', 'F3')  then 'iap'
        when product_type_id in ('IA1', 'IA9', 'IAY', 'IAC', 'FI1') then 'iap'
        else 'other'
    end as transaction_type,

    coalesce(units, 0)                as units,
    coalesce(developer_proceeds, 0)   as developer_proceeds,
    coalesce(customer_price, 0)       as customer_price,
    coalesce(customer_currency, '')   as customer_currency,
    coalesce(country_code, '')        as country_code,
    coalesce(currency_of_proceeds, '') as currency_of_proceeds,
    coalesce(apple_identifier, '')    as apple_identifier,
    coalesce(device, '')              as device,
    coalesce(promo_code, '')          as promo_code,
    coalesce(order_type, '')          as order_type,
    _ingested_at

from source
"""

fct_sql = """-- marts/fct_appstore_daily.sql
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
"""

with open(stg_path, "w") as f:
    f.write(stg_sql)
print(f"Wrote {stg_path}")

with open(fct_path, "w") as f:
    f.write(fct_sql)
print(f"Wrote {fct_path}")
