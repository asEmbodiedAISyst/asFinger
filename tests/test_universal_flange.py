"""The universal base: the reBot hole pattern and a ring of M6 holes for an ISO 9409-1-50 flange in one pusher base.
The ring is cut in F_mount, and the editor turns the reBot pattern with the pusher, so the base is one printed part.
Run: uv run pytest"""

import math
import os

import pytest

from asfinger import Model

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'hardware', 'configs')
PUSHERS = ['iphone17pro_default.json', 'square_rod.json', 'pad_finger.json']
RING = {'a1': 45, 'a2': 135, 'a3': 225, 'a4': 315, 'b1': 0, 'b2': 90, 'b3': 180}  # deg in F_mount


def universal(cfg, mount_rot=90, **extra):
    """The config as the editor sets it for the adapter "Universal flange" (site/src/data/catalog.ts)."""
    m = Model.load(os.path.join(ROOT, cfg)).set_options(adapter=False)
    m.set(base_R=33, adapter_h=0, mount_screws=2, ring=1, mount_rot=mount_rot)
    m.set(
        hole_pcd=27, hole_d=3.4, hole_ang2=120, cbore_d=6.5, cbore_depth=7, relief_h=2, screw_head_d=5.5, screw_head_h=3
    )
    m.set(hole_rot=30 + mount_rot - 90, relief_p_rot=mount_rot - 90)  # the patterns in F_robot turn with the pusher
    return m.set(**extra)


def find(node, name):
    if node.get('name') == name:
        return node
    for c in node.get('children', []):
        f = find(c, name)
        if f:
            return f


def ids(msgs):
    return sorted(x.split('(')[-1].split(':')[0] for x in msgs)


@pytest.mark.parametrize('cfg', PUSHERS + ['rebot_rs_flange.json'])
def test_ring_is_off_by_default(cfg):
    m = Model.load(os.path.join(ROOT, cfg))
    assert m.params()['ring'] == 0
    body = next(p for p in m.resolve()['parts'] if p['name'] == 'tool_body')['tree']
    assert find(body, 'ring_hole_a1') is None and find(body, 'ring_cbore_b3') is None


@pytest.mark.parametrize('cfg', PUSHERS)
def test_universal_base_passes(cfg):
    m = universal(cfg)
    R = m.resolve(resolve=True)
    assert m.check(R) == []
    assert m.interference(R) == [], m.interference(R)
    # notes only: the spare hole under the leaning rod, and the screws a straight driver cannot reach
    assert ids(m.interference(R, level='warn')) == ['ring_driver', 'ring_extra']


@pytest.mark.parametrize('cfg', PUSHERS)
def test_ring_and_rebot_pattern_turn_with_the_pusher(cfg):
    """Seen from the pusher base (F_mount) every hole is in the same place at mount_rot 90 and 180: one printed part."""
    seen = []
    for rot in (90, 180):
        R = universal(cfg, rot).resolve(resolve=True)
        body = next(p for p in R['parts'] if p['name'] == 'tool_body')['tree']
        Ti = R['world']['F_mount'].inv()
        pos = {
            n: (Ti * find(body, n)['T']).p
            for n in [f'ring_hole_{k}' for k in RING] + [f'hole{i}' for i in (1, 2, 3, 4)]
        }
        for k, a in RING.items():
            x, y = 25 * math.cos(math.radians(a)), 25 * math.sin(math.radians(a))
            assert abs(pos[f'ring_hole_{k}'][0] - x) < 1e-9 and abs(pos[f'ring_hole_{k}'][1] - y) < 1e-9
        seen.append(pos)
    for n in seen[0]:
        assert all(abs(a - b) < 1e-9 for a, b in zip(seen[0][n], seen[1][n])), n
    # no hole at 270 deg of F_mount: that place is under the holder beam
    assert not any(abs(p[0]) < 1 and p[1] < -20 for p in seen[0].values())


def test_ring_rules_fail():
    cfg = PUSHERS[0]
    m = universal(cfg, ring_cbore_d=8)  # narrower than the screw head
    assert 'ring_heads' in ids(m.interference(m.resolve(resolve=True)))
    m = universal(cfg, beam_x=18)  # the beam over the hole at 315 deg
    assert 'ring_access' in ids(m.interference(m.resolve(resolve=True)))
    m = universal(cfg, ring=0)
    R = m.resolve(resolve=True)
    assert not [i for i in ids(m.interference(R) + m.interference(R, level='warn')) if i.startswith('ring')]
