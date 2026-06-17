# Copyright (c) 2026 iBreve Ltd. All rights reserved.
# Lead development: [Seán O'Riordan] (https://github.com/seanie5011)
#
# Licensed under the Apache License, Version 2.0 (the 'License');
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an 'AS IS' BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Report posture decision events to Orion-LD."""

import asyncio
import threading
import uuid

import aiohttp

import rclpy
from rclpy.qos import QoSProfile

from std_msgs.msg import String

NGSI_CONTEXT = ['https://uri.etsi.org/ngsi-ld/v1/ngsi-ld-core-context.jsonld']


class PostureOrionReporter:
    """Reports posture decision events to Orion-LD."""

    def __init__(self, node) -> None:
        """Initialize the Orion-LD reporter."""
        self._node = node
        self._orion_ld_url = ''
        self._session_id = ''
        self._session_sub = None  # kept to retain ROS subscription reference
        self._loop = None
        self._thread = None
        self._http = None

    def start(self, orion_ld_url: str) -> None:
        """Start the background Orion-LD reporting resources."""
        self._orion_ld_url = orion_ld_url.rstrip('/')
        self._node.get_logger().info(
            f'Starting Orion-LD reporter at {self._orion_ld_url}'
        )
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever,
            daemon=True,
        )
        self._thread.start()
        self._node.get_logger().debug(
            'Background asyncio loop started for Orion-LD reporting'
        )
        asyncio.run_coroutine_threadsafe(
            self._open_http_session(),
            self._loop,
        ).result()
        self._node.get_logger().debug(
            'HTTP session initialized for Orion-LD reporting'
        )

        session_qos = QoSProfile(
            reliability=rclpy.qos.ReliabilityPolicy.RELIABLE,
            history=rclpy.qos.HistoryPolicy.KEEP_LAST,
            depth=1,
            durability=rclpy.qos.DurabilityPolicy.TRANSIENT_LOCAL,
        )
        self._session_sub = self._node.create_subscription(
            String,
            '/session_id',
            self._on_session_id,
            session_qos,
        )
        self._node.get_logger().info(
            'Orion-LD reporter subscribed to /session_id'
        )

    def stop(self) -> None:
        """Stop the background Orion-LD reporting resources."""
        if self._loop is None or self._thread is None:
            self._node.get_logger().info(
                'Orion-LD reporter stop requested, but reporter was not '
                'running'
            )
            return

        self._node.get_logger().info('Stopping Orion-LD reporter')

        if self._http is not None:
            try:
                asyncio.run_coroutine_threadsafe(
                    self._http.close(),
                    self._loop,
                ).result(timeout=2.0)
                self._node.get_logger().info('Closed Orion-LD HTTP session')
            except Exception:
                self._node.get_logger().warning(
                    'Failed to close Orion-LD HTTP session cleanly'
                )

        if self._session_sub is not None:
            self._node.destroy_subscription(self._session_sub)
            self._session_sub = None

        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=2.0)
        self._http = None
        self._loop = None
        self._thread = None
        self._node.get_logger().info('Orion-LD reporter stopped')

    def report(
        self,
        value: str,
        timestamp: str,
    ) -> None:
        """Report a posture decision event to Orion-LD."""
        self._node.get_logger().debug(
            'Preparing Orion-LD posture decision '
            f'value={value} timestamp={timestamp} '
            f'session_id={self._session_id or "none"}'
        )

        if self._loop is None:
            self._node.get_logger().warning(
                'Skipping Orion-LD report because async loop is not '
                'initialized'
            )
            return

        future = asyncio.run_coroutine_threadsafe(
            self._post_decision_event(value, timestamp),
            self._loop,
        )
        future.add_done_callback(self._log_post_future_result)

    def _log_post_future_result(self, future) -> None:
        """Log unexpected async failures when publishing events."""
        try:
            future.result()
        except Exception as exc:
            self._node.get_logger().error(
                f'Orion-LD report task failed: {exc}'
            )

    def _on_session_id(self, msg: String) -> None:
        self._session_id = msg.data
        self._node.get_logger().info(f'Session updated: {self._session_id}')

    async def _open_http_session(self) -> None:
        if self._http is None or self._http.closed:
            self._node.get_logger().debug(
                'Creating new aiohttp session for Orion-LD'
            )
            self._http = aiohttp.ClientSession()

    async def _post_decision_event(
        self,
        value: str,
        timestamp: str,
    ) -> None:
        if self._http is None or self._http.closed:
            self._node.get_logger().debug(
                'HTTP session unavailable, re-opening before POST'
            )
            await self._open_http_session()

        if self._http is None:
            self._node.get_logger().error(
                'Unable to POST to Orion-LD because HTTP session is '
                'unavailable'
            )
            return

        event_id = f'urn:ngsi-ld:EmbraceEvent:{uuid.uuid4()}'
        payload = {
            'id': event_id,
            'type': 'EmbraceEvent',
            'label': {'type': 'Property', 'value': value},
            'timestamp': {'type': 'Property', 'value': timestamp},
            '@context': NGSI_CONTEXT,
        }
        endpoint = f'{self._orion_ld_url}/ngsi-ld/v1/entities'
        self._node.get_logger().debug(
            f'POSTing Orion-LD event to {endpoint}'
        )

        try:
            async with self._http.post(
                endpoint,
                json=payload,
                headers={'Content-Type': 'application/ld+json'},
                timeout=aiohttp.ClientTimeout(total=5.0),
            ) as resp:
                if resp.status not in (201, 409):
                    err = await resp.text()
                    self._node.get_logger().error(
                        f'EmbraceEvent POST failed with status '
                        f'{resp.status}: {err}'
                    )
                else:
                    self._node.get_logger().debug(
                        f'Orion-LD accepted event_id={event_id} with '
                        f'status={resp.status}'
                    )
        except Exception as exc:
            self._node.get_logger().warning(
                f'EmbraceEvent POST error: {exc}'
            )
