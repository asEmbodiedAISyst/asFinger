"""Checks of the release bundles (release/bundles.toml, release/pack.py): every bundle packs, the zips are
reproducible, and the Fusion bundle works on its own, outside the repository.
Run: uv run pytest tests/test_release.py"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, 'release', 'pack.py')

pytestmark = pytest.mark.skipif(
    subprocess.run(['git', '-C', ROOT, 'rev-parse'], capture_output=True).returncode != 0,
    reason='the bundles are made from the files tracked by git',
)


@pytest.fixture(scope='module')
def pack():
    spec = importlib.util.spec_from_file_location('release_pack', PACK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope='module')
def fusion_dir(pack, tmp_path_factory):
    """The Fusion bundle, packed and extracted into a folder outside the repository."""
    out = tmp_path_factory.mktemp('release')
    (bundle,) = [b for b in pack.load_bundles() if b['name'] == 'asfinger-fusion']
    path = pack.pack(bundle, pack.project_version(), str(out))
    with zipfile.ZipFile(path) as zf:
        zf.extractall(out / 'x')
    return out / 'x' / 'asfinger-fusion'


def test_every_bundle_packs(pack, tmp_path):
    bundles = pack.load_bundles()
    assert bundles
    version = pack.project_version()
    for b in bundles:
        path = pack.pack(b, version, str(tmp_path))
        assert os.path.basename(path) == f'{b["name"]}-{version}.{b.get("ext", "zip")}'
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
        if b.get('flat'):  # an archive that a program opens: its manifest is at the top
            assert not [n for n in names if n.startswith(b['name'] + '/')]
        else:
            assert all(n.startswith(b['name'] + '/') for n in names), 'a bundle holds one folder named after it'
            assert f'{b["name"]}/VERSION' in names
        assert not [n for n in names if '__pycache__' in n or n.endswith('.pyc') or n.endswith('settings.json')]


def test_zips_are_reproducible(pack, tmp_path):
    (bundle,) = pack.load_bundles()[:1]
    a = pack.pack(bundle, '0.0.0', str(tmp_path / 'a'))
    b = pack.pack(bundle, '0.0.0', str(tmp_path / 'b'))
    assert pack.sha256(a) == pack.sha256(b)


def test_tag_must_match_the_version(pack, tmp_path):
    version = pack.project_version()
    assert pack.main(['--out', str(tmp_path), '--tag', 'v999.0.0']) == 1
    assert not list(tmp_path.iterdir())
    assert pack.main(['--out', str(tmp_path), '--tag', f'v{version}']) == 0
    sums = (tmp_path / 'SHA256SUMS.txt').read_text(encoding='utf-8')
    for b in pack.load_bundles():
        ext = b.get('ext', 'zip')
        assert re.search(rf'^[0-9a-f]{{64}}  {re.escape(b["name"])}-{re.escape(version)}\.{ext}$', sums, re.M)
    assert f'asFinger {version}' in (tmp_path / 'notes.md').read_text(encoding='utf-8')


def test_unknown_include_is_an_error(pack, tmp_path):
    with pytest.raises(ValueError, match='matches no file'):
        pack.pack({'name': 'x', 'title': 't', 'include': ['no/such/path']}, '0.0.0', str(tmp_path))


def test_fusion_bundle_has_the_layout_of_the_repository(fusion_dir):
    """The add-in finds the package, its module and the configs by their place in the repository."""
    for rel in (
        'hardware/cad/fusion/asFingerAddIn/asFingerAddIn.py',
        'hardware/cad/fusion/asFingerAddIn/asFingerAddIn.manifest',
        'hardware/cad/fusion/asFingerAddIn/palette.html',
        'hardware/cad/fusion/asFingerFromJSON/asFingerFromJSON.py',
        'hardware/cad/fusion/asfinger_fusion/asfinger_fusion.py',
        'src/asfinger/__init__.py',
        'hardware/configs/iphone17pro_default.json',
        'LICENSE',
        'NOTICE',
        'README.md',
    ):
        assert (fusion_dir / rel).is_file(), rel
    text = (fusion_dir / 'README.md').read_text(encoding='utf-8')
    assert '{version}' not in text and (fusion_dir / 'VERSION').read_text().strip() in text


def test_fusion_bundle_has_every_mesh_of_its_configs(fusion_dir):
    hardware = fusion_dir / 'hardware'
    for cfg in sorted((hardware / 'configs').glob('*.json')):
        files = set(re.findall(r'"file":\s*"([^"]+)"', cfg.read_text(encoding='utf-8')))
        for f in files:
            assert (hardware / f).is_file(), f'{cfg.name}: {f}'


def test_fusion_bundle_solves_the_default_config_without_numpy(fusion_dir):
    """What the add-in runs before it touches Fusion (load, resolve, check, resolved.json), from the extracted folder,
    with the standard library only: -S leaves out site-packages, so numpy and manifold3d cannot be imported."""
    code = (
        'import json, sys\n'
        f'sys.path.insert(0, {str(fusion_dir / "src")!r})\n'
        'from asfinger import Model\n'
        f'm = Model.load({str(fusion_dir / "hardware" / "configs" / "iphone17pro_default.json")!r})\n'
        'R = m.resolve(resolve=True)\n'
        'assert not m.check(R), m.check(R)\n'
        'print(json.dumps(len(m.resolved_json(R)["parts"])))\n'
    )
    r = subprocess.run([sys.executable, '-I', '-S', '-c', code], capture_output=True, text=True, cwd=fusion_dir)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) > 0


@pytest.fixture(scope='module')
def designer_dir(pack, tmp_path_factory):
    """The Claude Desktop bundle of the designer, packed and extracted into a folder outside the repository."""
    out = tmp_path_factory.mktemp('mcpb')
    (bundle,) = [b for b in pack.load_bundles() if b['name'] == 'asfinger-designer']
    path = pack.pack(bundle, pack.project_version(), str(out))
    assert path.endswith('.mcpb')
    with zipfile.ZipFile(path) as zf:
        zf.extractall(out / 'x')
    return out / 'x'


def test_designer_bundles_carry_the_version_and_the_dependencies(pack, designer_dir, tmp_path):
    import tomllib

    version = pack.project_version()
    manifest = json.loads((designer_dir / 'manifest.json').read_text(encoding='utf-8'))
    assert manifest['version'] == version and manifest['server']['type'] == 'uv'
    for rel in (manifest['server']['entry_point'], manifest['icon'], 'pyproject.toml', 'src/asfinger/__init__.py'):
        assert (designer_dir / rel).is_file(), rel
    with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
        project = tomllib.load(f)['project']
    with open(designer_dir / 'pyproject.toml', 'rb') as f:
        inner = tomllib.load(f)['project']
    assert inner['version'] == version and inner['requires-python'] == project['requires-python']
    assert sorted(inner['dependencies']) == sorted(project['dependencies'] + project['optional-dependencies']['mcp'])
    # the plugin: its manifest at the top of the zip, the same version, and no bundle files in it
    (bundle,) = [b for b in pack.load_bundles() if b['name'] == 'asfinger-designer-plugin']
    with zipfile.ZipFile(pack.pack(bundle, version, str(tmp_path))) as zf:
        names = zf.namelist()
        plugin = json.loads(zf.read('.claude-plugin/plugin.json'))
    assert plugin['version'] == version
    assert '.mcp.json' in names and 'skills/asfinger-design/SKILL.md' in names and 'README.md' in names
    assert not [n for n in names if n.startswith('mcpb/')]


def test_designer_bundle_serves_its_tools_outside_the_repository(designer_dir):
    """What Claude Desktop does with the bundle: run server.py in its folder and talk MCP over stdio."""
    pytest.importorskip('mcp')
    msgs = [
        {
            'jsonrpc': '2.0',
            'id': 1,
            'method': 'initialize',
            'params': {
                'protocolVersion': '2025-06-18',
                'capabilities': {},
                'clientInfo': {'name': 't', 'version': '0'},
            },
        },
        {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
        {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
        {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'design_guide', 'arguments': {}}},
    ]
    env = {**os.environ, 'ASFINGER_DESIGNS': str(designer_dir / 'designs')}
    env.pop('ASFINGER_TOOL_CONFIG', None)
    proc = subprocess.Popen(
        [sys.executable, 'server.py'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=designer_dir,
        env=env,
    )
    killer = threading.Timer(120, proc.kill)
    killer.start()
    try:
        proc.stdin.write(''.join(json.dumps(m) + '\n' for m in msgs))
        proc.stdin.flush()
        replies = {}
        while set(replies) != {1, 2, 3}:  # the server stops when its input ends, so read before closing it
            line = proc.stdout.readline()
            assert line, proc.stderr.read()[-2000:]
            m = json.loads(line)
            if 'id' in m:
                replies[m['id']] = m
    finally:
        killer.cancel()
        proc.kill()
        proc.communicate()
    tools = {t['name']: t for t in replies[2]['result']['tools']}
    assert set(tools) == {'design_guide', 'build_design'}
    assert tools['design_guide']['annotations']['readOnlyHint'] is True
    assert tools['build_design']['annotations']['readOnlyHint'] is False
    assert '## Tool heads' in replies[3]['result']['content'][0]['text']
