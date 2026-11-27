# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

# Message formats of the ecobee device server (device-servers/server_ecobee.py), for reference only;
# nothing imports this module. Thermostat identifiers and times are placeholders. In a deployment the
# keys of "output" are the ecobee thermostat identifiers listed in the ECOBEE_ROOM_ID_MAP CSV.

# /get_point
"""
{
    "status": 200,
    "message": null,
    "payload": {
        "output": {
            "thermostat-01": {
                "ZoneTemperature": 73.6,
                "Setpoint": {
                    "desiredHeat": 68,
                    "desiredCool": 74
                },
                "HVACMode": "auto"
            },
            "thermostat-02": {
                "ZoneTemperature": 72.1,
                "Setpoint": {
                    "desiredHeat": 70,
                    "desiredCool": 70
                },
                "HVACMode": "cool"
            }
        },
        "time": "YYYY-MM-DD-HH-MM-SS"
    }
}
"""
# /set_point

"""
input:
{
  "thermostat-01": {"TSet": 75}
}

output:
{
    "status": 200,
    "message": null,
    "payload": {
        "output": null,
        "time": "YYYY-MM-DD-HH-MM-SS"
    }
}
"""
