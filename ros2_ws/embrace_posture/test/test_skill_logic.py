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

import math
from types import SimpleNamespace

import pytest

from embrace_posture.skill_impl import EmbracePostureSkillImpl
from embrace_posture_skill_msgs.msg import PostureLabelArray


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


class DummyPublisher:
    def __init__(self):
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg)


class DummySkill:
    def __init__(self, nb_duration_splits=4, nb_persons=6):
        self._params = {
            "nb_duration_splits": nb_duration_splits,
            "nb_persons": nb_persons,
        }
        self.current_class_counts = {person_id: {} for person_id in range(nb_persons)}
        self.should_compute = False
        self._compute_enable_pub = DummyPublisher()
        self._logger = DummyLogger()

    def get_parameter(self, name):
        return DummyParameter(self._params[name])

    def get_logger(self):
        return self._logger

    def _set_compute_enable(self, enabled: bool) -> None:
        self.should_compute = enabled
        self._compute_enable_pub.publish(SimpleNamespace(data=enabled))


def test_resolve_and_validate_goal_params_valid():
    goal = SimpleNamespace(
        class_to_look_for="higher",
        duration_seconds=2.5,
        class_appearance_percentage=0.7,
    )
    resolved, error = EmbracePostureSkillImpl._resolve_and_validate_goal_params(None, goal)
    assert error is None
    assert resolved == ("higher", 2.5, 0.7)


@pytest.mark.parametrize(
    "goal,error_fragment",
    [
        (SimpleNamespace(class_to_look_for=" ", duration_seconds=1.0, class_appearance_percentage=0.5), "class_to_look_for"),
        (SimpleNamespace(class_to_look_for="higher", duration_seconds=0.0, class_appearance_percentage=0.5), "duration_seconds"),
        (SimpleNamespace(class_to_look_for="higher", duration_seconds=math.inf, class_appearance_percentage=0.5), "duration_seconds"),
        (SimpleNamespace(class_to_look_for="higher", duration_seconds=1.0, class_appearance_percentage=0.0), "class_appearance_percentage"),
        (SimpleNamespace(class_to_look_for="higher", duration_seconds=1.0, class_appearance_percentage=1.2), "class_appearance_percentage"),
    ],
)
def test_resolve_and_validate_goal_params_invalid(goal, error_fragment):
    resolved, error = EmbracePostureSkillImpl._resolve_and_validate_goal_params(None, goal)
    assert resolved is None
    assert error_fragment in error


def test_posture_callback_accumulates_counts():
    skill = DummySkill(nb_persons=3)
    skill.should_compute = True
    msg = PostureLabelArray(labels=["higher", "other", "higher"])
    EmbracePostureSkillImpl.posture_callback(skill, msg)
    assert skill.current_class_counts == {
        0: {"higher": 1},
        1: {"other": 1},
        2: {"higher": 1},
    }


def test_posture_callback_ignored_when_not_computing():
    skill = DummySkill(nb_persons=1)
    skill.should_compute = False
    msg = PostureLabelArray(labels=["higher"])
    EmbracePostureSkillImpl.posture_callback(skill, msg)
    assert skill.current_class_counts == {0: {}}


def test_run_skill_decision_logic(monkeypatch):
    skill = DummySkill(nb_duration_splits=2)

    def fake_sleep(_duration):
        skill.should_compute = True
        EmbracePostureSkillImpl.posture_callback(
            skill,
            PostureLabelArray(labels=["higher", "higher", "other"]),
        )

    monkeypatch.setattr("embrace_posture.skill_impl.time.sleep", fake_sleep)

    found = EmbracePostureSkillImpl.run_skill(
        skill,
        class_to_look_for="higher",
        duration_seconds=2.0,
        class_appearance_percentage=0.5,
    )
    assert found is True
    assert skill.should_compute is False
    assert skill._compute_enable_pub.messages[-1].data is False


def test_run_skill_cancellation(monkeypatch):
    skill = DummySkill(nb_duration_splits=3)
    monkeypatch.setattr("embrace_posture.skill_impl.time.sleep", lambda _duration: None)

    with pytest.raises(Exception):
        EmbracePostureSkillImpl.run_skill(
            skill,
            class_to_look_for="higher",
            duration_seconds=1.0,
            class_appearance_percentage=0.5,
            cancel_cb=lambda: True,
        )

    assert skill.should_compute is False
    assert skill._compute_enable_pub.messages[-1].data is False
