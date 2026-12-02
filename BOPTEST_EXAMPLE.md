# BOPTEST example deployment (ORBIT v0.2.0)

This guide sets up the whole ORBIT system with two BOPTEST test cases, **BESTEST Air** and **BESTEST Hydronic**. BOPTEST simulates the buildings, ORBIT's VOLTTRON middleware exchanges readings and commands with it, and the web application shows the data and sends setpoints back. ORBIT's configuration converter sets up all of these components from one YAML file (step 3).

**Requirements**
- Docker Desktop or Docker Engine with Compose v2.20 or later (`docker compose version`). Python and Node.js are not needed; they run in containers.
- git. Clone with git, so that scripts keep their LF line endings on Windows.
- At least 30 GB of free disk and 8 GB of memory for Docker, and internet access for the first build.
- Free host ports 3000 (web app) and 5432 (Postgres), and 8000 for BOPTEST with method 1.

All commands run from the root of the ORBIT clone, in bash or zsh. In PowerShell they are the same, except where a PowerShell line is given.

## Step 1: Get ORBIT

```bash
git clone --branch v0.2.0 https://github.com/JChung-Research/ornl-building-interactive-toolkit.git
cd ornl-building-interactive-toolkit
```

## Step 2: Choose BOPTEST

ORBIT does not include BOPTEST. Use one of the two methods.

### Method 1: BOPTEST in Docker on your computer

```bash
git clone https://github.com/ibpsa/project1-boptest.git ../project1-boptest
cd ../project1-boptest
docker compose up -d web worker provision --scale worker=2
cd ../ornl-building-interactive-toolkit
curl http://localhost:8000/version        # PowerShell: curl.exe http://localhost:8000/version
```

- The first start provisions the test cases. Wait until the `provision` container has exited (`docker compose ps -a` in the BOPTEST folder). On later starts BOPTEST's `mc` container exits with code 1 because its bucket already exists; that is harmless.
- Two workers are needed, because ORBIT runs both test cases at once.
- ORBIT's default BOPTEST address is `http://host.docker.internal:8000`, so nothing else is needed. If BOPTEST is published on another port, set the address in the shell you use for steps 5 and 7:

  ```bash
  export BOPTEST_URL=http://host.docker.internal:8040        # PowerShell: $env:BOPTEST_URL = "http://host.docker.internal:8040"
  ```

### Method 2: the public BOPTEST API

```bash
curl http://api.boptest.net/version        # PowerShell: curl.exe http://api.boptest.net/version
export BOPTEST_URL=http://api.boptest.net        # PowerShell: $env:BOPTEST_URL = "http://api.boptest.net"
```

- Set `BOPTEST_URL` in the shell you use for steps 5 and 7, or add the line `BOPTEST_URL=http://api.boptest.net` to `web-app/.env` after step 3 (step 7 still needs it in the shell).
- Use `http`: the middleware verifies HTTPS certificates, and `https://api.boptest.net` failed certificate verification when this guide was written.
- The service is shared, so it may be slower. To load it less, set `heartbeat period: 30` for both entries in `examples/boptest/boptest_YAML-config.yml` before step 3; simulated time then runs 10 times faster than the wall clock instead of 60 times.

## Step 3: Configure with the YAML example and the configuration converter

ORBIT's configuration converter writes a deployment's whole configuration from one YAML file: for the web app, the building units, the login users and the server and UI settings; for VOLTTRON, the platform configuration, the agent configurations and their install scripts. You describe the buildings once, with keys such as `schedule`, `default setpoints` and `chart configs`, instead of writing each component's files by hand. For this example it writes 14 files.

YAML examples for the BOPTEST test cases:

| YAML file | Contents |
|---|---|
| `examples/boptest/boptest_YAML-config.yml` | BESTEST Air and BESTEST Hydronic together; this guide uses it |
| `configuration-converter/quickstart/bestest_air/quickstart_bestest-air.yml` | BESTEST Air alone, next to the files the converter writes from it |
| `configuration-converter/quickstart/bestest_hydronic/quickstart_bestest-hydronic.yml` | BESTEST Hydronic alone, likewise |

**The web app's settings file** is the only setting outside the YAML:

```bash
cp web-app/.env.example web-app/.env
```

In `web-app/.env`, set `DATABASE_PASSWORD` to letters and digits only, before the first start: it becomes part of a database URL, and Postgres keeps the first value. Keep `CONFIG_USERNAME=admin` and `CONFIG_PASSWORD=admin`, the UI gateway's fixed internal login.

**Optional edits to `examples/boptest/boptest_YAML-config.yml`:** the login users and their password, `ChAnGe_ThIs_PaSsWoRd_0x2E` (`web server → system users`); the schedules, default setpoints and charts (`building unit`); the BOPTEST address and time step (`volttron → agent info`: `url`, which `BOPTEST_URL` overrides, and `heartbeat period`).

**Run the converter.** The `configure` service runs `configuration-converter/main.py -i boptest_YAML-config.yml` in a Python container. It lists the files it writes, copies the ones the services use to where they read them, and ends with `--- done`:

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm configure
```

Steps 4 and 5 build and start ORBIT from these files, with no further configuration. `git status` stays clean. If you change the YAML later, run `configure` again, delete `middleware/influxdb-data/` (step 8) and repeat steps 4 and 5.

## Step 4: Build

Build the operator UI into the web server, then the images:

```bash
docker build -f web-app/web-client/Dockerfile.build --output type=local,dest=web-app/web-server/public web-app/web-client
docker compose --env-file web-app/.env build
```

Pass `--env-file web-app/.env` on every `docker compose` command for ORBIT (or set `COMPOSE_ENV_FILES=web-app/.env` once in the shell); without it the web app's settings are empty. The first build downloads several GB; with Docker's base images present, steps 3 to 7 take about 8–10 min.

## Step 5: Start

```bash
docker compose --env-file web-app/.env up -d
docker compose --env-file web-app/.env ps
docker compose --env-file web-app/.env logs middleware | grep installed        # PowerShell: ... | Select-String installed
docker compose --env-file web-app/.env logs --tail 20 ui
```

- Run `up -d` only after a successful `build`; otherwise it starts older images without saying so.
- Within about 1.5 min the middleware log shows `installed 4 agent(s)`.
- About a minute after `up`, the `ui` log prints `Writing.. bestest_air` and `Writing.. bestest_hydronic` every 5 s.
- BOPTEST then runs 60 times faster than the wall clock (a 300 s step every 5 s), so the 14-day scenario ends after about 5.6 h.

## Step 6: Open the dashboard

Open <http://localhost:3000> (exactly this address: the session cookie works over plain HTTP only on `localhost`) and log in as `test-admin@example.com` with the password from step 3.

- **Overview** shows the two BOPTEST buildings as tiles or as a list.
- **Dashboard** has one campus tab, *BOPTEST*, with the cards *BESTEST-Air* and *BESTEST-Hydronic*. Select the room (`bestest_air` or `bestest_hydronic`) and press **Enter** for *Room Info*, *Room Monitoring* (two charts per room) and *Room Control* (setpoints; a saved change reaches BOPTEST within about a minute).

The readings are dated in 2019, on BOPTEST's calendar (Air from 2019-12-01, Hydronic from 2019-11-08), so the charts' default window, which ends now, is empty. To see the data:
1. In the building's *Building Info*, set *Timezone* to *UTC*.
2. In each *Room Detail Chart*, set *Start Time* first, then *End Time*, with the arrow keys rather than typing digits: for example Hydronic 2019-11-08 00:00 to 2019-11-09 00:00, Air 2019-12-02 00:00 to 2019-12-03 00:00.

The time stamps, the schedule and the gateway's settings are described in [`middleware/README.md`](middleware/README.md).

## Step 7: Automatic check

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm check
```

The check confirms that BOPTEST answers at `BOPTEST_URL`, that readings of both cases arrive in InfluxDB, that a setpoint written through the UI gateway comes back from BOPTEST (and is then written back), and that the web app serves the UI. It takes about 70 s once data flow and ends with:

```
6/6 checks passed
```

- Run it in the shell where `BOPTEST_URL` is set (method 2, or another port).
- Run it while the scenario runs. After its end (about 5.6 h) no reading comes back, and the check reports 4/6 after about 16 min.

## Step 8: Stop and clean up

```bash
docker compose --env-file web-app/.env down -v
rm -rf middleware/influxdb-data        # PowerShell: Remove-Item -Recurse -Force middleware\influxdb-data
cd ../project1-boptest                 # method 1 only: stop BOPTEST
docker compose down -v
cd ../ornl-building-interactive-toolkit
```

- Delete `middleware/influxdb-data/` before every new start. `down -v` keeps it, and every start begins BOPTEST's scenario again with the same time stamps, which would mix two runs.
- BOPTEST keeps the tests that ORBIT started for 15 min after ORBIT stops, unless the scenario reached its end.
- The files that steps 3 and 4 generate are ignored by git; `git clean -ndX` lists them (`-fdX` would also delete `web-app/.env`).

## Troubleshooting

- **Port already in use** (`port is already allocated`): change `APP_PORT` or `DATABASE_PORT` in `web-app/.env` and repeat step 5. For BOPTEST on another port, set `BOPTEST_URL` (step 2).
- **Networks that intercept TLS** (certificate errors in builds): add `--build-arg NODE_TLS_REJECT_UNAUTHORIZED=0 --build-arg YARN_ENABLE_STRICT_SSL=false` to the UI build, set `NODE_TLS_REJECT_UNAUTHORIZED=0` in `web-app/.env` for `docker compose build`, and set `PIP_TRUSTED_HOST="pypi.org files.pythonhosted.org"` in the shell for `configure` and `check`. Undo them on a normal network.
- **No data:** check `BOPTEST_URL` with `curl` (step 2) and the `ui` log. If an earlier ORBIT run used BOPTEST in the last 15 min, its tests still hold the workers and the data start up to 15 min late. `installed 0 agent(s)` means `configure` did not run before the build.
- **A second copy on the same computer:** every clone is the Compose project `orbit`, so a second one replaces the first one's containers and database. Set `COMPOSE_PROJECT_NAME` in the second copy's `web-app/.env` before step 5, and `ORBIT_NETWORK=<name>_default` for step 7.
- **Login fails:** use exactly `http://localhost:3000`. If the `init` or `services` log shows `P1000`, `DATABASE_PASSWORD` changed after the first start; restore it, or run `docker compose --env-file web-app/.env down -v` and start again.
- **Apple Silicon:** the middleware image is amd64 only and runs under emulation; the `InvalidBaseImagePlatform` warning is expected, and builds take longer. Docker Desktop's *Use Rosetta for x86_64/amd64 emulation* helps.
- **`configure` stops with `set: Illegal option -`:** the scripts have Windows (CRLF) line endings because they were copied without git. Clone again with git.
