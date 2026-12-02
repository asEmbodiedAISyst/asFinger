"""Tool heads for the round rod: a spoon, a fork, a spatula and a hook, written in the config language.

Nothing here is a new kind of geometry. Each head is a tree of the existing elements (box, sphere, cylinder, union,
difference) with expressions, bound to one new frame, `H_head`, at the rod end. `tool_rod_config` puts them into a
copy of the round-rod config; the parameter `head` picks one. The result is an ordinary config file
(`hardware/configs/tool_rod.json`): the generator, the editor and the Fusion add-in read it without any change.

The head frame `H_head` (origin = rod end `T_tip`):
    +Z  forward, away from the rod
    +X  the open side of the head: where the bowl of the spoon opens and the hook bends to. With `head_roll` = 0 it
        is the side of the camera.
    +Y  across the head
`head_roll` turns the head about the rod axis, `head_pitch` then bends it towards +X. The bend is not a kink: the rod
runs on as an arc of radius `neck_R` (the neck), and `H_head` sits at the end of that arc.

A config with heads also says how the tool is used, and what follows from that:
    use_flange   the angle of the flange axis from straight down while the tool works (0 = the flange looks down at
                 the table). The plane of the rod tilt stands upright, so the phone is above the rod when
                 use_flange > rod_tilt and below it otherwise.
    use_attack   the angle of the head's +Z below the horizontal while it works (0 = level, 90 = straight down)
    load_N       the force at the TCP while it works
From these the config derives `head_roll` (the open side of the head looks up) and `head_pitch` (the head reaches the
attack angle), unless they are given as numbers. The frame `W_use` (origin at the TCP, +Z up, +X forward) is the working pose:
rules keep the phone, its holder and the wrist of the robot above the surface under the TCP. Checks on the bending
of the rod, the tines, the blade and the hook under `load_N` limit how thin they may be.

    python -m asfinger.designer.heads hardware/configs/iphone17pro_default.json hardware/configs/tool_rod.json
writes the config file again after a change here (tests/test_designer.py compares the two).
"""

import copy
import json
import math

# head number -> id; the value of the parameter `head`
HEADS = ('ball', 'spoon', 'fork', 'spatula', 'hook', 'custom')
CUSTOM = HEADS.index('custom')

# Parameters of the heads: default, lowest, highest, unit, what it is (English, Chinese).
# The same table feeds the config (`params`, `param_notes`), the prompt of the designer and its validation.
HEAD_PARAMS = {
    'head_roll': (
        None,
        -180,
        180,
        'deg',
        'Turn of the head about the rod axis. 0 = its open side faces the camera. Left out, it follows from the working pose: the open side looks up.',
        '工具头绕杆轴的转角。0 = 开口一侧朝向相机。不填时由工作姿态推出：开口一侧朝上。',
    ),
    'head_pitch': (
        None,
        -90,
        90,
        'deg',
        'Bend of the neck between the rod and the head, towards the open side of the head. Left out, it follows from the working pose: the head reaches use_attack.',
        '杆和工具头之间颈部的弯角，朝开口一侧弯。不填时由工作姿态推出：让工具头达到 use_attack。',
    ),
    'neck_R': (
        20,
        6,
        80,
        'mm',
        'Radius of the bend of the neck, to its centre line. The neck is as thick as the rod.',
        '颈部弯曲的半径（到中心线）。颈部和杆一样粗。',
    ),
    'spoon_w': (42, 20, 90, 'mm', 'Spoon: width of the round bowl at its rim.', '勺子：圆形勺头在口沿处的宽度。'),
    'spoon_depth': (
        11,
        4,
        40,
        'mm',
        'Spoon: depth of the bowl, outside. At most half the width.',
        '勺子：勺头的深度（外侧）。最多为宽度的一半。',
    ),
    'spoon_t': (2, 1.2, 4, 'mm', 'Spoon: wall thickness of the bowl.', '勺子：勺头壁厚。'),
    'spoon_neck': (6, 0, 60, 'mm', 'Spoon: from the rod end to the rim of the bowl.', '勺子：杆端到勺头口沿的距离。'),
    'fork_n': (4, 2, 5, '', 'Fork: number of tines.', '叉子：叉齿数量。'),
    'fork_w': (26, 10, 80, 'mm', 'Fork: width over all tines.', '叉子：所有叉齿的总宽度。'),
    'fork_L': (45, 10, 120, 'mm', 'Fork: length of the tines.', '叉子：叉齿长度。'),
    'fork_tine_w': (3.6, 2, 10, 'mm', 'Fork: width of one tine.', '叉子：单个叉齿的宽度。'),
    'fork_t': (
        3,
        1.6,
        8,
        'mm',
        'Fork: thickness of the tines and of the plate that carries them.',
        '叉子：叉齿和齿根板的厚度。',
    ),
    'fork_root': (
        20,
        6,
        80,
        'mm',
        'Fork: length of the plate between the rod end and the tines.',
        '叉子：杆端到叉齿之间那块板的长度。',
    ),
    'spat_w': (55, 20, 140, 'mm', 'Spatula: width of the blade.', '铲子：铲面的宽度。'),
    'spat_L': (65, 20, 160, 'mm', 'Spatula: length of the blade.', '铲子：铲面的长度。'),
    'spat_t': (2.4, 1.2, 6, 'mm', 'Spatula: thickness of the blade.', '铲子：铲面的厚度。'),
    'spat_edge': (
        8,
        0,
        30,
        'mm',
        'Spatula: length of the bevel at the front edge. 0 = square edge.',
        '铲子：前缘斜面的长度。0 = 直边。',
    ),
    'spat_wall': (
        0,
        0,
        50,
        'mm',
        'Spatula: height of a back wall and two side walls. 0 = flat turner, more = a scoop or shovel.',
        '铲子：后壁和两侧壁的高度。0 = 平铲，大于 0 = 带围边的铲斗。',
    ),
    'spat_slots': (0, 0, 4, '', 'Spatula: number of slots through the blade.', '铲子：铲面上长槽的数量。'),
    'hook_R': (22, 8, 70, 'mm', 'Hook: bend radius, to the centre line.', '钩子：弯钩半径（到中心线）。'),
    'hook_d': (9, 4, 18, 'mm', 'Hook: thickness (diameter) of the hook.', '钩子：钩身的粗细（直径）。'),
    'hook_sweep': (200, 60, 270, 'deg', 'Hook: angle that the bend covers.', '钩子：弯钩转过的角度。'),
    'hook_stem': (
        10,
        0,
        80,
        'mm',
        'Hook: straight part between the rod end and the bend.',
        '钩子：杆端到弯钩之间的直段长度。',
    ),
    'hook_tip': (
        0.5,
        0.3,
        1,
        '',
        'Hook: thickness at the end as a share of hook_d. The end is a ball, not a point.',
        '钩子：钩尖粗细与 hook_d 的比值。钩尖是球头，不是尖的。',
    ),
}

# How the tool is used. Same columns as HEAD_PARAMS.
USE_PARAMS = {
    'use_flange': (
        75,
        0,
        120,
        'deg',
        'Working pose: angle of the flange axis from straight down. 0 = the flange looks down at the table, 90 = it is level.',
        '工作姿态：法兰轴线与竖直向下方向的夹角。0 = 法兰朝下对着桌面，90 = 法兰水平。',
    ),
    'use_attack': (
        0,
        -30,
        90,
        'deg',
        'Working pose: angle of the forward axis of the head (+Z) below the horizontal. 0 = level, 90 = straight down.',
        '工作姿态：工具头前进方向（+Z）低于水平面的角度。0 = 水平，90 = 竖直向下。',
    ),
    'load_N': (
        5,
        0.5,
        50,
        'N',
        'Force at the TCP while the tool works, across the rod. 1 N holds about 100 g.',
        '工作时作用在 TCP 上、垂直于杆的力。1 N 约等于托住 100 g。',
    ),
}

# Fixed numbers of the rules: name -> (value, what it is)
RULE_PARAMS = {
    'use_clear': (10, 'Working pose: the least height of the phone, its holder and the wrist above the TCP, in mm.'),
    'wrist_R': (
        40,
        'Radius in mm of the last link of the robot behind the flange, as a cylinder 120 mm long. 0 = no wrist (a hand).',
    ),
    'mat_E': (2500, 'Stiffness of the printed material in MPa (PLA, printed).'),
    'mat_stress': (
        15,
        'Bending stress in MPa that the printed material is trusted with (PLA across its layers, with a margin).',
    ),
    'defl_share': (
        0.02,
        'How far the TCP may give way under load_N, as a share of the length from the base to the TCP.',
    ),
}

# The head angles when the config, not a number, decides them. use_w < 0: the phone is above the rod.
AUTO = {
    'head_roll': '0 if use_w < 0 else 180',
    'head_pitch': 'max(-90, min(90, use_rod - use_attack))',
}

# Parameters that follow from others (expressions). The designer does not set them.
DERIVED = {
    'spoon_a': 'spoon_w/2',
    'spoon_Rs': '(spoon_a**2 + spoon_depth**2)/(2*spoon_depth)',
    'spoon_xc': 'spoon_Rs - spoon_depth',
    'spoon_zc': 'spoon_neck + spoon_a',
    'spoon_r0': '0.55*spoon_a',
    'spoon_x0': 'spoon_xc - sqrt(spoon_Rs**2 - spoon_r0**2)',
    'fork_pitch': '(fork_w - fork_tine_w)/(fork_n - 1)',
    'fork_edge': 'min(12, fork_L/3)',
    'head_edge_keep': 0.6,
    'use_w': 'rod_tilt - use_flange',
    'use_rod': '90 - abs(use_w)',
    'neck_on': '(head > 0)*(abs(head_pitch) >= 0.5)',
    'neck_sgn': '1 if head_pitch >= 0 else -1',
    'neck_x': 'neck_on*neck_R*2*sind(head_pitch/2)*abs(sind(head_pitch/2))',
    'neck_z': 'neck_on*neck_R*abs(sind(head_pitch))',
    'tool_reach': 'rod_L + neck_on*neck_R*abs(head_pitch)*pi/180 + sqrt(tcp_x**2 + tcp_y**2 + tcp_z**2)',
    'rod_defl': '64*load_N*tool_reach**3/(3*pi*mat_E*rod_D**4)',
    'rod_stress': '32*load_N*tool_reach/(pi*rod_D**3)',
    'custom_tcp_x': 0,
    'custom_tcp_y': 0,
    'custom_tcp_z': 10,
    'tcp_x': '0 if head == 0 else ((spoon_t - spoon_depth) if head == 1 else ((hook_R - (hook_R - hook_d/2)*cosd(hook_sweep/2)) if head == 4 else (custom_tcp_x if head == 5 else 0)))',
    'tcp_y': 'custom_tcp_y if head == 5 else 0',
    'tcp_z': 'tip_R if head == 0 else (spoon_zc if head == 1 else ((fork_root + fork_L) if head == 2 else (spat_L if head == 3 else ((hook_stem + (hook_R - hook_d/2)*sind(hook_sweep/2)) if head == 4 else custom_tcp_z))))',
}

# Limits between parameters. They become checks of the config ({"expr": ...}), so the editor shows them as well.
CONSTRAINTS = [
    (
        'spoon_depth <= spoon_w/2',
        'head == 1',
        'Spoon: the bowl is deeper than half its width. Lower spoon_depth or raise spoon_w.',
        '勺子：勺头深度超过了宽度的一半。减小 spoon_depth 或加大 spoon_w。',
    ),
    (
        'spoon_depth >= spoon_t + 2',
        'head == 1',
        'Spoon: the bowl is too shallow for its wall thickness. Raise spoon_depth or lower spoon_t.',
        '勺子：相对壁厚来说勺头太浅。加大 spoon_depth 或减小 spoon_t。',
    ),
    (
        'fork_n*fork_tine_w + (fork_n - 1)*2 <= fork_w',
        'head == 2',
        'Fork: the tines do not fit side by side with 2 mm between them. Raise fork_w, or lower fork_n or fork_tine_w.',
        '叉子：叉齿之间留 2 mm 间隙时排不下。加大 fork_w，或减小 fork_n、fork_tine_w。',
    ),
    (
        'spat_edge <= spat_L/2',
        'head == 3',
        'Spatula: the bevel is longer than half the blade. Lower spat_edge.',
        '铲子：前缘斜面超过了铲面长度的一半。减小 spat_edge。',
    ),
    (
        'spat_slots*8 + 12 <= spat_w',
        'head == 3',
        'Spatula: the blade is too narrow for this number of slots. Lower spat_slots or raise spat_w.',
        '铲子：铲面太窄，开不下这么多长槽。减小 spat_slots 或加大 spat_w。',
    ),
    (
        'hook_R >= hook_d',
        'head == 4',
        'Hook: the bend is tighter than the hook is thick. Raise hook_R or lower hook_d.',
        '钩子：弯钩半径小于钩身粗细。加大 hook_R 或减小 hook_d。',
    ),
    (
        'neck_R >= rod_D/2 + 1',
        'neck_on',
        'Neck: the bend is tighter than the rod is thick. Raise neck_R or lower rod_D.',
        '颈部：弯曲半径小于杆的半径。加大 neck_R 或减小 rod_D。',
    ),
]

# What the tool must carry. Checks like CONSTRAINTS; the bar is taken as a beam fixed at one end, loaded at the other.
STRENGTH = [
    (
        'rod_defl <= defl_share*tool_reach',
        None,
        'Strength: under load_N the TCP gives way by more than 2 % of the length from the base to the TCP (rod_defl > defl_share*tool_reach). Raise rod_D, shorten rod_L, or lower load_N if the task needs less force.',
        '强度：在 load_N 作用下，TCP 的挠度超过了底座到 TCP 长度的 2 %（rod_defl > defl_share*tool_reach）。加大 rod_D、缩短 rod_L，或者在任务用不到这么大力时减小 load_N。',
    ),
    (
        'rod_stress <= mat_stress',
        None,
        'Strength: load_N bends the rod at its root beyond what printed plastic is trusted with (rod_stress > mat_stress). Raise rod_D, shorten rod_L or lower load_N.',
        '强度：load_N 在杆根部产生的弯曲应力超过了打印塑料的许用值（rod_stress > mat_stress）。加大 rod_D、缩短 rod_L 或减小 load_N。',
    ),
    (
        '6*load_N*fork_L/(fork_n*fork_tine_w*fork_t**2) <= mat_stress',
        'head == 2',
        'Strength: the tines are too thin for load_N at their tips. Raise fork_t or fork_tine_w, shorten fork_L, or lower load_N.',
        '强度：叉齿太细，齿尖承受不了 load_N。加大 fork_t 或 fork_tine_w、缩短 fork_L，或减小 load_N。',
    ),
    (
        '6*load_N*spat_L/(spat_w*spat_t**2) <= mat_stress',
        'head == 3',
        'Strength: the blade is too thin for load_N at its front edge. Raise spat_t, shorten spat_L, or lower load_N.',
        '强度：铲面太薄，前缘承受不了 load_N。加大 spat_t、缩短 spat_L，或减小 load_N。',
    ),
    (
        '32*load_N*2*hook_R/(pi*hook_d**3) <= mat_stress',
        'head == 4',
        'Strength: the hook is too thin for load_N in its bend. Raise hook_d, lower hook_R, or lower load_N.',
        '强度：钩身太细，弯钩处承受不了 load_N。加大 hook_d、减小 hook_R，或减小 load_N。',
    ),
]

HOOK_SEGMENTS = 14
NECK_SEGMENTS = 8
SPOON_PANELS = 10
BIG = 400  # mm: larger than any head, for the boxes that cut a half space


def _n(x):
    """A number as it is written into an expression."""
    return repr(round(float(x), 6))


def _joint():
    # a ball at the rod end: it closes the bend between the rod and a pitched head
    return {'name': 'head_joint', 'sphere': {'r': 'rod_D/2'}}


def _wedge(name, z_end, length, t):
    """A box that cuts a bevel on the +X side of a plate of thickness `t` (centred on X = 0): from full thickness at
    z_end - length down to `head_edge_keep` at z_end. All arguments are expressions."""
    ang = f'-atan2d(({t}) - head_edge_keep, max({length}, 0.01))'  # the cut plane, as a turn about Y
    cz = f'0.6*({length})'
    return {
        'name': name,
        'sim': 'none',
        'enabled': f'({length}) > 0.01',
        'box': {'size': [20, BIG, f'2*({length})']},
        'rot': {'axis': [0, 1, 0], 'deg': ang},
        'pos': [
            f'({t})/2 + cosd({ang})*10 + sind({ang})*{cz}',
            0,
            f'({z_end}) - ({length}) - sind({ang})*10 + cosd({ang})*{cz}',
        ],
    }


def spoon():
    """A round bowl: the lower cap of a sphere as a shell, on a neck that runs under it as a rib."""
    c = ['spoon_xc', 0, 'spoon_zc']
    bowl = {
        'name': 'spoon_bowl',
        'difference': [
            {'name': 'spoon_outer', 'sphere': {'r': 'spoon_Rs'}, 'pos': c},
            {'name': 'spoon_inner', 'sim': 'none', 'sphere': {'r': 'spoon_Rs - spoon_t'}, 'pos': c},
            {
                'name': 'spoon_above_rim',
                'sim': 'none',
                'box': {'size': [BIG, BIG, BIG]},
                'pos': [BIG / 2, 0, 'spoon_zc'],
            },
        ],
    }
    neck = {
        'name': 'spoon_neck_cut',
        'difference': [
            {'name': 'spoon_neck', 'cylinder': {'r': 'rod_D/2', 'from': [0, 0, 0], 'to': [0, 0, 'spoon_zc']}},
            {'name': 'spoon_neck_inner', 'sim': 'none', 'sphere': {'r': 'spoon_Rs - spoon_t'}, 'pos': c},
            # the neck does not stand above the rim inside the bowl
            {
                'name': 'spoon_neck_top',
                'sim': 'none',
                'cylinder': {'r': 'spoon_a - spoon_t/2', 'h': BIG},
                'rot': {'axis': [0, 1, 0], 'deg': 90},
                'pos': [BIG / 2, 0, 'spoon_zc'],
            },
        ],
    }
    csg = {'name': 'spoon', 'union': [_joint(), neck, bowl]}
    # MuJoCo has no hollow shapes: a disc for the floor of the bowl and a ring of flat panels for its wall
    col = [
        _joint(),
        {'name': 'spoon_stub', 'cylinder': {'r': 'rod_D/2', 'from': [0, 0, 0], 'to': [0, 0, 'max(spoon_neck, 1)']}},
    ]
    col.append(
        {
            'name': 'spoon_floor',
            'cylinder': {'r': 'spoon_r0', 'h': 'spoon_t'},
            'rot': {'axis': [0, 1, 0], 'deg': 90},
            'pos': ['spoon_t/2 - spoon_depth', 0, 'spoon_zc'],
        }
    )
    for k in range(SPOON_PANELS):
        a = 2 * math.pi * k / SPOON_PANELS
        cy, sz = _n(math.cos(a)), _n(math.sin(a))
        col.append(
            {
                'name': f'spoon_wall{k}',
                'box': {
                    'size': [f'{_n(2.2 * math.tan(math.pi / SPOON_PANELS))}*(spoon_r0 + spoon_a)/2', 'spoon_t'],
                    'from': ['spoon_x0 + spoon_t/2', f'spoon_r0*{cy}', f'spoon_zc + spoon_r0*{sz}'],
                    'to': [0, f'(spoon_a - spoon_t/2)*{cy}', f'spoon_zc + (spoon_a - spoon_t/2)*{sz}'],
                    'up': [1, 0, 0],
                },
            }
        )
    return csg, {'name': 'spoon_col', 'union': col}


def fork():
    """A flat plate with two to five tines, bevelled at the tips."""
    solid = [
        _joint(),
        {
            'name': 'fork_plate',
            'box': {'corners': [['-fork_t/2', '-fork_w/2', 0], ['fork_t/2', 'fork_w/2', 'fork_root']]},
        },
    ]
    for k in range(5):
        y = f'({k} - (fork_n - 1)/2)*fork_pitch'
        solid.append(
            {
                'name': f'fork_tine{k}',
                'enabled': f'fork_n > {k}',
                'box': {
                    'corners': [
                        ['-fork_t/2', f'{y} - fork_tine_w/2', 'fork_root - 0.5'],
                        ['fork_t/2', f'{y} + fork_tine_w/2', 'fork_root + fork_L'],
                    ]
                },
            }
        )
    pos = {'name': 'fork_solid', 'union': solid}
    csg = {'name': 'fork', 'difference': [pos, _wedge('fork_bevel', 'fork_root + fork_L', 'fork_edge', 'fork_t')]}
    return csg, pos


def spatula():
    """A flat blade with a bevelled front edge; with spat_wall > 0 a back wall and two side walls make it a scoop."""
    z_stub = 'min(1.2*rod_D, spat_L/2)'
    solid = [
        _joint(),
        {'name': 'spat_blade', 'box': {'corners': [['-spat_t/2', '-spat_w/2', 0], ['spat_t/2', 'spat_w/2', 'spat_L']]}},
        # the rod runs on under the blade as a short rib; its upper half is cut off, so the blade stays flat on top
        {
            'name': 'spat_rib',
            'difference': [
                {'name': 'spat_rib_rod', 'cylinder': {'r': 'rod_D/2', 'from': [0, 0, 0], 'to': [0, 0, z_stub]}},
                {
                    'name': 'spat_rib_top',
                    'sim': 'none',
                    'box': {'corners': [['spat_t/2', -BIG / 2, 'rod_D/2'], [BIG / 2, BIG / 2, BIG / 2]]},
                },
            ],
        },
    ]
    walls = [
        {
            'name': 'spat_wall_back',
            'box': {
                'corners': [['spat_t/2 - 0.2', '-spat_w/2', 0], ['spat_t/2 + spat_wall', 'spat_w/2', 'max(spat_t, 2)']]
            },
        },
        {
            'name': 'spat_wall_l',
            'box': {
                'corners': [
                    ['spat_t/2 - 0.2', 'spat_w/2 - max(spat_t, 2)', 0],
                    ['spat_t/2 + spat_wall', 'spat_w/2', 'spat_L - spat_edge'],
                ]
            },
        },
        {
            'name': 'spat_wall_r',
            'box': {
                'corners': [
                    ['spat_t/2 - 0.2', '-spat_w/2', 0],
                    ['spat_t/2 + spat_wall', '-spat_w/2 + max(spat_t, 2)', 'spat_L - spat_edge'],
                ]
            },
        },
    ]
    solid.append({'name': 'spat_walls', 'enabled': 'spat_wall > 0', 'union': walls})
    pos = {'name': 'spat_solid', 'union': solid}
    cuts = [_wedge('spat_bevel', 'spat_L', 'spat_edge', 'spat_t')]
    for k in range(4):
        y = f'({k} - (spat_slots - 1)/2)*spat_w/(spat_slots + 1)'
        cuts.append(
            {
                'name': f'spat_slot{k}',
                'sim': 'none',
                'enabled': f'spat_slots > {k}',
                'box': {
                    'corners': [
                        [-BIG / 2, f'{y} - 2', '0.3*spat_L'],
                        ['spat_t/2 + 0.1', f'{y} + 2', '0.8*spat_L - 0.5*spat_edge'],
                    ]
                },
            }
        )
    return {'name': 'spatula', 'difference': [pos] + cuts}, pos


def hook():
    """A round bar bent along an arc in the X-Z plane, built from straight pieces with a ball at each joint. It gets
    thinner towards the end and ends in a ball. Every piece is a primitive, so the simulator collides with the true shape."""
    n = HOOK_SEGMENTS

    def pt(k):
        a = f'{_n(k / n)}*hook_sweep'
        return [f'hook_R - hook_R*cosd({a})', 0, f'hook_stem + hook_R*sind({a})']

    def r(k):  # radius of piece k: full for the first half, then down to hook_tip
        f = max(0.0, (k - n / 2 + 1) / (n / 2))
        return f'hook_d/2*(1 - (1 - hook_tip)*{_n(f)})'

    solid = [
        _joint(),
        {
            'name': 'hook_stem',
            'enabled': 'hook_stem > 0.01',
            'cylinder': {'r': 'hook_d/2', 'from': [0, 0, 0], 'to': [0, 0, 'hook_stem']},
        },
        {'name': 'hook_ball0', 'sphere': {'r': 'hook_d/2'}, 'pos': pt(0)},
    ]
    for k in range(n):
        solid.append({'name': f'hook_seg{k}', 'cylinder': {'r': r(k), 'from': pt(k), 'to': pt(k + 1)}})
        solid.append({'name': f'hook_ball{k + 1}', 'sphere': {'r': r(k)}, 'pos': pt(k + 1)})
    csg = {'name': 'hook', 'union': solid}
    return csg, csg


def neck():
    """The rod running on from its end to the head along an arc of radius neck_R, in the head frame: the head origin
    is the far end of the arc, the rod end the near one. Straight pieces with a ball at each joint, like the hook."""
    n = NECK_SEGMENTS

    def pt(k):
        a = f'{_n(k / n)}*abs(head_pitch)'
        return [f'neck_sgn*neck_R*(1 - cosd({a}))', 0, f'-neck_R*sind({a})']

    solid = []
    for k in range(n):
        solid.append({'name': f'neck_seg{k}', 'cylinder': {'r': 'rod_D/2', 'from': pt(k), 'to': pt(k + 1)}})
        solid.append({'name': f'neck_ball{k + 1}', 'sphere': {'r': 'rod_D/2'}, 'pos': pt(k + 1)})
    return {'name': 'neck', 'union': solid}


def ball():
    """The hemisphere of the round rod, as in the default config."""
    csg = {
        'name': 'tip',
        'difference': [
            {'sphere': {'r': 'tip_R'}},
            # the cut stops 0.5 mm below the rod end: the tip overlaps the rod, so the print set is one body
            {
                'sim': 'none',
                'box': {'size': ['2*tip_R+2', '2*tip_R+2', 'tip_R+1']},
                'pos': [0, 0, '-(tip_R+1)/2 - 0.5'],
            },
        ],
    }
    return csg, {'name': 'tip_col', 'sphere': {'r': 'tip_R'}}


def _find_named(node, name):
    if node.get('name') == name:
        return node
    for c in node.get('union', []) + node.get('difference', []):
        f = _find_named(c, name)
        if f is not None:
            return f
    return None


def _drop_named(node, name):
    """The tree without the node called `name` (unions only: that is where the tip sits)."""
    if 'union' in node:
        return {**node, 'union': [_drop_named(c, name) for c in node['union'] if c.get('name') != name]}
    if 'difference' in node:
        return {**node, 'difference': [_drop_named(node['difference'][0], name)] + node['difference'][1:]}
    return node


def tool_rod_config(base):
    """The round-rod config `base` (iphone17pro_default.json as a dict) with the tool heads added. `base` is not changed."""
    cfg = copy.deepcopy(base)
    cfg['name'] = 'tool_rod'
    cfg['description'] = (
        'The round rod with a tool head at its end instead of the ball tip: a spoon, a fork, a spatula or scoop, or a '
        'hook (parameter head). Every head is made of boxes, spheres and cylinders in the frame H_head at the rod end. '
        'Written by asfinger.designer.heads from iphone17pro_default.json. Units: mm, deg.'
    )
    P = cfg['params']
    P['head'] = 1
    for k, v in {**HEAD_PARAMS, **USE_PARAMS}.items():
        P[k] = AUTO[k] if v[0] is None else v[0]
    for k, v in RULE_PARAMS.items():
        P[k] = v[0]
    P.update(DERIVED)
    notes = cfg.setdefault('param_notes', {})
    notes['head'] = (
        'Which head sits at the rod end: '
        + ', '.join(f'{i} = {h}' for i, h in enumerate(HEADS))
        + '. custom = the shapes of the part tool_head named "custom" (see asfinger.designer).'
    )
    for k, v in {**HEAD_PARAMS, **USE_PARAMS}.items():
        notes[k] = v[4]
    for k, v in RULE_PARAMS.items():
        notes[k] = v[1]

    F = cfg['frames']
    F['H_head'] = {
        'parent': 'T_tip',
        'pos': ['neck_x*cosd(180 + head_roll)', 'neck_x*sind(180 + head_roll)', 'neck_z'],
        'rot': [
            {'axis': [0, 0, 1], 'deg': '(180 + head_roll)*(head > 0)'},
            {'axis': [0, 1, 0], 'deg': 'head_pitch*(head > 0)'},
        ],
        'module': 'tip',
        'desc': 'Tool head frame at the end of the neck (at the rod end when head_pitch = 0): +Z forward, +X the open side of the head (towards the camera when head_roll = 0), +Y across.',
    }
    F['T_tcp'] = {
        **{k: v for k, v in F['T_tcp'].items() if k not in ('parent', 'pos', 'rot')},
        'parent': 'H_head',
        'pos': ['tcp_x', 'tcp_y', 'tcp_z'],
        'desc': 'Tool centre point of the head: apex of the ball, inner bottom of the spoon bowl, middle of the tine tips, middle of the front edge of the spatula, inner side of the hook at half its bend.',
    }

    F['W_use'] = {
        'parent': 'T_tcp',
        'rot': [
            {'axis': [0, 1, 0], 'deg': '-head_pitch*(head > 0)'},
            {'axis': [0, 0, 1], 'deg': '-(180 + head_roll)*(head > 0)'},
            {'axis': [0, 1, 0], 'deg': '180 - use_w'},
            {'axis': [0, 0, 1], 'deg': '180*(use_w > 0)'},
        ],
        'module': 'tip',
        'desc': 'The working pose: origin at the TCP, +Z up, +X the level direction in which the rod points. The flange axis is use_flange away from straight down, in the upright plane of the rod tilt (the X-Z plane of this frame).',
    }

    heads = {'ball': ball(), 'spoon': spoon(), 'fork': fork(), 'spatula': spatula(), 'hook': hook()}
    shapes = cfg.setdefault('shapes', {})
    csg, col = [], []
    for i, h in enumerate(HEADS[:CUSTOM]):
        shapes[f'head_{h}'], shapes[f'head_{h}_col'] = heads[h]
        csg.append({'name': h, 'use': f'head_{h}', 'enabled': f'head == {i}'})
        col.append({'name': f'{h}_col', 'use': f'head_{h}_col', 'enabled': f'head == {i}'})
    # head 5: the designer writes its shapes here (see designer/brief.py); the ball joint keeps the part non-empty
    shapes['head_custom'] = {'name': 'custom', 'union': [_joint()]}
    shapes['head_custom_col'] = {'name': 'custom_col', 'union': [_joint()]}
    csg.append({'name': 'custom', 'use': 'head_custom', 'enabled': f'head == {CUSTOM}'})
    col.append({'name': 'custom_col', 'use': 'head_custom_col', 'enabled': f'head == {CUSTOM}'})
    shapes['head_neck'] = neck()
    csg.append({'name': 'neck', 'use': 'head_neck', 'enabled': 'neck_on'})
    col.append({'name': 'neck_col', 'use': 'head_neck', 'enabled': 'neck_on'})

    parts = cfg['parts']
    body = next(p for p in parts if p['name'] == 'tool_body')
    body['csg'] = _drop_named(body['csg'], 'tip')
    # The beam and the spine of the round-rod config meet on the mitre plane with faces that only touch. After a new
    # solve they often come out as two bodies. Here the spine goes 0.2 mm past the plane, into the beam.
    _find_named(body['csg'], 'spine_mitre_cut')['pos'] = [0, 0, -50.2]
    body['desc'] = (
        'The printed pusher without its head: base plate, rod, beam and spine; with mount_screws = 0 also the cup of adapter part B.'
    )
    parts.insert(
        parts.index(body) + 1,
        {
            'name': 'tool_head',
            'frame': 'H_head',
            'role': 'printed',
            'material': 'PLA',
            'density': 1.24,
            'color': '#d9822b',
            'desc': 'The tool head (parameter head) with the neck that carries it from the rod end. A part of its own, so that it can be printed in another material; the print set fuses it with the rod.',
            'csg': {'name': 'head', 'union': csg},
            'collision': col,
        },
    )
    for name in cfg.get('print_sets', {}):
        cfg['print_sets'][name].append('tool_head')
    cfg.pop('references', None)  # the Fusion reference body is the ball-tip pusher

    rules = cfg['interference']
    for r in rules:
        if r['id'] == 'holder_vs_rod':
            r['b'] = [{'part': 'tool_body', 'only': ['rod']}, 'tool_head']
    i = next(k for k, r in enumerate(rules) if r['id'] == 'phone_vs_holder')
    rules.insert(
        i,
        {
            'id': 'phone_vs_head',
            'a': 'phone',
            'b': 'tool_head',
            'msg': '工具头穿过了手机：加长 rod_L，或调整 head_roll / head_pitch',
            'msg_en': 'The tool head passes through the phone: lengthen rod_L, or change head_roll / head_pitch',
        },
    )
    rules.append(
        {
            'id': 'head_vs_base',
            'a': 'tool_head',
            'b': [{'part': 'tool_body', 'only': ['base']}, 'adapter_a', 'adapter_b'],
            'msg': '工具头碰到了底座或转接件：加长 rod_L，或调整 head_roll / head_pitch',
            'msg_en': 'The tool head reaches the base or the adapter: lengthen rod_L, or change head_roll / head_pitch',
        }
    )
    rules.append(
        {
            'id': 'sight_to_tcp',
            'level': 'warn',
            'enabled': 'head > 0',
            'a': {'sight': {'from': 'C_main', 'to': 'T_tcp', 'stop_before': 1.5, 'r': 0.5}},
            'b': ['tool_head', {'part': 'tool_body', 'only': ['rod']}],
            'tol_mm3': 0.3,
            'desc': 'Line from the main camera to the TCP of the head, stopping 1.5 mm before it. The head or the rod in the way means that the camera does not see the working point.',
            'msg': '相机看不到工具头的 TCP：被工具头或杆挡住了。把工具头侧过来对着相机（head_roll 取 90 或 -90），或调整 head_pitch',
            'msg_en': 'The camera does not see the TCP of the head: the head or the rod is in the way. Turn the head sideways to the camera (head_roll 90 or -90), or change head_pitch',
        }
    )
    table = {
        'csg': {'name': 'table', 'sim': 'none', 'box': {'size': [900, 900, 300]}, 'pos': [0, 0, 'use_clear - 150']},
        'frame': 'W_use',
    }
    rules.append(
        {
            'id': 'table_vs_camera',
            'a': table,
            'b': ['phone', 'holder'],
            'desc': 'In the working pose (frame W_use) everything lower than use_clear above the TCP is the table. The phone and its holder must stay above it.',
            'msg': '按工作姿态摆放时，手机或卡扣低于 TCP 所在的桌面：加大 use_flange（让法兰更接近水平，手机转到杆的上方）、加长 rod_L，或加大 distance',
            'msg_en': 'In the working pose the phone or its holder is lower than the surface under the TCP: raise use_flange (the flange more level, so the phone is above the rod), lengthen rod_L, or raise distance',
        }
    )
    rules.append(
        {
            'id': 'table_vs_wrist',
            'a': table,
            'b': [
                {
                    'csg': {
                        'name': 'wrist',
                        'sim': 'none',
                        'enabled': 'wrist_R > 0',
                        'cylinder': {'r': 'max(wrist_R, 1)', 'from': [0, 0, -120], 'to': [0, 0, -1]},
                    },
                    'frame': 'F_robot',
                },
                {'part': 'tool_body', 'only': ['base']},
                'adapter_a',
                'adapter_b',
            ],
            'desc': 'In the working pose the base of the tool and the last link of the robot (a cylinder of radius wrist_R behind the flange) must stay above the table.',
            'msg': '按工作姿态摆放时，底座或机器人手腕低于 TCP 所在的桌面：加长 rod_L、减小 use_flange，或调整 rod_tilt',
            'msg_en': 'In the working pose the base of the tool or the wrist of the robot is lower than the surface under the TCP: lengthen rod_L, lower use_flange, or change rod_tilt',
        }
    )
    checks = cfg.setdefault('checks', [])
    for expr, when, en, zh in CONSTRAINTS + STRENGTH:
        checks.append({'expr': expr, **({'enabled': when} if when else {}), 'msg': zh, 'msg_en': en})
    return cfg


def main(argv=None):
    import sys

    src, dst = (argv or sys.argv[1:])[:2]
    with open(src, encoding='utf-8') as f:
        cfg = tool_rod_config(json.load(f))
    from .. import Model

    m = Model(cfg, base_dir='.')
    m.log = lambda *a: None
    m.resolve(resolve=True)  # store the solved phone pose for the default head
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(m.cfg, f, indent=2, ensure_ascii=False)
        f.write('\n')


if __name__ == '__main__':
    main()
