# 01 — ARISE Context

## What this module is

`posture` recognition is provided by the **EMBRACE High Priority Posture Skill**, a ROS 2 lifecycle skill that performs MoveNet multipose keypoint detection followed by rule-based classification over an observation window, and returns whether a target posture class was observed above a configured threshold during the window.

It is one of two reusable EMBRACE skills published for the ROS 2 community as part of the ARISE programme:

- `embrace_gesture` — high-priority hand-gesture recognition
- `embrace_posture` — high-priority interaction-posture recognition

> This sub-project has received funding from the European Union's Horizon Europe research and innovation programme under Open Call 1 of ARISE grant agreement no. 101135784.

## Problem addressed

A key element of intuitive multimodal communication is body language. These skills turn high-priority body-language cues — for example a call-for-assistance gesture or posture — into machine-actionable events, so that any ROS 2 robot or supervisory system can respond, without bespoke per-robot perception code.

The skill closes a perception-to-action loop: a high-priority cue is detected, classified over a time window, and converted into a discrete decision (`found=true`), a high-priority ROS 2 signal (`/priority`), and an optional context-broker event. The skills are embodiment-agnostic interaction building blocks: their outputs follow ROS4HRI conventions so any ROS 2 robot can consume them to drive actuation, navigation gating or alerts.

## Middleware alignment

| Interface | Role in this module |
|---|---|
| ROS 2 / Vulcanexus | Native ROS 2 lifecycle nodes built and run on Vulcanexus (ROS 2 Jazzy); skill and action structure follow the ROS4HRI standard-skill convention (`std_skills` interface, as provided by the ROS4HRI [`rpk`](https://ros4hri.github.io/tools/rpk.html) tool) |
| FIWARE / NGSI-LD | Optional reporting of high-priority detections as `EmbraceEvent` entities to an Orion-LD context broker |
| ROS4HRI / REP-155 | Human keypoints exposed with `hri_msgs` types (see [02 — Interfaces](02_interfaces.md)) |

## Off-the-shelf capabilities

| Capability | Input | Output | Interface | Status |
|---|---|---|---|---|
| High-priority posture recognition | `sensor_msgs/Image` | Posture labels + `/priority` Bool + action `found` | ROS 2 action / topics | Implemented & tested |
| Context-broker event reporting | Detected high-priority class | `EmbraceEvent` NGSI-LD entity | NGSI-LD / HTTP (Orion-LD) | Implemented (optional) |
| Lifecycle + diagnostics | — | `/diagnostics` (`DiagnosticArray`) | ROS 2 lifecycle | Implemented |

## Target platforms

| Target platform category | Tested on | Expected compatibility | Not supported or unknown |
|---|---|---|---|
| Humanoid / social robot based on Arm Cortex hardware | Screen-based agent running on RPi5 | Most RPi5-based robots (e.g. future Reachy Mini versions) or any ROS 2 robot consuming the outputs | Physical humanoid not validated |
| Sensors | RGB camera (Raspberry Pi Camera v3). Resolution (H/V): 4608 × 2592 pixels | Most ROS 2 `sensor_msgs/Image` sources via topic remap | Depth/RGB-D and multi-camera fusion not used |
| Humanoid / social robot based on x86_64 hardware | Screen-based agent running on an x86_64 device. Any ROS 2 Jazzy / Vulcanexus-capable Linux device | Most x86_64 portable machines or laptops | Wide variety of hardware landscape |
| Sensors | Standard laptop cameras (e.g. Chicony Electronics ACER QHD user-facing camera). Resolution (H/V): 2560 × 1440 pixels | Most standard RGB cameras via ROS 2 `sensor_msgs/Image` topic remap | Depth/RGB-D and multi-camera fusion not used |
| Simulation | Mock / recorded image topic + bundled model | RViz / any ROS 2 image source | No 3D simulator used |

## Robot missions and tasks

| Mission type | Contributes? | Explanation |
|---|---|---|
| Operator monitoring or assistance | Yes | Core use case: detect a high-priority call-for-assistance cue and raise a high-priority event / alert |
| Safety-aware task execution | Yes | The high-priority signal can pause or redirect a robot when a person signals |
| Human-aware navigation | Yes (indirect) | High-priority human cues can gate or trigger navigation behaviours via ROS4HRI events |
| Collaborative assembly / object handover / quality inspection / intralogistics | N/A | Not the focus of this module |

## Limitations and future work

- **Technical.** The default classifier is a reference example; provide your own model or rule for real use. Detection quality depends on the chosen model and on keypoint visibility/confidence; sparse detections are mitigated by lowering the confidence threshold. RGB monocular input.
- **Hardware.** Requires an RGB camera and a ROS 2 Jazzy / Vulcanexus-capable edge device (validated on Raspberry Pi 5 and x86_64). No depth/RGB-D or multi-camera fusion is used.
- **Untested cases.** Further industrial use cases; compatibility is expected across various ROS 2 platforms but has not been exhaustively validated.
- **Future work.** Additional work on the exploitation and commercialisation of the developed modules, with broader platform validation as further industrial use cases are addressed.
- **Ethical / privacy.** Privacy-by-design: local edge processing; only abstracted keypoints/labels leave the perception stage; the body index is a transient, session-scoped identifier, never used for re-identification. The skill is not certified for medical or clinical use, and the default classifier is an example stub to be replaced before any deployment.

## Documentation map

| Page | Contents |
|---|---|
| [01 — ARISE Context](01_arise_context.md) | This page: module overview, ARISE alignment, platforms, limitations and future work |
| [02 — Interfaces](02_interfaces.md) | ROS 2, NGSI-LD and ROS4HRI interface details |
| [03 — Installation and Hello World](03_installation_and_hello_world.md) | Dependencies, installation routes and the hardware-free hello world |
| [04 — Basic Demo / How to Use](04_basic_demo_how_to_use.md) | Running the full path, configuration and troubleshooting |
| [05 — Role in the Demonstrator](05_role_in_demonstrator.md) | The skill's role in the EMBRACE demonstrator |
