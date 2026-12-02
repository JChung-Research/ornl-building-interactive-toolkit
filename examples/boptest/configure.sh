#!/bin/sh
# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0
#
# Runs the configuration converter on boptest_YAML-config.yml inside a python:3.11-slim
# container. The YAML's paths write every file where the ORBIT services read it, and the
# stack's Docker settings to the repository's .env:
#   docker compose -p orbit-tools -f examples/boptest/docker-compose.tools.yml run --rm configure
set -e
cd /repo/examples/boptest
pip install --quiet --disable-pip-version-check --root-user-action=ignore pyyaml==6.0.2 rdflib==7.1.1
python /repo/configuration-converter/main.py -i boptest_YAML-config.yml
echo "--- done"
