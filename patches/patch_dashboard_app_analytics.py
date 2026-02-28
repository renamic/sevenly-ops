#!/usr/bin/env python3
"""Patch dashboard to use App Analytics (units) instead of Sales (downloads) for Downloads metric."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    content = f.read()

# Switch from Sales report (fct_appstore_daily.downloads) to App Analytics (fct_appstore_analytics_daily.units)
old_table = "fct_appstore_daily"
new_table = "fct_appstore_analytics_daily"
old_col = "downloads"
new_col = "units"

# Replace in queries - handle both patterns
replacements = [
    (f'SUM(downloads) AS dl FROM fct_appstore_daily', f'SUM(units) AS dl FROM fct_appstore_analytics_daily'),
    (f'SUM(downloads), 0) AS dl FROM fct_appstore_daily', f'SUM(units), 0) AS dl FROM fct_appstore_analytics_daily'),
]
for old_str, new_str in replacements:
    if old_str in content:
        content = content.replace(old_str, new_str)
        print(f"Replaced: {old_str[:50]}...")

# Update help text
old_help = "App Store downloads in this period (via App Store Connect API)."
new_help = "App Store Units (downloads) in this period — from App Analytics API."
if old_help in content:
    content = content.replace(old_help, new_help, 1)

with open(path, "w") as f:
    f.write(content)
print("Dashboard updated to use App Analytics Units")
