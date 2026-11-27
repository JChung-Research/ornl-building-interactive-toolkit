# BOPTEST example deployment (ORBIT v0.0.1)

This guide test-deploys the whole ORBIT system with two BOPTEST test cases. BOPTEST simulates the buildings, ORBIT's VOLTTRON middleware exchanges readings and commands with it, and the web application shows the data and sends setpoints back.

| What you run | What you get |
|---|---|
| BOPTEST test cases **BESTEST Air** and **BESTEST Hydronic**, connected to the full ORBIT stack (steps 1–7) | Live dashboards for both test cases. Setpoints written in ORBIT reach BOPTEST, and a script checks the result. |
| The configuration converter on the Brick model `bldg27` (step 8) | 17 zone configuration files, one per VAV zone |

You only need **Docker**: Python, Node.js and the build tools all run inside containers.

---

## 0. Prerequisites

| Item | Version | Notes |
|---|---|---|
| Docker Engine or Docker Desktop | with BuildKit (the default since Docker 23) | |
| Docker Compose | v2.20 or later | The `include:` directive needs 2.20. Check with `docker compose version`. |
| git | any | |
| Disk | about 15 GB free | |
| Memory | 8 GB or more for Docker | The web-server and client builds are the largest consumers. |
| Network | internet access during the first build | npm, PyPI, Docker Hub and GitHub |

**CPU architecture.** The VOLTTRON middleware image exists for `linux/amd64` only. On Apple Silicon or other arm64 hosts it runs under emulation (see [Troubleshooting](#apple-silicon-arm64)).

**Host ports used:**

| Port | Used by | Change in |
|---|---|---|
| 3000 | ORBIT web application | `APP_PORT` in `web-app/.env` |
| 5432 | ORBIT Postgres (published for debugging) | `DATABASE_PORT` in `web-app/.env` |
| BOPTEST web port | BOPTEST REST API | the BOPTEST Compose file |

The UI gateway, InfluxDB and the VOLTTRON container are not published on the host.

All commands below run from the root of the ORBIT clone. Commands for bash/zsh are shown; on Windows PowerShell, set environment variables with `$env:NAME = "value"` instead of `export NAME=value`.

## 1. Get the code

```bash
git clone --branch v0.0.1 https://github.com/JChung-Research/ornl-building-interactive-toolkit.git
cd ornl-building-interactive-toolkit
```

## 2. Start BOPTEST

Replace `<BOPTEST_TAG>` with the BOPTEST release you use, and `<BOPTEST_PORT>` with the host port of its `web` service.

```bash
git clone --branch <BOPTEST_TAG> https://github.com/ibpsa/project1-boptest.git ../project1-boptest
cd ../project1-boptest
docker compose up -d --scale worker=2 web worker provision
cd -
```

- **Two workers.** ORBIT runs both test cases at the same time, and each BOPTEST worker runs one test case.
- **First start.** `provision` loads the test cases into BOPTEST. Wait until it has exited (`docker compose ps -a` in the BOPTEST folder).
- **Check the API.** From the host:

```bash
curl http://localhost:<BOPTEST_PORT>/version
```

Then tell ORBIT where BOPTEST is. Containers reach the host as `host.docker.internal`:

```bash
export BOPTEST_URL=http://host.docker.internal:<BOPTEST_PORT>
```

`examples/boptest/boptest_YAML-config.yml` names `http://host.docker.internal:8000`. `BOPTEST_URL` overrides that URL in the middleware and in the checker, so you never need to edit the YAML for a different port.

## 3. Configure ORBIT for the two BOPTEST cases

**3.1 Create the web application's settings file.**

```bash
cp web-app/.env.example web-app/.env
```

Open `web-app/.env`. Set `DATABASE_PASSWORD` to a new value of letters and digits only. It is used only inside this stack, but it is also placed into a database URL, so characters such as `@ : / ? #` would break it.

Leave the other values as they are. In particular, keep `CONFIG_USERNAME=admin` and `CONFIG_PASSWORD=admin`. They are the UI gateway's fixed demo login, which is reachable only inside the Compose network. With any other value, setpoint changes made in the dashboard are rejected (HTTP 401).

**3.2 Choose the login password (optional).** The users who can log in are defined in `examples/boptest/boptest_YAML-config.yml` under `web server → system users`. All of them have the placeholder password `ChAnGe_ThIs_PaSsWoRd_0x2E`. Change it there now if you like.

**3.3 Run the configuration converter.** It turns `boptest_YAML-config.yml` into the files each service reads:

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm configure
```

It writes:

| File | Read by |
|---|---|
| `web-app/configs/config_BOPTEST-BESTEST-*.config` | the web server (building units) |
| `web-app/docker/init/20211103151730-system-user.json` | the web server (login users) |
| `web-app/web-client/.env_client` | the UI build (step 4) |
| `middleware/agent_config/{interface,recv}_config_bestest_*` | the middleware image (agent configurations) |
| `middleware/scripts/upgrade_{interface,rec}_bestest_*` | the middleware image (agent install scripts) |
| `middleware/middleware_config/config` | the middleware image (VOLTTRON platform settings) |

It prints the 14 files it generated, then the copies, and ends with:

```
'generated/middleware/scripts/upgrade_rec_bestest_hydronic' -> '/repo/middleware/scripts/upgrade_rec_bestest_hydronic'
--- done
```

The generated agent configurations use the topics `devices/BOPTEST/bestest_air/...` and `devices/BOPTEST/bestest_hydronic/...`.

> Run `configure` **before** step 5. The agent configurations and the UI settings are built into the images. If you change the YAML later, run `configure` again, then repeat steps 4 and 5.

## 4. Build the operator UI

The operator UI is a React application. This step builds it in a container and copies the static files into the web server:

```bash
docker build -f web-app/web-client/Dockerfile.build \
  --output type=local,dest=web-app/web-server/public \
  web-app/web-client
```

This writes `web-app/web-server/public/index.html`, `static/` and the other assets.

## 5. Build and start ORBIT

Pass `--env-file web-app/.env` on every `docker compose` command for the ORBIT stack. The web application's container settings take their values from that file; without it they are empty and the web app cannot start. Instead of passing the option, you can set `COMPOSE_ENV_FILES=web-app/.env` once in the shell.

Run these commands in the shell where you exported `BOPTEST_URL` (step 2). Otherwise the middleware uses the YAML's `http://host.docker.internal:8000`. Instead of exporting it, you can also add the line `BOPTEST_URL=...` to `web-app/.env`.

```bash
docker compose --env-file web-app/.env build
docker compose --env-file web-app/.env up -d
```

**What starts:**
- **Postgres and Redis**, plus a one-shot `init` container that runs the database migrations.
- **The web application:** `app` serves the UI and API; `services` runs the background tasks.
- **The middleware:** `middleware` is VOLTTRON with the agents, `ui` is the UI gateway, and `influxdb` stores the time series.

The device-server containers for real buildings are behind the Compose profile `devices` and do not start.

**Check that it is running:**

```bash
docker compose --env-file web-app/.env ps
docker compose --env-file web-app/.env logs middleware | grep -E "install|installed"
docker compose --env-file web-app/.env logs ui | tail -n 20
```

- **Middleware log:** within a few minutes of the start, it should show `installed 4 agent(s)`. `start.sh` waits 30 s for VOLTTRON, then installs the Interface/Recv agent pair for each test case.
- **UI gateway log:** it prints `Writing.. bestest_air` and `Writing.. bestest_hydronic` every 30 s.

**How the cases run.** Each Interface agent selects its BOPTEST test case, starts the scenario `peak_heat_day` with the `highly_dynamic` price profile, and then advances the simulation by 300 s every 30 s. Simulated time therefore runs 10 times faster than wall-clock time.

## 6. Log in and look at the dashboards

Open <http://localhost:3000>. Log in as `test-admin@example.com` with the password from step 3.2.

Use exactly `http://localhost:3000`, not a host name or LAN address. The session cookie is marked `Secure`, and browsers accept such a cookie over plain HTTP only from `localhost`. From another address the login appears to succeed, but the session is lost.


**What you should see:**

- **Overview.** The two BOPTEST buildings appear as tiles and in a sortable list.
- **BESTEST Air dashboard:**
  - Room Info shows the building description.
  - Room Monitoring shows three charts:
    - a line chart of zone air temperature with the heating and cooling setpoints;
    - a box plot of zone air temperature, split into occupied and unoccupied;
    - a scatter plot of heating power against zone air temperature.
  - Room Control has controls for supply fan speed, supply air setpoint and the zone cooling and heating setpoints.
- **BESTEST Hydronic dashboard:**
  - Room Monitoring shows three charts:
    - a line chart of the operative heating and cooling setpoints with heating power;
    - a scatter plot of heating power against operative temperature;
    - a box plot of operative temperature.
  - Room Control has controls for the pump stage, the supply heater setpoint and the operative cooling and heating setpoints, plus the configured weekly schedule (08:00–18:00 on weekdays).

The charts come from the `chart configs` blocks in `examples/boptest/boptest_YAML-config.yml`. They need some history before they fill; allow at least 30–60 minutes of running.

## 7. Run the automatic check

The script `examples/boptest/check_boptest.py` checks the deployment end to end:

1. BOPTEST answers at `BOPTEST_URL`.
2. Readings from both test cases arrive in InfluxDB, the dashboards' data source (at least 20 values in 15 minutes).
3. For each case, a command is written through the UI gateway the way the dashboard writes it (`SupplyAirSetpoint` for Air, `SupplyHeaterSetpoint` for Hydronic, ±2 °F). The check then waits until BOPTEST reports the new value back.
4. The web application serves the UI bundle.

It runs in a helper container on the ORBIT network:

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm check
```

- **BOPTEST URL.** The check uses the `BOPTEST_URL` from step 2. Export it again if you are in a new shell.
- **Network.** The check joins the network `orbit_default`, which is the network of the Compose project `orbit` started in step 5. If you started ORBIT under another project name (`COMPOSE_PROJECT_NAME` in `web-app/.env`, or `-p`), set `ORBIT_NETWORK=<project>_default`.
- **Runtime.** It takes a few minutes, at most about 30.

**Expected output** (values will differ):

```
[PASS] BOPTEST reachable: http://host.docker.internal:<BOPTEST_PORT>/version -> 200 ...
[PASS] bestest_air: readings in InfluxDB: ... values in the last 15 min; latest: ...
[PASS] bestest_hydronic: readings in InfluxDB: ... values in the last 15 min; latest: ...
[PASS] bestest_air: command round trip: SupplyAirSetpoint ... -> ... °F written via http://ui:8443/gs; BOPTEST reported ... °F back
[PASS] bestest_hydronic: command round trip: SupplyHeaterSetpoint ... -> ... °F written via http://ui:8443/gs; BOPTEST reported ... °F back
[PASS] web UI served: GET / -> 200; static/js/main.<hash>.js -> 200

6/6 checks passed
```

The exit code is 0 when every check passes and 1 otherwise.

## 8. Brick example: model `bldg27`

This case needs only the converter. Run it in a scratch folder, so that nothing is written into the clone:

```bash
mkdir -p /tmp/orbit-case2
cp configuration-converter/quickstart/brick_bldg27/quickstart_brick_bldg27.yml /tmp/orbit-case2/
curl -fsSL -o /tmp/orbit-case2/bldg27.ttl https://brickschema.org/ttl/mortar/bldg27.ttl
shasum -a 256 /tmp/orbit-case2/bldg27.ttl        # or: sha256sum
docker run --rm \
  -v "$PWD/configuration-converter:/converter:ro" \
  -v /tmp/orbit-case2:/work -w /work \
  python:3.11-slim sh -c "pip install -q pyyaml==6.0.2 rdflib==7.1.1 && python /converter/main.py -i quickstart_brick_bldg27.yml"
```

Then compare the output with the committed reference output:

```bash
diff -r /tmp/orbit-case2/unit configuration-converter/quickstart/brick_bldg27/unit && echo identical
```

This prints `identical`: the converter writes its output in a fixed order, so the 17 files match the committed ones byte for byte.

**Checksum.** The guide was tested on 2026-11-27 on Windows and on macOS. Both times `bldg27.ttl` was 34,085 bytes with SHA-256 `1b1016b5e6dbd1ea22640505c0385cab9cc67f3469c1eb238d1d5ef32a4a0432`.

**Expected result:**
- The converter writes 17 files `unit/config_Campus-bldg27-<zone>.config`, one for each VAV zone served by AHU `AC07`.
- The campus name `Campus` is the converter's default, because the Brick model has no campus.

The Brick model is maintained by the Brick consortium and may change. If the checksum differs from the one above, the output can differ too.

## 9. Stop and clean up

```bash
docker compose --env-file web-app/.env down -v           # ORBIT containers, network and named volumes
(cd ../project1-boptest && docker compose down -v)       # BOPTEST
```

**Files the steps left in the clone.** Bind mounts and generated files are not removed by `down -v`:

| Path | Created by |
|---|---|
| `middleware/influxdb-data/` | InfluxDB data (step 5) |
| `middleware/certs/` | the gateway's self-signed certificate (step 5) |
| `web-app/docker/certs/` | the web app's local certificates (step 5) |
| `web-app/configs/*.config`, `middleware/agent_config/*_bestest_*`, `middleware/scripts/upgrade_*_bestest_*`, `web-app/web-client/.env_client` | `configure` (step 3) |
| everything in `web-app/web-server/public/` except `README.md` | the UI build (step 4) |

All of these are ignored by git. List them with `git clean -ndX` (a dry run), then remove what you no longer need. Note that `git clean -fdX` would also delete `web-app/.env`. On Linux, the InfluxDB folder belongs to root: `sudo rm -rf middleware/influxdb-data`.

One tracked file also changes: `configure` replaces the example users in `web-app/docker/init/20211103151730-system-user.json` with the users from `boptest_YAML-config.yml`, so `git status` lists it as modified. That is expected. Restore it with `git checkout -- web-app/docker/init/20211103151730-system-user.json`. Every other file that steps 3–5 write is ignored by git.

## Troubleshooting

### Networks that intercept TLS

On corporate networks that replace TLS certificates, downloads inside the build containers fail with certificate errors. Each tool has its own switch:

| Step | What to set |
|---|---|
| Step 3 (`configure`) and step 7 (`check`) | `export PIP_TRUSTED_HOST="pypi.org files.pythonhosted.org"` before running |
| Step 4 (UI build) | add `--build-arg NODE_TLS_REJECT_UNAUTHORIZED=0 --build-arg YARN_ENABLE_STRICT_SSL=false` |
| Step 5 (web server images) | set `NODE_TLS_REJECT_UNAUTHORIZED=0` in `web-app/.env`. Behind an HTTP proxy, also set `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY` there. |
| BOPTEST images | follow BOPTEST's own instructions. The web image downloads Node.js from NodeSource. |

Turn these off again on a normal network: they disable certificate checks.

### Apple Silicon (arm64)

- The middleware base image is `linux/amd64` only. Docker Desktop runs it under emulation, so the build prints an `InvalidBaseImagePlatform` warning. That warning is expected.
- In Docker Desktop, enable *Use Rosetta for x86_64/amd64 emulation* for better speed.
- Builds and the VOLTTRON start take noticeably longer than on an amd64 machine.

### Port already in use

`Bind for 0.0.0.0:3000 failed: port is already allocated` (or 5432) means another program is using the port. Change `APP_PORT` or `DATABASE_PORT` in `web-app/.env` and run step 5 again. For BOPTEST, change the host side of its `web` port mapping and update `BOPTEST_URL`.

### The first build is slow

The first build downloads several GB of images and packages. It compiles the React client and the Next.js server, and installs Python packages in the middleware images.

Later builds reuse Docker's cache.

### No data in the dashboards or the check

| Symptom | What to look at |
|---|---|
| `BOPTEST reachable` fails | `BOPTEST_URL`, and `curl` from step 2. |
| BOPTEST is reachable from the host but not from containers | On Linux, `host.docker.internal` is the Docker bridge gateway. A port that BOPTEST publishes only on `127.0.0.1` is not reachable there. Publish it on all interfaces, or use the host's LAN address in `BOPTEST_URL`. |
| The middleware log shows `installed 0 agent(s)` | `configure` did not run before `docker compose build`. Run step 3, then step 5 again. |
| http://localhost:3000 is blank or 404, or `web UI served` fails | step 4 did not run before `docker compose build`, so `web-app/web-server/public/` holds only its README. Run step 4, then step 5 again. |
| The gateway log shows `No point-mapping file` | the `ui` image was built from an incomplete checkout. Rebuild it. |
| `readings` pass but `command round trip` fails | the middleware log, for errors from `/advance`. |

### BOPTEST workers stay busy

Each start of the middleware selects a new BOPTEST test for each case. Tests from a previous run occupy the workers until BOPTEST stops them, and with two workers a restarted ORBIT can wait for free workers. Restart BOPTEST, or start it with more workers (`--scale worker=4`).

### Login fails

The users are seeded from `web-app/docker/init/20211103151730-system-user.json` when the `services` container starts. If you changed the YAML after the first start, run step 3 again and restart `services`. The seed runs again when the file's modification time changes.
