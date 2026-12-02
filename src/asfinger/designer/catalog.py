"""What a design can be put together from: carriers, mount adapters, cameras, tool heads and the free parameters.

The carriers and adapters are the ones of the web editor (site/src/data/catalog.ts and flanges.ts). The numbers are
copied from there; tests/test_designer.py compares the two files, so a change on one side fails the tests until the
other side follows. Text here is English: it goes into the prompt of the language model.
"""

from .heads import CONSTRAINTS, HEAD_PARAMS, HEADS, STRENGTH, USE_PARAMS

# Robot flange patterns: the parameters of the pusher base when it is bolted straight onto the flange.
FLANGES = {
    'iso50': {
        'base_R': 31.5,
        'hole_pcd': 50,
        'hole_d': 6.6,
        'hole_rot': 45,
        'hole_ang2': 90,
        'cbore_d': 11,
        'cbore_depth': 6.5,
        'relief_h': 0,
        'screw_head_d': 10,
        'screw_head_h': 6,
    },
    'rebot': {
        'base_R': 28.4,
        'hole_pcd': 27,
        'hole_d': 3.4,
        'hole_rot': 30,
        'hole_ang2': 120,
        'cbore_d': 6.5,
        'cbore_depth': 7,
        'relief_h': 2,
        'screw_head_d': 5.5,
        'screw_head_h': 3,
    },
}

# flange: entry of FLANGES; mount_rot: default angle of the pusher about the flange axis; direct: defaults that differ
# when the base is bolted on without an adapter; payload_kg: what the arm carries at the flange (None = not an arm);
# wrist_R: radius in mm of a cylinder around the last link behind the flange (0 = no arm). The rules keep that
# cylinder above the table in the working pose. These radii are estimates, not taken from drawings.
CARRIERS = {
    'rebot_rs': {
        'name': 'reBot Arm RS',
        'about': 'Seeed, 6 axes, small flange with 4 x M3',
        'flange': 'rebot',
        'mount_rot': 180,
        'adapter': 'gripper_ab',
        'direct': {'mount_rot': 90},
        'payload_kg': 1.5,
        'wrist_R': 35,
    },
    'franka_fr3': {
        'name': 'Franka FR3',
        'about': '7 axes, ISO 9409-1-50 flange with 4 x M6',
        'flange': 'iso50',
        'mount_rot': 180,
        'adapter': 'none',
        'payload_kg': 3.0,
        'wrist_R': 45,
    },
    'ur5e': {
        'name': 'UR5e',
        'about': 'Universal Robots, 6 axes, ISO 9409-1-50 flange with 4 x M6',
        'flange': 'iso50',
        'mount_rot': 90,
        'adapter': 'none',
        'payload_kg': 5.0,
        'wrist_R': 38,
    },
    'unitree_g1': {
        'name': 'Unitree G1',
        'about': 'humanoid, the tool sits in the right wrist',
        'flange': 'rebot',
        'mount_rot': 180,
        'adapter': 'g1_wrist',
        'payload_kg': 2.0,
        'wrist_R': 32,
    },
    'hand': {
        'name': 'Human hand',
        'about': 'a handheld grip with the reBot interface, for demonstrations and data collection',
        'flange': 'rebot',
        'mount_rot': 180,
        'adapter': 'gripper_ab',
        'direct': {'mount_rot': 90},
        'payload_kg': None,
        'wrist_R': 0,
    },
}

# option: value of the config option `adapter`; False = the base sits on the carrier's flange and takes its pattern.
ADAPTERS = {
    'none': {
        'name': 'None',
        'about': 'the base is bolted straight onto the robot flange',
        'fits': ['hand', 'rebot_rs', 'franka_fr3', 'ur5e'],
        'option': False,
        'sets': {'adapter_h': 0, 'mount_screws': 2},
    },
    'universal': {
        'name': 'Universal flange',
        'about': 'no adapter; one base with both the reBot and the ISO 9409-1-50 holes',
        'fits': ['hand', 'rebot_rs', 'franka_fr3', 'ur5e'],
        'option': False,
        'flange': 'rebot',
        'sets': {'base_R': 33, 'adapter_h': 0, 'mount_screws': 2, 'relief_p_rot': 0, 'ring': 1},
        'turns_with_mount': {'at': 90, 'keys': ['hole_rot', 'relief_p_rot']},
    },
    'gripper_ab': {
        'name': 'Connector A + B',
        'about': 'the two official parts of the reBot gripper connector; the base is screwed onto part B',
        'fits': ['rebot_rs', 'hand'],
        'option': True,
        'sets': {
            'mount_screws': 2,
            'base_R': 28.4,
            'hole_pcd': 38.01,
            'hole_rot': 45,
            'hole_ang2': 90,
            'hole_d': 3.2,
            'cbore_d': 7.5,
            'cbore_depth': 3.5,
            'relief_h': 0,
            'screw_head_d': 5.5,
            'screw_head_h': 3,
        },
    },
    'gripper_fused': {
        'name': 'Fused connector',
        'about': 'reBot connector part A, with the shape of part B printed in one piece with the tool',
        'fits': ['rebot_rs', 'hand'],
        'option': True,
        'sets': {
            'mount_screws': 0,
            'base_R': 28.4,
            'hole_pcd': 38,
            'hole_rot': 45,
            'hole_ang2': 90,
            'hole_d': 2.6,
            'cbore_d': 6.5,
            'cbore_depth': 3.5,
            'relief_h': 0,
            'screw_head_d': 5.5,
            'screw_head_h': 3,
        },
    },
    'g1_wrist': {
        'name': 'G1 wrist adapter',
        'about': 'a plug that the Unitree G1 wrist clamps, with the reBot holes on the tool side',
        'fits': ['unitree_g1'],
        'option': False,
        'options': {'g1_adapter': True},
        'flange': 'rebot',
        'sets': {'adapter_h': 16, 'mount_screws': 2, 'hole_rot': 60, 'hole_ang2': 60, 'relief_h': 0},
    },
}

CAMERAS = {
    'iphone17pro': {
        'name': 'iPhone 17 Pro',
        'about': 'a phone in a MagSafe holder on the tool; its main camera looks at the TCP',
        'options': {},
    },
    'none': {
        'name': 'None',
        'about': 'the tool alone: no phone, holder, beam or spine',
        'options': {'phone': False, 'telephoto': False, 'lidar': False},
    },
}

# The tool heads a design can pick, with the head parameters each one reads and a line for the prompt.
TOOLS = {
    'ball': {
        'head': HEADS.index('ball'),
        'about': 'the plain rod with a hemispherical end, for pushing and poking',
        'params': [],
        'defaults': {'use_flange': 0, 'load_N': 5},
    },
    'spoon': {
        'head': HEADS.index('spoon'),
        'about': 'a round bowl (a spherical cap) at the rod end, for scooping, stirring and serving; a ladle is a deep one',
        'params': ['spoon_w', 'spoon_depth', 'spoon_t', 'spoon_neck'],
        'defaults': {'use_flange': 75, 'use_attack': 0, 'load_N': 2},
    },
    'fork': {
        'head': HEADS.index('fork'),
        'about': 'a flat plate with 2 to 5 straight tines, for piercing and raking',
        'params': ['fork_n', 'fork_w', 'fork_L', 'fork_tine_w', 'fork_t', 'fork_root'],
        'defaults': {'use_flange': 75, 'use_attack': 20, 'load_N': 5},
    },
    'spatula': {
        'head': HEADS.index('spatula'),
        'about': 'a flat blade with a bevelled front edge, for turning, scraping and lifting; with spat_wall > 0 it gets a back wall and side walls and becomes a scoop, shovel or dustpan',
        'params': ['spat_w', 'spat_L', 'spat_t', 'spat_edge', 'spat_wall', 'spat_slots'],
        'defaults': {'use_flange': 75, 'use_attack': 15, 'load_N': 5},
    },
    'hook': {
        'head': HEADS.index('hook'),
        'about': 'a round bar bent into an arc with a ball end, for hanging, pulling and opening',
        'params': ['hook_R', 'hook_d', 'hook_sweep', 'hook_stem', 'hook_tip'],
        # hangs under a flange that looks down, side-on to the camera: it sees into the bend
        'defaults': {'use_flange': 0, 'head_roll': 90, 'head_pitch': 0, 'load_N': 10},
    },
    'custom': {
        'head': HEADS.index('custom'),
        'about': 'a head put together from up to 40 boxes, cylinders and spheres that you place yourself (see "custom"), for a simple rigid tool that is none of the above',
        'params': [],
        'defaults': {'use_flange': 75, 'use_attack': 0, 'load_N': 5},
    },
}

# Free parameters of every design: default (None = the value of the config), lowest, highest, unit, meaning.
COMMON_PARAMS = {
    'rod_L': (None, 80, 260, 'mm', 'Length of the rod, from the base to the rod end where the head starts.'),
    'rod_tilt': (None, 0, 60, 'deg', 'Angle between the rod and the flange axis.'),
    'rod_D': (None, 8, 25, 'mm', 'Diameter of the rod.'),
    'mount_rot': (
        None,
        -180,
        180,
        'deg',
        'Turn of the whole tool about the flange axis. Leave it out to get the default of the carrier.',
    ),
    'distance': (None, 130, 320, 'mm', 'Distance from the camera lens to the TCP (only with a camera).'),
    **{k: (None, *v[1:5]) for k, v in USE_PARAMS.items()},
    'head_roll': HEAD_PARAMS['head_roll'][:5],
    'head_pitch': HEAD_PARAMS['head_pitch'][:5],
    'neck_R': HEAD_PARAMS['neck_R'][:5],
}

# The printer the print must fit on, and how much of the payload the tool may use.
PRINT_VOLUME_MM = (256, 256, 256)
PAYLOAD_SHARE = 0.6


def param_table(tool=None):
    """name -> (default, lowest, highest, unit, meaning) of the parameters a design with this tool may set."""
    out = dict(COMMON_PARAMS)
    for t, spec in TOOLS.items():
        if tool in (None, t):
            for k in spec['params']:
                out[k] = HEAD_PARAMS[k][:5]
    return out


__all__ = [
    'ADAPTERS',
    'CAMERAS',
    'CARRIERS',
    'COMMON_PARAMS',
    'CONSTRAINTS',
    'FLANGES',
    'STRENGTH',
    'TOOLS',
    'param_table',
]
