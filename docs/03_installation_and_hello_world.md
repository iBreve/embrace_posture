# 03 — Installation and Hello World

## Dependencies

| Dependency category | Required for hello world | Required for full demo | Evidence |
|---|---|---|---|
| Operating system | Ubuntu 24.04 (ROS 2 Jazzy-supported) | Ubuntu 24.04 | README |
| ROS 2 Packages | `cv_bridge`, `diagnostic_msgs`, `hri_msgs`, `launch`, `launch_pal`, `launch_ros`, `rcl_interfaces`, `sensor_msgs`, `std_msgs` | same | `ros2_ws/embrace_posture/package.xml` |
| Python dependencies | `aiohttp`, `numpy`, `onnxruntime`, `opencv-python` | same | requirements.txt |
| FIWARE / Context Broker | Optional (`use_orion_ld=false`) | Optional | `config/`, README |
| Hardware | None — bundled model + mock/recorded image topic | RGB camera (ROS 2-compatible, e.g. Pi Camera v3 on RPi5) | Docs, subscribes to a standard sensor_msgs/Image topic |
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
