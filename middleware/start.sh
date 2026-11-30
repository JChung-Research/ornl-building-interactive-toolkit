#!/bin/bash
# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

# Starts VOLTTRON and installs the agents the converter generated (middleware/scripts, middleware/agent_config).

cd /home/volttron/volttron || exit 1
source env/bin/activate

volttron -vv -l v.log > /dev/null 2>&1 &
disown
sleep 30

installed=0
# Recv agents first: pubsub does not queue, so the Interface agents' first readings need a subscriber.
for script in upgrade_scripts/upgrade_rec* upgrade_scripts/upgrade_interface*; do
  [ -f "$script" ] || continue
  cfg=$(grep -o -- '--config [^ ]*' "$script" | awk '{print $2}')
  if [ -n "$cfg" ] && [ ! -f "$cfg" ]; then
    echo "skip $script (no $cfg)"
    continue
  fi
  echo "install $script"
  bash "$script" && installed=$((installed + 1))
done
echo "installed $installed agent(s)"

python /home/volttron/ping_server.py > /tmp/ping.log 2>&1 &
disown

tail -f v.log
