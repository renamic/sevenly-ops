#!/usr/bin/env bash
# Deploy App Analytics integration to server a7.
# Run from this directory: ./deploy_app_analytics.sh

set -euo pipefail
HOST="${1:-a7}"

echo "Deploying App Analytics to $HOST..."

# Copy scripts and models
scp appstore_analytics_to_duckdb.py "$HOST:/data/pipelines/appstore_analytics_to_duckdb.py"
scp stg_appstore_analytics_downloads.sql "$HOST:/data/pipelines/dbt/sevenly_analytics/models/staging/stg_appstore_analytics_downloads.sql"
scp fct_appstore_analytics_daily.sql "$HOST:/data/pipelines/dbt/sevenly_analytics/models/marts/fct_appstore_analytics_daily.sql"
scp patch_dashboard_app_analytics.py "$HOST:/tmp/patch_dashboard_app_analytics.py"

# Add Analytics ingest to pipeline (after Sales pull, before dbt)
ssh "$HOST" 'python3 -c "
path = \"/data/pipelines/run_pipeline.sh\"
with open(path) as f:
    c = f.read()
if \"appstore_analytics_to_duckdb\" in c:
    print(\"Already in pipeline\")
else:
    old = \"python /data/pipelines/appstore_to_duckdb.py\"
    new = old + \"\npython /data/pipelines/appstore_analytics_to_duckdb.py || echo \\\"WARN: App Analytics pull failed\\\"\"
    c = c.replace(old, new, 1)
    with open(path, \"w\") as f:
        f.write(c)
    print(\"Added to pipeline\")
"'

# Run Analytics ingest once
echo "Running App Analytics ingest..."
ssh "$HOST" 'source ~/A7/venv_duck/bin/activate && set -a && source ~/A7/configs/appstore.env && set +a && python /data/pipelines/appstore_analytics_to_duckdb.py'

# Run dbt for new models
echo "Running dbt..."
ssh "$HOST" 'source ~/A7/venv_duck/bin/activate && cd /data/pipelines/dbt/sevenly_analytics && dbt run --select stg_appstore_analytics_downloads fct_appstore_analytics_daily'

# Patch dashboard to use App Analytics Units
echo "Patching dashboard..."
ssh "$HOST" 'python3 /tmp/patch_dashboard_app_analytics.py'

# Restart app
echo "Restarting analytics app..."
ssh "$HOST" 'sudo systemctl restart sevenly-analytics'

echo "Done. Dashboard Downloads now uses App Analytics Units."
