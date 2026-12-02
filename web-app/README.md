# ORBIT — Web Application

The operator-facing web application of the **ORBIT** platform — a configuration-driven dashboard for real-time monitoring, time-series visualization, and supervisory control of building energy systems, plus the API / auth / orchestration layer behind it. See the [root README](../README.md) for the overall architecture and motivation.

## Components

| Path | Stack | Role |
|------|-------|------|
| [`web-server/`](web-server/) | Next.js, Prisma, GraphQL (Apollo/Pothos), Postgres, Redis | Backend, database, GraphQL API, auth |
| [`web-client/`](web-client/) | React | Operator UI |
| [`docker/`](docker/) | Docker Compose | Orchestration (Traefik proxy, certs, db) |
| [`configs/`](configs/) | — | Site-specific building configs (unit configs, `site.json`, templates); not included — see its README |

**Data path:** the client sends control inputs to the server (API); the server mediates with the [middleware](../middleware/), persists configuration, users, and logs in **Postgres**, and buffers recent sensor/actuator data in a short-term **InfluxDB** store.


## Configuration files

| File | Tracked | Purpose |
|---|---|---|
| `.env.example` → the repository's `.env` | the template | Settings for this machine: project name, `APP_PORT`, the database password, proxy and TLS options, `COMPOSE_PROFILES`, the UI-gateway URLs and credentials (`CONFIG_*`), and the building units to load (`SETUP_FILES`). The configuration converter creates and updates the repository's `.env` from it (`docker env file`), or copy it there by hand. `.env` itself is never committed. |
| `docker/.env.app`, `.env.services`, `.env.init`, `.env.database` | yes | Environment of each container. They contain no secrets; every value is either fixed or taken from `.env` (`${VAR}`). |
| `docker/init/*.json` | yes | Seed data loaded by the `services` container at start, such as the login users (`20211103151730-system-user.json`, written by the converter). |
| `configs/*.config` | no | Building-unit configs written by the converter, mounted read-only into `services` as `/app/configs`. |
| `web-client/.env` | yes | Build-time defaults for the UI (`REACT_APP_*`). |
| `web-client/.env_client` | no | The converter's web-client settings. They override `.env` during the UI build. |

The container env files take their values from the repository's `.env`, which `docker compose` reads by itself when run from the repository root. When the web app runs alone from `web-app/`, `web-app/.env` takes that role (see *Run*).

Three settings have consequences elsewhere:
- **`DATABASE_PASSWORD`** is also placed into `DATABASE_URL`, so use letters and digits only.
- **`CONFIG_USERNAME`/`CONFIG_PASSWORD`** must stay `admin`/`admin`, the UI gateway's fixed demo login. Otherwise Room Control changes get HTTP 401.
- **`AUTHENTICATE=true`** (in `docker/.env.app`) turns on session checks. The session cookie is `Secure`, so open the app as `http://localhost:<APP_PORT>`.

## Building the UI

The web server serves the operator UI as static files from `web-server/public/`. `web-client/Dockerfile.build` builds them in Docker, so you need no Node.js on the host:

```bash
docker build -f web-app/web-client/Dockerfile.build \
  --output type=local,dest=web-app/web-server/public \
  web-app/web-client
```

- **Settings.** The build uses `web-client/.env`, overridden by `web-client/.env_client` if the converter has written one (copied in as `.env.production.local`).
- **Networks that inspect HTTPS.** The build skips the certificate check for its package downloads, as the other images do, so it needs no setting.
- **Order.** Build the UI **before** `docker compose build`, because the `app` image copies `web-server/public/` at build time.
- **Not tracked.** `web-server/public/` is build output, so only its README is tracked. A fresh clone serves no UI until this step has run.

## Ports

| Host port | Service | Setting |
|---|---|---|
| 3000 | `app` (UI and API) | `APP_PORT` |
| 5432 | `database` (Postgres, for debugging) | `DATABASE_PORT`. Containers always use 5432 internally. |
| 81, 443, 8080 | `proxy` (Traefik), only with `COMPOSE_PROFILES=proxy` | `TRAEFIK_PORT` for the dashboard |

The web server reaches the middleware's UI gateway inside the Compose network at `http://ui:8443` (`CONFIG_AUTH_URL`, `CONFIG_API_URL`). The gateway is not published on the host.

## Run

The whole platform normally runs as one Compose project from the repository root. See [`../BOPTEST_EXAMPLE.md`](../BOPTEST_EXAMPLE.md) for the complete sequence: converter, UI build, build and start.

```bash
cp web-app/.env.example .env      # or let the converter write it (`docker env file`); set DATABASE_PASSWORD
docker compose up -d              # from the repo root
```

To run just the web application:

```bash
cd web-app
cp .env.example .env                     # web-app/.env: this project's default env file
docker compose up -d                     # uses web-app/docker/ via the include wrapper
```

Here `web-app/.env` is the project's default env file, so the `docker/.env.*` values resolve without `--env-file` (checked with `docker compose config`).

Without the middleware, the dashboards show no sensor data.

> Prerequisites for local development: Node.js 20.x, Yarn, and Postgres 16.x. Per-component dev commands are in [`web-server/README.md`](web-server/README.md) and [`web-client/README.md`](web-client/README.md). Sensor collection requires the [middleware](../middleware/) to be running.

## Features

The ORNL operator UI contributes:

- **Sensor-data integration** — collects real-time sensor data from the middleware, stores it long-term, and relays it to the client.
- **Sensor-data visualization** — time-series data line charts, scatter plots, and box plots; users can add/remove charts and select variables.
- **Expanded building/control metadata** — broader building-system compatibility (variables below).

### Supported building & control variables

- `bldgType` / `operator` / `image` / `description` — building type, operator, unit image, description
- `supplyDuctPressure` — supply duct pressure setpoint (AHU)
- `coolingCoilValve` / `heatingCoilValve` — cooling/heating coil valve control signal (AHU)
- `coolingCoilPump` / `heatingCoilPump` — cooling/heating coil pump control signal (AHU)
- `supplyFanSpeed` — supply fan speed setpoint (AHU)
- `supplyAirSetpoint` / `supplyHeaterSetpoint` — supply air / heater temperature setpoints
- `outsideAirDamperPosition` / `returnAirDamperPosition` — damper position setpoints (AHU)
- `zoneDamperPosition` / `zoneReheatControl` — zone damper position / reheat control signal
- `zoneAirSetpoint` / `zoneAirCoolingSetpoint` / `zoneAirHeatingSetpoint` — zone air temperature setpoints
- `zoneOperativeCoolingSetpoint` / `zoneOperativeHeatingSetpoint` — zone operative temperature setpoints
- `controlStagePump` — integer signal to stage the pump on/off
- `hvacMode` (`auto`/`cooling`/`heating`) · `heatingMode` (`heating`/`off`) · `coolingMode` (`cooling`/`off`)

## Provenance

Derived from PNNL's `volttron-pnnl-aems` web application (the `web-server` and parts of `web-client` come from upstream's `app/` and `client/`, Apache-2.0, © Battelle Memorial Institute), substantially extended at ORNL. See the root [`NOTICE`](../NOTICE) and [`LICENSE`](../LICENSE).
