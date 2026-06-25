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

"""Implement the embrace posture skill ROS 2 lifecycle node."""

import math
import time
from typing import Callable, List, Optional, Tuple

from embrace_posture_skill_msgs.action import EmbracePosture
from embrace_posture_skill_msgs.msg import PostureLabelArray

from rcl_interfaces.msg import ParameterDescriptor

from rclpy.action import ActionServer, GoalResponse
from rclpy.lifecycle import Node
from rclpy.lifecycle import State
from rclpy.lifecycle import TransitionCallbackReturn

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue

from std_msgs.msg import Bool

from std_skills.msg import Result


class EmbracePostureSkillImpl(Node):
    """Implementation of embrace_posture.

    This is the main class for the skill. It is a ROS2 node that uses the
    lifecycle feature of ROS2 to manage its states.

    The node accepts posture search goals and decides if a target class appears
    frequently enough during the configured observation window. Detection and
    classification are performed by the companion model_handler node.
    """
    
    def __init__(self) -> None:
        """Construct the node."""
        super().__init__('skill_embrace_posture')

        # Declare ROS parameters
        #
        # These can also be seen in config/00-defaults.yml
        self.declare_parameter(
            'posture_topic', '/skill/embrace_posture/posture',
            ParameterDescriptor(description='The topic to subscribe to for the posture class output of type embrace_posture_skill_msgs/PostureLabelArray')
        )
        self.declare_parameter(
            'compute_enable_topic', '/skill/embrace_posture/compute_enable',
            ParameterDescriptor(description='The topic to publish for enabling model_handler inference of type std_msgs/Bool')
        )
        self.declare_parameter(
            'nb_duration_splits', 10,
            ParameterDescriptor(description='The number of splits to divide the duration into')
        )
        self.declare_parameter(
            'nb_persons', 6,
            ParameterDescriptor(description='The number of persons the model looks at')
        )

        self.get_logger().info('Initialising...')
        self._timer = None
        self._diag_pub = None
        self._diag_timer = None
        self._posture_sub = None
        self._compute_enable_pub = None

        self.current_class_counts = {}
        self.should_compute = False
        self._nb_requests = 0

        self.get_logger().info('Skill embrace_posture started, but not yet configured.')

    def posture_callback(self, msg: PostureLabelArray) -> None:
        """Accumulate posture labels from the model handler during a skill run."""
        # make sure we are allowed to compute
        if not self.should_compute:
            return
        
        # record how much we see the class computed
        for i, pose_class in enumerate(msg.labels):
            if pose_class not in self.current_class_counts.setdefault(i, {}):
                self.current_class_counts[i][pose_class] = 1
            else:
                self.current_class_counts[i][pose_class] += 1

    def _set_compute_enable(self, enabled: bool) -> None:
        """Tell the model handler whether to run inference."""
        self.should_compute = enabled
        out = Bool()
        out.data = enabled
        self._compute_enable_pub.publish(out)

    def publish_feedback(self, goal_handle, duration_remaining: float, message: str) -> None:
        """Publish feedback to the goal handle."""
        feedback_msg = EmbracePosture.Feedback(
            duration_remaining=duration_remaining,
            message=message
        )
        goal_handle.publish_feedback(feedback_msg)

    def run_skill(
        self,
        class_to_look_for: str,
        duration_seconds: float,
        class_appearance_percentage: float,
        feedback_cb: Optional[Callable[[float, str], None]] = None,
        cancel_cb: Optional[Callable[[], bool]] = None,
    ) -> bool:
        """Run skill loop and return whether target class was found."""
        if feedback_cb is not None:
            feedback_cb(
                duration_seconds,
                f'Starting search for "{class_to_look_for}" for {duration_seconds:.1f}s',
            )
        else:
            self.get_logger().warning('No feedback callback provided')

        self.current_class_counts = { person_id: {} for person_id in range(self.get_parameter("nb_persons").value)}

        # allow compute for duration seconds
        self._set_compute_enable(True)
        try:
            for i in range(int(self.get_parameter('nb_duration_splits').value)):
                if feedback_cb is not None:
                    feedback_cb(duration_seconds - (duration_seconds * i / float(self.get_parameter('nb_duration_splits').value)), f'Searching for {class_to_look_for}')
                if cancel_cb is not None and cancel_cb():
                    self.get_logger().info('Skill cancelled')
                    raise Exception('Skill cancelled')
                time.sleep(duration_seconds / float(self.get_parameter('nb_duration_splits').value))
        except Exception as e:
            raise e
        finally:
            self._set_compute_enable(False)
        
        if feedback_cb is not None:
            feedback_cb(0.0, f'Finished searching for {class_to_look_for}, processing result...')

        # process the results of the compute for each person
        for person_id in range(self.get_parameter("nb_persons").value):
            total = sum(self.current_class_counts.get(person_id, {0:0}).values())
            target_class_counts = 0
            if total > 0:
                target_class_counts = self.current_class_counts.get(person_id, {0:0}).get(class_to_look_for, 0)
                found = (float(target_class_counts) / float(total)) > class_appearance_percentage
                if found: return True
        
        return False

    def _resolve_and_validate_goal_params(self, goal_request) -> Tuple[Optional[Tuple[str, float, float]], Optional[str]]:
        """Resolve request values with parameter fallback and validate them."""
        class_to_look_for = str(goal_request.class_to_look_for).strip()
        duration_seconds = goal_request.duration_seconds
        class_appearance_percentage = goal_request.class_appearance_percentage

        if not class_to_look_for:
            return None, 'class_to_look_for must be a non-empty string'

        if not isinstance(duration_seconds, (int, float)) or not math.isfinite(duration_seconds):
            return None, 'duration_seconds must be a finite number'
        if duration_seconds <= 0.0:
            return None, 'duration_seconds must be > 0.0 seconds'

        if not isinstance(class_appearance_percentage, (int, float)) or not math.isfinite(class_appearance_percentage):
            return None, 'class_appearance_percentage must be a finite number'
        if class_appearance_percentage <= 0.0 or class_appearance_percentage > 1.0:
            return None, 'class_appearance_percentage must be in range (0.0, 1.0]'

        return (
            class_to_look_for,
            float(duration_seconds),
            float(class_appearance_percentage),
        ), None

    def on_request_goal(self, goal_handle):
        """Accept incoming goal if appropriate."""
        if self._state_machine.current_state[1] != 'active':
            self.get_logger().error('Skill is not active yet, rejecting goal')
            return GoalResponse.REJECT

        _, error = self._resolve_and_validate_goal_params(goal_handle)
        if error is not None:
            self.get_logger().error(f'Rejecting goal due to invalid request parameters: {error}')
            return GoalResponse.REJECT

        self.get_logger().info(f'Accepted a new goal: {goal_handle}')
        return GoalResponse.ACCEPT

    def on_request_exec(self, goal_handle):
        """Process incoming goal."""
        self.get_logger().info(f'Executing the skill with goal handle request: {goal_handle.request}')

        # perform request here
        # perform request here
        try:
            found = self.run_skill(
                goal_handle.request.class_to_look_for, 
                goal_handle.request.duration_seconds, 
                goal_handle.request.class_appearance_percentage,
                feedback_cb=lambda duration_remaining, message: self.publish_feedback(goal_handle, duration_remaining, message),
                cancel_cb=lambda: goal_handle.is_cancel_requested,
            )
        except Exception as e:
            self.get_logger().error(f'Error executing skill: {e}')
            goal_handle.abort()
            return EmbracePosture.Result(
                found=False,
                result=Result(
                    error_code=255,
                    error_msg=str(e)
                )
            )

        self.get_logger().info('Goal executed successfully')
        goal_handle.succeed()
        return EmbracePosture.Result(
                found=found,
                result=Result(
                    error_code=0,
                    error_msg=''
                ),
            )

    #################################
    #
    # Lifecycle transitions callbacks
    #
    def on_configure(self, state: State) -> TransitionCallbackReturn:
        """
        Configure the skill.

        While the skill is configured, but not activated, it should not
        perform any actions that are not required for configuration, such as
        effectively processing data or calling external services.
        For instance, incoming goals on an action server should be rejected.

        :return: The state machine either invokes a transition to the
            'inactive' state or stays in 'unconfigured' depending on the
            return value.
            TransitionCallbackReturn.SUCCESS transitions to 'inactive'.
            TransitionCallbackReturn.FAILURE transitions to 'unconfigured'.
            TransitionCallbackReturn.ERROR or any uncaught exceptions to
            'errorprocessing'
        """
        self._nb_requests = 0

        # note that we create the action server in the configure state,
        # so that the API is available to users, but we only start accepting
        # goals in the activate state
        self.skill_server = ActionServer(self,
                                         EmbracePosture,
                                         '/skill/embrace_posture',
                                         goal_callback=self.on_request_goal,
                                         execute_callback=self.on_request_exec)

        # configure and start diagnostics publishing
        self._diag_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 1)
        self._diag_timer = self.create_timer(1., self.publish_diagnostics)

        self._posture_sub = self.create_subscription(
            PostureLabelArray,
            self.get_parameter('posture_topic').value,
            self.posture_callback,
            10
        )
        self._compute_enable_pub = self.create_publisher(
            Bool,
            self.get_parameter('compute_enable_topic').value,
            10
        )

        self.get_logger().info('Skill embrace_posture is configured, but not yet active')
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: State) -> TransitionCallbackReturn:
        """Activate the skill."""
        self.get_logger().info('Skill embrace_posture is active and running')
        return super().on_activate(state)

    def on_deactivate(self, state: State) -> TransitionCallbackReturn:
        """Deactivate the skill."""
        self._set_compute_enable(False)
        self.get_logger().info('Skill embrace_posture is stopped (inactive)')
        return super().on_deactivate(state)

    def on_shutdown(self, state: State) -> TransitionCallbackReturn:
        """
        Shutdown the node, after a shutting-down transition is requested.

        :return: The state machine either invokes a transition to the
            'finalized' state or stays in the current state depending on the
            return value.
            TransitionCallbackReturn.SUCCESS transitions to 'finalized'.
            TransitionCallbackReturn.FAILURE remains in current state.
            TransitionCallbackReturn.ERROR or any uncaught exceptions to
            'errorprocessing'
        """
        self.get_logger().info('Shutting down embrace_posture skill.')

        self.skill_server.destroy()

        self.destroy_timer(self._diag_timer)
        self.destroy_publisher(self._diag_pub)
        self.destroy_publisher(self._compute_enable_pub)

        self.get_logger().info('Skill embrace_posture finalized.')
        return TransitionCallbackReturn.SUCCESS

    #################################

    def publish_diagnostics(self):
        """Publish the current diagnostic status."""
        arr = DiagnosticArray()
        msg = DiagnosticStatus(
            level=DiagnosticStatus.OK,
            name='/skill/embrace_posture',
            message='skill embrace_posture is running',
            values=[
                KeyValue(key='Module name', value='embrace_posture'),
                KeyValue(key='Current lifecycle state',
                         value=self._state_machine.current_state[1]),
                KeyValue(key='# invokations', value=str(self._nb_requests)),
            ],
        )

        arr.header.stamp = self.get_clock().now().to_msg()
        arr.status = [msg]
        self._diag_pub.publish(arr)
