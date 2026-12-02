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


def config_issues(model, R):
    """The failed checks and interference rules of the config, in English. Levels: error, warn, info."""
    out = [issue('check', msg) for msg in model.check(R, lang='en')]
    for job, vol in _interf.run(model, R):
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


def measure(model, R, report, out_dir):
    """Numbers about the built tool, for the report and for the language model: sizes, mass, where the TCP is."""
    import os

    from .. import mesh as MS

    facts = {}
    for name in report.get('print_sets', {}):
        V, _ = MS.read_stl(os.path.join(out_dir, 'print', f'{name}.stl'))
        facts['print_size_mm'] = [round(float(x), 1) for x in (V.max(0) - V.min(0))]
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
    return facts
