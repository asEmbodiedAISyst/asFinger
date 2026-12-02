# Architecture

The generator is a pipeline with one input, the config, and several outputs. The web editor runs the first half of the same pipeline in the browser.

## The pipeline

```text
config (JSON)
   │  expr.py        evaluate the parameters
   │  options.py     drop the frames and parts of options that are off
   │  frames.py      resolve the frame tree, run the solvers
   │  csg.py         resolve each shape tree: every leaf gets a pose in the root frame and numeric sizes
   ▼
resolved model      (pure Python up to here: no numpy, no native code)
   │  mesh.py        build solids with manifold3d, clean them, read and write STL, mass properties
   │  interference.py  select the solids of each rule; mesh.py intersects them
   ▼
build.py            write resolved.json, print/*.stl, meshes/*.stl, ipush_tool.xml (mjcf.py), preview.html (preview.py), report.json
```

`Model` in `__init__.py` is the public entry point. `__main__.py` is the command line.

| Module | Function | Needs |
| --- | --- | --- |
| `geom.py` | Vectors, rotation matrices, quaternions and the transform class `Tf`. | standard library |
| `expr.py` | Safe evaluation of parameter expressions with the `ast` module. | standard library |
| `frames.py` | Frame tree, rotation forms, `pos_from`, `z_from`, the solver `coplanar_look_at` (with a given or a solved plane angle), the stale-result hash. | `geom`, `expr` |
| `options.py` | The pruned view of a config when options are off. | standard library |
| `csg.py` | Shape trees: resolution, collision leaves, JSON output. | `geom`, `expr`, `frames` |
| `interference.py` | Interference rules: which resolved trees to intersect. | `geom`, `expr`, `csg` |
| `mjcf.py` | The MJCF writer. | `expr` |
| `mesh.py` | Solids, STL input and output, mass and inertia. | numpy, manifold3d |
| `preview.py` | The HTML preview. | numpy |
| `build.py` | Runs all the steps and writes the files. | all of the above |

## The resolved model

`Model.resolve()` returns a dictionary:

| Key | Content |
| --- | --- |
| `P` | Every parameter as a number. |
| `world`, `local` | For each frame, its pose in the root frame and in its parent (`Tf`). |
| `info` | For each frame, its source (`module`, `manual` or `solved`) and the solver report. |
| `parts` | The parts, each with its resolved shape tree and its collision leaves. |
| `cfg` | The config as evaluated: the pruned view when options are off. |

A resolved leaf has a type, numeric sizes and a pose `T` in the root frame. Every backend reads this one structure: the mesh builder, the MJCF writer, the interference rules and the browser. `Model.resolved_json()` is the same data as plain JSON, with poses as position and quaternion.

## The solver and stale results

A solved frame stores `solve` (the intent) and `result` (the pose and a hash of the solver inputs). `resolve_frames` computes the hash again on each run. It uses the stored result unless `resolve=True`. If the hash differs, it reports the result as stale. This makes a build repeatable: the same config file gives the same files, also when a solver changes later.

## The browser

The editor in `site/` runs the pure-Python half of the pipeline and replaces the mesh backend.

```text
site/scripts/sync-core.mjs      copies src/asfinger/*.py (the pure modules), hardware/configs/*.json and the meshes
                                they import into site/public/, and the Pyodide runtime from node_modules
site/src/engine/worker.ts       a web worker: Pyodide imports asfinger and returns resolved_json, the check messages
                                and the config with new solver results
site/src/engine/csg.ts          builds the resolved trees with manifold-3d (WebAssembly); mirrors mesh.py
site/src/engine/client.ts       the main-thread handle; only the newest solve request is kept
site/src/editor/                the React user interface and the three.js view
site/src/data/                  the catalog of carriers, adapters and cameras, and the labels of the parameters
site/src/designer/              the designer page: the conversation with the model, the result and a three.js view
```

The list `PURE` in `sync-core.mjs` names the modules that are copied. A module in that list must not import numpy or manifold3d. The interference rules reach the browser as resolved trees inside `resolved_json`, and `worker.ts` intersects them.

`csg.ts` and `mesh.py` are two implementations of one step. A change in one must be made in the other.

## The designer

`src/asfinger/designer/` turns a request into a config. See [Design a tool from a request](../user/designer.md) for what it does.

```text
catalog.py     the carriers, adapters, cameras and tool heads a brief can name, with their parameters and ranges
heads.py       writes hardware/configs/tool_rod.json from iphone17pro_default.json: the heads, the neck, the frame
               W_use of the working pose, the table rules and the strength checks (a test compares the file)
brief.py       validates a brief and writes it into the config
rules.py       the rules on the solved and on the built tool, and the measured numbers; `Solids` is the mesh kernel
loop.py        fit (the values the program chooses), one round, and the conversation with the model
prompt.py      the instructions for the model, made from the catalog
llm.py         the model: a server with the OpenAI chat protocol, Anthropic, a script, or a person (`Manual`)
render.py      pictures from MuJoCo
cli.py         `asfinger design`
mcp_server.py  `asfinger-mcp`: the tools design_guide and build_design; plugin/ wraps it for chat programs
web.py         the loop for the web page: `BrowserSolids` asks the kernel of the page instead of mesh.py
```

The model never writes geometry of the standard parts. It names catalog items and the working pose; `heads.py` holds the geometry in the config language, so the editor, the Fusion add-in and the checks read a design like any other config.

The designer page (`site/src/designer/`) runs `web.py` in the same worker as the editor. Python stops at every turn of the model and the page brings the reply: the visitor pastes it from a chat model or an agent of their own. The page can also call a provider with the key of the visitor (build variable `PUBLIC_DESIGNER_KEY=1`) or a trial server (`PUBLIC_DESIGNER_API`); both are off in the published site. `worker.ts` gives Python a function `kernel` that returns the overlaps of the interference rules and the volume, the bodies and the size of the print. A change of what `rules.Solids` returns must be made in `web.BrowserSolids` and in `kernel`.

## The documentation site

`site/scripts/sync-docs.mjs` copies `docs/en` and `docs/zh` into the content folder of Starlight, rewrites the links between pages, and writes `llms.txt` and `llms-full.txt`. The landing page, the editor and the designer are plain Astro pages in `site/src/pages`. See [Build, test and contribute](contributing.md#documentation).

## The Fusion add-in

`hardware/cad/fusion/` holds a third backend. `asFingerAddIn` runs inside Autodesk Fusion with the Python of Fusion. It puts `src/` of the repository on its import path and uses the pure-Python half of the pipeline: `Model.resolve`, `Model.check` and `Model.resolved_json`. `asfinger_fusion.py` turns the resolved trees into Fusion features and tags each feature with an attribute, so that a later run can change the same features in place. The script `asFingerFromJSON` gives a `resolved.json` to the same module and does not import the package.

The command `asfinger send` and the add-in talk over HTTP on 127.0.0.1:47910. The request goes to the main thread of Fusion through a custom event, because the API of Fusion runs on one thread. `tests/test_fusion_addin.py` imports the add-in with stand-ins for the `adsk` modules. See [The Fusion add-in](../user/fusion.md).

## The robot side

`robot/`, `calibration/` and `sim/` are a second part of the repository. They do not import the package `asfinger`, and the package does not import them. The link between the two parts is data: the tool file `calibration/tool_ip17pro_print.yaml` is written from the frames that the generator gives for the pusher as built, and `sim/assets/meshes/ipush_print.stl` is the print output of the generator.

```text
robot/*.py            scripts, run from the root of the repository; they import each other by file name
   │  rebot_control   the control library (a dependency from GitHub): servo loop, limits, Cartesian control, simulator
   │  imuninn         the phones: video and IMU streams
   ▼
calibration/*.yaml    the gains and models of one arm and one tool; the tools read them and some tools write them
sim/scene.py          the MuJoCo scene; `--sim` in a tool makes the same code run on rebot-control's simulated motors
sim/twin.py           the twin scene: the same arm on the simulator, with meshes, the closed box, lights and camera tone
data/episodes/        what the recording tools write (not in git)
```

- `robot/teleop.py` holds the arm side of teleoperation. `teleop_iphone.py` and `teleop_star.py` give it a source of commands.
- `robot/episode.py` records and reads episodes. `record.py` adds the keys. `to_lerobot.py` converts.
- `robot/snapshot.py` has `camera()`, the one function that knows where the phones are. It reads `robot/cameras.local.yaml`, which is not in git.
- `sim/twin.py` builds the twin scene from `sim/twin.yaml` and the `sim:` block of the tool file. The camera poses and the board geometry in `sim/twin.yaml` are parameters of one reference setup; a local, ignored `sim/twin_registration.yaml` overrides them. The arm meshes come from `sim/fetch_arm_meshes.py` and are not in git. `sim/twin_filament.py` is the optional second renderer.
- The scripts depend on the group `robot` in `pyproject.toml`. The other jobs of the continuous integration do not install it.

This code moves a real arm. It was imported without changes to its control flow, and `ruff` rules that would need an edit are switched off for `robot/`. See [Arm tools and safety rules](../user/robot-arm-tools.md).

## Names kept from the earlier project name

The project was named iPush before it became asFinger. These names are part of file formats or stored data and did not change: the output files `ipush_tool.xml` and `ipush_print.stl`, the print set name `ipush_print`, the MJCF body `ipush` and the classes `ipush_col` and `ipush_vis`, the local storage keys `ipush.editor.v3` and `ipush.theme`, the name of the exported config file, the path `/ipush/apply` of the `send` command with its port 47910, the name `ipush-fusion` in the health reply of the Fusion add-in, and the attribute group `ipush` with its keys in a Fusion design (the add-in finds the features of an existing design through them). On the robot side, the mesh `sim/assets/meshes/ipush_print.stl`, the tool file name `tool_ip17pro_print.yaml`, the fields of an episode and the task names are data names and did not change. The environment variables have new names (`ASFINGER_TOP_CAM`, `ASFINGER_WRIST_CAM`, `ASFINGER_TEST_ABORT`), and the earlier names with `IPUSH_` still work. The name that people see is defined once in the package (`PRODUCT_NAME`) and once in the site (`PRODUCT` and `EDITOR_NAME` in `site/src/i18n/index.ts`).
