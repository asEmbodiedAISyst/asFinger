"""The flip cube: a printed 50 mm cube that opens, so that what is put inside sets its mass and centre of mass.

This script is the CAD source. It builds every variant with CadQuery and writes the STL files of `stl/`.

    pip install cadquery
    python flip_cube_cq.py                 # STL files into stl/ beside this file, and the volume table
    python flip_cube_cq.py --out DIR       # another folder
    python flip_cube_cq.py --step          # also one STEP assembly per variant

Parts
  tube     square tube, the 4 side faces, with a round boss in every inner corner for the screws
  plate    top / bottom face, 2 identical pieces, 4 x M3 screws each (either one opens the cube)
  tray2    optional filler tray, 2 x 2 big pockets, 2 trays fill the cavity -> 8 compartments (octants)
  tray3    optional filler tray, 3 x 3 round pockets for 10 mm balls, 4 layers (3 with the cap plates)
Frame: origin = cube centre, Z = tube axis (print direction of the tube), faces +X -X +Y -Y on the tube, +Z -Z = plates.
Every face has a shallow pocket for a paper marker, so the paper never touches the table.
Print: tube standing (Z up), plates and trays flat with the outer face / the pocket openings up. No supports.

Variants = plate type x how the screws hold in the tube (files flip_cube[_cap][_nut|_tap]_*):
  plate type
    (none)  M3 countersunk screws, plates 3 mm, tube 44 high, cavity 44 x 44 x 44
    cap     M3 socket head cap or pan head screws: the head is up to 3 mm high, so the plates are 5 mm with a
            counterbore and the tube is 4 mm shorter, cavity 44 x 44 x 40. tray3 is the same part (3 layers).
  tube type
    (none)  M3 heat-set inserts (OD 5) at both ends of every boss
    nut     no inserts: every boss end has a slot for a plain M3 hex nut, pushed in from the cavity
    tap     no inserts: a 2.8 mm hole, the screw goes straight into the plastic (steel screws cut the thread
            themselves; for nylon screws run a steel M3 screw or a tap through first)
  nut and tap only change the tube; plates and trays are those of flip_cube_* or flip_cube_cap_*.
"""

import argparse
import json
import math
import os

import cadquery as cq

P = dict(
    cube=50.0,  # outer edge length
    wall=3.0,  # wall of the tube
    plate=3.0,  # thickness of the plates (5 for cap head screws)
    edge_r=1.5,  # radius on all 12 outer edges (the pivot edge when the cube is tipped)
    tag_w=35.0,  # side of the square sticker pocket (30 mm ArUco + 2.5 mm white margin)
    tag_depth=0.4,  # depth of the sticker pocket (0 = no pocket, sticker flush on the face)
    tag_r=1.0,  # corner radius of the sticker pocket
    screw_inset=5.0,  # screw axis to the two neighbouring outer faces
    boss_d=9.0,  # corner boss around the insert
    m3_insert_d=4.6,  # bore through the whole boss: 4.6 for an M3 heat-set insert of OD 5 (OD minus about 0.4),
    # 3.4 = clearance with nut slots, 2.8 = screw straight into the plastic
    m3_guide_d=5.2,  # lead-in counterbore: centres the insert before heating (OD + 0.2), or starts the screw
    guide_depth=1.0,  # depth of the lead-in counterbore
    nut_af=0.0,  # 0 = no nut slots; 5.7 = slot for an M3 hex nut (across flats 5.5 + 0.2)
    nut_h=2.7,  # height of the nut slot (nut 2.4 + 0.3)
    nut_ceiling=3.0,  # material between the end of the boss and the nut slot
    m3_clear_d=3.4,  # clearance hole in the plates
    m3_csk_d=6.8,  # 90 deg countersink, M3 flat head sits about 0.2 below the face
    m3_cbore_d=6.5,  # counterbore for an M3 socket cap head (5.5) or pan head (up to 6.0)
    m3_cbore_depth=0.0,  # 0 = countersunk screws; 3.3 = cap head (3.0 high) sits 0.3 below the face
    tray_gap=0.5,  # clearance of the trays to the cavity walls (with 0.3 a printed tray could not be pulled out)
    tray_boss_gap=0.7,  # clearance of the trays to the round bosses (larger: the tray corners are the tight spot)
    tray_foot=0.3,  # extra inset of the lowest tray_foot_h of the trays (room for the first-layer 'elephant foot')
    tray_foot_h=0.6,  # height of that relief
    tray_slack=0.4,  # total height slack of a full stack of trays
    tray_floor=1.2,  # floor of the 2 x 2 tray
    tray_wall=1.6,  # walls of the 2 x 2 tray
    tray_pocket_r=2.0,  # corner radius of the 2 x 2 pockets
    cell_d=10.3,  # 3 x 3 tray: round pocket for a 10 mm ball or pin
    cell_pitch=12.0,  # 3 x 3 tray: pitch of the pockets
    cell_floor=0.8,  # 3 x 3 tray: floor; tray height = cell_d - 0.2 + cell_floor, so a 10 mm ball cannot rattle
)
CAP = dict(plate=5.0, m3_cbore_depth=3.3)
NUT = dict(m3_insert_d=3.4, m3_guide_d=3.4, nut_af=5.7)
TAP = dict(m3_insert_d=2.8, m3_guide_d=3.4)
VARIANTS = {
    '': P,
    'nut': dict(P, **NUT),
    'tap': dict(P, **TAP),
    'cap': dict(P, **CAP),
    'cap_nut': dict(P, **CAP, **NUT),
    'cap_tap': dict(P, **CAP, **TAP),
}
TUBE_ONLY = ('nut', 'tap', 'cap_nut', 'cap_tap')  # these share the plate and the trays of '' or 'cap'


def build(p=P):
    A, t = p['cube'], p['plate']
    h = A / 2
    cav = A - 2 * p['wall']  # cavity edge in X and Y
    cav_z = A - 2 * t  # cavity height = height of the tube
    sc = h - p['screw_inset']  # screw axis coordinate
    corners = [(sx * sc, sy * sc) for sx in (1, -1) for sy in (1, -1)]

    outer = cq.Workplane('XY').box(A, A, A).edges().fillet(p['edge_r'])
    if p['tag_depth'] > 0:
        d = p['tag_depth']
        pocket = (
            cq.Workplane('XY').box(p['tag_w'], p['tag_w'], 2 * d).edges('|Z').fillet(p['tag_r']).translate((0, 0, h))
        )
        for axis, ang in (
            ((1, 0, 0), 0),
            ((1, 0, 0), 90),
            ((1, 0, 0), 180),
            ((1, 0, 0), 270),
            ((0, 1, 0), 90),
            ((0, 1, 0), 270),
        ):
            outer = outer.cut(pocket.rotate((0, 0, 0), axis, ang))

    # tube
    tube = outer.intersect(cq.Workplane('XY').box(2 * A, 2 * A, cav_z))
    cavity = cq.Workplane('XY').box(cav, cav, cav_z)
    cavity = cavity.cut(cq.Workplane('XY').pushPoints(corners).circle(p['boss_d'] / 2).extrude(cav_z / 2, both=True))
    tube = tube.cut(cavity)
    tube = tube.cut(cq.Workplane('XY').pushPoints(corners).circle(p['m3_insert_d'] / 2).extrude(cav_z / 2, both=True))
    if p['guide_depth'] > 0 and p['m3_guide_d'] > p['m3_insert_d']:
        for s in (1, -1):
            tube = tube.cut(
                cq.Workplane('XY')
                .workplane(offset=s * cav_z / 2)
                .pushPoints(corners)
                .circle(p['m3_guide_d'] / 2)
                .extrude(-s * p['guide_depth'])
            )
    if p['nut_af'] > 0:
        # slot for a hex nut: flats along the diagonal, pointed end towards the outer corner, open towards the cavity
        af = p['nut_af']
        slot = (
            cq.Workplane('XY')
            .polygon(6, 2 * af / math.sqrt(3))
            .extrude(p['nut_h'])
            .union(cq.Workplane('XY').center(-5, 0).rect(10, af).extrude(p['nut_h']))
        )
        z_slot = cav_z / 2 - p['nut_ceiling'] - p['nut_h']
        for x, y in corners:
            placed = slot.rotate((0, 0, 0), (0, 0, 1), math.degrees(math.atan2(y, x))).translate((x, y, 0))
            tube = tube.cut(placed.translate((0, 0, z_slot))).cut(placed.translate((0, 0, -z_slot - p['nut_h'])))

    # plate (top); the bottom one is the same part turned over
    plate = outer.intersect(cq.Workplane('XY').box(2 * A, 2 * A, t).translate((0, 0, h - t / 2)))
    holes = plate.faces('>Z').workplane(origin=(0, 0, 0)).pushPoints(corners)
    if p['m3_cbore_depth'] > 0:
        plate = holes.cboreHole(p['m3_clear_d'], p['m3_cbore_d'], p['m3_cbore_depth'])
    else:
        plate = holes.cskHole(p['m3_clear_d'], p['m3_csk_d'], 90)

    # trays
    w_t = cav - 2 * p['tray_gap']
    r_cut = p['boss_d'] / 2 + p['tray_boss_gap']
    ft, fh = p['tray_foot'], p['tray_foot_h']

    def blank(height):
        b = cq.Workplane('XY').box(w_t, w_t, height, centered=(True, True, False))
        b = b.cut(cq.Workplane('XY').pushPoints(corners).circle(r_cut).extrude(height))
        if ft > 0 and fh > 0:  # step back the lowest layers (elephant foot relief)
            ring = (
                cq.Workplane('XY')
                .rect(w_t + 2, w_t + 2)
                .extrude(fh)
                .cut(cq.Workplane('XY').rect(w_t - 2 * ft, w_t - 2 * ft).extrude(fh))
            )
            b = b.cut(ring).cut(cq.Workplane('XY').pushPoints(corners).circle(r_cut + ft).extrude(fh))
        return b

    h2 = (cav_z - p['tray_slack']) / 2
    tray2 = blank(h2)
    lo, hi = p['tray_wall'] / 2, w_t / 2 - p['tray_wall']
    pk = (
        cq.Workplane('XY')
        .box(hi - lo, hi - lo, h2, centered=False)
        .edges('|Z')
        .fillet(p['tray_pocket_r'])
        .translate((lo, lo, p['tray_floor']))
    )
    pk = pk.cut(
        cq.Workplane('XY').center(sc, sc).circle(r_cut + p['tray_wall']).extrude(2 * h2)
    )  # keep a wall to the boss
    for ang in (0, 90, 180, 270):
        tray2 = tray2.cut(pk.rotate((0, 0, 0), (0, 0, 1), ang))

    h3 = p['cell_d'] - 0.2 + p['cell_floor']
    cells = [(i * p['cell_pitch'], j * p['cell_pitch']) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    tray3 = blank(h3).cut(
        cq.Workplane('XY').workplane(offset=p['cell_floor']).pushPoints(cells).circle(p['cell_d'] / 2).extrude(h3)
    )
    return dict(tube=tube, plate=plate, tray2=tray2, tray3=tray3)


def report(parts, p=P, rho=1.24):
    """Volumes and solid-PLA masses (g)."""
    out = {
        k: dict(volume_cm3=round(v.val().Volume() / 1000, 2), mass_g_solid_pla=round(v.val().Volume() / 1000 * rho, 1))
        for k, v in parts.items()
    }
    out['shell_g_solid_pla'] = round(out['tube']['mass_g_solid_pla'] + 2 * out['plate']['mass_g_solid_pla'], 1)
    return out


def tray3_layers(p=P):
    cav_z = p['cube'] - 2 * p['plate']
    return int((cav_z - p['tray_slack']) / (p['cell_d'] - 0.2 + p['cell_floor']) + 1e-6)


def export(out_dir, step=False):
    """Write the STL files of every variant (and the STEP assemblies) into out_dir; returns the volume table."""
    os.makedirs(out_dir, exist_ok=True)
    reports = {}
    for variant, p in VARIANTS.items():
        base = 'flip_cube_' + variant if variant else 'flip_cube'
        parts = build(p)
        for name, wp in parts.items():
            if (variant and name == 'tray3') or (variant in TUBE_ONLY and name != 'tube'):
                continue  # same part as in the default / cap variant
            cq.exporters.export(wp, os.path.join(out_dir, f'{base}_{name}.stl'), tolerance=0.01, angularTolerance=0.1)
        if step:
            A, t = p['cube'], p['plate']
            asm = cq.Assembly(name=base)
            asm.add(parts['tube'], name='tube', color=cq.Color(0.92, 0.92, 0.9))
            asm.add(parts['plate'], name='plate_top', color=cq.Color(0.85, 0.85, 0.83))
            turned = parts['plate'].rotate((0, 0, 0), (1, 0, 0), 180)
            asm.add(turned, name='plate_bottom', color=cq.Color(0.85, 0.85, 0.83))
            z0 = -(A - 2 * t) / 2 + p['tray_slack'] / 2
            h2 = (A - 2 * t - p['tray_slack']) / 2
            asm.add(parts['tray2'].translate((0, 0, z0)), name='tray2_lower', color=cq.Color(0.95, 0.6, 0.2))
            asm.add(parts['tray2'].translate((0, 0, z0 + h2)), name='tray2_upper', color=cq.Color(0.95, 0.6, 0.2))
            asm.export(os.path.join(out_dir, base + '.step'))
        reports[variant or 'default'] = dict(report(parts, p), tray3_layers=tray3_layers(p))
    return reports


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl'))
    ap.add_argument('--step', action='store_true', help='also write one STEP assembly per variant')
    args = ap.parse_args()
    print(json.dumps(export(args.out, args.step), indent=1))
