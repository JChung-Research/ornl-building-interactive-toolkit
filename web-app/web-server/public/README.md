# web-server/public

The web server serves the operator UI from this folder. Everything else in this folder is build
output, so it is not tracked. To create it:

```bash
docker build -f web-app/web-client/Dockerfile.build \
  --output type=local,dest=web-app/web-server/public \
  web-app/web-client
```

Build the UI before `docker compose build`. The `app` image copies this folder at build time.
See [`../../../BOPTEST_EXAMPLE.md`](../../../BOPTEST_EXAMPLE.md), step 4.
