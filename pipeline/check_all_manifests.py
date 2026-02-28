import json, glob, os
manifests = sorted(glob.glob("/data/analytics/manifests/manifest_*.json"), key=os.path.getmtime, reverse=True)
for mf in manifests[:5]:
    print(f"\n=== {os.path.basename(mf)} ===")
    with open(mf) as f:
        m = json.load(f)
    print(f"  overall_ok: {m.get('overall_ok')}")
    errs = m.get("errors", [])
    if errs:
        print(f"  errors: {len(errs)}")
        for e in errs:
            print(f"    - {e.get('table')}: {e.get('error','')[:100]}")
    failed = [t for t, info in m.get("tables", {}).items() if info.get("status") != "ok"]
    if failed:
        print(f"  FAILED tables: {failed}")
    else:
        print(f"  All tables OK ({len(m.get('tables', {}))} tables)")
