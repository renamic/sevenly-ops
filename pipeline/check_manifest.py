import json, glob, os
manifests = sorted(glob.glob("/data/analytics/manifests/manifest_*.json"), key=os.path.getmtime, reverse=True)
if not manifests:
    print("No manifests found")
    exit()
latest = manifests[0]
print(f"Latest: {latest}")
with open(latest) as f:
    m = json.load(f)
print(f"overall_ok: {m.get('overall_ok')}")
errs = m.get("errors", [])
print(f"errors: {len(errs)}")
for e in errs:
    print(f"  - {e.get('table')}: {e.get('error','')[:120]}")
for t, info in m.get("tables", {}).items():
    if info.get("status") != "ok":
        print(f"FAILED: {t} - {info.get('status')}")
