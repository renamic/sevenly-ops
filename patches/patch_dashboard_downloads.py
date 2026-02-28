#!/usr/bin/env python3
"""Patch the dashboard to show real download data from App Store Connect."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    content = f.read()

old = '            col_dl.metric("Downloads", "\u2014", help="Placeholder \u2014 add data source.")'

new = '''            # Downloads from App Store Connect
            dl_result = qdf(
                "SELECT COALESCE(SUM(downloads), 0) AS dl FROM fct_appstore_daily "
                "WHERE report_date >= ? AND report_date <= ?",
                [start_week, end_week + timedelta(days=6)])
            dl_current = safe_int(dl_result["dl"].iloc[0]) if len(dl_result) > 0 else 0
            if compare_previous:
                dl_prev_result = qdf(
                    "SELECT COALESCE(SUM(downloads), 0) AS dl FROM fct_appstore_daily "
                    "WHERE report_date >= ? AND report_date <= ?",
                    [prev_start, prev_week + timedelta(days=6)])
                dl_prev = safe_int(dl_prev_result["dl"].iloc[0]) if len(dl_prev_result) > 0 else 0
            else:
                dl_prev = None
            col_dl.metric(
                "Downloads",
                dl_current,
                delta=wow_delta(dl_current, dl_prev) if compare_previous else None,
                help="App Store downloads in this period (via App Store Connect API)."
            )'''

if old not in content:
    # Try with different dash character
    old2 = '            col_dl.metric("Downloads", "\u2014", help="Placeholder — add data source.")'
    if old2 in content:
        old = old2
    else:
        # Try finding it
        for i, line in enumerate(content.split('\n')):
            if 'col_dl.metric' in line and 'Downloads' in line:
                old = line
                print(f"Found at line {i+1}: {repr(old)}")
                # Replace just this line
                new = '''            # Downloads from App Store Connect
            dl_result = qdf(
                "SELECT COALESCE(SUM(downloads), 0) AS dl FROM fct_appstore_daily "
                "WHERE report_date >= ? AND report_date <= ?",
                [start_week, end_week + timedelta(days=6)])
            dl_current = safe_int(dl_result["dl"].iloc[0]) if len(dl_result) > 0 else 0
            if compare_previous:
                dl_prev_result = qdf(
                    "SELECT COALESCE(SUM(downloads), 0) AS dl FROM fct_appstore_daily "
                    "WHERE report_date >= ? AND report_date <= ?",
                    [prev_start, prev_week + timedelta(days=6)])
                dl_prev = safe_int(dl_prev_result["dl"].iloc[0]) if len(dl_prev_result) > 0 else 0
            else:
                dl_prev = None
            col_dl.metric(
                "Downloads",
                dl_current,
                delta=wow_delta(dl_current, dl_prev) if compare_previous else None,
                help="App Store downloads in this period (via App Store Connect API)."
            )'''
                break
        else:
            print("ERROR: Could not find Downloads placeholder")
            exit(1)

content = content.replace(old, new, 1)

# Also update the explanation text
old_expl = '**Downloads / Ad spend** are placeholders — once connected, they let you see acquisition cost alongside engagement.'
new_expl = '**Downloads** are pulled from App Store Connect daily. **Ad spend** is still a placeholder.'
if old_expl in content:
    content = content.replace(old_expl, new_expl, 1)

with open(path, "w") as f:
    f.write(content)
print("Dashboard patched successfully")
