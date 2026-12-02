# ORNL Building Interactive Toolkit (ORBIT)

**ORBIT** is an open-source, scalable software platform for **building energy management (BEM) in small and medium-sized commercial
buildings (SMCBs)** — the segment that makes up the large majority of U.S. commercial buildings yet remains widely underserved by affordable, interoperable BEM tooling.

Built on PNNL's **VOLTTRON™** middleware and AEMS framework and substantially extended
at **Oak Ridge National Laboratory**, ORBIT provides:

- **Vendor-agnostic device integration** over open protocols such as **Modbus** — no proprietary lock-in;
- a configuration-driven **web application** for real-time monitoring, time-series visualization, and supervisory control; and
- **automated configuration** — a unified YAML (and Brick Schema) converter that generates each building's config files from a single semantic building model,

all containerized with Docker Compose for consistent deployment.

## v0.2.0: web interface, BOPTEST example deployment and fixes

Release **v0.2.0** adds to v0.1.0:
- **A web interface.** The Overview page is a grid and list of the building units, and the Dashboard has its campus tabs back. The menu is *Home | Overview | Dashboard | Account | Log | Info*, without the Units and ILC pages.
- **A BOPTEST example deployment.** Two BOPTEST test cases, BESTEST Air and BESTEST Hydronic, run through the whole system: BOPTEST, the middleware and the web app. [`BOPTEST_EXAMPLE.md`](BOPTEST_EXAMPLE.md) shows how to test-deploy it, with a pass/fail check, `examples/boptest/check_boptest.py`.
- **A Brick example.** The configuration converter on the Brick model `bldg27`, compared byte for byte with the committed output ([`configuration-converter/README.md`](configuration-converter/README.md#brick-example-bldg27)).
- **Fixes** needed to run the stack from a fresh clone: container env files, the UI build, the middleware image, a port clash, the BOPTEST URL and the point mapping.

It ships configuration for these examples only; no field-site configuration or measured data.

## Architecture

| Component | Path | Stack | Role |
|-----------|------|-------|------|
| Web application | [`web-app/`](web-app/) | Next.js + React | Dashboard, API, auth, orchestration |
| ↳ Web server | [`web-app/web-server/`](web-app/web-server/) | Next.js, Prisma, GraphQL, Docker | Server, database, GraphQL API |
| ↳ Web client | [`web-app/web-client/`](web-app/web-client/) | React, Docker | Operator UI |
| Middleware | [`middleware/`](middleware/) | VOLTTRON, Docker | Platform, agents, server UI |
| Device servers | [`device-servers/`](device-servers/) | Python, Docker | Device drivers (ecobee thermostats, Modbus power meter) |
| Configuration converter | [`configuration-converter/`](configuration-converter/) | Python | Unified YAML / Brick Schema → per-building config files |

## Repository layout

```
orbit/
├── docker-compose.yml       Top-level stack — `include`s the components below
├── BOPTEST_EXAMPLE.md       Guide: test-deploy the whole system with BOPTEST
├── web-app/                 Web application
│   ├── web-server/             Next.js backend + API
│   ├── web-client/             React operator UI
│   ├── docker/                 Compose orchestration (proxy, certs, db…)
│   └── configs/                Building unit configs (written by `configure`)
├── middleware/               VOLTTRON platform, agents, server UI
├── device-servers/           Device drivers (ecobee thermostats, Modbus power meter)
├── configuration-converter/  Unified YAML / Brick Schema → per-building configs
└── examples/
    ├── boptest/                BOPTEST example: configuration, configure + check helpers
    └── config-files/           Sample converter inputs and generated configs
```

## Getting started

The whole platform runs as a **single Compose project (`orbit`)** from the repo
root — middleware, device servers, and the web app share one network,
so services reach each other by name.

```bash
# 1. Provide the web app's secrets (database password, SSO, profiles, …).
cp web-app/.env.example web-app/.env        # then edit
#    Set COMPOSE_PROFILES=proxy in that file to enable the Traefik HTTPS proxy.

# 2. Generate the site configuration with the configuration converter, and build the UI.
#    For the BOPTEST example this is BOPTEST_EXAMPLE.md, steps 3-4.

# 3. Build and start the whole stack from the repo root. The container env files take
#    their values from web-app/.env, so pass it explicitly.
docker compose --env-file web-app/.env build
docker compose --env-file web-app/.env up -d
```

Instead of passing `--env-file`, you can set `COMPOSE_ENV_FILES=web-app/.env` once in the shell.

> Each component can also be built and run independently from its own folder.

## Use ORBIT with your building

This release supports ecobee thermostats and a Modbus power meter. The sample `SampleCampus` / `SampleBuilding` with `Room101` and `Room102` in [`examples/config-files/example_YAML-config.yml`](examples/config-files/example_YAML-config.yml) shows the setup.

1. **Copy and edit the sample YAML.** Keep a `building unit` system per room, and the two entries under `volttron` → `agent info`: `ecobee_init` at `http://ecobee:5005` and `modbus_init` at `http://modbus:5008`, both with the same `campus`.
2. **Fill in your devices.**
   - ecobee: `client_id` and `client_secret` in `get_credential()` of `device-servers/ecobee.py`, and `activate_get_point` / `activate_set_point` in `device-servers/server_ecobee_thermostat.py`. Both flags are `False` in the release, so the server answers with an empty reading.
   - Room map: copy `middleware/init/room_id.example.csv` to `room_id.csv` (ignored by git), with each thermostat's ecobee id and its room name.
   - Power meter: copy `device-servers/modbus_meters.example.json` to `modbus_meters.json` (ignored by git), set the meter's address, circuits and rooms, and mount it into the `modbus` service at `/app/modbus_meters.json` (format: [`device-servers/modbus_meters.example.json`](device-servers/modbus_meters.example.json)).
3. **Run the converter** on your YAML ([`configuration-converter/README.md`](configuration-converter/README.md)), place its outputs where [`examples/boptest/configure.sh`](examples/boptest/configure.sh) places them for BOPTEST, and set `SETUP_FILES` in `web-app/.env` to your unit configs.
4. **Select the sample mapping.** In `middleware/docker-compose.yml`, add to the `ui` service's `environment`: `DATA_MAPPING_FILE: /app/ui_config/data_mapping_sample.json` and `DEFAULT_BUILDING: <your campus>`.
5. **Start with the device servers:** `COMPOSE_PROFILES=devices docker compose --env-file web-app/.env up -d --build`.

- **One kind of building per deployment:** BOPTEST or a real building, not both together. The two mappings use the same variable names for different points.
- **What was checked:** the sample's converter outputs, both device servers starting and failing cleanly without devices or credentials, and the UI gateway storing the readings of a power-meter post. No real ecobee thermostat or Modbus meter was reached.

## Provenance / Attribution

This project is **derived from PNNL's [`volttron-pnnl-aems`](https://github.com/VOLTTRON/volttron-pnnl-aems)**, licensed under **Apache-2.0**,
© **Battelle Memorial Institute**. It has been substantially modified and extended at
**Oak Ridge National Laboratory (UT-Battelle, LLC)**.

In accordance with Apache-2.0 §4, the original Battelle copyright and notices are **retained**; UT-Battelle modifications are marked and added alongside them. See [`NOTICE`](NOTICE) for the full attribution and the U.S. Government disclaimer.

### What's different from upstream

ORNL's contributions on top of the upstream AEMS web application include:

- **Operator web client** with configuration-driven dashboards and customizable real-time data visualization ([`web-app/web-client/`](web-app/web-client/));
- **Device servers** exposing ecobee thermostats and Modbus power meters over REST / Modbus ([`device-servers/`](device-servers/));
- **Configuration converter** — a single YAML (or Brick Schema) specification that generates every building's config files, replacing manual multi-file setup ([`configuration-converter/`](configuration-converter/));
- **Top-level Docker Compose orchestration** that runs the whole stack as one project on a shared network.

## License

Licensed under the **Apache License, Version 2.0** — see [`LICENSE`](LICENSE).

`SPDX-License-Identifier: Apache-2.0`

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Contributions are accepted under Apache-2.0.

## Acknowledgements

This project is developed at **Oak Ridge National Laboratory** in collaboration with **Pacific Northwest National Laboratory**, with funding from the **U.S. Department of Energy Building Technologies Office**, and aims to provide low-cost, user-centric, and interoperable software that enables scalable building energy management systems for small and medium-sized commercial buildings.

## Release

- ORNL Software Registration System (SRS) number: `ORNL-CODE-004110`
- DOE CODE DOI: [https://doi.org/10.11578/dc.20261028.1](https://doi.org/10.11578/dc.20261028.1)
- Releases: `v0.1.0` (the first public code) and `v0.2.0` (web interface, BOPTEST example deployment, real-building samples and fixes)
