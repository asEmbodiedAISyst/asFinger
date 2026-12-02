"""Pack the release bundles listed in release/bundles.toml into zip files.

    python release/pack.py --out dist/release                 # all bundles, version from pyproject.toml
    python release/pack.py --out dist/release --tag v0.1.0    # also check that the tag matches the version
    python release/pack.py --out dist/release --bundle asfinger-fusion

Writes <name>-<version>.<ext> for each bundle, SHA256SUMS.txt and notes.md (the text of the release) into --out.
Only files tracked by git are packed. The zips are reproducible: the same commit gives the same bytes.
Standard library only, so the workflow needs no `uv sync`.
"""

import argparse
import fnmatch
import hashlib
import os
import subprocess
import sys
import time
import tomllib
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLES = os.path.join(ROOT, 'release', 'bundles.toml')


def project_version(root=ROOT):
    with open(os.path.join(root, 'pyproject.toml'), 'rb') as f:
        return tomllib.load(f)['project']['version']


def load_bundles(path=BUNDLES):
    with open(path, 'rb') as f:
        bundles = tomllib.load(f).get('bundle', [])
    names = [b.get('name') for b in bundles]
    for b in bundles:
        for key in ('name', 'title', 'include'):
            if not b.get(key):
                raise ValueError(f'{path}: a bundle has no "{key}"')
        unknown = set(b) - {'name', 'title', 'include', 'exclude', 'readme', 'ext', 'flat', 'top'}
        if unknown:
            raise ValueError(f'{path}: bundle {b["name"]} has unknown keys {sorted(unknown)}')
        if b.get('top') and not b.get('flat'):
            raise ValueError(f'{path}: bundle {b["name"]} has "top" without "flat"')
    if len(set(names)) != len(names):
        raise ValueError(f'{path}: two bundles have the same name')
    return bundles


def _git(root, *args):
    return subprocess.run(['git', '-C', root, *args], check=True, capture_output=True).stdout


def bundle_files(bundle, root=ROOT):
    """The repository paths (with /) that go into the bundle, sorted."""
    files = set()
    for inc in bundle['include'] + ([bundle['top']] if bundle.get('top') else []):
        found = [p for p in _git(root, 'ls-files', '-z', '--', inc).decode().split('\0') if p]
        if not found:
            raise ValueError(f'bundle {bundle["name"]}: "{inc}" matches no file tracked by git')
        files.update(found)
    excl = bundle.get('exclude', [])
    return sorted(p for p in files if not any(fnmatch.fnmatch(p, pat) for pat in excl))


def _commit_time(root):
    try:
        return int(_git(root, 'log', '-1', '--format=%ct').decode().strip())
    except (subprocess.CalledProcessError, ValueError):
        return 315532800  # 1980-01-01, the earliest time a zip can store


def _add(zf, arcname, data, date_time, mode=0o644):
    info = zipfile.ZipInfo(arcname, date_time)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o100000 | mode) << 16
    zf.writestr(info, data)


def pack(bundle, version, out_dir, root=ROOT):
    """Write <out_dir>/<name>-<version>.<ext> and return its path."""
    name = bundle['name']
    date_time = time.gmtime(max(_commit_time(root), 315532800))[:6]
    path = os.path.join(out_dir, f'{name}-{version}.{bundle.get("ext", "zip")}')
    # A flat bundle is an archive that a program opens (a plugin, a Claude Desktop bundle): its files sit at the top,
    # and the files of the folder `top` lose that folder, so that its manifest is the first thing in the archive.
    flat, top = bundle.get('flat', False), bundle.get('top', '').strip('/')
    prefix = '' if flat else f'{name}/'
    entries = []
    for rel in bundle_files(bundle, root):
        src = os.path.join(root, rel)
        if os.path.islink(src) or not os.path.isfile(src):
            raise ValueError(f'bundle {name}: {rel} is not a regular file in the working tree')
        with open(src, 'rb') as f:
            data = f.read()
        mode = 0o755 if os.stat(src).st_mode & 0o111 else 0o644
        inner = rel[len(top) + 1 :] if top and rel.startswith(top + '/') else rel
        entries.append((prefix + inner, data, mode))
    if bundle.get('readme'):
        with open(os.path.join(root, bundle['readme']), encoding='utf-8') as f:
            text = f.read().replace('{version}', version)
        entries.append((prefix + 'README.md', text.encode('utf-8'), 0o644))
    if not flat:
        entries.append((f'{name}/VERSION', f'{version}\n'.encode(), 0o644))
    arcnames = [e[0] for e in entries]
    if len(set(arcnames)) != len(arcnames):
        raise ValueError(f'bundle {name}: two files have the same path in the zip')
    os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(path, 'w') as zf:
        for arcname, data, mode in sorted(entries):
            _add(zf, arcname, data, date_time, mode)
    return path


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def write_notes(bundles, zips, version, out_dir):
    lines = [f'asFinger {version}', '', '| File | Content |', '| --- | --- |']
    for b, z in zip(bundles, zips):
        lines.append(f'| `{os.path.basename(z)}` | {b["title"]} |')
    lines += [
        '',
        'A zip holds one folder with a README.md that says how to install it. A file of another kind is opened by '
        'the program it is for. SHA256SUMS.txt lists the checksums.',
    ]
    path = os.path.join(out_dir, 'notes.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(ROOT, 'dist', 'release'), help='output folder')
    ap.add_argument('--tag', help='the release tag; it must be v<version of pyproject.toml>')
    ap.add_argument('--bundle', action='append', default=[], metavar='NAME', help='pack only this bundle')
    a = ap.parse_args(argv)

    version = project_version()
    if a.tag is not None and a.tag != f'v{version}':
        print(f'The tag {a.tag} does not match the version {version} in pyproject.toml (expected v{version}).')
        return 1
    bundles = load_bundles()
    if a.bundle:
        unknown = set(a.bundle) - {b['name'] for b in bundles}
        if unknown:
            print(f'Unknown bundle(s): {", ".join(sorted(unknown))}')
            return 1
        bundles = [b for b in bundles if b['name'] in a.bundle]

    zips = [pack(b, version, a.out) for b in bundles]
    with open(os.path.join(a.out, 'SHA256SUMS.txt'), 'w', encoding='utf-8') as f:
        for z in zips:
            f.write(f'{sha256(z)}  {os.path.basename(z)}\n')
    write_notes(bundles, zips, version, a.out)
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            n = len(zf.namelist())
        print(f'{os.path.relpath(z)}  {n} files  {os.path.getsize(z) / 1024:.0f} KiB')
    return 0


if __name__ == '__main__':
    sys.exit(main())
