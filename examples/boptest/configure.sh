#!/bin/sh
# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0
#
# Runs the configuration converter on boptest_YAML-config.yml in a python:3.11-slim container:
#   docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm configure
set -e
cd /repo/examples/boptest
pip install --quiet --disable-pip-version-check --root-user-action=ignore -r /repo/configuration-converter/requirements.txt
python /repo/configuration-converter/main.py -i boptest_YAML-config.yml
echo "--- done"
