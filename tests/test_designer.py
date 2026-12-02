"""The designer: tool heads, briefs, rules and the loop with a scripted model. Run: uv run pytest"""

import copy
import json
import os
import re

import pytest

from asfinger import Model
from asfinger.designer import brief as B
from asfinger.designer import catalog as C
from asfinger.designer import loop
from asfinger.designer.heads import tool_rod_config
from asfinger.designer.llm import Manual, Scripted, from_env
from asfinger.designer.prompt import system_prompt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGS = os.path.join(ROOT, 'hardware', 'configs')
TOOL_ROD = os.path.join(CONFIGS, 'tool_rod.json')

SPOON = {
    'name': 'spoon_test',
    'carrier': 'ur5e',
    'camera': 'iphone17pro',
    'tool': 'spoon',
    'params': {'rod_L': 170, 'spoon_w': 50, 'spoon_depth': 16},
    'match': 'exact',
    'summary': 'A spoon.',
}
TBAR = {
    'name': 'tbar_test',
    'carrier': 'rebot_rs',
    'camera': 'none',
    'tool': 'custom',
    'custom': {
        'shapes': [
            {'op': 'add', 'type': 'cylinder', 'r': 6, 'from': [0, 0, 0], 'to': [0, 0, 30]},
            {'op': 'add', 'type': 'box', 'size': [8, 60, 8], 'pos': [0, 0, 30]},
            {'op': 'cut', 'type': 'cylinder', 'r': 2, 'from': [-10, 20, 30], 'to': [10, 20, 30]},
        ],
        'tcp': [4, 0, 30],
    },
}


def errors(issues):
    return [i for i in issues if i['level'] == 'error']


def test_tool_rod_file_is_what_heads_writes():
    with open(os.path.join(CONFIGS, 'iphone17pro_default.json'), encoding='utf-8') as f:
        m = Model(tool_rod_config(json.load(f)), os.path.join(ROOT, 'hardware'))
    m.log = lambda *a: None
    m.resolve(resolve=True)
    with open(TOOL_ROD, encoding='utf-8') as f:
        assert json.load(f) == json.loads(json.dumps(m.cfg)), 'run: python -m asfinger.designer.heads (see heads.py)'


@pytest.mark.parametrize('tool', ['ball', 'spoon', 'fork', 'spatula', 'hook'])
@pytest.mark.parametrize('camera', ['iphone17pro', 'none'])
def test_every_head_builds_as_one_body(tool, camera, tmp_path):
    r = loop.build_brief({'name': 't', 'carrier': 'rebot_rs', 'camera': camera, 'tool': tool}, str(tmp_path))
    assert r['status'] == 'ok', r['issues']
    assert not [i for i in r['issues'] if i['level'] != 'info']
    with open(tmp_path / 'report.json', encoding='utf-8') as f:
        report = json.load(f)
    assert all(ps['bodies'] == 1 for ps in report['print_sets'].values())
    assert 'tool_head' in report['parts']
    # the config that the run leaves can be loaded and built again on its own
    again = Model.load(str(tmp_path / r['config']))
    again.log = lambda *a: None
    assert not again.check() and not again.interference()


def test_expression_checks():
    m = Model.load(TOOL_ROD)
    assert not m.check()
    m.set(head=1, spoon_w=40, spoon_depth=30)
    assert any('spoon_depth' in msg for msg in m.check(lang='en'))
    assert not m.feasible()
    m.set(head=2)  # the spoon rule is off for a fork
    assert not m.check()


def test_validate_names_what_is_wrong():
    assert not B.validate(SPOON)
    cases = {
        'carrier': {**SPOON, 'carrier': 'kuka'},
        'adapter': {**SPOON, 'adapter': 'gripper_ab'},  # does not fit the UR5e
        'outside its range': {**SPOON, 'params': {'rod_L': 900}},
        'another tool': {**SPOON, 'params': {'fork_n': 3}},
        'decided by the carrier': {**SPOON, 'params': {'hole_pcd': 40}},
        'Unknown key': {**SPOON, 'geometry': []},
        '"custom" is only read': {**SPOON, 'custom': TBAR['custom']},
    }
    for needle, brief in cases.items():
        msgs = ' '.join(i['msg'] for i in B.validate(brief))
        assert needle in msgs, (needle, msgs)
    bad = copy.deepcopy(TBAR)
    bad['custom']['shapes'][1]['size'] = [8, 600, 0.1]
    bad['custom']['shapes'].append({'type': 'cone', 'r': 3})
    msgs = ' '.join(i['msg'] for i in B.validate(bad))
    assert 'outside 0.8 .. 250' in msgs and '"type" must be one of' in msgs


def test_custom_head(tmp_path):
    r = loop.build_brief(TBAR, str(tmp_path / 'a'))
    assert r['status'] == 'ok', r['issues']
    assert r['facts']['head_mass_g'] > 1
    loose = copy.deepcopy(TBAR)
    loose['custom']['shapes'].append({'op': 'add', 'type': 'sphere', 'r': 5, 'pos': [0, 0, 80]})  # touches nothing
    r = loop.build_brief(loose, str(tmp_path / 'b'))
    assert r['status'] == 'failed' and [i['rule'] for i in errors(r['issues'])] == ['one_body']


def test_camera_distance_is_fitted(tmp_path):
    with open(TOOL_ROD, encoding='utf-8') as f:
        cfg = json.load(f)
    short = {**SPOON, 'carrier': 'rebot_rs', 'params': {'rod_L': 120}}
    model, _, issues, fitted = loop.fit(short, cfg, os.path.join(ROOT, 'hardware'))
    assert 'distance' in fitted and not errors(issues)
    assert model.cfg['designer'] == {'brief': short, 'fitted': fitted}
    # a distance in the brief is kept, and its failure is reported
    _, _, issues, fitted = loop.fit(
        {**short, 'params': {'rod_L': 120, 'distance': 250}}, cfg, os.path.join(ROOT, 'hardware')
    )
    assert not fitted and errors(issues)


def test_loop_feeds_errors_back(tmp_path):
    wrong = {**SPOON, 'params': {'spoon_w': 40, 'spoon_depth': 30}}
    model = Scripted(['Here it is:\n```json\n' + json.dumps(wrong) + '\n```', SPOON])
    r = loop.design('a soup spoon for the UR5e', model, str(tmp_path))
    assert r['status'] == 'ok' and r['rounds'] == 2 and r['brief'] == SPOON
    feedback = model.calls[1][-1]
    assert (
        feedback['role'] == 'user' and 'spoon_depth' in feedback['content'] and 'cannot be built' in feedback['content']
    )
    assert model.calls[0][0]['role'] == 'system' and '`spoon_w`' in model.calls[0][0]['content']
    for name in ('design.json', 'brief.json', 'ipush_tool.xml', os.path.join('print', 'ipush_print.stl'), r['config']):
        assert os.path.exists(tmp_path / name), name


def test_loop_gives_up_and_says_why(tmp_path):
    wrong = {**SPOON, 'params': {'spoon_w': 40, 'spoon_depth': 30}}
    r = loop.design('x', Scripted([wrong, 'no json here', wrong]), str(tmp_path), max_rounds=3)
    assert r['status'] == 'failed' and r['rounds'] == 3
    assert not os.path.exists(tmp_path / 'print')
    assert 'no JSON object' in r['history'][1][0]


def test_unsupported_request(tmp_path):
    r = loop.design(
        'a gripper', Scripted([{'match': 'unsupported', 'summary': 'It needs a mechanism.'}]), str(tmp_path)
    )
    assert r['status'] == 'unsupported' and r['summary'] == 'It needs a mechanism.'
    assert not os.path.exists(tmp_path / 'print')


def test_manual_model_waits_and_resumes(tmp_path):
    out = str(tmp_path)
    prompt = os.path.join(out, 'designer', 'prompt.md')
    r = loop.design('a spoon', Manual(prompt), out)
    assert r['status'] == 'pending'
    with open(prompt, encoding='utf-8') as f:
        text = f.read()
    assert 'Design this tool' in text and '## Tool heads' in text
    r = loop.resume(json.dumps(SPOON), Manual(prompt), out)
    assert r['status'] == 'ok'
    with pytest.raises(ValueError):
        loop.resume(json.dumps(SPOON), Manual(prompt), out)


def test_model_from_environment():
    m = from_env(env={'DEEPSEEK_API_KEY': 'k'})
    assert (m.base_url, m.model, m.api_key) == ('https://api.deepseek.com', 'deepseek-flash', 'k')
    m = from_env(env={'ASFINGER_LLM_BASE_URL': 'http://localhost:11434/v1/', 'ASFINGER_LLM_MODEL': 'some-model'})
    assert (m.base_url, m.model, m.api_key) == ('http://localhost:11434/v1', 'some-model', None)
    assert isinstance(from_env('manual', env={}, manual_path='p.md'), Manual)
    with pytest.raises(RuntimeError, match='No language model'):
        from_env(env={})


def test_prompt_lists_the_catalog():
    with open(TOOL_ROD, encoding='utf-8') as f:
        text = system_prompt(json.load(f)['params'])
    for table in (C.CARRIERS, C.ADAPTERS, C.CAMERAS, C.TOOLS, C.param_table()):
        for key in table:
            assert f'`{key}`' in text, key
    assert 'iPush' not in text


def _numbers(block):
    return {k: float(v) for k, v in re.findall(r'(\w+):\s*(-?[\d.]+)\s*[,}]', block)}


def test_catalog_matches_the_editor():
    """The carriers, adapters and flange patterns here are copies of the ones in the web editor."""
    data = os.path.join(ROOT, 'site', 'src', 'data')
    with open(os.path.join(data, 'flanges.ts'), encoding='utf-8') as f:
        flanges = f.read()
    with open(os.path.join(data, 'catalog.ts'), encoding='utf-8') as f:
        catalog = f.read()
    for fid, sets in C.FLANGES.items():
        block = re.search(rf'\n  {fid}: \{{.*?sets: \{{(.*?)\}}', flanges, re.S).group(1)
        assert _numbers(block + '}') == sets, fid
    carriers, adapters = catalog.split("id: 'adapter', title", 1)
    adapters = adapters.split("id: 'pusher', title", 1)[0]
    for cid, c in C.CARRIERS.items():
        block = re.search(rf"id: '{cid}',.*?\n.*?\n.*?\n", carriers).group(0)
        assert f'FLANGES.{c["flange"]}.sets' in block, cid
        assert float(re.search(r'mountRot: (-?[\d.]+)', block).group(1)) == c['mount_rot'], cid
        assert re.search(r"defaultAdapter: '(\w+)'", block).group(1) == c['adapter'], cid
        direct = re.search(r'direct: \{ defaults: (\{.*?\})', block)
        assert (_numbers(direct.group(1)) if direct else {}) == c.get('direct', {}), cid
    for aid, a in C.ADAPTERS.items():
        block = re.search(rf"id: '{aid}',.*?\n(?:.*?\n)*?.*?sets: \{{(.*?)\}}", adapters)
        head = block.group(0)
        fits = re.findall(r"'(\w+)'", re.search(r'fits: \[(.*?)\]', head).group(1))
        assert sorted(f for f in fits if f != 'custom') == sorted(a['fits']), aid
        sets = _numbers(block.group(1) + '}')
        spread = re.search(r'\.\.\.FLANGES\.(\w+)\.sets', block.group(1))
        assert (spread.group(1) if spread else None) == a.get('flange'), aid
        assert sets == {k: float(v) for k, v in a['sets'].items()}, aid
        assert ('option: false' in head) == (a['option'] is False), aid
