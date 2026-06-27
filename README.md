# EMBRACE High Priority Posture Skill

`embrace_posture` is a ROS 2 lifecycle skill that runs keypoint-based posture detection and rule-based classification over a configurable observation window, then returns whether a target posture class was detected above a configured threshold.


This skill is published as a reusable open-source module for the ROS 2 community, developed as part of the EMBRACE project under the ARISE programme. It is designed so that third-party developers can integrate their own custom posture classification rules without modifying the skill infrastructure. As a key element of intuitive multimodal communication is body language our reusable module focuses on posture detection, in particular, we target high-priority postures, as they present a meaningful way to enrich existing systems with multimodal interaction.

> This sub-project has received funding from the European Union's Horizon Europe research and innovation programme under Open Call 1 of ARISE grant agreement no. 101135784.

## Disclaimer

This software is provided as a reference implementation for research and development purposes. It is **not** certified for use in medical or clinical applications. The default classifier is an intentional example stub and should be replaced before use. iBreve Ltd accepts no liability for any use of this software. See the [License](#license) section for full terms.

## Design Rationale

Posture classification is implemented through configurable rule-based evaluation of geometric relationships between body keypoints. This approach was chosen deliberately to ensure transparency, explainability and deterministic outputs - properties that are particularly important in assisted living contexts where reliability and interpretability are critical requirements. This also contributes to trustworthy robotic development and drives compliant adoption across the EU.

## What It Does

For each action goal, the skill node:

1. Enables inference on the model handler.
2. Subscribes to posture labels published by the model handler.
3. Aggregates per-person class counts during the configured duration.
4. Returns `found=true` when any person's target class ratio exceeds the request threshold.

The model handler node:

1. Subscribes to camera frames (`sensor_msgs/Image`).
2. Runs keypoint detection and posture classification per frame.
3. Publishes classified posture labels.
4. Publishes a high-priority signal when the configured high-priority class is detected.

The skill closes a perception-to-action loop: a sustained high-priority posture is detected, classified over a time window, and converted into a discrete decision (`found=true`), a high-priority ROS 2 signal, and an optional context-broker event that any robot or supervisory system can act on.

## Connection with ARISE

This module is one of two reusable EMBRACE skills (`embrace_gesture` and `embrace_posture`) published for the ROS 2 community as part of the ARISE programme.

- **ROS 2 / Vulcanexus.** The skill is a native ROS 2 lifecycle node set, built and run on Vulcanexus (ROS 2 Jazzy). Its skill and action structure follow the ROS4HRI standard-skill convention, using the `std_skills` action interface — the same structure provided by the ROS4HRI [`rpk`](https://ros4hri.github.io/tools/rpk.html) code-generation tool.
- **FIWARE / NGSI-LD.** High-priority detections can optionally be reported as `EmbraceEvent` NGSI-LD entities to an Orion-LD context broker (see [Optional Orion-LD Reporting](#optional-orion-ld-reporting)).
- **ROS4HRI / REP-155.** Body keypoints use `hri_msgs/Skeleton2D` and the skill is compatible with the `/humans/bodies/<bodyID>/` namespace (see [ROS4HRI Compatibility](#ros4hri-compatibility)).

## Target Platforms

| Target platform category | Tested on | Expected compatibility | Not supported or unknown |
|---|---|---|---|
| Social robot based on Arm Cortex Hardware | Embodied setup using Raspberry Pi 5-based edge hardware running the full ROS 2 perception stack, including camera-based input and a screen-based interactive agent. | ROS 2 Jazzy/Vulcanexus- based ARM robots using RPi 5 or equivalent hardware and consuming the module outputs (e.g. future Reachy Mini versions).| Platforms other than the RPi 5 (ARM) and x86_64 Linux environments have not been validated |
| External Sensors | RGB camera (Raspberry Pi Camera v3). Resolution (H/V): 4608 × 2592 pixels | Most ROS 2 `sensor_msgs/Image` sources via topic remap | Depth/RGB-D and multi-camera fusion not used |
| Social robot based on x86_64 Hardware | Additional screen-based agent validation on x86_64 systems | ROS 2 Jazzy/Vulcanexus-compatible x86_64 Linux systems, including laptops, mini PCs and robot controllers capable of running the perception modules or consuming their outputs.| Platforms other than the RPi 5 (ARM) and x86_64 Linux environments have not been validated. |
| Integrated Sensors | Standard integrated device RGB cameras like Chicony Electronics ACER QHD user-facing camera or equivalent embedded sensors. Resolution (Horizontal/Vertical): 2560 × 1440 pixels | Most standard RGB cameras via ROS 2 `sensor_msgs/Image` topic remap | Depth/RGB-D and multi-camera fusion not used |
| Simulation | Mock / recorded image topic + bundled model | RViz / any ROS 2 image source | No 3D simulator used |

## Robot Missions and Tasks

| Mission | Contributes | How |
|---|---|---|
| Operator monitoring / assistance | Yes | Core use case: detect a high-priority "call-for-assistance" posture and raise a priority event/alert. |
| Safety-aware task execution | Yes | The high-priority signal can pause or redirect a robot when a person signals. |
| Human-aware navigation | Indirect | High-priority human cues can gate or trigger navigation behaviours. |
| Teleoperation / remote supervision | Indirect | Priority events can notify a remote supervisor or dashboard. |
| Other - Assisted-care / social HRI | Yes | Primary validated use case: Multimodal interaction for older adults through gesture or posture in assisted-living environments. |

## Off-the-shelf Capabilities

| Capability | Input | Output | Interface | Status |
|---|---|---|---|---|
| High-priority posture recognition | `sensor_msgs/Image` | Posture labels + `/priority` Bool + action `found` | ROS 2 action / topics | Implemented & tested (with example rule) |
| Context-broker event reporting | Detected high-priority class | `EmbraceEvent` NGSI-LD entity | NGSI-LD / HTTP (Orion-LD) | Implemented (optional) |
| Lifecycle + diagnostics | — | `/diagnostics` (`DiagnosticArray`) | ROS 2 lifecycle | Implemented |

## Requirements

- ROS 2 Jazzy, or a compatible ROS 2 distribution with `rclpy` lifecycle support
- Python 3.10 or higher
- Python dependencies: `onnxruntime`, `opencv-python`, `numpy`, `aiohttp`, `cv_bridge`, `hri_msgs`
- A posture model file at `share/embrace_posture/models/model.onnx` (default filename set by `posture_model_name` on `model_handler`)

## Quick Start (Hello World)

The hello world proves a successful installation without any camera or robot, using the bundled MoveNet model.

Build the skill and its message package, then run the smoke test, which exercises the message/action types and package resources:

```bash
cd ros2_ws
colcon build --packages-select embrace_posture embrace_posture_skill_msgs
source install/setup.bash
colcon test --packages-select embrace_posture --pytest-args -k test_hello_world
```

Expected result: the test passes, confirming the action type (`EmbracePosture`) and message (`PostureLabelArray`) are available, the package share contains `config/00-defaults.yml` and `models/model.onnx`, and the skill modules import cleanly. Launching the skill then brings the lifecycle nodes to the **active** state with the action server available on `/skill/embrace_posture` and healthy `/diagnostics`.

## Model Setup

This skill accepts any ONNX keypoint detection model. The `detect()` method in `model_handler.py` handles preprocessing and inference, and the `classify()` method implements rule-based classification on the detected keypoints. These methods are designed so they can be replaced with your own custom implementation.

A compatible model is bundled for quick setup. By default the skill loads `model.onnx` from the package share directory, which is installed automatically on build. To use your own model, place it in `embrace_posture/models/` and set the `posture_model_name` parameter at launch:

```bash
ros2 launch embrace_posture embrace_posture.launch.py \
  posture_model_name:=your_model.onnx
```

> **Note:** The model input name, shape, and dtype are configured in
> `on_configure()` in `ros2_ws/embrace_posture/embrace_posture/model_handler.py`. Update these values to match your
> model's input specification.


## Model Attribution and License

The bundled example ONNX model is from the Hugging Face repository `Xenova/movenet-multipose-lightning`, distributed under the Apache-2.0 license. It is an example detector; the default classification rule should be replaced with your own logic for real use.

## Build

```bash
cd ros2_ws
colcon build --packages-select embrace_posture embrace_posture_skill_msgs
source install/setup.bash
```

## Run

```bash
ros2 launch embrace_posture embrace_posture.launch.py
```

Action endpoint: `/skill/embrace_posture`

## Basic Demo

Unlike the hello world (which only proves installation), the basic demo runs the full path end-to-end.

1. Provide a camera image stream. From the repository root, you can use the bundled example rosbag (publishes `/camera/image_raw`, which matches the default `camera_topic`):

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

2. Send an action goal for the class your `classify()` returns:

   ```bash
   ros2 action send_goal /skill/embrace_posture \
     embrace_posture_skill_msgs/action/EmbracePosture \
     "{class_to_look_for: higher, duration_seconds: 3.0, class_appearance_percentage: 0.7}"
   ```

3. **Expected output:** per-frame posture labels on `/skill/embrace_posture/posture`, a `True` on `/skill/embrace_posture/priority` while the high-priority class is observed, and an action result with `found=true` if the class ratio exceeds the requested threshold within the window. With `use_orion_ld:=true`, an `EmbraceEvent` entity also appears in the Orion-LD broker.

Demo video: see [this Google Drive link](https://drive.google.com/file/d/1KM2HAtMGAMAec2wctn6b4mXlTLhNkgcm/view?usp=sharing). Screenshots: see `media/`.

**Troubleshooting:** if detections are sparse, lower `confidence_threshold` (e.g. `0.1`) and ensure the relevant body parts are visible; verify lifecycle state via `/diagnostics`.

## Published Topics

The model handler publishes while inference is enabled (during an active skill goal).

- `/skill/embrace_posture/posture` — `embrace_posture_skill_msgs/msg/PostureLabelArray`
- `/skill/embrace_posture/priority` — `std_msgs/msg/Bool` when `high_priority_class` is detected (default: `higher`)

## Action Interface

Action type: `embrace_posture_skill_msgs/action/EmbracePosture`

Goal fields:
* `meta` (`std_skills/Meta`): framework metadata; defaults to `caller=''` and `priority=0` and can be left unset for standard use
* `class_to_look_for` (`string`): class label to search for; must match a label returned by your `classify()` implementation
* `duration_seconds` (`float32`): observation window in seconds; must be `> 0`
* `class_appearance_percentage` (`float32`): minimum class ratio in `(0.0, 1.0]`

Result fields:
* `found` (`bool`): whether the target class ratio exceeded the threshold for any detected person
* `result.error_code` (`uint8`): `0` on success, `255` on error
* `result.error_msg` (`string`): error details when non-zero

Feedback fields:
* `duration_remaining` (`float32`): remaining observation time in seconds
* `message` (`string`): status description

## Example Goal

```bash
ros2 action send_goal /skill/embrace_posture \
  embrace_posture_skill_msgs/action/EmbracePosture \
  "{class_to_look_for: higher, duration_seconds: 3.0, class_appearance_percentage: 0.7}"
```

## Parameters

Defaults are defined in `ros2_ws/embrace_posture/config/00-defaults.yml`.

### `embrace_posture` node

| Parameter | Default | Description |
|---|---|---|
| `posture_topic` | `/skill/embrace_posture/posture` | Topic to subscribe to for per-frame posture labels |
| `compute_enable_topic` | `/skill/embrace_posture/compute_enable` | Topic used to enable inference during an active goal |
| `nb_duration_splits` | `10` | Number of polling intervals within the observation window |
| `nb_persons` | `6` | Maximum number of persons tracked per frame |

### `model_handler` node

| Parameter | Default | Description |
|---|---|---|
| `camera_topic` | `/camera/image_raw` | Camera input topic |
| `posture_topic` | `/skill/embrace_posture/posture` | Topic to publish per-frame posture labels |
| `high_priority_topic` | `/skill/embrace_posture/priority` | Topic to publish high-priority detection signal |
| `compute_enable_topic` | `/skill/embrace_posture/compute_enable` | Topic to subscribe to for enabling inference |
| `posture_model_name` | `model.onnx` | ONNX model filename in the package share models directory |
| `confidence_threshold` | `0.5` | Minimum keypoint confidence; keypoints below this are treated as undetected |
| `high_priority_class` | `higher` | Class label that triggers high-priority topic publishing and Orion-LD reporting |

## ROS4HRI Compatibility

This skill is designed to be compatible with the [ROS4HRI standard (REP-155)](https://www.ros.org/reps/rep-0155.html), the ROS convention for human perception and representation in HRI systems, and a core focus of the ARISE middleware project.

### Keypoint representation

Body keypoints detected by the model handler are indexed using `hri_msgs/Skeleton2D` constants, following the ROS4HRI body joint convention defined in REP-155. This ensures structural compatibility with ROS4HRI-compliant downstream components.

### Topic compatibility

The model handler subscribes to a configurable camera topic (default `/camera/image_raw`) and can be integrated alongside ROS4HRI nodes that publish under the `/humans/bodies/<bodyID>/` namespace. Topic remapping allows connection to any camera source without modifying the node:

```bash
ros2 launch embrace_posture embrace_posture.launch.py \
  camera_topic:=/my_camera/image_raw
```

### Body and person identifiers

Consistent with REP-155 conventions, the body ID in the EMBRACE reference implementation is a session-scoped transient identifier generated at launch time. It is not used for persistent identity tracking or re-identification across sessions.

### Diagnostics

The skill and model handler nodes publish on `/diagnostics` (`diagnostic_msgs/DiagnosticArray`), reporting lifecycle state, compatible with standard ROS 2 monitoring tooling.

Example output from `ros2 topic echo /diagnostics` with both nodes active:

```yaml
---
header:
  stamp:
    sec: 1781686152
    nanosec: 699132371
  frame_id: ''
status:
- level: "\0"
  name: /skill/embrace_posture
  message: skill embrace_posture is running
  hardware_id: ''
  values:
  - key: Module name
    value: embrace_posture
  - key: Current lifecycle state
    value: active
  - key: '# invokations'
    value: '0'
---
header:
  stamp:
    sec: 1781686152
    nanosec: 945457231
  frame_id: ''
status:
- level: "\0"
  name: /skill/embrace_posture/model_handler
  message: embrace_posture model handler is running
  hardware_id: ''
  values:
  - key: Module name
    value: embrace_posture
  - key: Current lifecycle state
    value: active
  - key: Compute enabled
    value: 'False'
---
```

## Customising the Classifier

The `classify()` method in `model_handler.py` is the primary integration point for third-party adaptation: define your posture rules here without changing the skill infrastructure. Each rule evaluates geometric relationships between normalised keypoints (see below). You should return one string label per detected person; those labels are what you pass as `class_to_look_for` in action goals. Tune geometric thresholds via ROS parameters such as `confidence_threshold`, or add your own parameters in `ros2_ws/embrace_posture/config/00-defaults.yml` for rule-specific limits.

### Keypoint structure

The `classify()` method receives a `keypoints` array of shape `[6, 18, 3]`:

* axis 0: up to 6 detected persons per frame
* axis 1: 18 body keypoints, indexed using `hri_msgs/Skeleton2D` constants
* axis 2: `[y, x, confidence]`

Coordinates are normalised to `[0.0, 1.0]` relative to the image frame:

* `y`: `0.0` = top of image, `1.0` = bottom
* `x`: `0.0` = left, `1.0` = right
* `confidence`: `0.0`–`1.0`; filter using `confidence_threshold`

Available keypoints via `Skeleton2D` constants:

| Constant | Body part |
|---|---|
| `Skeleton2D.NOSE` | Nose |
| `Skeleton2D.NECK` | Neck (computed as midpoint of shoulders) |
| `Skeleton2D.RIGHT_SHOULDER` | Right shoulder |
| `Skeleton2D.RIGHT_ELBOW` | Right elbow |
| `Skeleton2D.RIGHT_WRIST` | Right wrist |
| `Skeleton2D.LEFT_SHOULDER` | Left shoulder |
| `Skeleton2D.LEFT_ELBOW` | Left elbow |
| `Skeleton2D.LEFT_WRIST` | Left wrist |
| `Skeleton2D.RIGHT_HIP` | Right hip |
| `Skeleton2D.RIGHT_KNEE` | Right knee |
| `Skeleton2D.RIGHT_ANKLE` | Right ankle |
| `Skeleton2D.LEFT_HIP` | Left hip |
| `Skeleton2D.LEFT_KNEE` | Left knee |
| `Skeleton2D.LEFT_ANKLE` | Left ankle |

### Example rule (default stub)

The default implementation is a minimal example checking whether the left wrist is higher in the frame than the right wrist. It is not intended for production use and should be replaced with your own logic.

The labels you return from `classify()` are what you pass as `class_to_look_for` in the action goal. Define your own labels to match your application.

### Integration tips

* Always check confidence before using a keypoint: `keypoint[2] >= threshold`
* Both spatial positions and angular relationships between keypoints can be used to define rules - for example, computing the angle between shoulder, elbow and wrist to detect arm extension
* Lower `confidence_threshold` (e.g. `0.1`) if detections are sparse with your model; the default `0.5` requires clear keypoint visibility
* Ensure the relevant body parts are fully visible in frame
* The model handler processes up to 6 persons per frame; your rule receives all of them and should return one label per person

## Optional Orion-LD Reporting

When `use_orion_ld=true` on `model_handler`, high-priority posture detections are reported as `EmbraceEvent` entities to Orion-LD over HTTP (`orion_ld_url`):

```bash
curl -s 'http://localhost:1026/ngsi-ld/v1/entities?type=EmbraceEvent&options=keyValues' | python3 -m json.tool
```

Example `EmbraceEvent` payload:

```json
{
  "id": "urn:ngsi-ld:EmbraceEvent:550e8400-e29b-41d4-a716-446655440000",
  "type": "EmbraceEvent",
  "label": { "type": "Property", "value": "higher" },
  "timestamp": { "type": "Property", "value": "2026-06-30T10:15:00Z" },
  "@context": [
    "https://uri.etsi.org/ngsi-ld/v1/ngsi-ld-core-context.jsonld"
  ]
}
```

Alternatively, the `/skill/embrace_posture/priority` topic can be bridged to Orion-LD at the DDS layer using the Vulcanexus DDS↔NGSI-LD enabler. The bridge configuration lives at `config/orionld.json` in the repository root and maps the priority topic to an `EmbraceEvent` entity. This has a different entity structure, in that only one entity is created for the skill, and the attribute is simply whether `priorityDetected` rather than a `class`.

Example bridge configuration:

```json
"ngsild": {
  "topics": {
    "rt/skill/embrace_posture/priority": {
      "entityType": "EmbraceEvent",
      "entityId": "urn:ngsi-ld:EmbraceEvent:embrace_posture",
      "attribute": "priorityDetected"
    }
  }
}
```

## Limitations

- **Technical.** The default classifier is a reference example (left-wrist-higher-than-right); provide your own rules for real use. Detection quality depends on keypoint visibility/confidence; sparse detections are mitigated by lowering `confidence_threshold`. RGB monocular input.
- **Hardware.** Requires an RGB camera and a ROS 2 Jazzy / Vulcanexus-capable edge device (validated on Raspberry Pi 5 and x86_64). No depth/RGB-D or multi-camera fusion.
- **Untested cases.** Further industrial use cases; compatibility is expected across various ROS 2 platforms.
- **Future work.** Additional work on the exploitation and commercialisation of the developed modules, with broader platform validation as further industrial use cases are addressed.
- **Privacy.** Privacy-by-design: local edge processing; only abstracted keypoints and labels leave the perception stage. Not certified for medical/clinical use; the example stub must be replaced before any real use.

## Role in the EMBRACE Demonstrator

This skill was developed and validated as part of the EMBRACE project's demonstrator, an intuitive multimodal interaction system for assisted-care settings. In the demonstrator the posture skill detected high-priority interaction postures and raised priority signals/events that drove system responses. See `docs/05_role_in_demonstrator.md`.

## Documentation

| Page | Contents |
|---|---|
| `docs/01_arise_context.md` | ARISE context and module overview |
| `docs/02_interfaces.md` | ROS 2, NGSI-LD and ROS4HRI interface details |
| `docs/03_installation_and_hello_world.md` | Installation routes and the hello world |
| `docs/04_basic_demo_how_to_use.md` | Basic demo, configuration and execution paths |
| `docs/05_role_in_demonstrator.md` | Role in the demonstrator |

## Citation and Contact

- **Maintainer:** Seán O'Riordan, iBreve Ltd — [github.com/seanie5011](https://github.com/seanie5011), sean@ibreve.com
- **Acknowledgement:** "This module was developed in the EMBRACE project, funded by the European Union's Horizon Europe programme under Open Call 1 of ARISE, grant agreement no. 101135784."

## Contributors

Copyright (c) 2026 iBreve Ltd. All rights reserved.  
Lead development: [Seán O'Riordan](https://github.com/seanie5011)

## License

The EMBRACE Posture Skill source code is licensed under the **Apache License, Version 2.0**. Copyright (c) 2026 iBreve Ltd. All rights reserved.

You may use, reproduce, and distribute this work in accordance with the terms of the Apache License 2.0. See the `LICENSE` file for full terms.

The bundled MoveNet ONNX model (`model.onnx`) is licensed separately under Apache-2.0 by its respective authors. See [Model Attribution](#model-attribution-and-license).

This software is provided "as is", without warranty of any kind. iBreve Ltd shall not be liable for any damages arising from the use of this software. See Sections 7 and 9 of the Apache License 2.0 for the full liability exclusion and disclaimer of warranties.
