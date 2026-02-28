#!/usr/bin/env python3
import os, time, jwt, requests, zipfile, io

BASE = "https://api.appstoreconnect.apple.com"
BUNDLE_ID = "com.sevenly.app"

KEY_ID = os.environ["ASC_KEY_ID"]
ISSUER_ID = os.environ["ASC_ISSUER_ID"]
PK_PATH = os.environ["ASC_PRIVATE_KEY_PATH"]

with open(PK_PATH) as f:
    pk = f.read()


def token() -> str:
    now = int(time.time())
    return jwt.encode(
        {"iss": ISSUER_ID, "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
        pk,
        algorithm="ES256",
        headers={"alg": "ES256", "kid": KEY_ID, "typ": "JWT"},
    )


def req(method: str, path: str, **kwargs) -> requests.Response:
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token()}"
    return requests.request(method, BASE + path, headers=headers, timeout=30, **kwargs)


def main():
    # Find app id
    r = req(
        "GET",
        "/v1/apps",
        params={"filter[bundleId]": BUNDLE_ID, "fields[apps]": "name,bundleId", "limit": 50},
    )
    print("apps status", r.status_code)
    print(r.text[:400])
    r.raise_for_status()
    data = r.json().get("data", [])

    if not data:
        r = req("GET", "/v1/apps", params={"limit": 50, "fields[apps]": "name,bundleId"})
        r.raise_for_status()
        data = r.json().get("data", [])

    app = None
    for a in data:
        attrs = a.get("attributes") or {}
        if attrs.get("bundleId") == BUNDLE_ID or attrs.get("bundleID") == BUNDLE_ID:
            app = a
            break
    if not app:
        raise SystemExit(f"Could not find app for bundleId={BUNDLE_ID}")
    app_id = app["id"]
    print("app_id", app_id, "name", (app.get("attributes") or {}).get("name"))

    # Ensure ongoing request exists
    r = req(
        "GET",
        f"/v1/apps/{app_id}/analyticsReportRequests",
        params={"filter[accessType]": "ONGOING,ONE_TIME_SNAPSHOT", "fields[analyticsReportRequests]": "accessType"},
    )
    print("requests status", r.status_code)
    print(r.text[:400])
    r.raise_for_status()
    reqs = r.json().get("data", [])
    access_types = [(x.get("attributes") or {}).get("accessType") for x in reqs]
    print("existing accessTypes", access_types)

    if "ONGOING" not in access_types:
        payload = {
            "data": {
                "type": "analyticsReportRequests",
                "attributes": {"accessType": "ONGOING"},
                "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
            }
        }
        cr = req("POST", "/v1/analyticsReportRequests", json=payload)
        print("create ongoing", cr.status_code, cr.text[:200])
        cr.raise_for_status()

    # Pick request id
    r = req(
        "GET",
        f"/v1/apps/{app_id}/analyticsReportRequests",
        params={"filter[accessType]": "ONGOING,ONE_TIME_SNAPSHOT", "fields[analyticsReportRequests]": "accessType"},
    )
    r.raise_for_status()
    reqs = r.json().get("data", [])
    ongoing = [x for x in reqs if (x.get("attributes") or {}).get("accessType") == "ONGOING"]
    rr_id = (ongoing[0]["id"] if ongoing else reqs[0]["id"])
    print("using reportRequest id", rr_id)

    # List reports
    r = req(
        "GET",
        f"/v1/analyticsReportRequests/{rr_id}/reports",
        params={"limit": 200, "fields[analyticsReports]": "name,category"},
    )
    print("reports status", r.status_code)
    print(r.text[:400])
    r.raise_for_status()
    reports = r.json().get("data", [])
    print("report count", len(reports))
    for rep in reports[:40]:
        attrs = rep.get("attributes") or {}
        print("-", attrs.get("category"), attrs.get("name"))

    dl = [rep for rep in reports if "Download" in ((rep.get("attributes") or {}).get("name") or "")]
    if not dl:
        raise SystemExit("No downloads report found")
    rep = dl[0]
    rep_id = rep["id"]
    print("downloads report id", rep_id, "name", (rep.get("attributes") or {}).get("name"))

    # Instances
    r = req("GET", f"/v1/analyticsReports/{rep_id}/instances", params={"limit": 50})
    print("instances status", r.status_code)
    print(r.text[:400])
    r.raise_for_status()
    instances = r.json().get("data", [])
    print("instances", len(instances))
    for inst in instances[:10]:
        print(" instance id", inst["id"], "attrs", inst.get("attributes"))
    if not instances:
        raise SystemExit("No instances")
    inst_id = instances[0]["id"]

    # Segments
    r = req(
        "GET",
        f"/v1/analyticsReportInstances/{inst_id}/segments",
        params={"limit": 3, "fields[analyticsReportSegments]": "url,checksum,sizeInBytes"},
    )
    print("segments status", r.status_code)
    print(r.text[:400])
    r.raise_for_status()
    segs = r.json().get("data", [])
    print("segments", len(segs))
    if not segs:
        raise SystemExit("No segments")
    url = (segs[0].get("attributes") or {}).get("url")
    print("segment url", url)

    zr = requests.get(url, timeout=60)
    print("zip download", zr.status_code, "bytes", len(zr.content))
    zr.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(zr.content))
    print("zip files", z.namelist())
    raw = z.read(z.namelist()[0]).decode("utf-8", errors="replace")
    print("first lines:")
    for l in raw.splitlines()[:10]:
        print(l[:300])


if __name__ == "__main__":
    main()

