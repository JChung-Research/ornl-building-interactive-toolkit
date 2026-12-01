# ORBIT — Device Servers

Lightweight HTTP/Modbus device drivers that expose building equipment (thermostats, power meters) as simple REST endpoints for the agents
to poll. Part of the **ORBIT** platform — see the [root README](../README.md)
for the overall architecture.

## Where it fits

Each driver is a small Flask service that talks to a physical (or simulated) device
and serves its readings/controls over HTTP. The `InterfaceAgent`
(`middleware/`) reaches these by **service name** on the shared
`orbit` Compose network — e.g. `http://ecobee:5005`.

| Service | Port | Driver | Device |
|---------|------|--------|--------|
| `ecobee` | 5005 | `server_ecobee_thermostat.py` | ecobee thermostats |
| `modbus` | 5008 | `server_modbus_power_meter.py` | power meter (Modbus) |

## Modbus power meter

`server_modbus_power_meter.py` reads its meters from the JSON file named by `MODBUS_METERS_FILE` (default `/app/modbus_meters.json` in the container), in the format of [`modbus_meters.example.json`](modbus_meters.example.json):
- each meter has a `name`, a `host`, an optional `port` (default 502), the `circuits` to read, and optional `rooms` that name circuits;
- copy the example to `modbus_meters.json` (ignored by git) and mount it into the `modbus` service, for example `./modbus_meters.json:/app/modbus_meters.json:ro`;
- without the file the server starts, and every read answers with status 503 and the reason.

## Run

Normally launched with the whole platform from the repository root (the root
`docker-compose.yml` includes this folder, so the drivers share one network with
the agents that poll them):

```bash
docker compose up -d            # from the repo root
```

Each `Dockerfile.<driver>` builds its service (`orbit-ecobee`, `orbit-modbus`).

## Provenance

ORNL-original components. `SPDX-License-Identifier: Apache-2.0`,
Copyright UT-Battelle, LLC — see the root [`NOTICE`](../NOTICE) and [`LICENSE`](../LICENSE).
