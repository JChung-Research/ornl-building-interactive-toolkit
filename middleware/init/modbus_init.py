# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

import logging, os
from volttron.platform.agent import utils
from typing import Dict, Tuple

utils.setup_logging()
_log = logging.getLogger(__name__)

HEADERS = {'Content-Type': 'application/json'}
# Payload entries to skip besides 'time', e.g. circuits that serve no room: MODBUS_EXCLUDE, comma-separated names.
to_exclude = ['time'] + [k.strip() for k in os.environ.get('MODBUS_EXCLUDE', '').split(',') if k.strip()]

def initialize(BASE, system_id):
    _log.info('Initialize agent "{}"'.format(system_id))
    url = f'{BASE}'
    return url

def preprocessing(payload: Dict, data_point: Dict) -> Tuple[Dict, Dict]:
    """
    Processes raw payload from the modbus API and aligns it with data point definitions.

    Args:
        payload (Dict): Incoming payload containing real-time energy data.
        data_point (Dict): Mapping of parameter names to their metadata from config files.

    Returns:
        Tuple[Dict, Dict]: 
            - temp1: Extracted real-time values for each room/parameter.
            - temp2: Corresponding metadata from data_point.
    """
    try:
        input_data = payload['output']
    except KeyError as e:
        _log.error(f"Error reading payload: missing key {e}. Payload was: {payload}")
        return {}, {}

    for key in to_exclude:
      if key in input_data:
        del input_data[key]

    temp1, temp2 = {}, {}
    for key, room_data in input_data.items():
        parts = key.split()
        key = parts[1] if len(parts) > 1 else key
        temp1.setdefault(key, {})
        temp2.setdefault(key, {})
        
        for subkey, subvalue in room_data.items():
            if subkey != 'time':
                temp1[key][subkey] = subvalue
                temp2[key][subkey] = data_point.get(subkey, {})

    return temp1, temp2