"""The text that the language model reads: what it may choose from (written from the catalog, so the two cannot
drift apart), how to reply, and how the result of a round is told back to it."""

import json

from . import brief as B
from . import catalog as C
from .heads import RULE_PARAMS, USE_PARAMS

USE = tuple(USE_PARAMS)
ROD_D = (10, 12, 15, 18, 20, 22, 25)  # mm: the rod diameters the program picks from

EXAMPLE = {
    'name': 'soup_spoon_ur5e',
    'carrier': 'ur5e',
    'camera': 'iphone17pro',
    'tool': 'spoon',
    'params': {'rod_L': 170, 'use_flange': 75, 'use_attack': 0, 'load_N': 3, 'spoon_w': 50, 'spoon_depth': 16},
    'match': 'exact',
    'summary': 'A deep spoon on a 170 mm rod for a UR5e. The arm holds its flange almost level, the bowl is level under it, and the phone camera looks down into the bowl.',
    'assumptions': [
        'The request gave no length: 170 mm keeps the wrist well above the table.',
        'A full bowl weighs about 100 g; 3 N leaves a margin for stirring.',
    ],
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
        if d is None and base and k in ('rod_L', 'rod_tilt') and isinstance(base.get(k), (int, float)):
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
    use, common = ({k: v for k, v in C.COMMON_PARAMS.items() if (k in USE) == u} for u in (True, False))
    diameters = ', '.join(f'{d:g}' for d in ROD_D)
    strength = '\n'.join(f'- `{expr}`' for expr, when, _, _ in C.STRENGTH if when)
    return f"""You design a rigid, 3D-printed end effector for a robot arm: one tool on a round rod, with no moving parts. It is printed, bolted to a real arm and used, and the same files go into a simulator. So it must work the way a real tool of its kind works: held at an angle that the arm can reach, clear of the table, and stiff enough for its load. You do not draw it. You pick items from a catalog and say how the tool is used; a program derives the shape from that, builds the solid, checks it against its rules (collisions, the working pose over a table, strength, line of sight of the camera, one printable body, size, weight) and tells you what failed. Then you correct your reply.

The tool is: a base bolted to the robot flange, a straight round rod that leaves the base at an angle, a curved neck, and a tool head at its end. Optionally a phone sits beside the rod as the wrist camera and looks at the working point of the head (the TCP).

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

## How the tool is used

Say how the arm holds the tool while it works, and how hard it works. The program shapes the tool from these three numbers. Each tool head has its own defaults (below); set them when the request says or implies something else.

{_param_rows(use, table)}

The working pose is the tool over a level surface (a table, a pan, a plate) with the TCP on that surface. The rod, the neck and the phone lie in one upright plane. With `use_flange` larger than `rod_tilt` the phone is above the rod and looks down at the head; with a smaller `use_flange` (the flange looks down, the usual pose of an arm over a table) the phone hangs below the rod.

What the program derives when you leave these parameters out, as you normally should:
- `head_roll`: so that the open side of the head looks up.
- `head_pitch`, the bend of the neck: so that the head points `use_attack` below the horizontal. A spoon is level (0), a turner slides under things at about 15, a fork stabs at 20 to 90, a scraper or a rake pulls at 60 to 90.
- `rod_D`: the thinnest of {diameters} mm that carries `load_N` at the TCP without giving way by more than 2 % of the length. So a truthful `load_N` matters: a spoon of soup is 1 to 3 N, turning a pancake or pushing objects 5 N, scraping or pulling a drawer 10 to 20 N.
- `distance` (camera to TCP, at least 130 mm) and `mount_rot` (so that the flange screws can be reached).

In the working pose, the phone, its holder, the base and the wrist of the robot must stay at least 10 mm above the surface under the TCP. If that rule fails, change `use_flange`, `rod_L` or `rod_tilt`.

## Parameters of every design

{_param_rows(common, table, base_params)}

The tool is printed in one piece and must fit a printer of {' x '.join(f'{v:g}' for v in C.PRINT_VOLUME_MM)} mm. Its height is about 15 mm for the base, plus rod_L x cos(rod_tilt), plus the length of the head.

## Tool heads

The head frame has its origin at the end of the neck. +Z points forward, away from the rod. +X is the open side of the head (where the bowl of a spoon opens, where a hook bends to, the upper face of a fork or a spatula). +Y is across the head. In the working pose, with `head_roll` and `head_pitch` left to the program, +X points up (leaning forward by `use_attack`) and +Z points forward and `use_attack` below the horizontal. So "down, towards the table" is -X, and "forward" is +Z.

`head_roll` = 0 turns the open side to the camera, and `head_pitch` bends the neck towards the open side. Set them yourself only for a head that works sideways (the hook does: `head_roll` 90, `head_pitch` 0).

The camera looks at the TCP from behind, at a flat angle to the rod. When it is above the rod it sees the +X face of the head and what lies in front of it; it does not see a TCP that is under the head. With `head_roll` 90 or -90 the camera sees the head side-on.

{chr(10).join(tools)}

These must hold between the parameters (`load_N` enters the last ones: the tines, the blade and the hook must carry it too; `mat_stress` is {RULE_PARAMS['mat_stress'][0]:g} MPa):
{rules}
{strength}

## Custom heads

With `"tool": "custom"` add `"custom"` to the reply:

```json
{json.dumps(CUSTOM_EXAMPLE)}
```

- At most {B.MAX_SHAPES} shapes of type `box` (`size` [x, y, z], centred on `pos`), `sphere` (`r`, centred on `pos`) or `cylinder` (`r` with `from` and `to` end points, or `r` and `h` along Z centred on `pos`). `rot` [rx, ry, rz] in degrees turns a box or an `h` cylinder about the X, then Y, then Z axis of the head frame.
- Coordinates are in the head frame, in mm. The neck ends at the origin with a ball of the rod diameter; the neck and the rod lie on the -Z side. In the working pose +X is up and -X is down, towards the table (see above): the teeth of a rake or the lip of a scraper point to -X. Every `"op": "add"` shape must overlap that ball or another shape by at least 1 mm, so that the print is one body. Do not let them only touch.
- `"op": "cut"` shapes are removed from the union of all `add` shapes.
- Every size is between {B.SIZE[0]:g} and {B.SIZE[1]:g} mm. Walls and bars thinner than 2 mm break in a print.
- `tcp` is the working point of your head in the head frame: the point that touches the work. The table of the working pose is the level plane through it, and the camera looks at it. Put it on the lowest working edge or surface, where the camera can see it: at the front or on a side edge rather than under the middle of the head.
- Use a custom head only when no other head can do the job. Keep it simple: a few shapes that a person can check by eye.

## Which head for which job

Most jobs of a tool without moving parts are one of eight kinds. Take the head of the kind, and set the working pose and the load for the job:

- Press a button or a switch, or hold a thing down: `ball`; for holding down, a `custom` head with a flat pad. The flange looks down.
- Push or sweep things across a surface: `spatula` held steep (`use_attack` 60 to 90), so that the blade stands on its front edge.
- Hook and pull (a handle, a ring, a hanger): `hook`.
- Scoop loose material: `spoon`, or `spatula` with `spat_wall`.
- Hold or carry something level: a deep `spoon` (a ladle), or `spatula` with `spat_wall` (a tray).
- Slide under a flat thing and lift or turn it: `spatula` held flat (`use_attack` 10 to 20), thin, with a bevel.
- Pound or tap: a `custom` head with a block or a short cylinder across the rod end; `tcp` in the middle of the flat striking face, which faces -X. Printed plastic takes light taps only: say so in `summary`.
- Wipe, spread or scrape along a surface: `spatula` at `use_attack` 30 to 60 with a higher `load_N`.

Cutting needs a sharp edge and is "unsupported".

## What cannot be made

No moving or sprung parts, no grippers, no electronics. No free-form surfaces: a spoon bowl is a spherical cap, a hook is a bent round bar with a ball end, tines and edges are blunt. One material (printed plastic, trusted with {RULE_PARAMS['mat_stress'][0]:g} MPa in bending): a load above 50 N, heat (a hot pan, an oven) and food safety are outside what the rules can promise; say so in `summary` when the request touches them. If the request is a picture, describe the tool you see in `summary` and choose the nearest head.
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
