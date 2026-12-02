"""The text that the language model reads: what it may choose from (written from the catalog, so the two cannot
drift apart), how to reply, and how the result of a round is told back to it."""

import json

from . import brief as B
from . import catalog as C

EXAMPLE = {
    'name': 'soup_spoon_ur5e',
    'carrier': 'ur5e',
    'camera': 'iphone17pro',
    'tool': 'spoon',
    'params': {'rod_L': 170, 'rod_tilt': 20, 'spoon_w': 50, 'spoon_depth': 16, 'head_pitch': 20},
    'match': 'exact',
    'summary': 'A deep spoon on a 170 mm rod for a UR5e, with the phone camera looking into the bowl.',
    'assumptions': ['The request gave no length: 170 mm keeps the bowl clear of the wrist.'],
}

CUSTOM_EXAMPLE = {
    'shapes': [
        {'op': 'add', 'type': 'cylinder', 'name': 'stem', 'r': 6, 'from': [0, 0, 0], 'to': [0, 0, 30]},
        {'op': 'add', 'type': 'box', 'name': 'bar', 'size': [8, 60, 8], 'pos': [0, 0, 30]},
        {'op': 'cut', 'type': 'cylinder', 'name': 'hole', 'r': 2, 'from': [-10, 20, 30], 'to': [10, 20, 30]},
    ],
    'tcp': [0, 0, 34],
}


def _rows(table):
    return '\n'.join(f'- `{k}` ({v["name"]}): {v["about"]}.' for k, v in table.items())


def _param_rows(names, table, base=None):
    out = []
    for k in names:
        d, lo, hi, unit, text = table[k]
        if d is None and base and k not in ('distance', 'mount_rot') and isinstance(base.get(k), (int, float)):
            d = base[k]
        default = '' if d is None else f', default {d:g}'
        out.append(f'- `{k}` ({lo:g} .. {hi:g}{" " + unit if unit else ""}{default}): {text}')
    return '\n'.join(out)


def system_prompt(base_params=None):
    """The instructions. `base_params` are the parameters of the tool-rod config: they give the defaults of the rod."""
    table = C.param_table()
    tools = []
    for k, t in C.TOOLS.items():
        defaults = ''.join(f' Default {n} = {v:g}.' for n, v in t['defaults'].items())
        tools.append(
            f'### `{k}`\n{t["about"][0].upper()}{t["about"][1:]}.{defaults}\n{_param_rows(t["params"], table)}'.rstrip()
        )
    fits = '\n'.join(
        f'- `{c}`: {", ".join(a for a, s in C.ADAPTERS.items() if c in s["fits"])} (default `{v["adapter"]}`)'
        for c, v in C.CARRIERS.items()
    )
    rules = '\n'.join(f'- `{expr}`' for expr, _, _, _ in C.CONSTRAINTS)
    return f"""You design a rigid, 3D-printed end effector for a robot arm: one tool on a round rod, with no moving parts. You do not draw it. You pick items from a catalog and set numbers; a program builds the solid, checks it against its rules (collisions, line of sight of the camera, one printable body, size, weight) and tells you what failed. Then you correct your reply.

The tool is: a base bolted to the robot flange, a straight round rod that leaves the base at an angle, and a tool head at the rod end. Optionally a phone sits beside the rod as the wrist camera and looks at the working point of the head (the TCP).

## Reply

Reply with one JSON object and nothing else (no Markdown, no comments):

```json
{json.dumps(EXAMPLE, indent=1)}
```

- `name`: a-z, 0-9 and _; it becomes a file name.
- `carrier`, `adapter`, `camera`, `tool`: ids from the lists below. Leave `adapter` out to get the default of the carrier.
- `params`: only what you want to differ from the defaults. Use numbers, never expressions. Units are mm and degrees.
- `match`: "exact" if the result does the job that was asked for with the sizes that were asked for, even though every shape here is a simple one; "approximate" if a size or a feature of the request is missing (say in `summary` what differs); "unsupported" if the request needs something that cannot be done here (a mechanism, a gripper, a motor, a sensor, a sharp blade, a soft part, a shape with no sensible approximation). With "unsupported" give only `match` and `summary`.
- `summary`: one or two sentences for the person, in the language of the request.
- `assumptions`: what you decided because the request did not say it, in the language of the request.

Be honest in `match` and `summary`. A person will print this and bolt it to a robot.

## Carriers

{_rows(C.CARRIERS)}

If the request names no robot, take `rebot_rs`.

## Adapters

{_rows(C.ADAPTERS)}

Which adapter fits which carrier:
{fits}

## Cameras

{_rows(C.CAMERAS)}

Take `iphone17pro` unless the request says there is no camera or phone. The program places the phone by itself so that it sees the TCP.

## Parameters of every design

{_param_rows(C.COMMON_PARAMS, table, base_params)}

Leave `distance` and `mount_rot` out unless the request is about them: the program then chooses them itself (the camera distance so that the phone holder can be built, `mount_rot` so that the flange screws can be reached).

The tool is printed in one piece and must fit a printer of {' x '.join(f'{v:g}' for v in C.PRINT_VOLUME_MM)} mm. Its height is about 15 mm for the base, plus rod_L x cos(rod_tilt), plus the length of the head.

## Tool heads

The head frame has its origin at the rod end. +Z points forward, away from the rod. +X is the open side of the head (where the bowl of a spoon opens, where a hook bends to, the upper face of a fork or a spatula); with `head_roll` = 0 that is the side of the camera. +Y is across the head. `head_pitch` bends the head towards +X.

Nothing here knows where the table or the floor is: the arm decides how the tool is held. Read "down", "up" and "forward" in a request relative to the rod: "forward" is along the rod (+Z), and a part that must stand across the rod (the teeth of a rake, a pushing face) needs a large `head_pitch` or a custom head.

The camera sits beside the rod on its +X side and looks at the TCP from behind, at a flat angle to the rod. It sees the +X face of the head and what lies in front of it. It does not see a TCP that is behind the head or on its -X face. With `head_roll` 90 or -90 the camera sees the head side-on.

{chr(10).join(tools)}

These must hold between the parameters:
{rules}

## Custom heads

With `"tool": "custom"` add `"custom"` to the reply:

```json
{json.dumps(CUSTOM_EXAMPLE)}
```

- At most {B.MAX_SHAPES} shapes of type `box` (`size` [x, y, z], centred on `pos`), `sphere` (`r`, centred on `pos`) or `cylinder` (`r` with `from` and `to` end points, or `r` and `h` along Z centred on `pos`). `rot` [rx, ry, rz] in degrees turns a box or an `h` cylinder about the X, then Y, then Z axis of the head frame.
- Coordinates are in the head frame, in mm. The rod ends at the origin with a ball of the rod diameter; the rod itself lies on the -Z side. Every `"op": "add"` shape must overlap that ball or another shape by at least 1 mm, so that the print is one body. Do not let them only touch.
- `"op": "cut"` shapes are removed from the union of all `add` shapes.
- Every size is between {B.SIZE[0]:g} and {B.SIZE[1]:g} mm. Walls and bars thinner than 2 mm break in a print.
- `tcp` is the working point of your head in the head frame; the camera looks at it. Put it on the surface that does the work, where the camera can see it: on the +X face or on a side edge, not behind the head.
- Use a custom head only when no other head can do the job. Keep it simple: a few shapes that a person can check by eye.

## What cannot be made

No moving or sprung parts, no grippers, no electronics. No free-form surfaces: a spoon bowl is a spherical cap, a hook is a bent round bar with a ball end, tines and edges are blunt. One material (printed plastic). If the request is a picture, describe the tool you see in `summary` and choose the nearest head.
"""


def user_message(request):
    return f'Design this tool:\n\n{request.strip()}'


def feedback(issues, facts=None, final=False):
    """What the program found in the last reply, as the next message to the model."""
    errors = [i for i in issues if i['level'] == 'error']
    warns = [i for i in issues if i['level'] == 'warn']
    notes = [i for i in issues if i['level'] == 'info']
    out = []
    if errors:
        out.append(
            'Your design was checked and cannot be built as it is:\n'
            + '\n'.join(f'- [{i["rule"]}] {i["msg"]}' for i in errors)
        )
    else:
        out.append('Your design was built.')
    if warns:
        out.append('Warnings:\n' + '\n'.join(f'- [{i["rule"]}] {i["msg"]}' for i in warns))
    if notes:
        out.append(
            'Notes for the person who assembles it (nothing to correct):\n'
            + '\n'.join(f'- [{i["rule"]}] {i["msg"]}' for i in notes)
        )
    if facts:
        out.append('Measured on the built tool:\n' + '\n'.join(f'- {k}: {json.dumps(v)}' for k, v in facts.items()))
    if errors:
        out.append(
            'Reply with the complete corrected JSON object. Change only what the errors need. If the request cannot be met, set "match" to "approximate" or "unsupported" and say why in "summary".'
        )
    else:
        out.append(
            'This is your one chance to improve it. If a warning can be removed, or the measured numbers show that the tool is not what was asked for, reply with a corrected JSON object: it is checked again and then kept if it has no error. A warning that stays is shown to the person. To keep the design as it is, reply with exactly the same JSON object.'
        )
    if final:
        out.append('This is the last round.')
    return '\n\n'.join(out)
