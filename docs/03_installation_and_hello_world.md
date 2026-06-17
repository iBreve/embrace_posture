# 03 — Installation and Hello World

## Dependencies

| Dependency category | Required for hello world | Required for full demo | Evidence |
|---|---|---|---|
| Operating system | Ubuntu 24.04 (ROS 2 Jazzy-supported) | Ubuntu 24.04 | README / Dockerfile |
| ROS 2 / Vulcanexus | ROS 2 Jazzy / Vulcanexus | ROS 2 Jazzy / Vulcanexus | README |
| Python dependencies | `onnxruntime`, `opencv-python`, `numpy`, `aiohttp`, `cv_bridge`, `hri_msgs` | same | `package.xml` / requirements |
| FIWARE / Context Broker | Optional (`use_orion_ld=false`) | Optional | `config/`, README |
| Hardware | None — bundled model + mock/recorded image topic | RGB camera (Pi Camera v3) on RPi5 or x86_64 | docs |
| Simulation / recorded data | Mock/recorded image topic; bundled model; smoke test | Live camera | `test/`, examples |

## Build / install

The ROS packages live in the `ros2_ws/` colcon workspace, so build from there:

```bash
cd ros2_ws
colcon build --packages-select embrace_posture embrace_posture_skill_msgs
source install/setup.bash
```

## Hello world

The hello world proves a successful installation **without any camera, robot or trained model**. It runs the smoke test, which loads the bundled model and exercises the message/action types and package resources:

```bash
colcon test --packages-select embrace_posture --pytest-args -k test_hello_world
```

**Expected result:** the test passes, confirming the action type (`EmbracePosture`) and the skill messages are available, the package share contains `config/00-defaults.yml` and `models/model.onnx`, and the skill modules import cleanly.

Launching the skill then brings the lifecycle nodes to the **active** state with the action server available on `/skill/embrace_posture` and healthy `/diagnostics`:

```bash
ros2 launch embrace_posture embrace_posture.launch.py
```

The bundled `model.onnx` is the MoveNet multipose-lightning model from the Hugging Face repository `Xenova/movenet-multipose-lightning` (Apache-2.0), provided as an example detector.
