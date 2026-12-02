"""From a request in words (and pictures) to a built tool: ask the model for a brief, build it, tell the model what
the rules found, and repeat until the design passes or the rounds are used up.

    from asfinger.designer import design, from_env
    result = design('a soup spoon for the UR5e', from_env(), 'out/spoon')
    result['status']      # 'ok' | 'unsupported' | 'failed' | 'pending'

What a run leaves in `out_dir`:
    design.json               status, the brief, what is still warned about, numbers of the built tool
    brief.json                the accepted brief
    configs/<name>.json       the design as an ordinary config (assets/ beside it): edit it, rebuild it, send it to Fusion
    print/, meshes/, ipush_tool.xml, preview.html, report.json, resolved.json     the usual outputs of a build
    views/*.png               pictures, with views=True
    designer/state.json       the whole conversation; a run that waits for a reply (Manual) continues from it
"""

import copy
import json
import os
import shutil

from . import brief as B
from . import catalog as C
from . import prompt as PR
from . import rules as RU
from .llm import Pending

BUILD_FILES = ('print', 'meshes', 'ipush_tool.xml', 'preview.html', 'report.json', 'resolved.json')


def find_base(path=None):
    """The tool-rod config that every design starts from: `path`, $ASFINGER_TOOL_CONFIG, ./hardware/configs/, the one
    of this repository, or the copy that an installed package carries."""
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.join(here, '..', '..', '..', 'hardware', 'configs', 'tool_rod.json')
    packaged = os.path.join(here, 'data', 'configs', 'tool_rod.json')
    local = os.path.join('hardware', 'configs', 'tool_rod.json')
    for p in (path, os.environ.get('ASFINGER_TOOL_CONFIG'), local, repo, packaged):
        if p and os.path.isfile(p):
            return os.path.abspath(p)
    raise FileNotFoundError(
        'tool_rod.json not found: pass its path, set ASFINGER_TOOL_CONFIG, or run in the repository.'
    )


def parse_reply(text):
    """The JSON object in a reply of the model -> (object, None) or (None, issue). Text around the object and a
    Markdown fence are tolerated."""
    start = text.find('{')
    if start < 0:
        return None, B.issue('reply', 'The reply holds no JSON object. Reply with one JSON object and nothing else.')
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as e:
        return None, B.issue(
            'reply',
            f'The reply is not valid JSON ({e.msg} at character {e.pos}). Reply with one JSON object and nothing else.',
        )
    return obj, None


def new_state(request, images=(), base=None, max_rounds=4, review='warn'):
    base = find_base(base)
    with open(base, encoding='utf-8') as f:
        system = PR.system_prompt(json.load(f)['params'])
    msg = {'role': 'user', 'content': PR.user_message(request)}
    if images:
        msg['images'] = [os.path.abspath(p) for p in images]
    return {
        'request': request,
        'base': base,
        'max_rounds': max_rounds,
        'review': review,
        'messages': [{'role': 'system', 'content': system}, msg],
        'rounds': [],
        'good': None,  # index of the last round whose build has no error
        'reviewed': False,
        'status': 'running',
    }


def _load_base(state):
    with open(state['base'], encoding='utf-8') as f:
        return json.load(f), os.path.dirname(os.path.dirname(state['base']))


SCREW_RULES = ('screw_heads', 'screw_access', 'ring_heads', 'ring_access')
ROD_D = PR.ROD_D
ROD_CHECKS = ('rod_defl <= defl_share*tool_reach', 'rod_stress <= mat_stress')


def _rod_ok(params, **changed):
    """True when the rod carries load_N: the two strength checks of the rod, with `changed` written into `params`."""
    from ..expr import evaluate

    p = {**params, **changed}
    return all(evaluate(c, p) for c in ROD_CHECKS)


def _errors(issues, rules=None):
    return [i for i in issues if i['level'] == 'error' and (rules is None or i['rule'] in rules)]


def fit(brief, base_cfg, base_dir, solids=None):
    """Build the model of a brief, and choose the numbers that a request rarely names and that the rules decide:
    the rod diameter (the thinnest of ROD_D that carries load_N; only when the brief leaves it out), the camera
    distance (so that the phone holder can be solved) and the turn about the flange axis (so that the flange screws
    can be reached). A distance or a turn of the brief is kept when it can be built; when it cannot and another value
    can, the program takes that value and says so in a warning. -> (model, R, issues, fitted)"""
    given, fitted, notes = brief.get('params', {}), {}, []

    def make():
        b = {**brief, 'params': {**given, **fitted}}
        m = B.to_model(b, base_cfg, base_dir)
        m.cfg['designer'] = {'brief': m.cfg['designer']['brief'] | {'params': dict(given)}, 'fitted': dict(fitted)}
        return m

    def changed(name, value):
        if name in given:
            notes.append(
                B.issue(
                    'program_changed',
                    f'"{name}" = {given[name]:g} cannot be built with the rest of this design; the program used {value:g}. Leave "{name}" out, or say in "summary" that the request could not be met in this point.',
                    'warn',
                )
            )
        fitted[name] = value

    model = make()
    if 'rod_D' not in given:
        d = next((d for d in ROD_D if _rod_ok(model.cfg['params'], rod_D=d)), None)
        if d is not None:
            fitted['rod_D'] = d
            model = make()
    if brief['camera'] != 'none' and not model.feasible():
        lo, hi = C.COMMON_PARAMS['distance'][1:3]
        d0, best = float(model.cfg['params']['distance']), None
        for a, b in model.intervals('distance', lo, hi):
            margin = min(5.0, (b - a) / 2)
            d = min(max(d0, a + margin), b - margin)
            if best is None or abs(d - d0) < abs(best - d0):
                best = d
        if best is not None:
            changed('distance', round(best, 1))
            model = make()
    R = model.resolve(resolve=True)
    issues = RU.config_issues(model, R, solids)
    if _errors(issues, SCREW_RULES):
        rot0 = float(model.cfg['params']['mount_rot'])
        before = dict(fitted), list(notes)
        for turn in (90, -90, 180, 45, -45, 135, -135):
            fitted, notes = dict(before[0]), list(before[1])
            changed('mount_rot', ((rot0 + turn + 180) % 360) - 180)
            m2 = make()
            R2 = m2.resolve(resolve=True)
            i2 = RU.config_issues(m2, R2, solids)
            if not _errors(i2, SCREW_RULES):
                return m2, R2, i2 + notes, fitted
        fitted, notes = before
        model = make()
        P = R['P']
        wider = [a for a, s in C.ADAPTERS.items() if brief['carrier'] in s['fits'] and a != B.adapter_of(brief)]
        hint = (
            f' The program tried eight turns about the flange axis and none frees the screws: the rod is {P["rod_D"]:g} mm thick'
            f'{" (chosen for load_N = {:g})".format(P["load_N"]) if "rod_D" in fitted else ""} and leans {P["rod_tilt"]:g} deg over the screw circle of this flange.'
            f' Lower rod_tilt, or make the rod thinner (a lower load_N or a shorter rod_L), or take another adapter ({", ".join(wider)}).'
        )
        for i in issues:
            if i['level'] == 'error' and i['rule'] in SCREW_RULES:
                i['msg'] += hint
    return model, R, issues + notes, fitted


def evaluate(brief, base_cfg, base_dir, build_dir, solids=None):
    """Validate a brief and build it into `build_dir` -> (issues, facts, model). The model is None when the brief
    did not get as far as a build. `solids` does the work on the solids (default: rules.Solids)."""
    solids = solids or RU.Solids()
    issues = B.validate(brief)
    if issues or brief.get('match') == 'unsupported':
        return issues, {}, None
    try:
        model, R, issues, fitted = fit(brief, base_cfg, base_dir, solids)
        if _errors(issues):
            return issues, {}, None
        shutil.rmtree(build_dir, ignore_errors=True)
        report, sizes = solids.build(model, R, build_dir)
        facts = RU.measure(model, R, report, sizes)
        if fitted:
            facts['chosen_by_the_program'] = fitted
        issues += RU.build_issues(brief, report, facts)
    except Exception as e:  # whatever a wrong number does to the solver or the kernel goes back to the model
        return [B.issue('build', f'The design could not be built: {type(e).__name__}: {e}')], {}, None
    return issues, facts, model


def _install(build_dir, out_dir, model, base_dir):
    """Make the build in `build_dir` the result in `out_dir`, with its config and the meshes that config reads."""
    for name in BUILD_FILES:
        src, dst = os.path.join(build_dir, name), os.path.join(out_dir, name)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        elif os.path.exists(dst):
            os.remove(dst)
        if os.path.exists(src):
            shutil.move(src, dst)
    cfg_dir = os.path.join(out_dir, 'configs')
    shutil.rmtree(cfg_dir, ignore_errors=True)
    os.makedirs(cfg_dir)
    path = os.path.join(cfg_dir, f'{model.cfg["name"]}.json')
    model.save(path)

    def files(node):
        if isinstance(node, dict):
            if isinstance(node.get('file'), str):
                yield node['file']
            for v in node.values():
                yield from files(v)
        elif isinstance(node, list):
            for v in node:
                yield from files(v)

    for rel in sorted(set(files(model.cfg))):
        src = os.path.join(base_dir, rel)
        if not os.path.isabs(rel) and os.path.isfile(src):
            dst = os.path.join(out_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
    return path


def _save(state, out_dir):
    path = os.path.join(out_dir, 'designer', 'state.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=1, ensure_ascii=False)


def load_state(out_dir):
    with open(os.path.join(out_dir, 'designer', 'state.json'), encoding='utf-8') as f:
        return json.load(f)


def step(state, backend, out_dir, views=False, solids=None):
    """Run the conversation in `state` until it ends or the model has to be waited for. Returns the result."""
    base_cfg, base_dir = _load_base(state)
    build_dir = os.path.join(out_dir, 'designer', 'build')
    messages, rounds = state['messages'], state['rounds']
    while state['status'] in ('running', 'pending'):
        if messages[-1]['role'] != 'assistant':
            try:
                text = backend.complete(messages)
            except Pending as p:
                state['status'] = 'pending'
                _save(state, out_dir)
                return _result(state, out_dir, pending=p.path)
            messages.append({'role': 'assistant', 'content': text})
        state['status'] = 'running'
        brief, err = parse_reply(messages[-1]['content'])
        last = len(rounds) + 1 >= state['max_rounds']
        good = rounds[state['good']] if state['good'] is not None else None
        if err:
            rnd = {'brief': None, 'issues': [err], 'facts': {}}
        elif good and brief == good['brief']:
            rounds.append({'brief': brief, 'issues': good['issues'], 'facts': good['facts'], 'accepted': True})
            state['status'] = 'ok'
            break
        else:
            issues, facts, model = evaluate(brief, base_cfg, base_dir, build_dir, solids)
            rnd = {'brief': brief, 'issues': issues, 'facts': facts}
        rounds.append(rnd)
        errors = _errors(rnd['issues'])
        if not errors and rnd['brief'] and rnd['brief'].get('match') == 'unsupported':
            state['status'] = 'unsupported'
            break
        if not errors:
            state['good'] = len(rounds) - 1
            rnd['config'] = os.path.relpath(_install(build_dir, out_dir, model, base_dir), out_dir)
            ask = state['review'] == 'always' or (
                state['review'] == 'warn' and any(i['level'] == 'warn' for i in rnd['issues'])
            )
            if not ask or state['reviewed'] or last:
                state['status'] = 'ok'
                break
            state['reviewed'] = True
        elif last:
            state['status'] = 'ok' if state['good'] is not None else 'failed'
            break
        messages.append(
            {
                'role': 'user',
                'content': PR.feedback(rnd['issues'], rnd['facts'], final=len(rounds) + 1 >= state['max_rounds']),
            }
        )
    _save(state, out_dir)
    result = _result(state, out_dir)
    usage = getattr(backend, 'usage', None)
    if usage:
        result['usage'] = dict(usage, model=getattr(backend, 'model', None))
    if state['status'] == 'ok':
        with open(os.path.join(out_dir, 'brief.json'), 'w', encoding='utf-8') as f:
            fitted = (result.get('facts') or {}).get('chosen_by_the_program') or {}
            json.dump(
                {**result['brief'], 'params': {**result['brief'].get('params', {}), **fitted}},
                f,
                indent=1,
                ensure_ascii=False,
            )
        if views:
            from .render import render_views

            shots = render_views(os.path.join(out_dir, 'ipush_tool.xml'), os.path.join(out_dir, 'views'))
            result['views'] = {k: os.path.relpath(v, out_dir) for k, v in shots.items()}
    with open(os.path.join(out_dir, 'design.json'), 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1, ensure_ascii=False)
    return result


def _result(state, out_dir, pending=None):
    rounds = state['rounds']
    out = {
        'status': state['status'],
        'request': state['request'],
        'rounds': len(rounds),
        'out_dir': os.path.abspath(out_dir),
    }
    if pending:
        out['prompt'] = pending
        return out
    good = rounds[state['good']] if state['good'] is not None else None
    final = good or (rounds[-1] if rounds else None)
    if final and final['brief']:
        b = final['brief']
        out['brief'] = b
        for k in ('match', 'summary', 'assumptions'):
            if k in b:
                out[k] = b[k]
    if good:
        out['issues'], out['facts'], out['config'] = good['issues'], good['facts'], good['config']
        if state['good'] != len(rounds) - 1 and not rounds[-1].get('accepted'):
            out['note'] = 'A later correction by the model did not pass; this is the last design that did.'
            out['rejected'] = rounds[-1]['issues']
    elif final:
        out['issues'] = final['issues']
    out['history'] = [[f'{i["level"]}: [{i["rule"]}] {i["msg"]}' for i in r['issues']] for r in rounds]
    return out


def design(request, backend, out_dir, images=(), base=None, max_rounds=4, review='warn', views=False, solids=None):
    """Design a tool for `request` with the model `backend` and build it into `out_dir`. Returns the result (also
    written to design.json). `review`: 'warn' gives the model one look at the built tool when it has warnings,
    'always' in every case, 'never' accepts the first design that builds."""
    os.makedirs(out_dir, exist_ok=True)
    return step(new_state(request, images, base, max_rounds, review), backend, out_dir, views, solids)


def resume(reply, backend, out_dir, views=False, solids=None):
    """Continue the run waiting in `out_dir` with the text `reply` of the model."""
    state = load_state(out_dir)
    if state['status'] != 'pending':
        raise ValueError(f'The run in {out_dir} does not wait for a reply (status: {state["status"]}).')
    state['messages'].append({'role': 'assistant', 'content': reply})
    return step(state, backend, out_dir, views, solids)


def build_brief(brief, out_dir, base=None, views=False, solids=None):
    """Build a brief without a model: the same checks and outputs, one round."""
    from .llm import Scripted

    return design(
        '(brief given)',
        Scripted([copy.deepcopy(brief)]),
        out_dir,
        base=base,
        max_rounds=1,
        review='never',
        views=views,
        solids=solids,
    )
