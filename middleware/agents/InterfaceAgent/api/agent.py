# Modifications Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

# -*- coding: utf-8 -*- {{{
# vim: set fenc=utf-8 ft=python sw=4 ts=4 sts=4 et:
#
# Copyright 2020, Battelle Memorial Institute.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# This material was prepared as an account of work sponsored by an agency of
# the United States Government. Neither the United States Government nor the
# United States Department of Energy, nor Battelle, nor any of their
# employees, nor any jurisdiction or organization that has cooperated in the
# development of these materials, makes any warranty, express or
# implied, or assumes any legal liability or responsibility for the accuracy,
# completeness, or usefulness or any information, apparatus, product,
# software, or process disclosed, or represents that its use would not infringe
# privately owned rights. Reference herein to any specific commercial product,
# process, or service by trade name, trademark, manufacturer, or otherwise
# does not necessarily constitute or imply its endorsement, recommendation, or
# favoring by the United States Government or any agency thereof, or
# Battelle Memorial Institute. The views and opinions of authors expressed
# herein do not necessarily state or reflect those of the
# United States Government or any agency thereof.
#
# PACIFIC NORTHWEST NATIONAL LABORATORY operated by
# BATTELLE for the UNITED STATES DEPARTMENT OF ENERGY
# under Contract DE-AC05-76RL01830
# }}}


import logging
import sys
import importlib

import requests
import json
from datetime import datetime, timedelta
from volttron.platform.agent import utils
from volttron.platform.messaging.health import STATUS_GOOD
from volttron.platform.vip.agent import Agent, Core, PubSub
from volttron.platform.scheduling import periodic
from volttron.platform.messaging.headers import TIMESTAMP
from volttron.platform.agent.utils import (get_aware_utc_now,
                                           format_timestamp)

utils.setup_logging()
_log = logging.getLogger(__name__)
__version__ = '3.3'

DEFAULT_HEARTBEAT_PERIOD = 60
API_HEADER = {'Content-Type': 'application/json'}

# Temperature unit converters (Kelvin / Fahrenheit degree)
def temp_f_to_k(f: float) -> float:
    return ((f - 32) * 5) / 9 + 273.15

def temp_k_to_f(k: float) -> float:
    return ((k - 273.15) * 9) / 5 + 32

class InterfaceAgent(Agent):
    """Listens to everything and publishes a heartbeat according to the
    heartbeat period specified in the settings module.
    """

    def __init__(self, config_path, **kwargs):
        super().__init__(**kwargs)
        self.config = utils.load_config(config_path)
        self._heartbeat_period = self.config.get('heartbeat_period',
                                                 DEFAULT_HEARTBEAT_PERIOD)
        self.url = self.config.get('url', None)
        self.api = self.config.get('api', None)
        self.topic = self.config.get('topic', None)
        self.points = self.config.get('data_point', None)
        self.inputs = self.config.get('inputs', None)
        # The configuration converter writes no 'building'/'manager' keys; take them from the topic
        # 'devices/<building>/<manager>/all' when they are absent.
        _parts = (self.topic or '').split('/')
        self.building_id = self.config.get('building') or (_parts[1] if len(_parts) > 2 else None)
        self.manager_id = self.config.get('manager') or (_parts[2] if len(_parts) > 2 else None)
        self.u = None
        self._scenario_ended = False   # BOPTEST: set once the scenario's end is reached
        self._last_sent_signals = {}
        self._last_sent_time = {}

        if self.config['module'] is not None:
            try:
                control_class="{}.{}".format(self.config['module'],self.config['class'])
                controller = importlib.import_module(control_class)
                self.initialize = controller.initialize
                self.preprocessing = getattr(controller, "preprocessing", None)
                self.thermostat_control = getattr(controller, "thermostat_control", None)
            except:
                _log.error('Invalid control module')    
        try:
            self._heartbeat_period = int(self._heartbeat_period)
        except:
            _log.warning('Invalid heartbeat period specified setting to default')
            self._heartbeat_period = DEFAULT_HEARTBEAT_PERIOD        

    @Core.receiver('onstart')
    def onstart(self, sender, **kwargs):
        self.subscribe()
        if self.config['module'] is not None:
            control_class="{}.{}".format(self.config['module'],self.config['class'])
            controller = importlib.import_module(control_class)
            self.initialize = controller.initialize
            self.preprocessing = getattr(controller, "preprocessing", None)
            self.convert_names_to_ids = getattr(controller, "convert_names_to_ids", None)
            self.url = self.initialize(self.url, self.manager_id) # Provide to 'control_init.py' with testcase info for BOPTEST initialization
        if self._heartbeat_period != 0:
            self.core.schedule(periodic(self._heartbeat_period), self.control_update)

    def control_update(self):
        headers = {TIMESTAMP: format_timestamp(get_aware_utc_now())}

        # BOPTEST API inputs to activate all building systems in the test case
        if self.building_id == 'BOPTEST':
            if self._scenario_ended:
                return
            # Check the temperature variables whose unit is Kelvin to convert it to Fahrenheit degree, using 'interface_config' files
            # Temperatures exchanged with BOPTEST in kelvin: old configs mark them unit 'F' (app side),
            # converter-generated configs mark them units 'K' (BOPTEST side).
            temp_k_vars = [k for k, v in self.points.items() if v.get('unit') == 'F' or v.get('units') == 'K']

            if self.u is not None:
                _log.info(f"[BOPTEST] self.u.get('payload'): {self.u.get('payload')}")
                # Convert Fahrenheit degree to Kelvin unit for the BOPTEST API
                data = {
                    k: temp_f_to_k(v) if k in temp_k_vars else v
                    for k, v in self.u.get('payload').items()
                    }
                # Override (activate) only the inputs that are sent with a value, so each '<name>_u'
                # travels with its '<name>_activate'. Until the gateway has answered (self.u is None)
                # no overrides are sent and BOPTEST keeps its baseline control.
                data.update({k[:-len('_u')] + '_activate': 1 for k in list(data) if k.endswith('_u')})
            else:
                data = {} 

            _log.info('Inputs for BOPTEST advance "{}": {}'.format(self.manager_id, data))
            result = requests.post('{}'.format(self.url),
                                                    json=data,
                                                    headers=API_HEADER).json()

        # API inputs for device servers (real buildings)
        else:
            _log.info(f'"/get_point" request to {self.manager_id} API')
            try:
                result = requests.get('{}/get_point'.format(self.url),
                                      headers=API_HEADER).json()
            except Exception as e:
                _log.error(f'[InterfaceAgent] GET /get_point from {self.manager_id} failed: {e}')
                return

            if result['status'] == 200:
                _log.info('"/get_point" result from {}: {}'.format(
                    self.manager_id, result.get('payload')))
                temp1, temp2 = self.preprocessing(result.get('payload'), self.points)

                # Publish sensor data to VOLTTRON (RecvAgent forwards to ui_gateway)
                message = [temp1, temp2]
                try:
                    self.vip.pubsub.publish(peer='pubsub', topic=self.topic,
                                            message=message,
                                            headers=headers).get(timeout=2)
                except Unreachable as exc:
                    self.connect_error = True
                    self.stop()

                # Apply control signals (self.u from RecvAgent via VOLTTRON) to device
                if self.u is not None and self.thermostat_control is not None:
                    payload = self.u.get('payload') if isinstance(self.u, dict) else self.u
                    _log.info(f'self.u: {self.u} '
                                f'payload: {payload}')
                    if payload:
                        tc_input = (self.convert_names_to_ids(payload)
                                    if self.convert_names_to_ids else payload)
                        thermostat_set_points = self.thermostat_control(tc_input)

                        # Skip if signal unchanged and less than 30 min since last send
                        now = datetime.now()
                        signal_key = str(sorted(thermostat_set_points.items()))
                        last_key = self._last_sent_signals.get('_all')
                        last_time = self._last_sent_time.get('_all')
                        if (last_key == signal_key
                                and last_time is not None
                                and (now - last_time) < timedelta(minutes=30)):
                            _log.info('Skipping duplicate control signal (unchanged, <30min)')
                        else:
                            _log.info(f'Forwarding control signals to '
                                        f'{self.manager_id}: {thermostat_set_points}')
                            try:
                                r = requests.put('{}/set_point'.format(self.url),
                                                 json=thermostat_set_points,
                                                 headers=API_HEADER).json()
                                _log.info(f'Results: {r}')
                                if r['status'] == 200:
                                    self._last_sent_signals['_all'] = signal_key
                                    self._last_sent_time['_all'] = now
                                    _log.info(f'Control signals forwarded to '
                                              f'{self.manager_id}: {thermostat_set_points}')
                            except Exception as e:
                                _log.error(f'[InterfaceAgent] PUT /set_point to '
                                           f'{self.manager_id} failed: {e}')
            else:
                _log.error('Error during access to drivers: ' + result['message'])
            return

        if result['status'] == 200:
            if self.building_id == 'BOPTEST':
                if not result.get('payload'):
                    # After the scenario's end time BOPTEST answers 200 with an empty payload and the message
                    # 'End of test case scenario time period reached.': stop stepping and publish nothing.
                    self.end_of_scenario(result.get('message'))
                    return
                _log.info('Advance result: {}'.format(result.get('payload')))
                raw_data = {
                        k: temp_k_to_f(v) if k in temp_k_vars else v
                        for k, v in result.get('payload').items()
                        if k in self.points
                    }

                _log.info('raw_data: {}'.format(raw_data))

                temp1 = {}
                temp2 = {}
                for key in raw_data:
                    temp1[key] = raw_data[key]
                    temp2[key] = self.points[key]

                # BOPTEST's simulated time (seconds since Jan 1) travels with the readings, so that the gateway can stamp
                # them with it. It is not a data point: it has no entry in temp2, and the gateway removes it again.
                if 'time' in result.get('payload'):
                    temp1['time'] = result['payload']['time']

            message = [temp1, temp2]
            try:
                self.vip.pubsub.publish(peer='pubsub',
                                        topic=self.topic,
                                        message=message,
                                        headers=headers).get(timeout=2)
            except Unreachable as exc:
                self.connect_error = True
                self.stop()
        else:
            _log.error('Error during the access to the drivers: ' + result['message'])


    def end_of_scenario(self, message):
        """Stop stepping BOPTEST after the scenario's end, and release the test so that its worker is free."""
        self._scenario_ended = True
        _log.info('[BOPTEST] "{}": {} No more steps.'.format(self.manager_id, message))
        base, _, testid = self.url.rpartition('/advance/')   # self.url is <BOPTEST>/advance/<testid> (control_init)
        stop_url = '{}/stop/{}'.format(base, testid)
        try:
            # No JSON content type: BOPTEST parses every application/json request as JSON, so an empty body fails with 500 "Unexpected end of JSON input".
            r = requests.put(stop_url, timeout=30)
            log = _log.info if r.status_code == 200 else _log.warning
            log('[BOPTEST] PUT {}: {} {}'.format(stop_url, r.status_code, r.text[:200]))
        except Exception as e:
            _log.warning('[BOPTEST] PUT {} failed: {}'.format(stop_url, e))

    def subscribe(self):
        """
        Subscribe to VOLTTRON topics
        :return:
        """
        topic = self.inputs.get('topic', None)
        if topic is not None:
            callback = self.on_match_topic
            _log.info('[InterfaceAgent] subscribed to ' + topic)
            self.vip.pubsub.subscribe(peer='pubsub', prefix=topic, callback=callback)

    def on_match_topic(self, peer, sender, bus, topic, headers, message):
        """
        Callback to capture VOLTTRON messages
        :param peer: 'pubsub'
        :param sender: sender identity
        :param bus:
        :param topic: topic for the message
        :param headers: message header
        :param message: actual message
        :return:
        """

        if message is None:
            return
        # If payload is None, there are no control signals — suppress thermostat control
        payload = message.get("payload") if isinstance(message, dict) else message
        if payload is None:
            self.u = None
            return
        self.u = message

def main(argv=sys.argv):
    '''Main method called by the eggsecutable.'''
    try:
        utils.vip_main(InterfaceAgent, version=__version__)
    except Exception as e:
        _log.exception('unhandled exception')

if __name__ == '__main__':
    # Entry point for script
    sys.exit(main())
