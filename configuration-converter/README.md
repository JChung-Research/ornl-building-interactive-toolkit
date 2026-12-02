# ORBIT — Configuration Converter

A unified YAML → multi-config converter for the **ORBIT** platform — see the [root README](../README.md) for the overall architecture. ORNL-original; `SPDX-License-Identifier: Apache-2.0`, Copyright UT-Battelle, LLC.

## Overview
A single, unified, natural language-friendly YAML config file drives all the system-specific configuration required for ORBIT deployment. This tool parses a YAML file and generates the essential artifacts for each component—web client, web server, middleware, and building unit config—so non-expert users don't have to manually maintain multiple scattered configs. 

## Project Background
In small/medium commercial building (SMCB) deployments, operators are often asked to edit multiple configs in different folders, each with its own syntax and key naming (e.g., JSON and .ENV formats). That is fragile and time-consuming and requires technical knowledge. This converter consolidates the inputs, ensure data consistency, and writes the outputs in the formats required for each subsystem. This configuration automation enables users to reduce setup effort and avoid human errors (e.g., ports, IDs, credentials).

## Key features
- Single YAML file in → many config files out
    - `<client_dir>/.env` (for web client)
    - `<server_dir>/.env` (for web server)
    - `config_<campus>-<building>-<system>.config` (building unit JSON)
    - `middleware/middleware_config/config` (VOLTTRO config-style)
    - `middleware/agent_config/*` + `middleware/scripts/*` (agent JSON + "upgrade" Python command-line scripts)
- Consistent mapping of natural, human keys (e.g., “application title”) to machine keys (e.g., `REACT_APP_TITLE`)
- Defaults & validation: missing values are filled from sane defaults; required fields are checked
- Schedule & chart normalization: minutes → `H:MM`, flexible “variable 1” → `var_1` handling
- Semantic building model ingestion (optional): parse a Brick Schema model (in TTL) to auto-generate building unit configs

## What the YAML includes

Each section below is optional, but include the ones you need.

### 1) `building unit`
- **Two modes**:
  - **Manual configs**: define `system 1`, `system 2`, … with campus/building/system IDs, points, schedules, etc.
  - **Brick import**: set `brick schema file path: <your_model.ttl>` to auto-generate systems from a Brick model.
- **Required per system** (keys with mark `*` in YAML to assert required):
  - `campus`, `building`, `system`, and `zone_point_names`
- **Normalization**:
  - Schedules: minutes → `"H:MM"` per day (`Monday`…`Sunday`)
  - Chart configs: `variable 1`, `var 1`, `var_1` → `"var_1"`
- **Output**: one JSON per system:
  ```
  config_<campus>-<building>-<system>.config
  ```

> When using Brick, the converter recognizes `brick:Site`, `brick:Building`, `brick:HVAC_Zone`, `brick:hasPart`, and collects zone points via equipment `brick:hasPoint` relationships. It automatically generates essential information (e.g,. campus/building/system IDs, zone point names).

### 2) `web client`
- Natural keys (e.g., `application title`) are mapped to `REACT_APP_*` keys.
- **Output**: `.env_client`

### 3) `web server`
- Natural keys (e.g., `server port`, `database url`) map to server environment variables.
- **Output**: `.env_server`
- **Auto-link** to building unit configs: the converter fills
  ```
  SETUP_FILES=config/<campus>-<building>-<system>.config,...
  ```
  based on files it just generated (paths are relative to the server section’s `config directory path`).
- **Docker settings (optional):** `docker env file: <path>`, relative to the YAML like `config directory path`, writes the whole stack's Docker Compose settings to that file, normally `.env` in the repository root, which `docker compose` reads by itself. Without the key nothing is written. Three layers, each overriding the one before, keys matched exactly:
  1. the keys and comments of `web-app/.env.example`, found under that file's directory;
  2. the values already in the file (keys outside the template are kept), so your own edits survive;
  3. the YAML's `database name`, `database username`, `database password`, `port` (→ `APP_PORT`), `hostname`, `config auth url`, `config api url`, `config username` and `config password`, and `SETUP_FILES` as `/app/configs/<file>` for the generated unit configs. `database port` and the other database keys stay in `.env_server`.

### 4) `volttron`
- Flat keys are written into INI-style `middleware/middleware_config/config`.
- `agent info` (if present) emits:
  - `middleware/agent_config/interface_config_<agent_id>`
  - `middleware/agent_config/recv_config_<agent_id>`
  - `middleware/scripts/upgrade_interface_<agent_id>`
  - `middleware/scripts/upgrade_rec_<agent_id>`

## Example YAML Config File
The following example represents the designed structure of the unified YAML configuration file:
```
building unit:
    config directory path: ./config
    system 1:
        campus*: campus01
        building*: building6000
        system*: zone6101
        ...

        zone point names*:
            zoneaircoolingsetpoint: ZoneAirCoolingSetpoint
            zoneairheatingsetpoint: ZoneAirHeatingSetpoint
            ...
        default setpoints:
            HVACMode: auto
            ZoneAirHeatingSetpoint: 65
            ZoneAirCoolingSetpoint: 78
            ...
        schedule:
            monday:
                start: 8:00
                end: 18:00
            ...
        ...
    system 2:
        ...
    ...

web client:
    config directory path: ./client
    application title: ORBIT Dashboard
    application login: true
    port: 2000
    ...

web server:
    config directory path: ./server
    project name: ORBIT
    port: 5000
    database url: postgresql://user:pass@localhost:5432/aems
    ...

    system users:
    user 1:
        name: Test Admin
        email: test-admin@example.com
        password: password
        role: admin
    user 2:
        ...
    ...

volttron:
    config directory path: ./volttron
    vip-address: tcp://127.0.0.1:23921
    ...

    agent info:
    agent 1:
        campus: campus01
        id: interface-01
        url: http://localhost:5000        
        ...
        data point:
            fcu_oveTSup_u:
                type: float
                units: K
                timezone: UTC
            ...
    agent 2:
        ...
    ...
```
For a complete exampl of both configuration modes (manual configs and brick import), see the provided example YAML input and output files in the `test` folder:
- `example_YAML-config.yml` — Manual definition of building units, web client/server, and VOLTTRON configs.
- `example_YAML-brick-config.yml` — Semantic model–based definition, where building units are auto-generated from a Brick Schema model (TTL).
- `example_brick.ttl` — A Brick Schema model to generate building unit configuration for demonstration.


## YAML Template for Quick Start
A ready-to-use YAML template (`template_YAML-config.yml`) is provided for beginners. This template gives you a starting point to quickly set up each section (`building unit`, `web client`, `web server`, `volttron`) without worrying about syntax, schema, or required keys. Users can easily copy this template , fill in only the values relevant to the deployment, and run the converter. The tool will handle defaults and validate required fields automatically.

The template covers all sections:
- `building unit` (manual and Brick-based system configuration)
- `web client` (UI application settings)
- `web server` (server application settings)
- `volttron` (middleware backend and agents)

For a quick start, an [industrial Brick Schema model](https://brickschema.org/ttl/mortar/bldg27.ttl)
, along with the corresponding YAML input file and translated building configuration files, is available in `quickstart/brick_bldg27`. Quick-start examples for two BOPTEST test cases—`bestest_air` and `bestest_hydronic`—can be found in `quickstart/bestest_air` and `quickstart/bestest_hydronic`, respectively.

## About `config directory path`
The converter is designed to generate each output file in the designated directory within this ORBIT repository. If users prefer, each YAML section can specify a `config directory path`. This key does not appear in the generated outputs. Instead, it controls where the converter writes the corresponding files. For instance:
```
building unit:
    config directory path: ./outputs/unit
```
→ All `config_<campus>-<building>-<system>.config` files are written into `./outputs/unit`.
This separation lets you organize outputs per component without editing paths manually.


## Repository layout
```
.
├─ main.py                  # CLI entrypoint
└─ utils/
   ├─ constants.py          # defaults, key maps, known env names
   ├─ general_utils.py      # shared I/O and string/YAML helpers
   ├─ building_config.py    # Key transforms, schedule/chart normalization
   ├─ brick_parser.py       # Brick TTL → building unit config files
   ├─ web_client.py         # .env_client writer
   ├─ web_server.py         # .env_server writer + system-user JSON (if present)
   └─ volttron.py           # VOLTTRON config + agent artifacts
```

## Installation
The package versions are pinned in `requirements.txt`. With Python 3.10 or later, from this folder:
```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```
In PowerShell, use `python -m venv .venv` and `.venv\Scripts\python` instead of `.venv/bin/python`.

## Quick start
1. Create your YAML with the sections you need:
- `building unit`
- `web client`
- `web server`
- `volttron`
2. (Optional) In any section, set `config directory path` to choose where outputs land.
3. Run the converter:
```
.venv/bin/python main.py -i path/to/config.yml
```
- `-i, --input` — path to the unified YAML file (required)
- The script prints the list of files it wrote, one per line

## Running without a local Python

The converter needs Python 3.10 or later (it uses `X | None` type hints). If you have Docker but no suitable Python, run it in a container. Mount the folder that holds your YAML as the working directory, because outputs are written relative to the YAML:

```bash
docker run --rm \
  -v "$PWD/configuration-converter:/converter:ro" \
  -v "$PWD/my-site:/work" -w /work \
  python:3.11-slim sh -c "pip install -q -r /converter/requirements.txt && python /converter/main.py -i my_config.yml"
```

**The examples.**
- **BOPTEST.** `examples/boptest/boptest_YAML-config.yml` writes each file where the ORBIT services read it, and the stack's `.env` (`docker env file`). Run the converter on it directly, or through the `configure` service in `examples/boptest/`, which runs it in a container.
- **Brick `bldg27`.** See [Brick example: `bldg27`](#brick-example-bldg27) below.

**Agent keys (`volttron` → `agent info`).**
- `id` names the agent. It becomes part of the file names (`interface_config_<id>`, `upgrade_rec_<id>`, …) and of the VOLTTRON topics. The legacy key `manager` is still accepted.
- `campus` forms the topic `devices/<campus>/<id>/all` (readings) and `.../control` (commands). The InterfaceAgent treats the agent as a BOPTEST connection when this segment is `BOPTEST`. A `building` key is used only when `campus` is absent.

**Login users.** `web server` → `system users` is written to `20211103151730-system-user.json` in the web-server output folder: an existing file is rewritten, otherwise it is created. The web app's `services` container seeds these users from `web-app/docker/init/`.

**Brick import.** Points are recognised by their Brick class, through `POINT_CLASS_TO_CANON` in `utils/brick_parser.py`:

| Brick class | Application variable |
|---|---|
| `Supply_Air_Temperature_Setpoint` | `SupplyAirSetpoint` |
| `Fan_Speed_Command` | `SupplyFanSpeed` |
| `Cooling_Zone_Air_Temperature_Setpoint` | `ZoneAirCoolingSetpoint` |
| `Heating_Zone_Air_Temperature_Setpoint` | `ZoneAirHeatingSetpoint` |
| `Zone_Air_Temperature_Setpoint` | both `ZoneAirCoolingSetpoint` and `ZoneAirHeatingSetpoint` |
| `Damper_Position_Setpoint` | `ZoneDamperPosition` |
| `Pump_Command` | `ControlStagePump` |
| `Heating_Command` | `HvacMode` |
| `Entering_Water_Temperature_Setpoint` | `SupplyHeaterSetpoint` |
| `Cooling_Temperature_Setpoint` | `ZoneOperativeCoolingSetpoint` |
| `Heating_Temperature_Setpoint` | `ZoneOperativeHeatingSetpoint` |

Points of other classes are skipped, and the output is written in a fixed (sorted) order. The last three classes give the variables of the BOPTEST Hydronic case; `Cooling_Temperature_Setpoint` and `Heating_Temperature_Setpoint` are broad Brick classes, mapped here to the operative setpoints. With them, `example_brick.ttl`'s zone `Zone6101` gets four points (`config_Campus01-Building6000-Zone6101.config`).

## Brick example: `bldg27`

The converter on the Brick model `bldg27`, compared with the committed output in `quickstart/brick_bldg27/unit`. Run it from the repository root, in a scratch folder outside the clone.

**bash or zsh:**

```bash
mkdir -p /tmp/orbit-brick
cp configuration-converter/quickstart/brick_bldg27/quickstart_brick_bldg27.yml /tmp/orbit-brick/
curl -fsSL -o /tmp/orbit-brick/bldg27.ttl https://brickschema.org/ttl/mortar/bldg27.ttl
shasum -a 256 /tmp/orbit-brick/bldg27.ttl        # or: sha256sum
docker run --rm -v "$PWD/configuration-converter:/converter:ro" -v /tmp/orbit-brick:/work -w /work python:3.11-slim sh -c "pip install -q -r /converter/requirements.txt && python /converter/main.py -i quickstart_brick_bldg27.yml"
diff -r /tmp/orbit-brick/unit configuration-converter/quickstart/brick_bldg27/unit && echo identical
```

**Windows PowerShell:**

```powershell
$work = "$env:TEMP\orbit-brick"
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item configuration-converter/quickstart/brick_bldg27/quickstart_brick_bldg27.yml $work
curl.exe -fsSL -o "$work\bldg27.ttl" https://brickschema.org/ttl/mortar/bldg27.ttl
(Get-FileHash "$work\bldg27.ttl" -Algorithm SHA256).Hash
docker run --rm -v "${PWD}\configuration-converter:/converter:ro" -v "${work}:/work" -w /work python:3.11-slim sh -c "pip install -q -r /converter/requirements.txt && python /converter/main.py -i quickstart_brick_bldg27.yml"
$new = Get-ChildItem "$work\unit" | Get-FileHash | ForEach-Object { "$(Split-Path $_.Path -Leaf) $($_.Hash)" }
$ref = Get-ChildItem configuration-converter/quickstart/brick_bldg27/unit | Get-FileHash | ForEach-Object { "$(Split-Path $_.Path -Leaf) $($_.Hash)" }
if (Compare-Object $new $ref) { "different" } else { "identical" }
```

Both print `identical`: the converter writes 17 files `unit/config_Campus-bldg27-<zone>.config`, one per VAV zone served by AHU `AC07`, in a fixed order (it also writes `.env_server` and `.env_client`, which this example does not use). `Campus` is the converter's default campus name, because the model has none. With `bldg27.ttl` of 34,085 bytes and SHA-256 `1b1016b5e6dbd1ea22640505c0385cab9cc67f3469c1eb238d1d5ef32a4a0432` (as downloaded on 2026-11-27) the output matches; the Brick consortium maintains the model, and a changed model can give a different output. Behind a TLS-intercepting network, add `-e PIP_TRUSTED_HOST="pypi.org files.pythonhosted.org"` to `docker run`.

## Extending

- Add new human→machine key mappings in `constants.py` (e.g., for additional env vars).
- Customize defaults in `DEFAULTS`.
- Introduce a new output writer by following the pattern in `web_client.py`/`web_server.py` and calling it from `main.py`.