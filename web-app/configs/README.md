# ORBIT — Web-app configs (site-specific)

This folder is mounted read-only into the web server at `/app/configs`
(see [`../docker/docker-compose.yml`](../docker/docker-compose.yml)). It is also mounted
read-only into the UI gateway at `/app/unit_configs`
(see [`../../middleware/docker-compose.yml`](../../middleware/docker-compose.yml)). The
gateway reads each unit's time zone, schedule and default setpoints from it at startup, so
restart the `ui` service after the files change. Its contents depend on the deployment, so
none are included in the repository.

Place here the files that the repository's `.env` points to:

- `SETUP_FILES` — building unit configs (`config_<campus>-<building>-<system>.config`), generated
  by the [configuration converter](../../configuration-converter/).
  Examples: [`examples/config-files/unit/`](../../examples/config-files/unit/).
