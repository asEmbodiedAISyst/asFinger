"""Checks of the Pad pusher (pad_finger.json): the TCP on the bar end, the TPU tip and the sensor switch. Run: uv run pytest"""

import math
import os
import tempfile

from asfinger import Model

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'hardware')
PAD = os.path.join(ROOT, 'configs', 'pad_finger.json')
SENSOR_PARTS = {'pcb_cover', 'pcb', 'usb_plug'}


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def parts(m):
    return {p['name'] for p in m.resolve(resolve=True)['parts']}


def test_tcp_on_the_tip_arc_at_the_bar_end():
    """T_tcp is the point of the tip arc at tcp_ang, measured from the bar end: it follows rod_L and rod_tilt."""
    for kw in ({}, {'rod_L': 210}, {'rod_tilt': 20}, {'tcp_ang': 30}):
        m = Model.load(PAD).set(**kw)
        P = m.params()
        w, _, _ = m.frames(resolve=True)
        local = w['R_rod'].inv() * w['T_tcp']
        R_, a = P['tip_R'], math.radians(P['tcp_ang'])
        expect = [P['bar_t'] / 2 - R_ + R_ * math.cos(a), 0, P['rod_L'] - R_ + R_ * math.sin(a)]
        assert close(local.p, expect, 1e-9), (kw, local.p)


def test_one_piece_without_sensor_by_default():
    m = Model.load(PAD)
    names = parts(m)
    assert 'tip_tpu' not in names and not names & SENSOR_PARTS, names
    R = m.resolve()
    for f in ('S_pcb', 'K_cover', 'S_fpc', 'T_recess'):
        assert f not in R['world'], f
    assert m.check(R) == []


def test_tpu_tip_and_sensor_switch():
    tpu = Model.load(PAD).set(tip_split=1)
    assert 'tip_tpu' in parts(tpu) and not parts(tpu) & SENSOR_PARTS
    full = Model.load(PAD).set(tip_split=1).set_options(tactile=True)
    assert {'tip_tpu'} | SENSOR_PARTS <= parts(full)
    _, rep = full.build(tempfile.mkdtemp(), mjcf=False, preview=False)
    _, rep0 = tpu.build(tempfile.mkdtemp(), mjcf=False, preview=False)
    # the TPU tip is the same body with or without the sensor apart from the pad recess and the groove
    assert abs(rep['parts']['tip_tpu']['volume_cm3'] - rep0['parts']['tip_tpu']['volume_cm3']) < 0.5
    # the sensor cuts its groove and pocket into the bar
    assert rep['parts']['tool_body']['volume_cm3'] < rep0['parts']['tool_body']['volume_cm3']


def test_one_piece_with_the_sensor():
    """The editor's standard tip with the e-skin: the sensor without the TPU tip. The fingertip stays in the bar."""
    mono = Model.load(PAD).set_options(tactile=True)
    assert 'tip_tpu' not in parts(mono) and SENSOR_PARTS <= parts(mono)
    assert mono.check(mono.resolve()) == []
    _, rep = mono.build(tempfile.mkdtemp(), mjcf=False, preview=False)
    _, split = (
        Model.load(PAD).set(tip_split=1).set_options(tactile=True).build(tempfile.mkdtemp(), mjcf=False, preview=False)
    )
    # the same solid as the two-material finger, in one body: bar + TPU tip, with the recess, the groove and the pocket
    two = split['parts']['tool_body']['volume_cm3'] + split['parts']['tip_tpu']['volume_cm3']
    assert abs(rep['parts']['tool_body']['volume_cm3'] - two) < 0.01
    s = rep['print_sets']['ipush_print']
    assert s['bodies'] == 1 and s['groups'] == 1 and s['face_only'] == [], s
    assert rep['interference'] == []


def test_screw_rules_without_the_sensor():
    # Without the sensor there is no PCB cover. The rules that list it beside the bar still run on the bar.
    from asfinger import interference as I

    for m in (Model.load(PAD).set(mount_screws=2), Model.load(PAD).set(mount_screws=2, tip_split=1)):
        assert 'pcb_cover' not in parts(m)
        ran = {j['id'] for j in I.jobs(m.resolve(resolve=True))}
        assert ran >= {'phone_vs_body', 'screw_heads', 'screw_access', 'screw_driver'}, ran
