#!/bin/sh
# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0
#
# Runs the configuration converter on boptest_YAML-config.yml and puts each generated
# file where the ORBIT services read it. Runs inside a python:3.11-slim container:
#   docker compose -f examples/boptest/docker-compose.tools.yml run --rm configure
set -e
cd /repo/examples/boptest
pip install --quiet --disable-pip-version-check --root-user-action=ignore pyyaml==6.0.2 rdflib==7.1.1
rm -rf generated
python /repo/configuration-converter/main.py -i boptest_YAML-config.yml

echo "--- placing generated files"
cp -v generated/unit/*.config /repo/web-app/configs/                                   # building units -> web server
cp -v generated/web-server/20211103151730-system-user.json /repo/web-app/docker/init/  # login users -> seed folder
cp -v generated/web-client/.env_client /repo/web-app/web-client/.env_client            # UI settings -> client build
cp -v generated/middleware/middleware_config/config /repo/middleware/middleware_config/config
cp -v generated/middleware/agent_config/* /repo/middleware/agent_config/               # agent configs -> middleware image
cp -v generated/middleware/scripts/* /repo/middleware/scripts/                         # agent install scripts
echo "--- done"
