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

"""ROS 2 lifecycle node for posture detection and classification."""

import os
import threading
from datetime import datetime, timezone
from typing import List, Tuple

from ament_index_python.packages import get_package_share_directory

import cv2

from cv_bridge import CvBridge

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue

from embrace_posture.orion_ld_reporting import PostureOrionReporter

from embrace_posture_skill_msgs.msg import PostureLabelArray

from hri_msgs.msg import Skeleton2D

import numpy as np

import onnxruntime as ort

from rcl_interfaces.msg import ParameterDescriptor

from rclpy.lifecycle import Node
from rclpy.lifecycle import State
from rclpy.lifecycle import TransitionCallbackReturn

from sensor_msgs.msg import Image

from std_msgs.msg import Bool


def resize_with_pad(img, target_h, target_w=None, color=(0, 0, 0)):
    """Resize an image with preserved aspect ratio and symmetric padding.

    Args:
        img: A numpy array of shape [H, W, C].
        target_h: Target output height (int).
        target_w: Target output width (int). If None, set equal to target_h.
        color: Padding color as a tuple (B, G, R). Defaults to (0, 0, 0).

    Returns:
        resized_img: A numpy array of shape [target_h, target_w, C].
        params: A dict containing transformation parameters:
            - scale (float): Resize scale factor applied to the original image.
            - pad_x (int): Horizontal padding (pixels) applied on the left.
            - pad_y (int): Vertical padding (pixels) applied on the top.
            - new_w (int): Width of the resized image before padding.
            - new_h (int): Height of the resized image before padding.
            - orig_w (int): Original image width.
            - orig_h (int): Original image height.
            - target_w (int): Output width.
            - target_h (int): Output height.

    Notes:
        - The image is scaled uniformly to fit within the target size.
        - Padding is applied equally on both sides (±1 pixel if odd).
        - The returned params can be used to map coordinates from the
        resized image back to the original image space.
    """
    if target_w is None:
        target_w = target_h

    h, w = img.shape[:2]

    scale = min(target_w / w, target_h / h)

    new_w = round(w * scale)
    new_h = round(h * scale)

    pad_x = (target_w - new_w) // 2
    pad_y = (target_h - new_h) // 2

    resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

    out = np.full((target_h, target_w, img.shape[2]), color, dtype=img.dtype)
    out[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized

    params = {
        'scale': scale,
        'pad_x': pad_x,
        'pad_y': pad_y,
        'new_w': new_w,
        'new_h': new_h,
        'orig_w': w,
        'orig_h': h,
        'target_w': target_w,
        'target_h': target_h,
    }

    return out, params


class EmbracePostureModelHandler(Node):
    """Detection and classification for the embrace posture skill.

    This is a ROS2 lifecycle node that subscribes to camera images, runs the
    ONNX posture model, classifies poses, and publishes posture labels.
    """

    def __init__(self) -> None:
        """Construct the node."""
        super().__init__('model_handler_embrace_posture')

        # Declare ROS parameters
        #
        # These can also be seen in config/00-defaults.yml
        self.declare_parameter(
            'camera_topic', '/camera/image_raw',
            ParameterDescriptor(description='The topic to subscribe to for the camera image of type sensor_msgs/Image')
        )
        self.declare_parameter(
            'posture_topic', '/skill/embrace_posture/posture',
            ParameterDescriptor(description='The topic to publish posture class output of type embrace_posture_skill_msgs/PostureLabelArray')
        )
        self.declare_parameter(
            'high_priority_topic', '/skill/embrace_posture/priority',
            ParameterDescriptor(description='The topic to publish high-priority posture output of type std_msgs/Bool')
        )
        self.declare_parameter(
            'compute_enable_topic', '/skill/embrace_posture/compute_enable',
            ParameterDescriptor(description='The topic to subscribe to for enabling inference of type std_msgs/Bool')
        )
        self.declare_parameter(
            'posture_model_name', 'model.onnx',
            ParameterDescriptor(description='The name of the ONNX model to use for posture detection')
        )
        self.declare_parameter(
            'confidence_threshold', 0.5,
            ParameterDescriptor(description='Minimum keypoint confidence for the rule-based classifier')
        )
        self.declare_parameter(
            'high_priority_class', 'higher',
            ParameterDescriptor(description='The class label for the high-priority posture')
        )
        self.declare_parameter(
            'use_orion_ld', False,
            ParameterDescriptor(description='Whether to use ORION-lD for FIWARE event reporting')
        )
        self.declare_parameter(
            'orion_ld_url', 'http://localhost:1026',
            ParameterDescriptor(description='ORION-LD base URL for FIWARE event reporting')
        )

        self.get_logger().info('Initialising...')
        self._timer = None
        self._diag_pub = None
        self._diag_timer = None
        self._image_sub = None
        self._compute_enable_sub = None
        self._posture_pub = None
        self._high_priority_pub = None

        self.model = None
        self.input_name = None
        self.input_shape = None
        self.input_dtype = None
        self.output_name = None
        self.output_shape = None

        self.processing_lock = threading.Lock()
        self.should_compute = False
        self.br = CvBridge()
        self._orion_reporter = None

        self.get_logger().info('Model handler embrace_posture started, but not yet configured.')

    def _load_model(self, model_path: str) -> ort.InferenceSession:
        """Load an ONNX model."""
        # create session
        session = ort.InferenceSession(model_path)
        return session

    def _warmup_model(self, warmup_runs: int = 10):
        """Warm up the model with dummy inputs."""
        self.get_logger().info('Warming up model...')
        dummy_input = np.random.randn(*self.input_shape).astype(self.input_dtype)
        
        # Perform warmup runs
        for i in range(warmup_runs):
            try:
                _ = self.model.run([self.output_name], {self.input_name: dummy_input.astype(self.input_dtype)})
            except Exception as e:
                self.get_logger().warning(f'Warmup run {i+1} failed: {e}')

        self.get_logger().info(f'Model warmup completed ({warmup_runs} runs)')

    def compute_enable_callback(self, msg: Bool) -> None:
        """Enable or disable inference based on an external signal."""
        self.should_compute = msg.data

    def image_callback(self, data: Image) -> None:
        """Process an incoming camera image when computation is enabled."""
        # make sure we are allowed to compute
        if not self.should_compute:
            return
        
        # make sure we only run one at a time
        with self.processing_lock:
            keypoints, _ = self.detect(data)
            pose_classes = self.classify(keypoints)
            self.handle_posture_pub(pose_classes)

    def detect(self, input_image: Image) -> Tuple[np.ndarray, np.ndarray]:
        """Run detection on an input image.

        Args:
            input_image: A ROS2 Image message.

        Returns:
            Tuple of `(keypoints, bboxes)`.
        """
        # preprocess frame
        # convert to cv2, RGB, letterbox, batched
        current_frame = self.br.imgmsg_to_cv2(input_image, desired_encoding='bgr8')
        current_frame = cv2.cvtColor(current_frame, cv2.COLOR_BGR2RGB)
        current_frame, lb = resize_with_pad(current_frame, self.input_shape[1], self.input_shape[2])
        current_frame = np.expand_dims(current_frame, axis=0)
        
        # retrieve keypoints and bboxes
        outputs = self.model.run([self.output_name], {self.input_name: current_frame.astype(self.input_dtype)})
        outputs = np.asarray(outputs).squeeze()
        keypoints = outputs[:, :51].reshape(6, 17, 3).astype(np.float32)
        bboxes = outputs[:, 51:].astype(np.float32)

        # process these to account for letterboxing
        keypoints[..., 0] = (keypoints[..., 0] * lb['target_h'] - lb['pad_y']) / lb['new_h']  # y
        keypoints[..., 1] = (keypoints[..., 1] * lb['target_w'] - lb['pad_x']) / lb['new_w']  # x
        bboxes[..., [0, 2]] = (bboxes[..., [0, 2]] * lb['target_h'] - lb['pad_y']) / lb['new_h']
        bboxes[..., [1, 3]] = (bboxes[..., [1, 3]] * lb['target_w'] - lb['pad_x']) / lb['new_w']
        
        # keep normalized range and leave scores intact
        np.clip(keypoints[:, :, 0], 0.0, 1.0, out=keypoints[:, :, 0])
        np.clip(keypoints[:, :, 1], 0.0, 1.0, out=keypoints[:, :, 1])
        np.clip(bboxes[:, 0], 0.0, 1.0, out=bboxes[:, 0])
        np.clip(bboxes[:, 1], 0.0, 1.0, out=bboxes[:, 1])
        np.clip(bboxes[:, 2], 0.0, 1.0, out=bboxes[:, 2])
        np.clip(bboxes[:, 3], 0.0, 1.0, out=bboxes[:, 3])

        # for this specific model, we need to add the neck point (mid-point of two shoulders)
        neck_points = (keypoints[:, 5, :] + keypoints[:, 6, :]) / 2  # shape [n_persons, 3]
        keypoints = np.concatenate((keypoints, neck_points[:, np.newaxis, :]), axis=1)
        # now we rearrange so that the indices match the hri_msgs/Skeleton2D standard
        keypoints = keypoints[:, [0, 17, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 1, 2, 3, 4]]

        return keypoints, bboxes

    def classify(self, keypoints: np.ndarray) -> List[str]:
        """Classify postures using keypoint positions.

        TODO: Replace with your own rule.
        The current rule is an example to detect if the left wrist is higher than the right wrist.
        It returns 'higher' if true and 'lower' if false, if the confidence is too low return 'na'.

        Args:
            keypoints: A numpy array of shape [6, 18, 3].

        Returns:
            A list of lists of strings of class names, one list for each person in the image.
        """
        classes = []
        for person_id in range(keypoints.shape[0]):
            left_wrist = keypoints[person_id, Skeleton2D.LEFT_WRIST]
            right_wrist = keypoints[person_id, Skeleton2D.RIGHT_WRIST]
            if left_wrist[2] < self.get_parameter('confidence_threshold').value or right_wrist[2] < self.get_parameter('confidence_threshold').value:
                classes.append('na')
            elif left_wrist[0] < right_wrist[0]:
                classes.append('higher')
            else:
                classes.append('other')

        return classes

    def handle_posture_pub(self, pose_classes: List[str]) -> None:
        """Publishes to posture and high-priority topics"""
        time = self.get_clock().now()
        # always publish results
        msg = PostureLabelArray(
            labels=[str(label) for label in pose_classes]
        )
        msg.header.stamp = time.to_msg()
        self._posture_pub.publish(msg)

        # check for high-priority
        if self.get_parameter('high_priority_class').value in pose_classes:
            msg = Bool(
                data=True
            )
            self._high_priority_pub.publish(msg)
            # publish to orion-ld
            if self._orion_reporter is not None:
                stamp = time.to_msg()
                event_time = datetime.fromtimestamp(
                    stamp.sec + stamp.nanosec * 1e-9,
                    tz=timezone.utc,
                ).isoformat()
                self._orion_reporter.report(
                    value=self.get_parameter('high_priority_class').value,
                    timestamp=event_time,
                )

    #################################
    #
    # Lifecycle transitions callbacks
    #
    def on_configure(self, state: State) -> TransitionCallbackReturn:
        """
        Configure the model handler.

        While configured but not activated, the node should not perform
        inference beyond what is required for setup.

        :return: The state machine either invokes a transition to the
            'inactive' state or stays in 'unconfigured' depending on the
            return value.
            TransitionCallbackReturn.SUCCESS transitions to 'inactive'.
            TransitionCallbackReturn.FAILURE transitions to 'unconfigured'.
            TransitionCallbackReturn.ERROR or any uncaught exceptions to
            'errorprocessing'
        """
        if self.get_parameter('use_orion_ld').value:
            self._orion_reporter = PostureOrionReporter(self)
            self._orion_reporter.start(
                orion_ld_url=self.get_parameter('orion_ld_url').value
            )

        # configure and start diagnostics publishing
        self._diag_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 1)
        self._diag_timer = self.create_timer(1., self.publish_diagnostics)

        self._image_sub = self.create_subscription(
            Image,
            self.get_parameter('camera_topic').value,
            self.image_callback,
            10
        )
        self._compute_enable_sub = self.create_subscription(
            Bool,
            self.get_parameter('compute_enable_topic').value,
            self.compute_enable_callback,
            10
        )

        self._posture_pub = self.create_publisher(
            PostureLabelArray,
            self.get_parameter('posture_topic').value,
            1
        )
        self._high_priority_pub = self.create_publisher(
            Bool,
            self.get_parameter('high_priority_topic').value,
            1
        )

        try:
            # find ONNX model
            pkg_share = get_package_share_directory('embrace_posture')
            model_path = os.path.join(pkg_share, 'models', self.get_parameter('posture_model_name').value)
            self.get_logger().info(f'Loading model from: {model_path}')
            self.get_logger().info(f'Model path exists: {os.path.exists(model_path)}')
            # initialise model
            self.model = self._load_model(model_path)
            # input details
            # TODO: you should modify this to account for your own model
            self.input_name = 'input'
            self.input_shape = (1, 192, 192, 3)
            self.input_dtype = np.int32
            # output details - assumes single output
            output_details = self.model.get_outputs()[0]
            self.output_name = output_details.name
            self.output_shape = output_details.shape
            self._warmup_model()
        except Exception as exc:
            self.get_logger().error(
                f'model_handler configure failed: {exc}',
                exc_info=True,
            )
            return TransitionCallbackReturn.FAILURE

        self.get_logger().info('Model handler embrace_posture is configured, but not yet active')
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: State) -> TransitionCallbackReturn:
        """Activate the model handler."""
        self.get_logger().info('Model handler embrace_posture is active and running')
        return super().on_activate(state)

    def on_deactivate(self, state: State) -> TransitionCallbackReturn:
        """Deactivate the model handler."""
        self.should_compute = False
        self.get_logger().info('Model handler embrace_posture is stopped (inactive)')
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
        self.get_logger().info('Shutting down embrace_posture model handler.')

        if self._orion_reporter is not None:
            self._orion_reporter.stop()
            self._orion_reporter = None

        self.destroy_timer(self._diag_timer)
        self.destroy_publisher(self._diag_pub)
        self.destroy_publisher(self._posture_pub)
        self.destroy_publisher(self._high_priority_pub)

        self.get_logger().info('Model handler embrace_posture finalized.')
        return TransitionCallbackReturn.SUCCESS

    #################################

    def publish_diagnostics(self):
        """Publish the current diagnostic status."""
        arr = DiagnosticArray()
        msg = DiagnosticStatus(
            level=DiagnosticStatus.OK,
            name='/skill/embrace_posture/model_handler',
            message='embrace_posture model handler is running',
            values=[
                KeyValue(key='Module name', value='embrace_posture'),
                KeyValue(key='Current lifecycle state',
                         value=self._state_machine.current_state[1]),
                KeyValue(key='Compute enabled', value=str(self.should_compute)),
            ],
        )

        arr.header.stamp = self.get_clock().now().to_msg()
        arr.status = [msg]
        self._diag_pub.publish(arr)
