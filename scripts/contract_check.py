#!/usr/bin/env python3
"""Read-only contract checks for backend unification (step 3).

GET only. Compares live responses with docs/compatibility-map.json.
A mismatch is recorded and reported; nothing is auto-corrected, no
client is rebound, and no data is moved. Owner: Cory Miller,
QuickPrompt Solutions.

Usage: python3 scripts/contract_check.py [--json]
Exit: 0 when every check matches an expected status (and expected JSON
fields where declared), 1 on any mismatch or unreachable check.
"""
import json
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP_PATH = ROOT / "docs" / "compatibility-map.json"
TIMEOUT = 15


def load_map(path=MAP_PATH):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def check_one(check, opener=urllib.request.urlopen):
    if check.get("method", "GET") != "GET":
        return {**check, "ok": False, "error": "only GET checks are allowed"}
    req = urllib.request.Request(
        check["url"], headers={"User-Agent": "QPS-contract-check/1.0"}, method="GET"
    )
    def safe_read(resp):
        try:
            return resp.read(65536)
        except Exception:
            return b""

    try:
        with opener(req, timeout=TIMEOUT) as resp:
            status, body = resp.status, safe_read(resp)
    except urllib.error.HTTPError as err:
        status, body = err.code, safe_read(err)
    except Exception as err:  # unreachable is a recorded mismatch, not a crash
        return {**check, "ok": False, "status": None, "error": type(err).__name__}
    ok = status in check.get("expected_status", [200])
    detail = {}
    expected_json = check.get("expect_json") or {}
    if expected_json:
        try:
            payload = json.loads(body.decode("utf-8", "replace"))
        except Exception:
            payload = {}
        for key, want in expected_json.items():
            got = payload.get(key)
            detail[key] = got
            if got != want:
                ok = False
    return {**check, "ok": ok, "status": status, "observed_json": detail}


def run(checks=None, opener=urllib.request.urlopen):
    if checks is None:
        checks = load_map()["contract_checks"]
    return [check_one(c, opener=opener) for c in checks]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    results = run()
    passed = sum(1 for r in results if r["ok"])
    if "--json" in argv:
        print(json.dumps({"passed": passed, "total": len(results),
                          "results": results}, indent=2))
    else:
        for r in results:
            mark = "PASS" if r["ok"] else "MISMATCH"
            print(f"{mark} {r['id']} status={r.get('status')} "
                  f"expected={r.get('expected_status')}"
                  + (f" error={r['error']}" if r.get("error") else "")
                  + (f" known_gap={r['known_gap']}" if r.get("known_gap") else ""))
        print(f"{passed}/{len(results)} contract checks match the map")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
