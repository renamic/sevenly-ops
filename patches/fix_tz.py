#!/usr/bin/env python3
"""Fix freshness display to convert UTC to local time."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

OLD = '''def get_data_freshness():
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

NEW = '''def get_data_freshness():
    try:
        df = con.execute("SELECT pipeline_run_ts, max_week_start_loaded FROM analytics_meta LIMIT 1").df()
        if len(df) > 0 and pd.notna(df["pipeline_run_ts"].iloc[0]):
            last_updated = pd.Timestamp(df["pipeline_run_ts"].iloc[0])
            # pipeline_run_ts is stored in UTC; convert to server local time
            if last_updated.tzinfo is None:
                last_updated = last_updated.tz_localize("UTC")
            local_ts = last_updated.tz_convert("America/Edmonton")
            return local_ts.strftime("%b %d, %I:%M %p %Z")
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

assert OLD in text, "Freshness anchor not found"
text = text.replace(OLD, NEW, 1)

with open(path, 'w') as f:
    f.write(text)
print("Timezone fix applied")
