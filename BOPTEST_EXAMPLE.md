# BOPTEST example deployment (ORBIT v0.2.0)

This guide sets up ORBIT with two BOPTEST test cases, **BESTEST Air** and **BESTEST Hydronic**. BOPTEST simulates the buildings, ORBIT's VOLTTRON middleware exchanges readings and setpoints with it, and the web application shows the data. The configuration converter configures all components from one YAML file (step 3).

**Requirements**
- Docker with Compose v2.20 or later. Python 3.10 or later only to run the converter outside a container.
- git. Clone with git, so that scripts keep their LF line endings on Windows.
- 30 GB of free disk, 8 GB of memory for Docker, and internet access for the first build.
- Free ports 3000 (web app) and 5432 (Postgres), and 8000 for BOPTEST with method 1.

Run all commands from the root of the ORBIT clone, in bash or zsh. PowerShell lines are given where they differ.

## Step 1: Get ORBIT

```bash
git clone --branch v0.2.0 https://github.com/JChung-Research/ornl-building-interactive-toolkit.git
cd ornl-building-interactive-toolkit
```

## Step 2: Choose BOPTEST

### Method 1: BOPTEST in Docker on your computer

```bash
git clone https://github.com/ibpsa/project1-boptest.git ../project1-boptest
cd ../project1-boptest
docker compose up -d web worker provision --scale worker=2
cd ../ornl-building-interactive-toolkit
curl http://localhost:8000/version        # PowerShell: curl.exe http://localhost:8000/version
```

- Wait until the `provision` container has exited (`docker compose ps -a` in the BOPTEST folder). The two workers run the two test cases.
- ORBIT uses `http://host.docker.internal:8000` by default. If BOPTEST runs on another port, set it in the shell you use for steps 5 and 7:

  ```bash
  export BOPTEST_URL=http://host.docker.internal:8040        # PowerShell: $env:BOPTEST_URL = "http://host.docker.internal:8040"
  ```

### Method 2: the public BOPTEST API

```bash
curl http://api.boptest.net/version        # PowerShell: curl.exe http://api.boptest.net/version
export BOPTEST_URL=http://api.boptest.net        # PowerShell: $env:BOPTEST_URL = "http://api.boptest.net"
```

- Set `BOPTEST_URL` in the shell you use for steps 5 and 7.
- Use `http`: `https://api.boptest.net` failed certificate verification when this guide was written.
- The service is shared and may be slower.

## Step 3: Configure with the YAML example and the configuration converter

The configuration converter writes ORBIT's whole configuration from one YAML file, so you don't edit each component's files by hand. YAML examples for the BOPTEST test cases:

| YAML file | Contents |
|---|---|
| `examples/boptest/boptest_YAML-config.yml` | BESTEST Air and BESTEST Hydronic; this guide uses it |
| `configuration-converter/quickstart/bestest_air/quickstart_bestest-air.yml` | BESTEST Air alone, with the files the converter writes from it |
| `configuration-converter/quickstart/bestest_hydronic/quickstart_bestest-hydronic.yml` | BESTEST Hydronic alone, likewise |

**Edit the YAML.** In `examples/boptest/boptest_YAML-config.yml`, set `web server → database password` to a new value of letters and digits before the first start. Optionally, change the login users and their password (`web server → system users`), the schedules, setpoints and charts (`building unit`), and the BOPTEST address and time step (`volttron → agent info`). Leave `config username` and `config password` as `admin`.

**Run the converter:**

```bash
python3 -m venv .venv                                         # Python 3.10 or later
.venv/bin/python -m pip install -r configuration-converter/requirements.txt
.venv/bin/python configuration-converter/main.py -i examples/boptest/boptest_YAML-config.yml
```

In PowerShell, use `python -m venv .venv` and `.venv\Scripts\python` instead of `.venv/bin/python`. Without Python, run the converter in a container:

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm configure
```

The converter writes each file where ORBIT reads it: the building units, the login users, the UI settings, the VOLTTRON configuration, and the Docker settings in `.env` at the repository root, which `docker compose` reads by itself. Your own values in `.env` are kept on later runs, except for the keys the YAML sets. After changing the YAML, run the converter again, delete `middleware/influxdb-data/` and repeat steps 4 and 5.

## Step 4: Build

```bash
docker build -f web-app/web-client/Dockerfile.build --output type=local,dest=web-app/web-server/public web-app/web-client
docker compose build
```

The first build downloads several GB and takes several minutes.

## Step 5: Start

```bash
docker compose up -d
docker compose ps
docker compose logs middleware | grep installed        # PowerShell: ... | Select-String installed
docker compose logs --tail 20 ui
```

- Start only after a successful build; otherwise `up -d` starts older images.
- Within about 1.5 min the middleware log shows `installed 4 agent(s)`, and the `ui` log prints `Writing.. bestest_air` and `Writing.. bestest_hydronic` every 5 s.
- BOPTEST runs 60 times faster than real time, so the 14-day scenario ends after about 5.6 h.

## Step 6: Open the dashboard

Open <http://localhost:3000> (exactly this address) and log in as `test-admin@example.com` with the password from step 3. The *Dashboard* has a *BOPTEST* tab with both rooms; select a room and press **Enter** for its data and setpoints.

The readings are dated in 2019, on BOPTEST's calendar (Air from 2019-12-01, Hydronic from 2019-11-08), so the default chart window is empty. In *Building Info*, set *Timezone* to *UTC*; then in each chart set *Start Time* and then *End Time* with the arrow keys, for example 2019-11-08 00:00 to 2019-11-09 00:00 for Hydronic.

## Step 7: Automatic check

```bash
docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm check
```

It checks BOPTEST, the readings of both cases, a setpoint round trip and the web UI, and ends with `6/6 checks passed`; once data are flowing it takes about 70 s. Run it while the scenario runs, in the shell where `BOPTEST_URL` is set, if you set it.

## Step 8: Stop and clean up

```bash
docker compose down -v
rm -rf middleware/influxdb-data        # PowerShell: Remove-Item -Recurse -Force middleware\influxdb-data
cd ../project1-boptest                 # method 1 only: stop BOPTEST
docker compose down -v
cd ../ornl-building-interactive-toolkit
```

Delete `middleware/influxdb-data/` before every new start: each start replays BOPTEST's scenario with the same time stamps, which would mix two runs.

## Troubleshooting

- **Port already in use:** change `port*` under `web server` in the YAML for the web app (then run the converter again), or `DATABASE_PORT` in `.env` for Postgres; then repeat step 5.
- **Networks that intercept TLS** (certificate errors): add `--build-arg NODE_TLS_REJECT_UNAUTHORIZED=0 --build-arg YARN_ENABLE_STRICT_SSL=false` to the UI build, set `NODE_TLS_REJECT_UNAUTHORIZED=0` in `.env`, and set `PIP_TRUSTED_HOST="pypi.org files.pythonhosted.org"` in the shell for `pip`, `configure` and `check`.
- **No data:** check `BOPTEST_URL` with `curl` (step 2) and the `ui` log. After an earlier run, BOPTEST's workers can stay busy for up to 15 min. `installed 0 agent(s)` means the converter did not run before the build.
- **A second copy on the same computer:** set `COMPOSE_PROJECT_NAME` in its `.env` before step 5, and `ORBIT_NETWORK=<name>_default` for step 7.
- **Login fails:** use exactly `http://localhost:3000`. If the `init` or `services` log shows `P1000`, the database password changed after the first start; restore it in the YAML and run the converter again, or run `docker compose down -v`.
- **Apple Silicon:** the middleware image is amd64 only and runs under emulation; the `InvalidBaseImagePlatform` warning is expected. Docker Desktop's *Use Rosetta* setting makes it faster.
- **`configure` stops with `set: Illegal option -`:** the files have Windows line endings because they were copied without git; clone again with git.
