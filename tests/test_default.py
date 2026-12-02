"""Checks of the default config and of the config without the flange adapter. Run: uv run pytest"""

import math
import os
import tempfile

from asfinger import Model
from asfinger import geom as G

# The folder that holds configs/ and assets/: asset paths in a config are relative to it.
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'hardware')
CFG = os.path.join(ROOT, 'configs', 'iphone17pro_default.json')
DIRECT = os.path.join(ROOT, 'configs', 'rebot_rs_flange.json')  # same pusher without the flange adapter


def in_mount(w):
    """Frames relative to F_mount (the pusher's own base face), whatever sits between it and the robot flange."""
    Ti = w['F_mount'].inv()
    return {k: Ti * T for k, T in w.items()}


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_frames_match_fusion():
    w, _, info = Model.load(CFG).frames()
    w = in_mount(w)
    # The Fusion model (iphone17supporter+tool sketches) has T_tip at (96.33, 0, 163.18) in the mount face, with the rod
    # root at x = 7.89 on the tool face. The config puts the rod axis through the F_mount origin instead
    # (rod_x = base_t*tan(rod_tilt) = 5.77), so the tip is 2.12 mm nearer to the flange axis than in that model.
    assert close(w['T_tip'].p, [96.33 - 2.116, 0, 163.18], 0.1), w['T_tip'].p
    assert close(G.col(w['R_rod'].R, 2), [0.5, 0, 0.866], 1e-3)
    # optical axis coplanar with the rod and the flange axis, and 55.14 deg from the flange axis: solved from
    # spine_L (54.778 mm, rounded from the spine of the printed design), so to 1e-3 deg
    a = G.mul(G.col(w['C_main'].R, 2), -1)
    assert abs(a[1]) < 1e-9 and abs(w['C_main'].p[1]) < 1e-9
    assert abs(math.degrees(math.acos(a[2])) - 55.14) < 1e-3
    # The holder sits on the phone's MagSafe centre: lateral offset = -(lens_y - magsafe_y), so the main camera stays
    # on the centre line. The printed connector (measured in Fusion at -42.0) predates the iMuninn phone data of
    # 2026-11-27 (camera glass 4.43 mm, MagSafe 2.735 mm below the display centre); its residual is only reported.
    P = Model.load(CFG).params()
    s = w['S_mount'].p
    assert abs(s[1] + (P['lens_y'] - P['magsafe_y'])) < 1e-6, s
    print(
        'S_mount offset vs the printed connector (mm):',
        [round(x - y, 2) for x, y in zip(s, [-27.27, -42.0, 56.98])],
    )
    assert not info['P_phone']['stale']


def test_param_edit_keeps_camera_on_tcp():
    m = Model.load(CFG).set(rod_L=140, rod_tilt=15, v_n=-0.4)
    w, _, _ = m.frames(resolve=True)
    C, T = w['C_main'], w['T_tcp']
    pc = C.inv().pt(T.p)
    tanY = math.tan(math.radians(56.82) / 2)
    assert abs(pc[0]) < 1e-9
    assert abs(pc[1] / -pc[2] / tanY - (-0.4)) < 2e-3
    assert abs(G.norm(pc) - 163.3) < 1e-6


def test_flange_chain():
    """F_robot (robot flange) -> adapter -> F_mount (pusher base face): height adapter_h, turned by mount_rot."""
    m = Model.load(CFG)
    w, _, _ = m.frames()
    P = m.params()
    assert close(w['F_mount'].p, [0, 0, 9.0], 1e-9) and P['adapter_h'] == 9.0
    assert close(G.col(w['F_mount'].R, 0), [-1, 0, 0], 1e-9)  # mount_rot = 180
    # TCP in the robot flange frame (link6 of the reBot): F_mount 9 mm up, turned 180 deg about Z. The pusher printed on
    # 2026-11-08 (calibration/tool_ip17pro_print.yaml) has its rod root 2.12 mm further out, at x = -100.09.
    assert close(w['T_tcp'].p, [-97.974, 0, 178.695], 0.01), w['T_tcp'].p
    # mount_rot turns the whole pusher about the flange axis and nothing else
    w2, _, _ = Model.load(CFG).set(mount_rot=30).frames()
    a, b = in_mount(w), in_mount(w2)
    assert all(close(a[k].p, b[k].p, 1e-9) for k in a if k not in ('F_robot', 'F_adapter'))
    r = math.hypot(*w['T_tcp'].p[:2])
    assert close(w2['T_tcp'].p, [r * math.cos(math.radians(30)), r * math.sin(math.radians(30)), w['T_tcp'].p[2]], 1e-9)


def test_adapter_modes():
    """mount_screws: 0 = part B printed with the pusher, 1 = separate part B screwed from below; option off = direct."""
    from asfinger import mesh as MS

    vol = lambda R, n: MS.build(next(p for p in R['parts'] if p['name'] == n)['tree'], ROOT).volume()
    m = Model.load(CFG)
    R = m.resolve()
    assert [p['name'] for p in R['parts']] == ['tool_body', 'holder', 'phone', 'adapter_a']
    m1 = Model.load(CFG).set(mount_screws=1)
    R1 = m1.resolve()
    assert [p['name'] for p in R1['parts']] == ['tool_body', 'holder', 'phone', 'adapter_a', 'adapter_b']
    cup = vol(R, 'tool_body') - vol(R1, 'tool_body')
    assert 15000 < cup < 18000, cup  # the cup of part B, mm^3
    assert abs(vol(R1, 'adapter_b') - cup) < 1500  # the same solid minus 4 screw holes
    assert m.interference(R) == [] and m1.interference(R1) == []
    # the four holes of the base stay on part B's pattern (PCD 38 at 45 deg in F_robot) for any mount_rot
    for rot in (180, 30):
        mm = Model.load(CFG).set(mount_screws=1, mount_rot=rot)
        RR = mm.resolve()
        body = next(p for p in RR['parts'] if p['name'] == 'tool_body')['tree']

        def find(n, name):
            if n.get('name') == name:
                return n
            for c in n.get('children', []):
                f = find(c, name)
                if f:
                    return f

        for k in range(4):
            a = math.radians(45 + 90 * k)
            assert close(find(body, f'hole{k + 1}')['T'].p[:2], [19 * math.cos(a), 19 * math.sin(a)], 1e-9)
    d = Model.load(DIRECT)
    Rd = d.resolve()
    assert [p['name'] for p in Rd['parts']] == ['tool_body', 'holder', 'phone']
    assert 'F_adapter' not in Rd['world'] and close(Rd['world']['F_mount'].p, [0, 0, 0], 1e-12)
    assert d.interference(Rd) == [], d.interference(Rd)  # all four rotor screws reachable
    # since the phone data of 2026-11-27 the support sits 2.7 mm further out and all four take a straight driver
    assert d.interference(Rd, level='warn') == []
    bad = Model.load(DIRECT).set(mount_rot=180, beam_x=0)  # the default layout straight on the rotor
    ids = [x.split('(')[-1].split(':')[0] for x in bad.interference(bad.resolve(resolve=True))]
    assert 'screw_access' in ids, ids
    # Without a phone the holder is gone. The screw rules list it beside the pusher body: they still test the body.
    bare = Model.load(DIRECT).set(mount_rot=180, beam_x=0).set_options(phone=False, telephoto=False, lidar=False)
    ids = [x.split('(')[-1].split(':')[0] for x in bare.interference(bare.resolve(resolve=True))]
    assert 'screw_access' in ids, ids


CONFIGS = [
    os.path.join(ROOT, 'configs', f)
    for f in ('iphone17pro_default.json', 'rebot_rs_flange.json', 'square_rod.json', 'pad_finger.json')
]


def test_rod_axis_passes_through_the_mount_face_centre():
    """At every tilt the rod axis passes through the origin of F_mount, the centre of the base mounting face."""
    for cfg in CONFIGS:
        for tilt in (10, 20, 30, 45):
            m = Model.load(cfg).set(rod_tilt=tilt)
            w = in_mount(m.frames(resolve=True)[0])
            p, z = w['R_rod'].p, G.col(w['R_rod'].R, 2)
            k = -p[2] / z[2]  # where the axis meets the plane z = 0 of F_mount
            assert close([p[0] + k * z[0], p[1] + k * z[1]], [0, 0], 1e-9), (cfg, tilt)
            assert abs(math.degrees(math.acos(z[2])) - tilt) < 1e-9


def test_rod_length_moves_the_tcp_and_the_phone():
    """A longer rod moves T_tcp along the rod; the phone is solved again and keeps looking at it."""
    for cfg in CONFIGS:
        a = Model.load(cfg)
        wa, _, _ = a.frames(resolve=True)
        b = Model.load(cfg).set(rod_L=a.params()['rod_L'] + 20)
        wb, _, info = b.frames(resolve=True)
        d = G.sub(wb['T_tcp'].p, wa['T_tcp'].p)
        assert close(d, G.mul(G.col(wa['R_rod'].R, 2), 20), 1e-9), (cfg, d)
        assert G.norm(G.sub(wb['C_main'].p, wa['C_main'].p)) > 10, cfg
        assert not info['P_phone']['stale']


def test_spine_length_fixed_and_beam_height_solved():
    """The spine keeps its length; the phone angle and the beam height are solved so that the spine ends on the beam."""
    cases = [(None, None), (200, 30), (180, 40), (190, 20), (176.9, 25)]
    for cfg in CONFIGS:
        for L, tilt in cases:
            m = Model.load(cfg)
            if L:
                m.set(rod_L=L, rod_tilt=tilt)
            R = m.resolve(resolve=True)
            P, w, info = R['P'], R['world'], R['info']['P_phone']
            assert info['plane_ok'], (cfg, L, tilt)
            foot = w['F_tool'].inv() * w['J_foot']
            assert abs(foot.p[0] - P['beam_x']) < 1e-6, (cfg, L, tilt)
            assert foot.p[2] >= P['plate_t'], (cfg, L, tilt)
            in_s = w['S_mount'].inv().pt(w['J_foot'].p)
            assert close(in_s, [-P['spine_L'], 0, -P['plate_t'] / 2], 1e-6), (cfg, L, tilt)
            pc = w['C_main'].inv().pt(w['T_tcp'].p)
            assert abs(pc[0]) < 1e-6 and abs(G.norm(pc) - P['distance']) < 1e-6
            assert m.check(R) == [], (cfg, L, tilt, m.check(R))


def test_no_solution_names_the_ranges():
    m = Model.load(CFG).set(rod_L=260, rod_tilt=45)
    R = m.resolve(resolve=True)
    assert R['info']['P_phone']['plane_ok'] is False
    msgs = m.check(R, 'en')
    assert len(msgs) == 1 and 'rod_L' in msgs[0] and 'rod_tilt' in msgs[0], msgs
    # with the defaults, the rod length can be solved over one range around the default
    ((lo, hi),) = Model.load(CFG).intervals('rod_L', 80, 300)
    assert 150 < lo < 176.9 < hi < 300, (lo, hi)
    assert Model.load(CFG).feasible(rod_L=lo + 0.5) and not Model.load(CFG).feasible(rod_L=lo - 0.5)


def test_adapter_face_frames():
    """F_adapter / F_adapter_tool: the robot-side and tool-side face centres of the adapter; F_mount shares the second."""
    m = Model.load(CFG)
    w, _, _ = m.frames()
    h = m.params()['adapter_h']
    assert close(w['F_adapter'].p, [0, 0, 0], 1e-12) and close(w['F_adapter_tool'].p, [0, 0, h], 1e-12)
    assert close(w['F_adapter_tool'].quat(), w['F_robot'].quat(), 1e-12)  # not turned by mount_rot
    assert close(w['F_adapter_tool'].p, w['F_mount'].p, 1e-12)
    wd, _, _ = Model.load(DIRECT).frames()
    assert 'F_adapter_tool' not in wd and 'F_g1_adapter_tool' not in wd
    g1 = Model.load(CFG).set_options(adapter=False, g1_adapter=True).set(adapter_h=16)
    wg, _, _ = g1.frames()
    assert 'F_adapter_tool' not in wg
    assert close(wg['F_g1_adapter'].p, [0, 0, 0], 1e-12) and close(wg['F_g1_adapter_tool'].p, [0, 0, 16], 1e-12)
    assert close(wg['F_g1_adapter_tool'].p, wg['F_mount'].p, 1e-12)


def test_direct_config_is_the_default_plus_listed_changes():
    import json

    a, b = json.load(open(CFG, encoding='utf-8')), json.load(open(DIRECT, encoding='utf-8'))
    changed = {k for k in a['params'] if a['params'][k] != b['params'][k]}
    assert changed == {
        'mount_rot',
        'adapter_h',
        'mount_screws',
        'hole_pcd',
        'hole_rot',
        'hole_ang2',
        'hole_d',
        'cbore_depth',
        'relief_h',
    }, changed
    assert b['options']['adapter']['value'] is False
    for k in a:
        if k not in ('name', 'description', 'params', 'options', 'mjcf', 'frames'):
            assert a[k] == b[k], k
    strip = lambda F: {n: {k: v for k, v in f.items() if k != 'result'} for n, f in F.items()}
    assert strip(a['frames']) == strip(b['frames'])


def test_beam_clears_counterbores():
    # The beam centre line (in the base plane) keeps clear of the four hole positions of the base.
    m = Model.load(CFG)
    w, _, _ = m.frames()
    P = m.params()
    a = [P['beam_x'], P['beam_y_in']]
    b = [P['beam_x'], w['J_foot'].p[1]]
    for k in range(4):
        ang = math.radians(P['hole_rot'] + 90 * k)
        h = [P['hole_pcd'] / 2 * math.cos(ang), P['hole_pcd'] / 2 * math.sin(ang)]
        d = [b[0] - a[0], b[1] - a[1]]
        t = max(0, min(1, ((h[0] - a[0]) * d[0] + (h[1] - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)))
        dist = math.hypot(a[0] + t * d[0] - h[0], a[1] + t * d[1] - h[1])
        assert dist > P['beam_w'] / 2 + P['cbore_d'] / 2, (k, dist)


def test_tcp_is_hemisphere_apex_and_golden():
    m = Model.load(CFG)
    w, _, _ = m.frames()
    P = m.params()
    tip, tcp = w['T_tip'], w['T_tcp']
    assert abs(G.norm(G.sub(tcp.p, tip.p)) - P['tip_R']) < 1e-9
    assert abs(P['v_n'] - (1 - 2 * 0.618)) < 1e-12


def test_checks_catch_phone_below_flange():
    assert Model.load(CFG).check() == []
    m = Model.load(CFG).set(rod_L=150)
    assert m.check(m.resolve(resolve=True)), 'rod_L=150 at 55 deg puts the spine below the flange face'


def test_build_and_mujoco():
    out = tempfile.mkdtemp()
    R, rep = Model.load(CFG).build(out)
    assert rep['parts']['tool_body']['volume_cm3'] > 50
    ps = rep['print_sets']['ipush_print']  # rod body + phone holder must print as ONE solid
    assert ps['bodies'] == 1, ps
    try:
        import mujoco
    except ImportError:
        print('mujoco not installed, skipped')
        return
    m = mujoco.MjModel.from_xml_path(os.path.join(out, 'ipush_tool.xml'))
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    cid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_CAMERA, 'C_main')
    sid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, 'T_tcp')
    pc = d.cam_xmat[cid].reshape(3, 3).T @ (d.site_xpos[sid] - d.cam_xpos[cid])
    t = math.tan(math.radians(m.cam_fovy[cid]) / 2)
    u, v = pc[0] / -pc[2] / (t * 4 / 3), pc[1] / -pc[2] / t
    assert abs(u) < 1e-4 and abs(v - (1 - 2 * 0.618)) < 1e-4, (u, v)
    print('MuJoCo: TCP image coords', round(u, 5), round(v, 5), 'mass g', round(m.body_mass[1] * 1000, 1))


def test_phone_option_off_leaves_rod_only():
    m = Model.load(CFG).set_options(phone=False)
    R = m.resolve(resolve=True)
    names = [p['name'] for p in R['parts']]
    assert names == ['tool_body', 'adapter_a'], names
    for f in ('P_phone', 'C_main', 'S_mount', 'J_foot', 'J_bend'):
        assert f not in R['world'], f
    assert 'T_tcp' in R['world'] and m.check(R) == []
    full = Model.load(CFG).resolve()
    assert close(R['world']['T_tcp'].p, full['world']['T_tcp'].p, 1e-9)  # the rod itself does not move
    rj = m.resolved_json(R)
    assert rj['cameras'] == {} and rj['options'] == {
        'adapter': True,
        'phone': False,
        'telephoto': True,
        'lidar': True,
        'g1_adapter': False,
    }
    out = tempfile.mkdtemp()
    _, rep = m.build(out)
    assert (
        rep['print_sets']['ipush_print']['members'] == ['tool_body'] and rep['print_sets']['ipush_print']['bodies'] == 1
    )
    _, rep_full = Model.load(CFG).build(tempfile.mkdtemp(), mjcf=False, preview=False)
    assert rep['parts']['tool_body']['volume_cm3'] < rep_full['parts']['tool_body']['volume_cm3']  # no beam/spine
    assert m.cfg['frames']['P_phone'] and 'holder' in [p['name'] for p in m.cfg['parts']]  # full config kept


def test_telephoto_and_lidar_options():
    # A phone without a telephoto or LiDAR (e.g. iPhone 17) drops those frames and the telephoto MJCF camera only.
    m = Model.load(CFG).set_options(telephoto=False, lidar=False)
    R = m.resolve()
    for f in ('C_tele', 'C_tele_cv', 'S_lidar'):
        assert f not in R['world'], f
    full = Model.load(CFG).resolve()
    for f in ('P_phone', 'C_main', 'C_ultrawide', 'L_flash', 'T_tcp'):
        assert close(R['world'][f].p, full['world'][f].p, 1e-9), f
    assert set(m.resolved_json(R)['cameras']) == {'C_main', 'C_ultrawide'}


def test_editor_phones_solve_clean():
    # Every phone of the editor's camera group (site/src/data/phones.json, from iMuninn's phone data) solves with
    # no failed check and no overlap. The holder is the same, so the phone angle differs a little from phone to phone.
    import json

    phones = json.load(
        open(os.path.join(os.path.dirname(ROOT), 'site', 'src', 'data', 'phones.json'), encoding='utf-8')
    )['phones']
    assert {p['id'] for p in phones} >= {
        'iphone17pro',
        'iphone17',
        'iphone18pro',
        'iphone16pro',
        'iphone15pro',
        'iphone14pro',
    }
    for p in phones:
        m = Model.load(CFG).set_options(**p['options'])
        m.set(**p['sets'])
        R = m.resolve(resolve=True)
        assert m.check(R) == [] and m.interference(R) == [], p['id']
        assert 54 < R['info']['P_phone']['plane_angle_deg'] < 57, p['id']


def test_interference_rules():
    assert Model.load(CFG).interference() == [], 'default must be free of overlaps'

    def ids(**kw):
        m = Model.load(CFG).set(**kw)
        return [x.split('(')[-1].split(':')[0] for x in m.interference(m.resolve(resolve=True))]

    assert ids(rod_L=150) == ['phone_vs_body'], 'rod too short: the phone comes down onto the rod root'
    assert ids(back_to_mount=0) == ['phone_vs_holder']
    # With the solved phone angle the beam stays out of the line of sight. The rule is tested on the earlier form:
    # a fixed phone angle, and the spine run down the support plane until it reaches the beam.
    m = Model.load(CFG).set(v_n=0.6, beam_y_in=0)  # the beam started at the rod root before the web
    sv = m.cfg['frames']['P_phone']['solve']
    del sv['plane_angle_from']
    sv['plane_angle_deg'] = 55.14
    m.cfg['frames']['J_foot']['pos_from'] = {
        'frame': 'S_mount',
        'pos': [0, 0, '-plate_t/2'],
        'dir': [-1, 0, 0],
        'until': {'frame': 'F_tool', 'axis': 'x', 'value': 'beam_x'},
    }
    assert 'sight_to_tip' in [x.split('(')[-1].split(':')[0] for x in m.interference(m.resolve(resolve=True))]
    m = Model.load(CFG).set_options(phone=False)
    assert m.interference() == [], 'rules on switched-off parts are skipped'
    from asfinger import interference as I

    ran = {j['id'] for j in I.jobs(m.resolve(resolve=True))}
    # a side that is gone skips its rule; a list side only loses the members that are gone
    assert not ran & {'phone_vs_body', 'phone_vs_holder', 'holder_vs_rod', 'sight_to_tip'}, ran
    assert 'adapter_vs_body' in ran, ran
    m = Model.load(DIRECT).set_options(phone=False)
    ran = {j['id'] for j in I.jobs(m.resolve(resolve=True))}
    assert ran == {'screw_heads', 'screw_access', 'screw_driver'}, ran
    assert I._side(['holder', 'phone'], m.resolve(), 'x') is False


def test_joints_tell_shared_volume_from_shared_faces():
    from asfinger import mesh as MS

    def box(name, lo, hi):
        size = [b - a for a, b in zip(lo, hi)]
        return name, MS.mf.Manifold.cube(size, True).translate([(a + b) / 2 for a, b in zip(lo, hi)])

    a, b, c = box('a', (0, 0, 0), (10, 10, 10)), box('b', (0, 0, 10), (10, 10, 20)), box('c', (0, 0, 19), (10, 10, 30))
    groups, face_only = MS.joints([a, b, c])
    assert sorted(map(sorted, groups)) == [['a'], ['b', 'c']] and face_only == [['a', 'b']], (groups, face_only)
    far = box('far', (50, 0, 0), (60, 10, 10))
    assert MS.joints([a, far]) == ([['a'], ['far']], [])


def test_every_print_is_one_solid_by_volume():
    # A union of two solids that only share a face is one body or two, by rounding: the stored numbers of a config may
    # give one body and the same config after a new solve two. So every member of a print has to share volume with
    # the rest, whatever is switched on.
    cases = [(n, {}, {}) for n in ('iphone17pro_default', 'rebot_rs_flange', 'square_rod', 'pad_finger', 'tool_rod')]
    cases += [('iphone17pro_default', {'mount_screws': 0}, {}), ('iphone17pro_default', {'rod_tilt': 15}, {})]
    cases += [('iphone17pro_default', {}, {'g1_adapter': True}), ('pad_finger', {'tip_split': 1}, {})]
    cases += [('tool_rod', {'head': h}, {}) for h in range(1, 6)]
    for name, params, options in cases:
        m = Model.load(os.path.join(ROOT, 'configs', name + '.json')).set(**params).set_options(**options)
        _, rep = m.build(tempfile.mkdtemp(), resolve=True, mjcf=False, preview=False)
        for ps in rep['print_sets'].values():
            assert ps['groups'] == 1 and ps['face_only'] == [] and ps['bodies'] == 1, (name, params, options, ps)


if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'):
            f()
            print('ok', k)
