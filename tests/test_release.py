"""Checks of the release bundles (release/bundles.toml, release/pack.py): every bundle packs, the zips are
reproducible, and the Fusion bundle works on its own, outside the repository.
Run: uv run pytest tests/test_release.py"""

import importlib.util
import json
import os
import re
import subprocess
import sys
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
        assert os.path.basename(path) == f'{b["name"]}-{version}.zip'
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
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
        assert re.search(rf'^[0-9a-f]{{64}}  {re.escape(b["name"])}-{re.escape(version)}\.zip$', sums, re.M)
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
