#!/usr/bin/env python3
"""Fix defaults: 4-week timeframe, exclude_me on, freshness as timestamp."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

changes = 0

# 1) Default time range to "Last 4 weeks" (index=0)
OLD = '            index=1,\n            key="time_range",'
NEW = '            index=0,\n            key="time_range",'
if OLD in text:
    text = text.replace(OLD, NEW, 1)
    changes += 1
    print("[1] Default time range → Last 4 weeks")

# 2) Default exclude_me to True
OLD2 = 'exclude_me = st.sidebar.toggle("Exclude me (imknzy)", value=False,'
NEW2 = 'exclude_me = st.sidebar.toggle("Exclude me (imknzy)", value=True,'
if OLD2 in text:
    text = text.replace(OLD2, NEW2, 1)
    changes += 1
    print("[2] Exclude me → default True")

# 3) Replace freshness function to show actual time
OLD3 = '''def get_data_freshness():
    try:
        df = con.execute("SELECT pipeline_run_ts, max_week_start_loaded FROM analytics_meta LIMIT 1").df()
        if len(df) > 0 and pd.notna(df["pipeline_run_ts"].iloc[0]):
            last_updated = pd.Timestamp(df["pipeline_run_ts"].iloc[0])
            now = pd.Timestamp.now()
            diff = now - last_updated
            if diff.total_seconds() < 3600:
                return f"{int(diff.total_seconds() / 60)}m ago"
            elif diff.total_seconds() < 86400:
                return f"{int(diff.total_seconds() / 3600)}h ago"
            else:
                return f"{int(diff.total_seconds() / 86400)}d ago"
    except Exception:
        pass
    manifest_dir = "/data/analytics/manifests"
    try:
        manifests = glob.glob(f"{manifest_dir}/manifest_*.json")
        if not manifests:
            return "Unknown"
        latest = max(manifests, key=os.path.getmtime)
        mtime = os.path.getmtime(latest)
        last_updated = pd.Timestamp.fromtimestamp(mtime)
        now = pd.Timestamp.now()
        diff = now - last_updated
        if diff.total_seconds() < 3600:
            return f"{int(diff.total_seconds() / 60)}m ago"
        elif diff.total_seconds() < 86400:
            return f"{int(diff.total_seconds() / 3600)}h ago"
        else:
            return f"{int(diff.total_seconds() / 86400)}d ago"
    except Exception:
        return "Unknown"'''

NEW3 = '''def get_data_freshness():
    try:
        df = con.execute("SELECT pipeline_run_ts, max_week_start_loaded FROM analytics_meta LIMIT 1").df()
        if len(df) > 0 and pd.notna(df["pipeline_run_ts"].iloc[0]):
            last_updated = pd.Timestamp(df["pipeline_run_ts"].iloc[0])
            return last_updated.strftime("%b %d, %I:%M %p")
    except Exception:
        pass
    manifest_dir = "/data/analytics/manifests"
    try:
        manifests = glob.glob(f"{manifest_dir}/manifest_*.json")
        if not manifests:
            return "Unknown"
        latest = max(manifests, key=os.path.getmtime)
        mtime = os.path.getmtime(latest)
        last_updated = pd.Timestamp.fromtimestamp(mtime)
        return last_updated.strftime("%b %d, %I:%M %p")
    except Exception:
        return "Unknown"'''

if OLD3 in text:
    text = text.replace(OLD3, NEW3, 1)
    changes += 1
    print("[3] Freshness → actual timestamp")

with open(path, 'w') as f:
    f.write(text)
print(f"\nDone: {changes} patches applied")
