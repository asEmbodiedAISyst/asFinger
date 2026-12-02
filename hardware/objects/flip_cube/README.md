# The flip cube

A printed 50 mm cube for pushing and flipping tasks. It opens, so what you put inside sets its mass and its centre of mass, and each face carries an ArUco marker (DICT_4X4_50, ids 0 to 5).

| Path | Content |
| --- | --- |
| `stl/` | The parts to print, for every variant. |
| `flip_cube_cq.py` | The CAD source (CadQuery). It writes the files of `stl/`. |
| `tags/` | The sticker sheets (A4, PDF) and a picture of the unfolded cube with every marker in its place. |
| `flip_cube_tags.py` | Writes the sticker sheets. |
| `flip_cube_markers.py` | The marker layout, the detection and the pose of the cube. It writes `flip_cube_markers.yaml`, `model/` and the picture of the unfolded cube. |
| `flip_cube_markers.yaml` | The layout as data. |
| `model/` | The cube as a textured box (OBJ, GLB, in metres) and a MuJoCo model that uses it. |

`FACES` in `flip_cube_markers.py` is the only place where the layout is defined. After a change, run `uv run --group robot python hardware/objects/flip_cube/flip_cube_markers.py write` and `uv run python hardware/objects/flip_cube/flip_cube_tags.py`, and commit the files they write. The tests compare them.

The guide is in [`docs/en/user/flip-cube.md`](../../../docs/en/user/flip-cube.md) ([website](https://asembodiedaisyst.github.io/asFinger/docs/user/flip-cube/), [中文](https://asembodiedaisyst.github.io/asFinger/zh/docs/user/flip-cube/)).
