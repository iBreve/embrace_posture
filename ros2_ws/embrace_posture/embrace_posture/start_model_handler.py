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

"""Start the embrace posture model handler node."""

import embrace_posture.model_handler

import rclpy
from rclpy.executors import MultiThreadedExecutor


def main():
    """Start the model handler executor."""
    rclpy.init()

    node = embrace_posture.model_handler.EmbracePostureModelHandler()
    executor = MultiThreadedExecutor()
    executor.add_node(node)

    try:
        executor.spin()
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        node.get_logger().info('Shutting down model handler executor')
        node.destroy_node()


if __name__ == '__main__':
    main()
