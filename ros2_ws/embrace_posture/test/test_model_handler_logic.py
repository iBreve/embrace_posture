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

import numpy as np
from hri_msgs.msg import Skeleton2D

from embrace_posture.model_handler import EmbracePostureModelHandler


class DummyLogger:
    def info(self, *_args, **_kwargs):
        return None

    def warning(self, *_args, **_kwargs):
        return None

    def error(self, *_args, **_kwargs):
        return None


class DummyParameter:
    def __init__(self, value):
        self.value = value


class DummyModelHandler:
    def __init__(self, confidence_threshold=0.5):
        self._params = {
            "confidence_threshold": confidence_threshold,
        }
        self._logger = DummyLogger()

    def get_parameter(self, name):
        return DummyParameter(self._params[name])

    def get_logger(self):
        return self._logger


def test_classify_returns_expected_classes():
    handler = DummyModelHandler(confidence_threshold=0.5)
    keypoints = np.zeros((2, 18, 3), dtype=np.float32)

    keypoints[0, Skeleton2D.LEFT_WRIST] = [0.1, 0.0, 0.9]
    keypoints[0, Skeleton2D.RIGHT_WRIST] = [0.3, 0.0, 0.9]
    keypoints[1, Skeleton2D.LEFT_WRIST] = [0.5, 0.0, 0.2]
    keypoints[1, Skeleton2D.RIGHT_WRIST] = [0.4, 0.0, 0.8]

    labels = EmbracePostureModelHandler.classify(handler, keypoints)
    assert labels == ["higher", "na"]
