"""The brief: the small JSON object that a language model (or a person) fills in, and how it becomes a config.

    {
      "name": "soup_spoon_ur5e",
      "carrier": "ur5e", "adapter": "none", "camera": "iphone17pro",
      "tool": "spoon",
      "params": {"rod_L": 180, "rod_tilt": 20, "spoon_w": 48, "spoon_depth": 14, "head_pitch": 20},
      "match": "exact",
      "summary": "...", "assumptions": ["..."]
    }

The brief never holds geometry of the standard parts: it picks items of the catalog and sets parameters inside their
ranges. `validate` checks it against the catalog, `to_model` writes it into a copy of the tool-rod config with the same
precedence as the web editor: what the adapter and the carrier fix, then the parameters of the brief, then the
defaults of the carrier and of the tool, then the config. The only free geometry is the head "custom": a list of
boxes, cylinders and spheres in the head frame, with every number bounded.
"""

import copy
import re

from .. import Model
from . import catalog as C
from .heads import _joint

MATCHES = ('exact', 'approximate', 'unsupported')
KEYS = ('name', 'carrier', 'adapter', 'camera', 'tool', 'params', 'custom', 'match', 'summary', 'assumptions')

# custom head: limits of one shape and of the whole list
MAX_SHAPES = 40
SIZE = (0.8, 250.0)  # mm, every size of a shape
REACH = 300.0  # mm, every coordinate of a shape in the head frame
SHAPE_KEYS = {
    'box': {'op', 'type', 'name', 'size', 'pos', 'rot'},
    'sphere': {'op', 'type', 'name', 'r', 'pos'},
    'cylinder': {'op', 'type', 'name', 'r', 'h', 'pos', 'rot', 'from', 'to'},
}


def issue(rule, msg, level='error'):
    return {'rule': rule, 'level': level, 'msg': msg}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


def _vec(v, n=3):
    return isinstance(v, (list, tuple)) and len(v) == n and all(_num(x) for x in v)


def _wrap(a):
    return ((a + 180) % 360) - 180


def fixed_params(brief):
    """The parameters that the carrier and the adapter decide (name -> value): the brief cannot set them."""
    carrier, adapter = C.CARRIERS[brief['carrier']], C.ADAPTERS[adapter_of(brief)]
    out = {'wrist_R': carrier['wrist_R']}
    if adapter['option'] is False:
        out.update(C.FLANGES[adapter.get('flange', carrier['flange'])])
    out.update(adapter['sets'])
    turn = adapter.get('turns_with_mount')
    if turn:
        rot = mount_rot(brief)
        for k in turn['keys']:
            if k in out:
                out[k] = _wrap(out[k] + rot - turn['at'])
    return out


def adapter_of(brief):
    return brief.get('adapter') or C.CARRIERS[brief['carrier']]['adapter']


def defaults(brief):
    """Defaults that the carrier and the tool bring. Parameters of the brief win over them."""
    carrier, adapter = C.CARRIERS[brief['carrier']], C.ADAPTERS[adapter_of(brief)]
    out = {'mount_rot': carrier['mount_rot']}
    if adapter['option'] is False:
        out.update(carrier.get('direct', {}))
    out.update(C.TOOLS[brief['tool']]['defaults'])
    return out


def mount_rot(brief):
    return float(brief.get('params', {}).get('mount_rot', defaults(brief)['mount_rot']))


def validate(brief):
    """Compare a brief with the catalog. Returns a list of issues; empty = the brief can be built."""
    if not isinstance(brief, dict):
        return [issue('brief', 'The reply must be one JSON object.')]
    out = []
    for k in brief:
        if k not in KEYS:
            out.append(issue('brief.keys', f'Unknown key "{k}". The keys are: {", ".join(KEYS)}.'))
    if brief.get('match', 'exact') not in MATCHES:
        out.append(issue('brief.match', f'"match" must be one of: {", ".join(MATCHES)}.'))
    if brief.get('match') == 'unsupported':
        return out  # nothing to build: the summary says why
    for key, table in (('carrier', C.CARRIERS), ('tool', C.TOOLS), ('camera', C.CAMERAS)):
        if brief.get(key) not in table:
            out.append(issue(f'brief.{key}', f'"{key}" is {brief.get(key)!r}. It must be one of: {", ".join(table)}.'))
    if out:
        return out
    ad = adapter_of(brief)
    if ad not in C.ADAPTERS:
        return [issue('brief.adapter', f'"adapter" is {ad!r}. It must be one of: {", ".join(C.ADAPTERS)}.')]
    if brief['carrier'] not in C.ADAPTERS[ad]['fits']:
        fit = [a for a, s in C.ADAPTERS.items() if brief['carrier'] in s['fits']]
        out.append(
            issue(
                'brief.adapter',
                f'The adapter "{ad}" does not fit the carrier "{brief["carrier"]}". Adapters that fit: {", ".join(fit)}.',
            )
        )
    name = brief.get('name', 'tool')
    if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_]{0,47}', name):
        out.append(issue('brief.name', '"name" must be 1 to 48 characters of a-z, 0-9 and _ (it becomes a file name).'))
    params = brief.get('params', {})
    if not isinstance(params, dict):
        return out + [issue('brief.params', '"params" must be an object of name: number.')]
    table = C.param_table(brief['tool'])
    fixed = fixed_params(brief) if not out else {}
    for k, v in params.items():
        if k in fixed:
            out.append(
                issue('brief.params', f'"{k}" is decided by the carrier and the adapter ({fixed[k]}). Leave it out.')
            )
        elif k not in table:
            hint = ' It belongs to another tool.' if k in C.param_table() else ''
            out.append(
                issue(
                    'brief.params',
                    f'Unknown parameter "{k}" for the tool "{brief["tool"]}".{hint} The parameters are: {", ".join(table)}.',
                )
            )
        elif not _num(v):
            out.append(issue('brief.params', f'"{k}" must be a number, not {v!r}.'))
        elif not table[k][1] <= v <= table[k][2]:
            out.append(
                issue('brief.params', f'"{k}" = {v} is outside its range {table[k][1]} .. {table[k][2]} {table[k][3]}.')
            )
    if brief['tool'] == 'custom':
        out += _validate_custom(brief.get('custom'))
    elif brief.get('custom') is not None:
        out.append(issue('brief.custom', '"custom" is only read when "tool" is "custom". Leave it out.'))
    return out


def _validate_custom(cu):
    if not isinstance(cu, dict) or not isinstance(cu.get('shapes'), list) or not cu['shapes']:
        return [issue('custom', 'With "tool": "custom" the brief needs "custom": {"shapes": [...], "tcp": [x, y, z]}.')]
    out = []
    if not _vec(cu.get('tcp')) or max(abs(x) for x in cu['tcp']) > REACH:
        out.append(issue('custom.tcp', f'"custom.tcp" must be [x, y, z] in the head frame, each within ±{REACH:g} mm.'))
    if len(cu['shapes']) > MAX_SHAPES:
        out.append(issue('custom.shapes', f'{len(cu["shapes"])} shapes: at most {MAX_SHAPES} are allowed.'))
    if not any(isinstance(s, dict) and s.get('op', 'add') == 'add' for s in cu['shapes']):
        out.append(issue('custom.shapes', 'At least one shape must have "op": "add".'))
    for i, s in enumerate(cu['shapes'][:MAX_SHAPES]):
        w = f'custom.shapes[{i}]'
        if not isinstance(s, dict) or s.get('type') not in SHAPE_KEYS:
            out.append(issue(w, f'{w}: "type" must be one of: {", ".join(SHAPE_KEYS)}.'))
            continue
        bad = set(s) - SHAPE_KEYS[s['type']]
        if bad:
            out.append(
                issue(
                    w, f'{w}: unknown keys {sorted(bad)} for a {s["type"]}. Allowed: {sorted(SHAPE_KEYS[s["type"]])}.'
                )
            )
        if s.get('op', 'add') not in ('add', 'cut'):
            out.append(issue(w, f'{w}: "op" must be "add" or "cut".'))
        sizes = []
        if s['type'] == 'box':
            if not _vec(s.get('size')):
                out.append(issue(w, f'{w}: a box needs "size": [x, y, z].'))
            else:
                sizes += s['size']
        else:
            if not _num(s.get('r')):
                out.append(issue(w, f'{w}: a {s["type"]} needs a radius "r".'))
            else:
                sizes.append(2 * s['r'])
        if s['type'] == 'cylinder':
            ends = _vec(s.get('from')) and _vec(s.get('to'))
            if ends and 'h' not in s:
                if sum((a - b) ** 2 for a, b in zip(s['from'], s['to'])) < SIZE[0] ** 2:
                    out.append(issue(w, f'{w}: "from" and "to" are closer than {SIZE[0]} mm.'))
            elif _num(s.get('h')) and 'from' not in s and 'to' not in s:
                sizes.append(s['h'])
            else:
                out.append(issue(w, f'{w}: a cylinder needs either "h" (with "pos" and "rot") or "from" and "to".'))
        for v in sizes:
            if not SIZE[0] <= v <= SIZE[1]:
                out.append(issue(w, f'{w}: the size {v} is outside {SIZE[0]} .. {SIZE[1]} mm.'))
        for k in ('pos', 'from', 'to'):
            if k in s and (not _vec(s[k]) or max(abs(x) for x in s[k]) > REACH):
                out.append(issue(w, f'{w}: "{k}" must be [x, y, z], each within ±{REACH:g} mm.'))
        if 'rot' in s and not _vec(s['rot']):
            out.append(
                issue(
                    w, f'{w}: "rot" must be [rx, ry, rz] in degrees (turns about X, then Y, then Z of the head frame).'
                )
            )
    return out


def _custom_node(s, i):
    """One shape of a custom head as a node of the config language."""
    node = {'name': s.get('name') or f'custom_{i}'}
    if s['type'] == 'box':
        node['box'] = {'size': list(s['size'])}
    elif s['type'] == 'sphere':
        node['sphere'] = {'r': s['r']}
    elif 'from' in s:
        node['cylinder'] = {'r': s['r'], 'from': list(s['from']), 'to': list(s['to'])}
    else:
        node['cylinder'] = {'r': s['r'], 'h': s['h']}
    if 'pos' in s and 'from' not in s:
        node['pos'] = list(s['pos'])
    if 'rot' in s and 'from' not in s:
        rx, ry, rz = s['rot']
        # fixed axes X, Y, Z = intrinsic Z, Y, X
        node['rot'] = [{'axis': [0, 0, 1], 'deg': rz}, {'axis': [0, 1, 0], 'deg': ry}, {'axis': [1, 0, 0], 'deg': rx}]
    return node


def custom_shapes(cu):
    """(shape tree, collision tree) of a custom head: the union of its "add" shapes minus its "cut" shapes."""
    adds = [_custom_node(s, i) for i, s in enumerate(cu['shapes']) if s.get('op', 'add') == 'add']
    cuts = [{**_custom_node(s, i), 'sim': 'none'} for i, s in enumerate(cu['shapes']) if s.get('op') == 'cut']
    solid = {'name': 'custom_solid', 'union': [_joint()] + adds}
    # the rod is another part, so a cut never reaches it
    csg = {'name': 'custom', 'difference': [solid] + cuts} if cuts else {**solid, 'name': 'custom'}
    return csg, {'name': 'custom_col', 'union': [_joint()] + adds}


def to_model(brief, base_cfg, base_dir='.'):
    """A valid brief as a Model: a copy of the tool-rod config `base_cfg` with the choices and parameters written in.
    The solved frames are not solved yet: call resolve(resolve=True) or build(..., resolve=True)."""
    cfg = copy.deepcopy(base_cfg)
    cfg['name'] = brief.get('name', 'tool')
    if brief.get('summary'):
        cfg['description'] = (
            f'{brief["summary"]} Written by asfinger.designer from the config tool_rod. Units: mm, deg.'
        )
    adapter, camera, tool = C.ADAPTERS[adapter_of(brief)], C.CAMERAS[brief['camera']], C.TOOLS[brief['tool']]
    P = cfg['params']
    values = {**defaults(brief), **brief.get('params', {}), **fixed_params(brief), 'head': tool['head']}
    if brief['tool'] == 'custom':
        cfg['shapes']['head_custom'], cfg['shapes']['head_custom_col'] = custom_shapes(brief['custom'])
        values.update(zip(('custom_tcp_x', 'custom_tcp_y', 'custom_tcp_z'), brief['custom']['tcp']))
    for k, v in values.items():
        if k in P:
            P[k] = v
    options = {
        'g1_adapter': False,
        **camera['options'],
        **adapter.get('options', {}),
        'adapter': adapter['option'] is not False,
    }
    for k, v in options.items():
        if k in cfg.get('options', {}):
            cfg['options'][k]['value'] = bool(v)
    cfg['designer'] = {'brief': {k: brief[k] for k in KEYS if k in brief}}
    m = Model(cfg, base_dir)
    m.log = lambda *a: None
    return m
