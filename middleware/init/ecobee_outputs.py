# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

# Reference only, not imported: message formats of device-servers/server_ecobee_thermostat.py, with placeholder identifiers.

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
