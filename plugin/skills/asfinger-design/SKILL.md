---
name: asfinger-design
description: Design a rigid, 3D-printed end effector for a robot arm (a spoon, fork, spatula, scoop, hook or a simple custom tool on a rod, with a phone as the wrist camera) from a request in words or a picture, using the asFinger designer. Use when the person asks to make, design or generate such a tool, an end effector, or a tool for a UR5e, Franka FR3, reBot Arm, Unitree G1 or a handheld grip.
---

# Design an end effector with asFinger

The asFinger designer turns a small JSON object, the brief, into a tool that can be printed and simulated: an STL, a MuJoCo model, a preview and a config file. You write the brief; a program builds the solid and checks it against rules (collisions, the working pose over a table, strength under the load, line of sight of the camera, one printable body, printer size, payload). You never draw geometry of the standard parts.

## Steps

1. **Read the guide.** It lists the robots, adapters, cameras and tool heads, every parameter with its range, how the working pose and the load shape the tool, and the form of the brief.
   - With the MCP tools of this plugin: call `design_guide`.
   - With a shell only: run `asfinger design --prompt`.
2. **Write the brief** for what the person asked. Say how the tool is used (`use_flange`, `use_attack`, `load_N`) and leave the parameters that the program derives out (`head_roll`, `head_pitch`, `rod_D`, `distance`, `mount_rot`), unless the request is about them. If the person gave a picture, describe the tool you see in `summary` and choose the nearest head.
3. **Build it.**
   - MCP: call `build_design` with the brief. It returns the status, errors, warnings, measured numbers, file paths and a sheet of four pictures.
   - Shell: save the brief as a file and run `asfinger design --brief brief.json -o out/NAME --views`. Exit code 0 means built. The result is also in `out/NAME/design.json`, the pictures in `out/NAME/views/`.
4. **Correct and repeat.** For every error, change what the message says and build again with the complete brief, up to about four times. Remove a warning if you can. Look at the pictures: the working pose must look like the tool the person asked for, in use.
5. **Report.** Tell the person what was built, the sizes that matter, what you assumed, which warnings stay, and where the files are (`print/*.stl` to print, `ipush_tool.xml` for MuJoCo, `configs/NAME.json` is an ordinary asFinger config that `asfinger build` builds again after an edit).

## Rules for you

- Never say that a tool was built unless the build returned `"status": "ok"` (shell: exit code 0).
- Be honest in `match`: `exact` only when the tool does the job with the sizes that were asked for; `approximate` when a size or a feature is missing, and say what differs; `unsupported` for anything with a mechanism, a gripper, a motor, a sensor, a sharp blade or a soft part.
- The strength rules assume printed plastic and a load across the rod. They do not cover heat, food safety or loads above 50 N: say so when the request touches them.
- If the same error comes back twice, change the approach (another adapter, a shorter rod, a lower `rod_tilt`, a truthful lower `load_N`) instead of the same number again.

## Setup, if the tools are missing

- MCP server: `uvx --from "asfinger[mcp] @ git+https://github.com/asEmbodiedAISyst/asFinger" asfinger-mcp` (stdio), or with `--http --port 8765` for a program that connects over the network.
- Shell: `pip install "asfinger[views] @ git+https://github.com/asEmbodiedAISyst/asFinger"`. On Linux without a display set `MUJOCO_GL=egl` for the pictures.
