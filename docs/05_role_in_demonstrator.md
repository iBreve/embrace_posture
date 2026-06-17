# 05 — Role in the EMBRACE Demonstrator

## The demonstrator

The EMBRACE High Priority Posture Skill was developed and validated as part of the EMBRACE demonstrator, an intuitive multimodal interaction system for assisted-care settings. The demonstrator was deployed at an assisted-living facility, where senior residents could interact naturally and intuitively with the system through body language, including gesture and posture cues.

## Role of this skill

In the demonstrator, this skill provided the high-priority posture channel of the multimodal interaction: it detected high-priority posture cues from a single RGB camera, classified them over a time window, and raised a high-priority signal and event that drove the system's responses. This is the perception-to-action capability that has been extracted and published as a standalone, reusable ROS 2 module.

## What is reusable vs demonstrator-specific

| Demonstrator component | Reusable module | Demonstrator-specific |
|---|---|---|
| Multimodal perception | The `embrace_posture` skill (detection + classification + high-priority event) is extracted as a standalone ROS 2 package | Other perception channels and the overall vision application |
| Decision / interaction logic | The high-priority event interface (`/priority` signal + action result + `EmbraceEvent`) is extracted | The broader interaction / state logic |

The broader EMBRACE application used in the demonstrator (interaction/state logic, audio and the on-screen interface) is demonstrator-specific and is not part of this reusable module; this skill is the extracted, reusable perception-to-event capability that any ROS 2 robot can consume.

## Validation summary

The skill was exercised end-to-end in the demonstrator with senior end users and showed that high-priority posture cues can be detected and turned into machine-actionable events in real time on edge hardware (Raspberry Pi 5 and x86_64). Visual evidence (architecture diagram, screenshots and a demo video) is provided in the repository `media/` directory.

## Future direction

Additional work on the exploitation and commercialisation of the developed modules, with broader platform validation as further industrial use cases are addressed.
