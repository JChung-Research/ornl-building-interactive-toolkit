# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

import json
import os
from datetime import datetime
from pymodbus.client import ModbusTcpClient
from time import gmtime, strftime
from flask import Flask
from flask_restful import Resource, Api

# ------------------------------------------------------------
# Modbus Configuration
# ------------------------------------------------------------
# Meters, their circuits and room names: a JSON file in the format of modbus_meters.example.json.
MODBUS_METERS_FILE = os.environ.get('MODBUS_METERS_FILE', '/app/modbus_meters.json')
MODBUS_PORT = 502

file_name = "power_data.json"

# ------------------------------------------------------------
# Utility Functions
# ------------------------------------------------------------

def load_meters():
    """The meters of MODBUS_METERS_FILE: [{"name", "host", "port", "circuits", "rooms"}]."""
    with open(MODBUS_METERS_FILE, encoding='utf-8') as fh:
        meters = json.load(fh).get('meters', [])
    if not meters or not all(m.get('host') for m in meters):
        raise ValueError(f"no meters with a host in {MODBUS_METERS_FILE}")
    return meters

def convert_measurement(measurement_reading):
    if not measurement_reading.isError():
        value = measurement_reading.registers[0]
        if value > 32768:
            value -= 65536
        return value
    else:
        print(f"Error reading: {measurement_reading}")
        return None

# ------------------------------------------------------------
# Main Job
# ------------------------------------------------------------
def read_floor_data(client, circuit_list, room_mapping, floor_name):
    floor_data = {}
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for circuit_id in circuit_list:
        power_address = circuit_id * 10 + 5
        voltage_address = circuit_id * 10
        current_address = circuit_id * 10 + 2
        pf_address = circuit_id * 10 + 4

        try:
            power_value = convert_measurement(client.read_holding_registers(address=power_address, count=2))
            voltage_value = convert_measurement(client.read_holding_registers(address=voltage_address, count=2)) * 0.1
            current_value = convert_measurement(client.read_holding_registers(address=current_address, count=2)) * 0.01
            pf_value = convert_measurement(client.read_holding_registers(address=pf_address, count=2)) * 0.001

            room = room_mapping.get(circuit_id, f"Unknown {floor_name} Circuit {circuit_id}")
            floor_data[room] = {
                "time": timestamp,
                "power": power_value,
                "voltage": voltage_value,
                "current": current_value,
                "power_factor": pf_value
            }

            print(f"{floor_name} - {room}: P={power_value}, V={voltage_value}, I={current_value}, PF={pf_value}")

        except Exception as e:
            print(f"⚠️ Error reading circuit {circuit_id} on {floor_name}: {e}")

    return floor_data

class building_data(Resource):
    '''Interface to get the energy data from Modbus devices.''' 
    def get(self):
        now = strftime("%Y-%m-%d-%H-%M-%S", gmtime())
        output = {}

        try:
            meters = load_meters()
        except (OSError, ValueError) as e:
            message = f"No Modbus meters configured ({e}); see device-servers/README.md"
            print(message)
            return {'status': 503, 'message': message, 'payload': None}

        for meter in meters:
            name = meter.get('name', meter['host'])
            client = ModbusTcpClient(meter['host'], port=int(meter.get('port', MODBUS_PORT)))
            if client.connect():
                rooms = {int(k): v for k, v in meter.get('rooms', {}).items()}
                output.update(read_floor_data(client, meter.get('circuits', []), rooms, name))
                client.close()
            else:
                print(f"Failed to connect to meter {name} at {meter['host']}.")

        print("Output from Modbus API: ", output)        

        return {'status': 200, 'message': None, 'payload': {'output': output, 'time': now}}

class health(Resource): 
    def get(self): 
        ts_local = datetime.now().astimezone().isoformat()

        return {'status': 200, 'message': None, 'payload': {"time": ts_local}}

# ------------------------------------------------------------
# API Configuration
# ------------------------------------------------------------
app = Flask(__name__)
api = Api(app)

api.add_resource(building_data, '/get_point')
api.add_resource(health, '/ping')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5008, debug=False)