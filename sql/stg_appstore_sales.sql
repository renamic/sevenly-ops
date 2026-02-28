-- staging/stg_appstore_sales.sql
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
        when product_type_id in ('S1')                    then 'subscription'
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
