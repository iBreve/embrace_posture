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

"""Smoke tests for embrace_posture and embrace_posture_skill_msgs integration."""

import os

from ament_index_python.packages import get_package_share_directory

from embrace_posture import model_handler, skill_impl
from embrace_posture_skill_msgs.action import EmbracePosture
from embrace_posture_skill_msgs.msg import PostureLabelArray


def test_skill_msgs_import_and_fields():
    labels = PostureLabelArray(labels=['higher', 'na'])
    assert labels.labels == ['higher', 'na']

    empty = PostureLabelArray()
    assert empty.labels == []


def test_action_type_is_available():
    goal = EmbracePosture.Goal()
    goal.class_to_look_for = 'higher'
    goal.duration_seconds = 1.0
    goal.class_appearance_percentage = 0.5
    assert goal.class_to_look_for == 'higher'


def test_package_share_contains_defaults_and_model():
    share_dir = get_package_share_directory('embrace_posture')
    assert os.path.isfile(os.path.join(share_dir, 'config', '00-defaults.yml'))
    assert os.path.isfile(os.path.join(share_dir, 'models', 'model.onnx'))


def test_skill_modules_are_importable():
    assert skill_impl.EmbracePostureSkillImpl.__name__ == 'EmbracePostureSkillImpl'
    assert model_handler.EmbracePostureModelHandler.__name__ == 'EmbracePostureModelHandler'
