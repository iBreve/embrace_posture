# 04 — Basic Demo and How to Use

Unlike the hello world (which only proves installation), the basic demo runs the full path end-to-end.

## 1. Provide a camera image stream

From the repository root, play the bundled example rosbag (publishes `/camera/image_raw`, which matches the default `camera_topic`):

```bash
ros2 bag play ./examples/embrace_posture
```

In a second terminal, launch the skill. When using the bundled rosbag, the default `camera_topic` is already correct:

```bash
ros2 launch embrace_posture embrace_posture.launch.py
```

For a live camera, remap `camera_topic` as needed:

```bash
ros2 launch embrace_posture embrace_posture.launch.py \
  camera_topic:=/my_camera/image_raw
```

## 2. Send an action goal

```bash
ros2 action send_goal /skill/embrace_posture \
  embrace_posture_skill_msgs/action/EmbracePosture \
  "{class_to_look_for: higher, duration_seconds: 3.0, class_appearance_percentage: 0.7}"
```

## 3. Expected output

While the goal is active you should see per-frame posture labels on `/skill/embrace_posture/posture`, and a `True` on `/skill/embrace_posture/priority` while the high-priority class (`higher`) is observed. The action returns `found=true` if the target class ratio exceeds the requested `class_appearance_percentage` within the window. With `use_orion_ld:=true`, an `EmbraceEvent` entity also appears in the Orion-LD broker.

## Configuration and execution paths

- **Use your own model / rule.** Replace the default classifier at `detect()` and `classify()` in `ros2_ws/embrace_posture/embrace_posture/model_handler.py` and set `posture_model_name:=your_model.onnx` at launch. The labels you return are what you pass as `class_to_look_for`.
- **Change the high-priority class.** Set `high_priority_class` (default `higher`) to the label that should raise the `/priority` signal and the optional Orion-LD event.
- **Enable context-broker reporting.** Set `use_orion_ld:=true` and point `orion_ld_url` at your Orion-LD broker.
- **Run without hardware.** Play the bundled rosbag: `ros2 bag play ./examples/embrace_gesture` (from the repository root).

## Troubleshooting

- Sparse or missing detections: lower the relevant confidence parameter and ensure the relevant body part is fully visible in frame.
- Verify the nodes are running and healthy via `/diagnostics`.
- Confirm the action server is available with `ros2 action list` (look for `/skill/embrace_posture`).
