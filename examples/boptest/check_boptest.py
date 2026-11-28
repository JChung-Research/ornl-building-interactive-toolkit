# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0
"""Pass/fail check of the two BOPTEST cases on a running ORBIT stack.

Run inside the ORBIT Compose network (see docker-compose.tools.yml, service `check`).
It checks, for BESTEST Air and BESTEST Hydronic:

  1. BOPTEST answers at BOPTEST_URL.
  2. Readings from the test case arrive in InfluxDB (the dashboard's data source).
  3. A command written through the UI gateway (the path the dashboard uses) reaches
     BOPTEST and comes back as the test case's reported input value. The value from
     before the check is then written back through the gateway.

and that the web application serves the operator UI.
"""
import json
import os
import sys
import time

import requests
from influxdb import InfluxDBClient

BOPTEST_URL = os.environ.get("BOPTEST_URL", "http://host.docker.internal:8000").rstrip("/")
GATEWAY = os.environ.get("GATEWAY_URL", "http://ui:8443")
WEB_APP = os.environ.get("WEB_APP_URL", "http://app:3000")
WAIT_MINUTES = float(os.environ.get("WAIT_MINUTES", "15"))
CASES = {
    # case id: (unit config written by the converter, command used for the round trip)
    "bestest_air": ("/repo/web-app/configs/config_BOPTEST-BESTEST-Air-bestest_air.config", "SupplyAirSetpoint"),
    "bestest_hydronic": ("/repo/web-app/configs/config_BOPTEST-BESTEST-Hydronic-bestest_hydronic.config", "SupplyHeaterSetpoint"),
}
influx = InfluxDBClient(host=os.environ.get("INFLUXDB_HOST", "influxdb"), port=8086, username="admin", password="admin")
results = []


def report(name, ok, detail):
    results.append((name, ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}", flush=True)


# The readings carry BOPTEST's simulated time (ui_gateway.py): Jan 1 of BOPTEST_SIM_YEAR (2019 by default) plus the
# `time` that BOPTEST returns, so the stamps lie in the past. The gateway's stepped clock or wall clock applies only to
# data without `time`. So the check does not compare time stamps with the wall clock; it only looks at their order.
def latest(case):
    """Latest value and time of every variable written for a case."""
    q = f'SELECT last("value") FROM "{case}" GROUP BY "name"'
    out = {}
    for (meas, tags), rows in influx.query(q, database=case).items():
        for row in rows:
            out[tags["name"]] = (row["last"], row["time"])
    return out


def count(case):
    q = f'SELECT count("value") FROM "{case}"'
    pts = list(influx.query(q, database=case).get_points())
    return pts[0]["count"] if pts else 0


# 1. BOPTEST
try:
    r = requests.get(f"{BOPTEST_URL}/version", timeout=10)
    report("BOPTEST reachable", r.ok, f"{BOPTEST_URL}/version -> {r.status_code} {r.text.strip()[:80]}")
except Exception as exc:
    report("BOPTEST reachable", False, f"{BOPTEST_URL}: {exc}")

# 2. Readings arrive
deadline = time.time() + WAIT_MINUTES * 60
counts = {}
while time.time() < deadline:
    try:
        counts = {case: count(case) for case in CASES}
    except Exception as exc:
        counts = {case: 0 for case in CASES}
        print(f"  waiting for InfluxDB data ({exc.__class__.__name__})", flush=True)
    if all(n >= 20 for n in counts.values()):
        break
    print(f"  waiting for data: {counts}", flush=True)
    time.sleep(30)
for case in CASES:
    snap = latest(case) if counts.get(case) else {}
    shown = ", ".join(f"{k}={v[0]:.2f}" if isinstance(v[0], (int, float)) else f"{k}={v[0]}" for k, v in sorted(snap.items()))
    report(f"{case}: readings in InfluxDB", counts.get(case, 0) >= 20, f"{counts.get(case, 0)} values stored; latest: {shown}")

def write_back(body, command, old):
    """Post the round trip's body again with the command at its value from before the check.

    Returns None when the gateway accepted it, otherwise the reason. It does not wait for BOPTEST.
    """
    body["params"]["data"][command] = old
    try:
        r = requests.post(f"{GATEWAY}/gs", json=body, timeout=15)
        if r.ok and r.json().get("status") == 200:
            return None
        return f"gateway answered {r.status_code} {r.text[:200]}"
    except Exception as exc:
        return f"{exc.__class__.__name__}: {exc}"


# 3. Command round trip through the UI gateway. Afterwards the value read before the check is written back, so
# that the run goes on with the room's own value; the readings show the raised value for a few steps.
for case, (unit_file, command) in CASES.items():
    accepted = None   # (body, old value) once the gateway has accepted the raised value
    try:
        unit = json.load(open(unit_file, encoding="utf-8"))
        snap = latest(case)
        # The unit's configured setpoints, with the command raised by 2 (or lowered, near the top of the range). The
        # zone setpoints come from the configuration, not from the latest readings: a reading may be an unoccupied
        # value, and the gateway would then keep it as the occupied setpoint.
        data = dict(unit.get("default_setpoints", {}))
        old = snap[command][0]
        new = round(old + 2.0 if old < 80 else old - 2.0, 1)
        data[command] = new
        body = {"jsonrpc": "2.0", "id": f"manager.{case}", "method": "set_temperature_setpoints",
                "params": {"authentication": True, "data": data}}
        newest_before = snap[command][1]   # time stamp of the newest reading of the command before it is sent
        r = requests.post(f"{GATEWAY}/gs", json=body, timeout=15)
        if not (r.ok and r.json().get("status") == 200):
            report(f"{case}: command round trip", False, f"gateway answered {r.status_code} {r.text[:200]}")
            continue
        accepted = (body, old)
        seen = None
        for _ in range(16):   # up to 8 minutes, polled every 30 s; one BOPTEST step per heartbeat (5 s in boptest_YAML-config.yml)
            time.sleep(30)
            q = (f'SELECT "value" FROM "{case}" WHERE "name"=\'{command}\' '
                 f"AND time > '{newest_before}'")
            values = [p["value"] for p in influx.query(q, database=case).get_points()]
            match = [v for v in values if abs(v - new) <= 0.2]
            if match:
                seen = match[0]
                break
        ok = seen is not None
        detail = (f"{command} {old:.1f} -> {new:.1f} °F written via {GATEWAY}/gs; "
                  + (f"BOPTEST reported {seen:.2f} °F back" if ok else "value never came back from BOPTEST"))
    except Exception as exc:
        ok, detail = False, f"{exc.__class__.__name__}: {exc}"
    if accepted is not None:
        error = write_back(accepted[0], command, accepted[1])
        if error is None:
            detail += f"; restored to {accepted[1]:.1f} °F"
        else:
            ok = False
            detail += f"; restoring {accepted[1]:.1f} °F failed: {error}"
    report(f"{case}: command round trip", ok, detail)

# 4. Operator UI is served
try:
    page = requests.get(f"{WEB_APP}/", timeout=15)
    script = next((part.split('"')[0] for part in page.text.split('src="/')[1:] if part.startswith("static/js/main")), None)
    js = requests.get(f"{WEB_APP}/{script}", timeout=15) if script else None
    report("web UI served", page.ok and js is not None and js.ok,
           f"GET / -> {page.status_code}; {script} -> {js.status_code if js is not None else 'not referenced'}")
except Exception as exc:
    report("web UI served", False, f"{WEB_APP}: {exc}")

failed = [name for name, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed" + (f"; failed: {', '.join(failed)}" if failed else ""))
sys.exit(1 if failed else 0)
