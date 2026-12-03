# The web editor

The [asFinger editor](https://asembodiedaisyst.github.io/asFinger/editor/) builds a pusher in the browser. You select the components, change the parameters, examine the result in 3D, and export the config and the STL files. No installation and no account are necessary.

The editor needs a desktop browser with a window at least 1100 px wide.

## What runs in the browser

The editor has no server side. The page downloads the Python runtime Pyodide and the `asfinger` package, and runs them in a web worker. The solid modelling uses the WebAssembly build of Manifold. The Python code is the same code that the command line uses.

- The first load takes a few seconds, because the page downloads about 13 MB.
- After that, each change is solved in about 0.1 to 0.3 seconds.
- Your selection and your parameters are stored in this browser only (local storage). Nothing is uploaded.

## The three areas

The 3D view fills the window. Two panels float over it.

| Area | Where | Function |
| --- | --- | --- |
| **Config** | Left | A rail with one button for each group. A click opens the cards of that group. |
| **View** | Centre | The 3D view, with a selection bar in the top strip. |
| **Inspect** | Right | Information about the selected component, and below it the parameters and the export buttons. Open it with the tab "Parameters & info". |

The top strip also has the switch for light and dark appearance, the language switch and the link to these pages.

## Guide

The button "Guide" at the bottom left opens the guide. It has seven steps: what the editor does, the three areas, select the components, look at the result, tune the pusher, export, and explore and share. Each step has a short text and a sketch of the layout with the area of the step highlighted.

"Start the interactive guide" turns the guide into a small card at the bottom left, above the "Guide" button, so the middle of the View stays free. The card shows the number and the name of the step and outlines the part of the editor that the step is about. When you do the step, the card goes on to the next one: open each group in Config, turn or zoom the view, change a parameter, export a file. "Skip" goes on without the step. The arrows button opens the large panel again. The last step has a button that copies the link of the editor and a link to the [issues](https://github.com/asEmbodiedAISyst/asFinger/issues) of the repository.

## Config: select the components

The tool is made of five groups.

| Group | Selection | Effect |
| --- | --- | --- |
| Carrier | Human hand, custom flange · reBot Arm RS, Franka FR3, UR5e · Unitree G1 | Sets the flange hole pattern and the default mounting angle. |
| Mount adapter | None, universal flange · Connector A + B, fused connector (reBot) · G1 wrist adapter | Sets the hole pattern, the height and the screw direction of the pusher base. |
| Pusher | Pad, Round, Square | The rod and the phone holder. Pad: a 22 × 22 square bar whose end is an R15 finger pad (the tactile finger without its sensor), printed in one piece. Round: the Ø15 rod, the one in use. Square: the earlier 10 × 10 rod with a flat end. All three have the same holder support: a 14 mm beam on the flange axis, tied to the rod root by a web between two flange screws, and the spine continued up the back of the holder. |
| Tip | Standard tip · Soft TPU tip | Standard: the pusher's own end (a hemisphere on Round, the flat end on Square, the finger pad on Pad). Soft TPU tip (Pad only): the fingertip as a second body for TPU. On the Pad pusher both tips have a switch under the card for the sensor: none or the 48 × 48 e-skin (pad recess, FPC groove, readout PCB pocket and cover). Standard tip with the e-skin: the finger with its sensor, printed in one piece and one material. The TCP is defined here. |
| Camera | None · iPhone 18 Pro, iPhone 17 Pro, iPhone 17, iPhone 16 Pro, iPhone 15 Pro, iPhone 14 Pro · RealSense D435i | Sets the phone dimensions and the lens positions. "None" builds the pusher without the phone, its holder and the camera solve. |

In the cards, a bar separates the sections of a group (the "·" in the table). Items marked "Planned" are not available yet.

The groups depend on each other:

- When you select a carrier, the editor also selects the default adapter of that carrier.
- A tip can be made for one pusher: the Soft TPU tip fits the Pad only. When you change the pusher, a tip that does not fit goes back to the standard tip.
- An adapter decides the hole pattern of the pusher base. With the adapter "None", the carrier decides it.
- The "Universal flange" is not a separate part either: the pusher base is bolted straight onto the flange, as with "None", but it is Ø66 and has two hole patterns at once, the 4 × M3 rectangle of the reBot rotor and seven Ø6.6 holes on Ø50 for an ISO 9409-1-50-4-M6 flange (UR, Franka). Four of the seven are at 45° to the rod direction; three spare ones are on the axes, for mounting 45° round. The fourth one on the axes would lie under the holder beam and is left out. Both patterns turn with the pusher when the mounting angle changes, so the printed base is the same part on every carrier.
- The carrier gives the default mounting angle, so that the phone is on top on every arm.
- The Unitree G1 has no flange: its wrist holds the hand in a clamp ring. Only the "G1 wrist adapter" fits it. The adapter has the reBot hole pattern on its tool side, turned 90°, so the pusher sits on it as on a bare reBot flange and the rod leans down with the phone on top at wrist zero.
- With the carrier "Custom flange", you enter the hole pattern in the pusher parameters. The base has four holes on one circle, as two opposite pairs.
- A phone fixes the phone size, the camera positions and the height of the camera glass, and switches the telephoto and LiDAR frames off when the phone has none. The editor then solves the phone pose again so that the main camera still looks at the TCP, and the holder moves with the phone. The holder sits on the phone's MagSafe circle. All phones take their values from Apple's dimensional drawings, as read into the phone data of [iMuninn](https://imuninn.projects.weijinqi.com/en/parameter-definition/); the iPhone 17 Pro values are those of the config.

Parameters that another group decides are read-only. They appear in the section "Set by other groups".

## View: examine the model

- Select a group or a card. The camera moves to that component and outlines it. Inspect then shows its data.
- A chip in the selection bar shows one component alone. Click the chip again, or "Full assembly", to go back.
- "Reset view" returns to the start view.
- "Dimensions" marks the rod length (`rod_L`) and the rod tilt (`rod_tilt`) in the full assembly and in the pusher view, as dimensions of a drawing. The rod length runs from the rod root on the tool face of the base to the centre of the rod end face (`T_tip`); the rod tilt is the angle between the flange axis and the rod axis, at the centre of the base mounting face (`F_mount`). While the pointer is on one of these two parameters in Inspect, or you drag its slider, the view shows that one alone.
- The frames are drawn with X red, Y green and Z blue. The full assembly shows `F_robot`, `F_mount` (the centre of the base mounting face), `T_tcp` and `C_cv`. The adapter view shows the robot-side face (`F_robot`, the same as `F_adapter`), the tool-side face (`F_adapter_tool`) and `F_mount`. See [Frames](frames.md).
- A solid shown in red is an overlap that an interference rule found.

## Inspect: parameters and checks

The parameter list starts with the two values that most people change, the rod length and the rod tilt, with the solved phone mount angle below them. The mounting angle (the carrier gives its default), the TCP position in the image, the lens to TCP distance, the connector values and the phone mount values keep their defaults and are advanced values. Tick "Advanced" to see the others. "Reset" restores the values of the config.

The phone mount angle and the beam height are solved, not set: the spine keeps its length (`spine_L`), and the phone turns so that the spine ends on the beam while the camera looks at the TCP. They are shown read-only. The tracks of the rod length, rod tilt, distance, image position and spine length sliders are green where the model can be solved and red where it cannot. See [Frames](frames.md#the-phone-angle-is-solved-from-the-spine-length).

The editor solves the model again after each change, so the phone pose is always up to date. It then runs the checks and the interference rules of the config (see [Checks and interference rules](checks.md)). A failed test appears as a message, and the overlap is shown in red.

## Export

| Button | File | Use |
| --- | --- | --- |
| Print STL | `ipush_print_<carrier>_<adapter>.stl` (`_<phone>` is added for a phone other than the iPhone 17 Pro) | The pusher and the phone holder fused into one body. The mounting face is on z = 0. Slice it with this face on the bed. |
| Config JSON | `ipush_<carrier>_<adapter>.json` | The config with your parameters and the solved frames. Build it later with `asfinger build`. |
| Part STL | `tool_body_<carrier>_<adapter>.stl`, `holder_<carrier>_<adapter>.stl` | One part alone, in its own frame. There is a button for each printed part that the current selection builds, for example `tip_tpu` with the Soft TPU tip and `pcb_cover` with the e-skin. |

While a check or an interference rule with the level "error" fails, only the config can be exported. A warning does not block the export.

An STL file from the editor and the STL file that `asfinger build` writes for the same config describe the same solid. The files are not identical byte for byte, because the browser and the Python package use different builds of Manifold, which divide the surfaces into triangles differently.

To build the exported config on your computer, put it in a folder `configs/` that has the folder `assets/` of this repository beside it. `hardware/configs/` is such a place. The config loads the phone holder mesh from `assets/`.

## Limits

- **Printed and tested: one combination.** Only the round rod for the iPhone 17 Pro on the reBot Arm RS is printed and used on a real arm. The "Fused connector" adapter is not printed yet.
- **Values to verify.** Some data in the information panel is marked "to verify". It does not come from an official drawing, or a program read it from the drawing and nobody has checked it yet. Examine it before you depend on it.
- **Other phones are not printed.** The holder and the case gap (`back_to_mount`) were made for an iPhone 17 Pro in its case. For another phone, check the case thickness before you print (`back_to_mount`, an advanced value).
- **The printed pusher has its rod root 2.12 mm further out.** On the pusher printed on 2026-11-08, `rod_x` is 7.89 mm. The configs now put the rod axis through the centre of the base mounting face (`rod_x` = 5.77 mm at 30°), so the default TCP is 2.12 mm nearer to the flange axis than on the printed part. See [Frames](frames.md#the-rod-axis-passes-through-the-centre-of-the-mounting-face).
- **The printed pusher is older than the phone data.** The pusher printed on 2026-11-08 was solved with a camera glass height of 1.88 mm and the holder under the display centre. With the phone data of 2026-11-27, the default config moves the holder by 3.7 mm so that the camera looks at the TCP as intended.
- **The Pad pusher is the tactile finger, moved onto the current holder.** Its bar, fingertip, TPU tip and sensor parts are those of the tactile finger. The holder follows the phone data of 2026-11-27, as for the round rod, and the joint between the holder beam and the spine is shaped like the round rod's.
- **The G1 wrist adapter is not printed yet.** The view draws its mesh. The G1 is shown standing, with the right arm raised so that the wrist faces the way the arm flanges do.
- **The human hand carrier is a placeholder.** The grip model in the view is a sketch, and its dimensions are not final.
- **Four screw holes only.** The pusher base supports four holes as two opposite pairs. A flange with six holes is not supported.
- **The arm models are for display.** The arm in the view shows how the tool sits on the flange. The editor does not test collisions with the arm.
- **Supports and material.** The phone plate and the snaps need print supports. The snaps are brittle in matte PLA. Print them in PETG, or flat as a separate part.
- The limits of the tests and of the phone frames also apply here. See [Checks and interference rules](checks.md#what-the-tests-do-not-find) and [Frames](frames.md#known-limits-of-the-phone-frames).
