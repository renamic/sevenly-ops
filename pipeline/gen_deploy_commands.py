#!/usr/bin/env python3
import sys
import base64

# Read all files and encode them
files = {
    '/Users/metaplane/appstore_analytics_to_duckdb.py': '/data/pipelines/appstore_analytics_to_duckdb.py',
    '/Users/metaplane/stg_appstore_analytics_downloads.sql': '/data/pipelines/dbt/sevenly_analytics/models/staging/stg_appstore_analytics_downloads.sql',
    '/Users/metaplane/fct_appstore_analytics_daily.sql': '/data/pipelines/dbt/sevenly_analytics/models/marts/fct_appstore_analytics_daily.sql',
    '/Users/metaplane/patch_dashboard_app_analytics.py': '/tmp/patch_dashboard_app_analytics.py',
}

for local, remote in files.items():
    with open(local, 'rb') as f:
        content = f.read()
    encoded = base64.b64encode(content).decode()
    
    # Write directly via python on server
    cmd = f'''python3 -c "
import base64
with open('{remote}', 'wb') as f:
    f.write(base64.b64decode('{encoded}'))
print('Wrote {remote}')
"'''
    
    print(f"# Deploy {local} -> {remote}")
    print(f"ssh a7 '{cmd}'")
    print()
