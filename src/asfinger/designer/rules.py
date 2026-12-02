"""What a built design must pass before it counts as usable, as a list of issues.

The checks and the interference rules are the ones in the config: the designer only runs them. Three rules are added
here because they need the built solids or the catalog: the print is one body, it fits the printer, and the arm can
carry the tool. Each issue is {"rule", "level": "error" | "warn" | "info", "msg"}.
"""

from .. import interference as _interf
from . import catalog as C
from .brief import issue

# warnings of the config that tell the person which key to use on the flange screws: nothing a design should change
ASSEMBLY_NOTES = ('screw_driver', 'ring_driver', 'ring_extra')


class Solids:
    """What needs the solids of a design: the overlaps of the interference rules, and the build. This one works
    with mesh.py (manifold3d); the web page has its own (designer/web.py), which asks the kernel of the browser."""

    def overlaps(self, model, R):
        """[(rule as interference.jobs gives it, overlap in mm³)] for the rules that fail."""
        return _interf.run(model, R)

    def build(self, model, R, out_dir):
        """Write the outputs into `out_dir` -> (report as Model.build gives it, {print set: [x, y, z] in mm})."""
        import os

        from .. import mesh as MS

        _, report = model.build(out_dir)
        sizes = {}
        for name in report.get('print_sets', {}):
            V, _ = MS.read_stl(os.path.join(out_dir, 'print', f'{name}.stl'))
            sizes[name] = [float(x) for x in (V.max(0) - V.min(0))]
        return report, sizes


def config_issues(model, R, solids=None):
    """The failed checks and interference rules of the config, in English. Levels: error, warn, info."""
    out = [issue('check', msg) for msg in model.check(R, lang='en')]
    for job, vol in (solids or Solids()).overlaps(model, R):
        level = 'info' if job['id'] in ASSEMBLY_NOTES else job['level']
        out.append(issue(job['id'], f'{job.get("msg_en") or job["msg"]} (overlap {vol:.0f} mm³)', level))
    return out


def build_issues(brief, report, facts):
    """Rules on the built tool. `report` is what Model.build returns, `facts` comes from `measure`."""
    out = []
    for name, ps in report.get('print_sets', {}).items():
        if ps['bodies'] != 1:
            out.append(
                issue(
                    'one_body',
                    f'The print "{name}" falls into {ps["bodies"]} bodies: a part of the head or of the holder does not touch the rest. For a custom head, every "add" shape must overlap the ball at the rod end or another shape.',
                )
            )
    size = facts.get('print_size_mm')
    if size and any(a > b + 1e-6 for a, b in zip(sorted(size), sorted(C.PRINT_VOLUME_MM))):
        bed = ' x '.join(f'{v:g}' for v in C.PRINT_VOLUME_MM)
        out.append(
            issue(
                'print_volume',
                f'The print is {size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm and does not fit a {bed} mm printer. Shorten rod_L or make the head smaller.',
            )
        )
    payload = C.CARRIERS[brief['carrier']]['payload_kg']
    mass = report.get('total', {}).get('mass_g')
    if payload and mass:
        share = mass / 1000 / payload
        if share > 1:
            out.append(
                issue(
                    'payload',
                    f'The tool weighs {mass:.0f} g with its camera: more than the {payload:g} kg that the {brief["carrier"]} carries.',
                )
            )
        elif share > C.PAYLOAD_SHARE:
            out.append(
                issue(
                    'payload',
                    f'The tool weighs {mass:.0f} g with its camera: {share:.0%} of the {payload:g} kg payload of the {brief["carrier"]}. Little is left for what the tool carries.',
                    'warn',
                )
            )
    return out


def measure(model, R, report, sizes):
    """Numbers about the built tool, for the report and for the language model: sizes, mass, where the TCP is.
    `report` and `sizes` are what Solids.build returns."""
    import math

    facts = {}
    for name in report.get('print_sets', {}):
        facts['print_size_mm'] = [round(float(x), 1) for x in sizes[name]]
        facts['print_volume_cm3'] = report['print_sets'][name]['volume_cm3']
    if 'total' in report:
        facts['mass_g'] = report['total']['mass_g']
    w = R['world']
    tcp = w['F_mount'].inv() * w['T_tcp']
    facts['tcp_from_mount_face_mm'] = [round(x, 1) for x in tcp.p]
    head = report.get('parts', {}).get('tool_head')
    if head:
        facts['head_mass_g'] = head['mass_g']
    if 'C_main' in w:
        d = [a - b for a, b in zip(w['C_main'].p, w['T_tcp'].p)]
        facts['camera_to_tcp_mm'] = round(sum(x * x for x in d) ** 0.5, 1)
    P = R['P']
    if 'W_use' in w and P.get('head', 0) > 0:
        up = [row[2] for row in w['W_use'].R]  # +Z of the working pose, in the root frame

        def height(frame):
            return round(sum((a - b) * u for a, b, u in zip(w[frame].p, w['T_tcp'].p, up)), 1)

        hx, hz = ([row[k] for row in w['H_head'].R] for k in (0, 2))

        def angle(axis, sign):
            return round(math.degrees(math.acos(max(-1.0, min(1.0, sign * sum(a * u for a, u in zip(axis, up)))))), 1)

        facts['working_pose'] = {
            'flange_axis_from_straight_down_deg': round(P['use_flange'], 1),
            'rod_below_horizontal_deg': round(P['use_rod'], 1),
            'head_forward_below_horizontal_deg': round(angle(hz, -1) - 90, 1) * -1,
            'head_open_side_from_straight_up_deg': angle(hx, 1),
            'flange_centre_above_tcp_mm': height('F_mount'),
            **({'camera_above_tcp_mm': height('C_main')} if 'C_main' in w else {}),
        }
        facts['neck'] = {'bend_deg': round(P['head_pitch'], 1), 'radius_mm': round(P['neck_R'], 1)}
    if 'rod_defl' in P:
        facts['strength'] = {
            'load_N': round(P['load_N'], 2),
            'rod_D_mm': round(P['rod_D'], 1),
            'base_to_tcp_mm': round(P['tool_reach'], 1),
            'tcp_gives_way_mm': round(P['rod_defl'], 2),
            'allowed_mm': round(P['defl_share'] * P['tool_reach'], 2),
            'rod_stress_MPa': round(P['rod_stress'], 1),
            'allowed_MPa': round(P['mat_stress'], 1),
        }
    return facts
