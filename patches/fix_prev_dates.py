#!/usr/bin/env python3
"""Fix previous-period dates for week-based range: non-overlapping block before current."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

old = """        if compare_previous:
            prev_week = end_week - timedelta(days=7)
            prev_start = start_week - timedelta(days=7)
        else:
            prev_week = end_week
            prev_start = start_week
        through_caption = f"Through week of {end_week}" """

new = """        if compare_previous:
            prev_week = start_week - timedelta(days=7)
            prev_start = start_week - timedelta(days=7 * window_weeks)
        else:
            prev_week = end_week
            prev_start = start_week
        through_caption = f"Through week of {end_week}" """

if old not in text:
    print("Block not found")
    exit(1)
text = text.replace(old, new, 1)
with open(path, "w") as f:
    f.write(text)
print("Fixed: previous period is now the non-overlapping block of same length before current.")
