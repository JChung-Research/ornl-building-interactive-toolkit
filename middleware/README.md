# ORBIT — Middleware

The agent layer of **ORBIT**: it connects building equipment, or a BOPTEST simulation, to the web application and the time-series historian. See the [root README](../README.md) for the overall architecture.

## How it works

For each device or data source, an **Interface/Recv agent pair** moves the data:
1. The **InterfaceAgent** polls the source, a [device server](../device-servers/) or a BOPTEST test case, and publishes the readings on a VOLTTRON topic.
2. The **RecvAgent** forwards them to the **UI gateway**, which names the points, writes them to InfluxDB and serves them to the web app.
3. The gateway answers with the current control values, which flow back to the InterfaceAgent and are applied on its next poll.

## Components

- **Agents** ([`agents/`](agents/)): InterfaceAgent, RecvAgent, and WeatherAgent (outdoor weather; not used by the BOPTEST example).
- **Controllers** ([`init/`](init/)), loaded by name from the agent configs: `control_init` for BOPTEST's web API (the repository contains no BOPTEST code), `ecobee_init` and `modbus_init` for the device servers, `weather_init`, and `ui_init`, the RecvAgent's callback to the gateway.
- **UI gateway** ([`init/ui_gateway.py`](init/ui_gateway.py)): a Flask server; port 5100 serves the agents, port 8443 the web server (JSON-RPC at `/gs`, login at `/auth`).
- **Configuration:** the agent configs in [`agent_config/`](agent_config/) and install scripts in [`scripts/`](scripts/), written by the [configuration converter](../configuration-converter/); the VOLTTRON settings in [`middleware_config/config`](middleware_config/config); the point mapping in [`ui_config/data_mapping.json`](ui_config/data_mapping.json).

## Services

`docker-compose.yml` defines three services. They publish no host ports and are reached by name on the Compose network.

| Service | Role | Internal ports |
|---|---|---|
| `middleware` | VOLTTRON platform and agents | 5000 (`/ping` health check) |
| `ui` | UI gateway | 5100, 8443 |
| `influxdb` | historian (`influxdb:1.8`); data in `./influxdb-data` | 8086 |

At start, `start.sh` installs every Interface/Recv pair that has a config in `agent_config/`, receivers first, and logs `installed N agent(s)` (4 for the BOPTEST example). The agent configs are copied into the `middleware` image, and `ui` reads the unit configs at startup: after running the converter again, rebuild `middleware` and restart `ui`.

## Settings

| Variable | Service | Default | Purpose |
|---|---|---|---|
| `BOPTEST_URL` | `middleware` | the agent configs' `url` | BOPTEST address |
| `DATA_MAPPING_FILE` | `ui` | `/app/ui_config/data_mapping.json` | point mapping; points not in it are dropped |
| `UNIT_CONFIG_DIR` | `ui` | `/app/unit_configs` (from `../web-app/configs`) | unit configs: time zone, schedule, default setpoints |
| `BOPTEST_SIM_YEAR` | `ui` | `2019` | year of BOPTEST's time stamps |
| `TIME_ACCELERATOR`, `TIME_STEP` | `ui` | `1`, `60` | stepped clock for readings without BOPTEST time |
| `ECOBEE_ROOM_ID_MAP` | `middleware` | `init/room_id.csv` (not shipped; see `init/room_id.example.csv`) | ecobee room-name map |
| `ECOBEE_SELECTED_ROOMS` | `middleware` | every room | ecobee rooms to read and control |
| `MODBUS_EXCLUDE` | `middleware` | none | power-meter entries to skip |

`BOPTEST_URL` is read from the shell or `.env`; add the others to the service's `environment` in `docker-compose.yml`.

## BOPTEST

`control_init` selects the test case, initializes it with one day of warm-up, sets the scenario (`peak_heat_day`, `highly_dynamic` electricity price) and a 300 s step, and then advances BOPTEST on every heartbeat with the current control values, converting temperatures between °F and K. Readings are stamped 1 January of `BOPTEST_SIM_YEAR` plus BOPTEST's `time`; each case has its own InfluxDB database (`bestest_air`, `bestest_hydronic`). At the end of the scenario the agent stops stepping and releases the test.

## Run only the middleware

```bash
cd middleware
docker compose build
BOPTEST_URL=http://host.docker.internal:8000 docker compose up -d
```

It needs the agent configs and scripts written by the converter. Normally the middleware runs with the whole platform from the repository root; see [`../BOPTEST_EXAMPLE.md`](../BOPTEST_EXAMPLE.md).

## Base image

`Dockerfile` builds on `senhuang/volttron:6.x`: Python 3.6.9 on Ubuntu 18.04 (both end-of-life), `linux/amd64` only (emulated on arm64), hosted on a personal Docker Hub account, with no Dockerfile to rebuild it. No VOLTTRON keystore is shipped; VOLTTRON creates one at first start.

## Provenance

The middleware and agents are derived from PNNL's `volttron-pnnl-aems` (PNNL, Apache-2.0) and carry `Modifications Copyright UT-Battelle, LLC`. The UI gateway and the device and controller components are ORNL-original. See the root [`NOTICE`](../NOTICE) and [`LICENSE`](../LICENSE).
