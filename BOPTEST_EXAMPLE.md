# BOPTEST example deployment (ORBIT v0.0.1)

This guide test-deploys the whole ORBIT system with two BOPTEST test cases. BOPTEST simulates the buildings, ORBIT's VOLTTRON middleware exchanges readings and commands with it, and the web application shows the data and sends setpoints back.

| What you run | What you get |
|---|---|
| BOPTEST test cases **BESTEST Air** and **BESTEST Hydronic**, connected to the full ORBIT stack (steps 1–7) | Live dashboards for both test cases. Setpoints written in ORBIT reach BOPTEST, and a script checks the result. |
| The configuration converter on the Brick model `bldg27` (step 8) | 17 zone configuration files, one per VAV zone |

You only need **Docker**: Python, Node.js and the build tools all run inside containers.

**How this guide was tested.**
- **Windows 11 (amd64), Docker 29.9.2, Compose v5.6.1:** the whole guide was followed on a fresh clone, using only this guide. The check (step 7) passed 6/6 three times: on the first start, after `down -v` and a rebuild without cache, and after 77 min of running.
- **macOS (Apple Silicon), Docker 29.9.3, Compose v5.7.0:** steps 3, 4 and 8, and the configuration and middleware build in step 5, were also run.

**Time needed.** Measured on the Windows test machine, with Docker's base images already downloaded. The total is that of a rebuild without Docker's cache.

| Phase | Time |
|---|---|
| Step 3, `configure` | 4 s |
| Step 4, UI build | about 2.5 min (142–161 s). Unchanged sources come from Docker's cache in about a second. |
| Step 5, `docker compose build` | about 4.5 min without Docker's cache (273 s); about 3 min with it (172 s) |
| Step 5, `docker compose up -d` | 14 s |
| First data from BOPTEST | about 70 s after `up` (69 s) when BOPTEST's workers are free. Up to 15 min longer after a recent run ([why](#boptest-workers-stay-busy)). |
| Step 7, the check | about 4 min right after a first start (248 s: about 2 min waiting for data, then the checks); about 2 min once data flow (129 s) |
| **Steps 3–7 in total** | **about 11–12 min** (681 s = 4 + 142 + 273 + 14 + 248 s) |
| Charts with a whole occupied period | Hydronic after about 102 min of running, Air after about 246 min (see [Time stamps and dates](#time-stamps-and-dates)) |

The first download of the base images, and of BOPTEST with option A, adds to this, depending on your network. The times were measured with option A (a local BOPTEST).

---

## 0. Prerequisites

| Item | Version | Notes |
|---|---|---|
| Docker Engine or Docker Desktop | with BuildKit (the default since Docker 23) | Tested with 29.9.2 and 29.9.3. |
| Docker Compose | v2.20 or later | The `include:` directive needs 2.20. Check with `docker compose version`. Tested with v5.6.1 and v5.7.0. |
| git | any | Clone with git, so that the repository's `.gitattributes` keeps the scripts that run in Linux containers with LF line endings, also on Windows. |
| Disk | at least 30 GB free | ORBIT images about 7.6 GB; BOPTEST images about 7.2 GB (option A only); Docker's build cache, which can grow to 20 GB or more; InfluxDB data, about 100 MB per hour of running. |
| Memory | 8 GB or more for Docker | The web-server and client builds are the largest consumers. |
| Network | internet access during the first build | npm, PyPI, Docker Hub and GitHub |

**CPU architecture.** The VOLTTRON middleware image exists for `linux/amd64` only. On Apple Silicon or other arm64 hosts it runs under emulation (see [Troubleshooting](#apple-silicon-arm64)).

**Host ports used:**

| Port | Used by | Change in |
|---|---|---|
| 3000 | ORBIT web application | `APP_PORT` in `web-app/.env` |
| 5432 | ORBIT Postgres (published for debugging). Often already taken by a local Postgres. | `DATABASE_PORT` in `web-app/.env` |
| 8000 | BOPTEST REST API, option A only (the port of BOPTEST's current version) | BOPTEST's Compose file. Then set `BOPTEST_URL` (step 2). |

The UI gateway, InfluxDB and the VOLTTRON container are not published on the host.

**Shell.** All commands run from the root of the ORBIT clone. They are written for bash or zsh, and most also run unchanged in Windows PowerShell: `docker`, `git`, `cd` and `cp` (an alias of `Copy-Item`) behave the same. The differences in PowerShell:
- set a variable with `$env:NAME = "value"` instead of `export NAME=value`;
- use `curl.exe` instead of `curl`, and `Select-String` instead of `grep`;
- step 8 has a separate PowerShell version.

## 1. Get the code

```bash
git clone --branch v0.0.1 https://github.com/JChung-Research/ornl-building-interactive-toolkit.git
cd ornl-building-interactive-toolkit
```

The tag `v0.0.1` exists once the release is published. Before that, use `--branch release/v0.0.1`.

## 2. Provide BOPTEST

ORBIT does not include BOPTEST. Choose one of two options.

### Option A: run BOPTEST on your own computer

This is the setup our tests used. Download BOPTEST from its own repository and start it as BOPTEST's README describes:

```bash
git clone https://github.com/ibpsa/project1-boptest.git ../project1-boptest
cd ../project1-boptest
docker compose up -d web worker provision --scale worker=2
cd ../ornl-building-interactive-toolkit
```

- **Two workers.** ORBIT runs both test cases at the same time, and each BOPTEST worker runs one test case.
- **First start.** `provision` loads the test cases into BOPTEST. Wait until it has exited (`docker compose ps -a` in the BOPTEST folder).
- **Building the web image.** If BOPTEST's web image fails to build on your network, see [Networks that intercept TLS](#networks-that-intercept-tls).
- **Port.** BOPTEST's current version on GitHub, `1.0.0-dev`, listens on port 8000. This is ORBIT's default BOPTEST address (`http://host.docker.internal:8000`; containers reach the host as `host.docker.internal`), so there is nothing else to set. Check it from the host (in PowerShell, write `curl.exe`):

  ```bash
  curl http://localhost:8000/version
  ```

- **BOPTEST releases.**
  - ORBIT needs BOPTEST v0.7.0 or later. ORBIT selects a test case and then addresses it by the returned test id, and BOPTEST's release notes introduce this for local use in v0.7.0.
  - Releases up to v0.9.0 listen on port 80 instead of 8000. With such a release, set `BOPTEST_URL=http://host.docker.internal`, as shown in option B.
  - Our tests did not use a release.

### Option B: use the public BOPTEST service

Nothing to install. Point ORBIT at the hosted service, in the shell you use for step 5 and step 7:

```bash
export BOPTEST_URL=http://api.boptest.net        # PowerShell: $env:BOPTEST_URL = "http://api.boptest.net"
```

- **Alternative.** Instead of exporting it, you can add the line `BOPTEST_URL=http://api.boptest.net` to `web-app/.env`, which step 5 reads. Step 7 still needs the exported variable.
- **Version.** On 2026-11-27 the service reported version 0.9.0.
- **Not used by our tests.** Our tests did not use the public service. It is shared, so response times can vary.

### What our tests used, and what ORBIT calls

**Our tests.** The test runs for this release used our own BOPTEST containers (option A): BOPTEST `1.0.0-dev`, built locally.

**The calls.** For each test case, ORBIT's middleware calls:
- `POST /testcases/{id}/select`;
- then, with the returned test id, `PUT /initialize/{testid}`, `PUT /scenario/{testid}` and `PUT /step/{testid}`;
- then `POST /advance/{testid}` every 30 s.

The check in step 7 also calls `GET /version`.

## 3. Configure ORBIT for the two BOPTEST cases

**3.1 Create the web application's settings file.**

```bash
cp web-app/.env.example web-app/.env
```

On Windows, git checks out `web-app/.env.example` with CRLF line endings, so the copy has them too. Docker Compose reads the file either way. If you edit it with a script, do not anchor patterns on the end of the line.

Open `web-app/.env` and set `DATABASE_PASSWORD` to a new value of **letters and digits only**:
- the value is also placed into a database URL, so characters such as `@ : / ? #` would break it;
- choose it before the first start. Postgres stores it in its data volume when it starts for the first time. Changing it later needs `docker compose --env-file web-app/.env down -v`, which deletes the web app's database, before the next start.

Leave the other values as they are. In particular, keep `CONFIG_USERNAME=admin` and `CONFIG_PASSWORD=admin`. They are the UI gateway's fixed demo login, and the gateway is reachable only inside the Compose network. With any other value, setpoint changes made in the dashboard are rejected (HTTP 401).

**3.2 Choose the login password (optional).** The users who can log in are defined in `examples/boptest/boptest_YAML-config.yml` under `web server → system users`. All of them have the placeholder password `ChAnGe_ThIs_PaSsWoRd_0x2E`. Change it there now if you like.

**3.3 Run the configuration converter.** It turns `boptest_YAML-config.yml` into the files each service reads.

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

It prints the 14 files it generated, then the 13 copies, and ends with:

```
'generated/middleware/scripts/upgrade_rec_bestest_hydronic' -> '/repo/middleware/scripts/upgrade_rec_bestest_hydronic'
--- done
```

- **Topics.** The generated agent configurations use `devices/BOPTEST/bestest_air/...` and `devices/BOPTEST/bestest_hydronic/...`.
- **`git status` stays clean.** The two tracked files in the list hold exactly what `configure` generates, also on Windows.

> Run `configure` **before** step 5. The agent configurations and the UI settings are built into the images. If you change the YAML later:
> 1. Run `configure` again.
> 2. Stop ORBIT and delete `middleware/influxdb-data/` (step 9).
> 3. Repeat steps 4 and 5.
> 4. Restart the UI gateway with `docker compose --env-file web-app/.env restart ui`. The gateway reads the unit configs (time zone, schedule, default setpoints) only when it starts, and `up -d` does not recreate it for a changed config.

## 4. Build the operator UI

The operator UI is a React application. This step builds it in a container and copies the static files into the web server, which takes about 2.5 min:

```bash
docker build -f web-app/web-client/Dockerfile.build --output type=local,dest=web-app/web-server/public web-app/web-client
```

This writes `web-app/web-server/public/index.html`, `static/` and the other assets.

**Building again.** Each build adds a new `static/js/main.<hash>.js` and keeps the old ones, and step 5 copies all of them into the web server image. That is harmless. For a clean tree, delete the folder `static` before you build again, and keep `public/README.md`:

```bash
rm -rf web-app/web-server/public/static        # PowerShell: Remove-Item -Recurse -Force web-app/web-server/public/static
```

The check in step 7 prints the bundle that `index.html` uses.

## 5. Build and start ORBIT

Pass `--env-file web-app/.env` on every `docker compose` command for the ORBIT stack. The web application's container settings take their values from that file; without it they are empty and the web app cannot start. Instead of passing the option, you can set `COMPOSE_ENV_FILES=web-app/.env` once in the shell.

If you set `BOPTEST_URL` in step 2, run these commands in that shell. Alternatively, add the line `BOPTEST_URL=...` to `web-app/.env`.

```bash
docker compose --env-file web-app/.env build
docker compose --env-file web-app/.env up -d
```

`build` takes 3–4.5 min and `up -d` about 15 s.

- **Run `up -d` only if `build` succeeded.** After a failed `build`, `up -d` still starts, from any older images with the same names, for example those of an earlier clone run under the same project name `orbit`. Nothing in its output says so.
- **Networks that intercept TLS.** There `build` can stop at `yarn compile` of the `services` target with `self-signed certificate in certificate chain`; see [Networks that intercept TLS](#networks-that-intercept-tls).

**What starts:**
- **Postgres and Redis**, plus a one-shot `init` container that runs the database migrations.
- **The web application:** `app` serves the UI and API; `services` runs the background tasks.
- **The middleware:** `middleware` is VOLTTRON with the agents, `ui` is the UI gateway, and `influxdb` stores the time series.

The device-server containers for real buildings are behind the Compose profile `devices` and do not start.

**Check that it is running:**

```bash
docker compose --env-file web-app/.env ps
docker compose --env-file web-app/.env logs middleware | grep installed      # PowerShell: ... | Select-String installed
docker compose --env-file web-app/.env logs --tail 20 ui
```

- **Middleware log.** Within about 1.5 min after `up`, it shows `installed 4 agent(s)`. `start.sh` waits 30 s for VOLTTRON, then installs the Interface/Recv agent pair for each test case.
- **UI gateway log.** Once BOPTEST answers, it prints lines starting with `Writing.. bestest_air` and `Writing.. bestest_hydronic` every 30 s. This is usually within about 2 min.
  - Right after `up` the log shows only the gateway's start-up lines, which is normal. Among them are `Loaded 2 unit configs from /app/unit_configs` and, for each room, a line `defaults from the unit config` that ends with `time zone=UTC`.
  - With each reading it also prints the simulated time, for example `BOPTEST time of 'bestest_air': 28858200 s -> 2019-12-01 00:10:00+00:00`.
  - The data can start **up to 15 min late** if an earlier ORBIT run used BOPTEST in the last 15 min (see [BOPTEST workers stay busy](#boptest-workers-stay-busy)).

**How the cases run.** Each Interface agent selects its BOPTEST test case, starts the scenario `peak_heat_day` with the `highly_dynamic` price profile, and then advances the simulation by 300 s every 30 s. Simulated time therefore runs 10 times faster than wall-clock time.

**Every start begins the scenario again.** Each start of the `middleware` container starts new BOPTEST tests, and their simulated time begins again on the scenario's first day. So delete `middleware/influxdb-data/` before every new start ([step 9](#9-stop-and-clean-up)).

### Time stamps and dates

**The readings carry BOPTEST's simulated time.** Nothing has to be switched on.
- Every reading of the two cases is stamped with 1 January of `BOPTEST_SIM_YEAR` (UTC), plus the `time` that BOPTEST returns with each step.
- The stamps therefore run 10 times faster than the wall clock, as BOPTEST does.
- The middleware evaluates the occupancy schedule on that time, in the room's `local timezone`: Monday to Friday 08:00–17:00 UTC in this example. The schedule therefore lines up with BOPTEST's weather and internal gains.

| Variable | Default | Meaning |
|---|---|---|
| `BOPTEST_SIM_YEAR` | `2019`, set in `middleware/docker-compose.yml` | The year of the time stamps. To use another year, add `BOPTEST_SIM_YEAR=<year>` to `web-app/.env`, or export it in the shell, before `up -d`. |
| `TIME_ACCELERATOR`, `TIME_STEP` | `1`, `60` | No effect on the BOPTEST cases. They apply only to readings that carry no `time`; see `middleware/README.md`. |

**Why 2019.**
- BOPTEST's BESTEST Hydronic model counts the weekdays of its occupants from 1 January 2019, a Tuesday, so its day 0 is a Tuesday. BESTEST Air has the same schedule every day.
- 2019 is the most recent year that starts on a Tuesday and has no 29 February. With it, the weekdays of the stamps are BOPTEST's own.
- With another year, the configured schedule and BOPTEST's Hydronic occupants fall on different days.

**Dates.** BOPTEST starts each test case of the scenario `peak_heat_day` on its own day of the year, at midnight, and ends it after 14 days. The two rooms are therefore 23 days apart:

| Room | Starts (UTC) | Ends (UTC) | First weekday |
|---|---|---|---|
| BESTEST Air | Sun 2019-12-01 00:00 (day 334) | 2019-12-15 00:00 | Mon 2019-12-02 |
| BESTEST Hydronic | Fri 2019-11-08 00:00 (day 311) | 2019-11-22 00:00 | Fri 2019-11-08, the first day |

Air's first day is a Sunday, so its zone setpoints stay at the unoccupied 62/84 °F for the first 24 simulated hours.

**Timings.** At 300 s of simulated time per 30 s:

| Event | Simulated time | Wall clock after the data start |
|---|---|---|
| One step | 300 s | 30 s |
| Hydronic, first day, 08:00 and 17:00 | 8 h and 17 h | 48 min and 102 min |
| Air, Monday 2019-12-02, 08:00 and 17:00 | 32 h and 41 h | 192 min and 246 min |
| The whole scenario | 14 days | 33.6 h |

- **The setpoints change one step after the occupancy.** The middleware computes the new setpoints from the reading that crosses 08:00 or 17:00, and BOPTEST reports them with the next one, 5 simulated minutes later.
- **The first reading can be missing.** The agent that receives the readings starts after the one that sends them, so a room's first reading can be lost. The stored stamps then start at 00:10 instead of 00:05.
- **The scenario ends after 14 simulated days.** That is about 33.6 h of running. No run of ours went that long. For a new run, stop ORBIT, delete `middleware/influxdb-data/`, and start again.
- **The charts must be set to these dates.** The charts' default window and the *Past …* buttons count back from now, so they show none of these readings. Set each chart's *Start Time* and *End Time* to the room's dates (step 6).

## 6. Log in and look at the dashboards

Open <http://localhost:3000>. Log in as `test-admin@example.com` with the password from step 3.2.

Use exactly `http://localhost:3000`, not a host name, `host.docker.internal` or a LAN address. The session cookie is marked `Secure`, and browsers accept such a cookie over plain HTTP only from `localhost`; from another address the login fails.

**What you should see.** The menu is *Home | Overview | Dashboard | Account | Log | Info*.

- **Home** shows a short description of this release.
- **Overview** shows the two BOPTEST buildings:
  - as tiles (Layout → *Grid tile*) or as a sortable, filterable list (Layout → *List*);
  - each tile shows BOPTEST's schematic of the test case;
  - *View* (tiles) or the link button (list) opens the Dashboard and scrolls to that building.
- **Dashboard** lists the *Building Units*. First comes the row of campus tabs. With this configuration it has a single tab, *BOPTEST*, tagged *2 bldgs*. Below it is a card for each building (*BESTEST-Air*, *BESTEST-Hydronic*), each with an **Auto Refresh** switch for its sensor data. Most panels start collapsed.
  - **Select a room,** then press **Enter**. Each BOPTEST building has one room: `bestest_air` or `bestest_hydronic`.
  - **Room Info** opens after *Enter*. It shows the room's details and description, and its image. The image is BOPTEST's HVAC schematic of the test case, linked from BOPTEST's documentation and not stored in this repository.
  - **Room Monitoring** opens with the caret on its right. It has two *Room Detail Charts* per room, generated from the `chart configs` blocks of `examples/boptest/boptest_YAML-config.yml`:

    | Case | Chart 1 (line) | Chart 2 |
    |---|---|---|
    | Air | heating and cooling setpoints and zone air temperature (°F), with cooling power (W) on a second axis | box plot: zone air temperature by hour of day, occupied and unoccupied |
    | Hydronic | operative heating and cooling setpoints and operative temperature (°F), with CO₂ (ppm) on a second axis | scatter plot: CO₂ against heating power, occupied and unoccupied |

    The charts show the readings only once their *Start Time* and *End Time* are set to the room's dates; see *Things to expect* below.
  - **Room Control** holds four parts:
    - *Setpoints* opens when you click it. It has these sliders:

      | Case | Sliders |
      |---|---|
      | Air | Supply Air Temperature Setpoint; Zone Air Temperature Setpoint (the heating–cooling range); Unoccupied Zone Temperature; Fan Control Signal as Air Mass Flow Rate |
      | Hydronic | Supply Temperature Setpoint of the Heater; Zone Operative Temperature Setpoint; Unoccupied Zone Temperature; Control Signal for the Stage of the Pump |

      - The sliders show the values stored in the web application, not the live BOPTEST values.
      - **Save writes the room's whole stored set,** not only the slider you moved: every stored setpoint is sent again.
      - The new values reach BOPTEST within about a minute (51–55 s in our tests).
      - BOPTEST accepts a Hydronic *Supply Temperature Setpoint of the Heater* of 68 °F or more (its input `oveTSetSup_u` has a minimum of 293.15 K). The slider goes down to 60 °F. For a lower value BOPTEST uses, and reports, 68 °F.
    - *Occupancy Schedules*, with the configured weekly schedule: 08:00–17:00 Monday to Friday, unoccupied at weekends. Its label shows the status at your computer's current time, not at the simulated time of the data.
    - *Holidays*.
    - *Temporary Occupancy*.
  - **Building-level panels.** Above the room, an administrator such as `test-admin@example.com` also sees *Building Info*, *Building Monitoring* (an aggregated chart and a room comparison) and *Building Control*. They start collapsed, and their charts stay empty ("Select one or more variable above to display a chart.") until you choose variables. Plain users such as `test-user@example.com` see only the room.

**Things to expect:**
- **Set the charts' time window first.** The readings carry BOPTEST's dates in 2019 ([Time stamps and dates](#time-stamps-and-dates)). The charts' default window, the last 6 hours, and the *Past …* buttons count back from now, so they show nothing. Set *Start Time* and *End Time* to the room's dates. For example, set the Hydronic charts to 2019-11-08 00:00 to 2019-11-09 00:00.
- **Charts fill within about 60 s.** A timer reads the data once a minute, so the room charts can stay empty for up to 60 s after you open the page.
- **Occupancy follows the simulated time.**
  - The **middleware** decides occupancy for the data: which setpoints go to BOPTEST, and the `Occupancy` values that group the box and scatter plots. It applies the configured schedule to BOPTEST's simulated time, in the room's `local timezone` (UTC).
  - It starts with the configured schedule and setpoints, taken from the unit configs that `configure` wrote. No Save is needed.
  - A Save in Room Control replaces them until the `ui` container restarts.
  - The **status label** next to *Occupancy Schedules* applies the schedule to your computer's current time instead. It therefore says nothing about the data.
- **Box plots** group the values by hour of day of the readings, in the chart's time zone, and by occupancy. They show the hours 6 to 20 only. Separate occupied and unoccupied boxes appear only once the data cover both: for Hydronic after about 48 min of running, for Air after about 192 min (Air's first day is a Sunday).
- **Chart dates.**
  - Your charts show BOPTEST's scenario dates in 2019, and the two rooms are on different dates.
  - A whole occupied period is in the data after about 102 min of running for Hydronic, and after about 246 min for Air.

## 7. Run the automatic check

The script `examples/boptest/check_boptest.py` checks the deployment end to end:

1. BOPTEST answers at `BOPTEST_URL`.
2. Readings from both test cases arrive in InfluxDB, the dashboards' data source: at least 20 stored values per case. The check counts all stored values and does not compare their time stamps with the wall clock, because the stamps are BOPTEST's simulated time.
3. For each case, a command is written through the UI gateway the way the dashboard writes it (`SupplyAirSetpoint` for Air, `SupplyHeaterSetpoint` for Hydronic, ±2 °F). The other setpoints are sent with the values of the unit config. The check then waits until a reading newer than the command's last one shows the new value.
4. The web application serves the UI bundle.

It runs in a helper container on the ORBIT network:

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm check
```

- **BOPTEST URL.** The check uses `http://host.docker.internal:8000`, or `BOPTEST_URL` if you set it in step 2. Set it again in a new shell.
- **Network.** The check joins the network `orbit_default`, which is the network of the Compose project `orbit` started in step 5. If you started ORBIT under another project name (`COMPOSE_PROJECT_NAME` in `web-app/.env`, or `-p`), set `ORBIT_NETWORK=<project>_default`.
- **Runtime.** About 4 min right after a first start, half of it waiting for the first data; about 2 min once data are flowing.
- **Waiting limit.** The check waits up to 15 min for data. If BOPTEST's workers are still busy (step 5), wait until the gateway log shows `Writing..` lines before you start it, or set `WAIT_MINUTES=30`.

**Output of a test run.** This is from a short Windows test run on a first start, where BOPTEST was on port 8040. It is abridged, and `…` marks values that were not recorded.
- The first start shows the configured values: Air `SupplyAirSetpoint=74.00` and `SupplyFanSpeed=0.90`, Hydronic `SupplyHeaterSetpoint=74.00` and `ControlStagePump=1.00`.
- The zone setpoints are the unoccupied 62/84 °F, because both rooms start at midnight.

```
[PASS] BOPTEST reachable: http://host.docker.internal:8040/version -> 200 {"status":200,"message":"Queried the version number successfully.","payload":{"v
  waiting for InfluxDB data (InfluxDBClientError)
  waiting for data: …
[PASS] bestest_air: readings in InfluxDB: 44 values stored; latest: …, SupplyAirSetpoint=74.00, …, SupplyFanSpeed=0.90, ZoneAirCoolingSetpoint=84.00, ZoneAirHeatingSetpoint=62.00, …
[PASS] bestest_hydronic: readings in InfluxDB: 27 values stored; latest: ControlStagePump=1.00, …, SupplyHeaterSetpoint=74.00, …, ZoneOperativeCoolingSetpoint=84.00, ZoneOperativeHeatingSetpoint=62.00, …
[PASS] bestest_air: command round trip: SupplyAirSetpoint 74.0 -> 76.0 °F written via http://ui:8443/gs; BOPTEST reported 76.00 °F back
[PASS] bestest_hydronic: command round trip: SupplyHeaterSetpoint 74.0 -> 76.0 °F written via http://ui:8443/gs; BOPTEST reported 76.00 °F back
[PASS] web UI served: GET / -> 200; static/js/main.<hash>.js -> 200
6/6 checks passed
```

The latest values depend on when the check runs. For example, `Occupancy` and the zone setpoints follow the schedule on the simulated time ([Time stamps and dates](#time-stamps-and-dates)).

**The `waiting` lines.** Before the first data, the check prints `waiting for InfluxDB data (InfluxDBClientError)`, because the databases are created with the first write. Then it counts the readings that have arrived, until there are at least 20 per case.

The exit code is 0 when every check passes and 1 otherwise.

## 8. Brick example: model `bldg27`

This case needs only the converter. Run it in a scratch folder outside the clone, so that nothing is written into it.

**bash or zsh:**

```bash
mkdir -p /tmp/orbit-case2
cp configuration-converter/quickstart/brick_bldg27/quickstart_brick_bldg27.yml /tmp/orbit-case2/
curl -fsSL -o /tmp/orbit-case2/bldg27.ttl https://brickschema.org/ttl/mortar/bldg27.ttl
shasum -a 256 /tmp/orbit-case2/bldg27.ttl        # or: sha256sum
docker run --rm -v "$PWD/configuration-converter:/converter:ro" -v /tmp/orbit-case2:/work -w /work python:3.11-slim sh -c "pip install -q pyyaml==6.0.2 rdflib==7.1.1 && python /converter/main.py -i quickstart_brick_bldg27.yml"
diff -r /tmp/orbit-case2/unit configuration-converter/quickstart/brick_bldg27/unit && echo identical
```

**Windows PowerShell:**

```powershell
$work = "$env:TEMP\orbit-case2"
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item configuration-converter/quickstart/brick_bldg27/quickstart_brick_bldg27.yml $work
curl.exe -fsSL -o "$work\bldg27.ttl" https://brickschema.org/ttl/mortar/bldg27.ttl
(Get-FileHash "$work\bldg27.ttl" -Algorithm SHA256).Hash
docker run --rm -v "${PWD}\configuration-converter:/converter:ro" -v "${work}:/work" -w /work python:3.11-slim sh -c "pip install -q pyyaml==6.0.2 rdflib==7.1.1 && python /converter/main.py -i quickstart_brick_bldg27.yml"
$new = Get-ChildItem "$work\unit" | Get-FileHash | ForEach-Object { "$(Split-Path $_.Path -Leaf) $($_.Hash)" }
$ref = Get-ChildItem configuration-converter/quickstart/brick_bldg27/unit | Get-FileHash | ForEach-Object { "$(Split-Path $_.Path -Leaf) $($_.Hash)" }
if (Compare-Object $new $ref) { "different" } else { "identical" }
```

Both print `identical`. The converter writes its output in a fixed order, so the 17 files match the committed ones byte for byte.

**Checksum.** The guide was tested on 2026-11-27 on Windows and on macOS. Both times `bldg27.ttl` was 34,085 bytes with SHA-256 `1b1016b5e6dbd1ea22640505c0385cab9cc67f3469c1eb238d1d5ef32a4a0432`. PowerShell prints the same value in capitals.

**Expected result:**
- The converter writes 17 files `unit/config_Campus-bldg27-<zone>.config`, one for each VAV zone served by AHU `AC07`.
- The campus name `Campus` is the converter's default, because the Brick model has no campus.

The Brick model is maintained by the Brick consortium and may change. If the checksum differs from the one above, the output can differ too.

## 9. Stop and clean up

```bash
docker compose --env-file web-app/.env down -v      # ORBIT containers, network and named volumes
cd ../project1-boptest
docker compose down -v                              # BOPTEST (option A)
cd ../ornl-building-interactive-toolkit
```

**`down -v` keeps the InfluxDB data. Delete it before every new start.** InfluxDB writes into the folder `middleware/influxdb-data/`, a bind mount, and `down -v` does not remove it.
- A new start begins BOPTEST's scenario again, so its readings get the same time stamps as those of the earlier run.
- InfluxDB then overwrites the old points one by one, and the charts mix the two runs.
- The check (step 7) can also give a false result:
  - it counts the old readings, so the readings check can pass before any new reading has arrived;
  - after a longer earlier run, the round trip waits for readings newer than the old run's last one, and fails after 8 min.

Delete the folder after `down -v`:

```bash
rm -rf middleware/influxdb-data          # Linux: sudo rm -rf …   PowerShell: Remove-Item -Recurse -Force middleware\influxdb-data
```

**BOPTEST tests outlive ORBIT** (option A). Stopping ORBIT does not stop the BOPTEST tests it started. BOPTEST ends them after 15 min without requests, or when BOPTEST itself is stopped.

**Files the steps left in the clone.** All of these are ignored by git:

| Path | Created by |
|---|---|
| `middleware/influxdb-data/` | InfluxDB data (step 5); about 100 MB per hour of running |
| `middleware/certs/`, `web-app/docker/certs/` | local certificates (step 5); may be empty |
| `examples/boptest/generated/` | `configure` (step 3): the converter's raw output |
| `configuration-converter/utils/__pycache__/` | `configure` (step 3): Python bytecode |
| `web-app/configs/*.config`, `middleware/agent_config/*_bestest_*`, `middleware/scripts/upgrade_*_bestest_*`, `web-app/web-client/.env_client` | `configure` (step 3) |
| everything in `web-app/web-server/public/` except `README.md` | the UI build (step 4) |

List them with `git clean -ndX` (a dry run), then remove what you no longer need. Note that `git clean -fdX` would also delete `web-app/.env`.

**Tracked files.** `configure` also rewrites two tracked files, `web-app/docker/init/20211103151730-system-user.json` and `middleware/middleware_config/config`. They hold exactly what `configure` generates from `boptest_YAML-config.yml`, so `git status` stays clean. They change only if you edit the YAML, for example the passwords in step 3.2; restore them with `git checkout -- <file>`.

## Troubleshooting

### Networks that intercept TLS

On corporate networks that replace TLS certificates, downloads inside the build containers fail with certificate errors. Each tool has its own switch:

| Step | What to set |
|---|---|
| Step 2 (BOPTEST web image) | BOPTEST's web image installs Node.js with NodeSource's setup script, and that download fails. A local Compose override that builds BOPTEST's `web` service from the `node:16-bullseye` image (which already has Node.js) worked on the test machine. It changes only your local BOPTEST build. |
| Step 3 (`configure`) and step 7 (`check`) | Set `PIP_TRUSTED_HOST` to `pypi.org files.pythonhosted.org` before running (`export PIP_TRUSTED_HOST="pypi.org files.pythonhosted.org"`, or `$env:PIP_TRUSTED_HOST = ...` in PowerShell). |
| Step 4 (UI build) | Add `--build-arg NODE_TLS_REJECT_UNAUTHORIZED=0 --build-arg YARN_ENABLE_STRICT_SSL=false`. |
| Step 5 (web server images) | Set `NODE_TLS_REJECT_UNAUTHORIZED=0` in `web-app/.env`. Without it, `docker compose build` stops at `yarn compile` of the `services` target with `Error: request to https://binaries.prisma.sh/... failed, reason: self-signed certificate in certificate chain`. Behind an HTTP proxy, also set `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY` there. |
| Step 8 (`docker run`) | Add `-e PIP_TRUSTED_HOST="pypi.org files.pythonhosted.org"` to the `docker run` command. A variable set in your shell does not reach the container. |

Turn these off again on a normal network: they disable certificate checks.

### Apple Silicon (arm64)

- The middleware base image is `linux/amd64` only. Docker Desktop runs it under emulation, so the build prints an `InvalidBaseImagePlatform` warning. That warning is expected.
- In Docker Desktop, enable *Use Rosetta for x86_64/amd64 emulation* for better speed.
- Builds and the VOLTTRON start take noticeably longer than on an amd64 machine.

### Port already in use

`Bind for 0.0.0.0:3000 failed: port is already allocated` (or 5432) means another program is using the port. Port 5432 is often taken by a local Postgres. Change `APP_PORT` or `DATABASE_PORT` in `web-app/.env` and run step 5 again. For BOPTEST, change the host side of its `web` port mapping and set `BOPTEST_URL` (step 2).

### The first build is slow

The first build downloads several GB of images and packages. It compiles the React client and the Next.js server, and installs Python packages in the middleware images. With the base images already present, the UI build took about 2.5 min, and `docker compose build` about 4.5 min without Docker's cache and 3 min with it. The UI build downloads its packages again whenever its sources change.

### No data in the dashboards or the check

| Symptom | What to look at |
|---|---|
| `BOPTEST reachable` fails | `BOPTEST_URL`, and `curl` from step 2. |
| BOPTEST is reachable from the host but not from containers | On Linux, `host.docker.internal` is the Docker bridge gateway. A port that BOPTEST publishes only on `127.0.0.1` is not reachable there. Publish it on all interfaces, or use the host's LAN address in `BOPTEST_URL`. |
| The middleware log shows `installed 0 agent(s)` | `configure` did not run before `docker compose build`. Run step 3, then step 5 again. |
| The gateway log shows only its start-up lines for several minutes | BOPTEST's workers are still busy with an earlier run's tests. Wait up to 15 min; see the next section. |
| http://localhost:3000 is blank or 404, or `web UI served` fails | Step 4 did not run before `docker compose build`, so `web-app/web-server/public/` holds only its README. Run step 4, then step 5 again. |
| The gateway log shows `No point-mapping file` | The `ui` image was built from an incomplete checkout. Rebuild it. |
| `readings` pass but `command round trip` fails | The middleware log, for errors from `/advance`. |

### BOPTEST workers stay busy

- **Why it happens.** Each start of the middleware selects a new BOPTEST test for each case. BOPTEST ends a test only after **15 minutes without requests**, and stopping ORBIT, even with `down -v`, does not stop it.
- **The effect.** With two workers, an ORBIT start within 15 min of the previous stop waits until the old tests have timed out. The test run measured delays of about 4.5 and 7 min; the first data arrived right after the old tests ended.
- **What to do.** With option A: wait, restart BOPTEST, or start it with more workers (`--scale worker=4`). With option B, the public service manages its own workers.

### Login fails

- **Wrong address.** Open the app as `http://localhost:3000` (step 6). Other addresses lose the `Secure` session cookie.
- **Users not seeded yet.** The users are seeded from `web-app/docker/init/20211103151730-system-user.json` when the `services` container starts. If you changed the YAML after the first start, run step 3 again and restart `services`. The seed runs again when the file's modification time changes.
- **Database password changed.** If the `init` or `services` log shows `P1000` (authentication failed), `DATABASE_PASSWORD` in `web-app/.env` was changed after the database was created. Restore the old value, or remove the database with `docker compose --env-file web-app/.env down -v` and start again.

### `configure` stops with `set: Illegal option -`

The scripts in your copy have Windows (CRLF) line endings. A git clone of this repository keeps them LF on every platform, through `.gitattributes`. This error appears with files copied without git, or edited by a tool that converted them. Clone again with git.
