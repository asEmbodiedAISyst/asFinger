"""Checks of the printable files of the flip cube (hardware/objects/flip_cube/stl): each STL is a closed solid with
the size that the documentation gives. The CAD source needs CadQuery and is not run here.
Run: uv run pytest tests/test_flip_cube.py"""

import os

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STL = os.path.join(ROOT, 'hardware', 'objects', 'flip_cube', 'stl')

# file: (bounding box in mm, volume of the CAD solid in cm3)
SIZES = {
    'flip_cube_tube.stl': ((50, 50, 44), 26.37),
    'flip_cube_nut_tube.stl': ((50, 50, 44), 27.12),
    'flip_cube_tap_tube.stl': ((50, 50, 44), 28.23),
    'flip_cube_plate.stl': ((50, 50, 3), 6.72),
    'flip_cube_tray2.stl': ((43, 43, 21.8), 9.92),
    'flip_cube_tray3.stl': ((43, 43, 10.9), 10.86),
    'flip_cube_cap_tube.stl': ((50, 50, 40), 23.79),
    'flip_cube_cap_nut_tube.stl': ((50, 50, 40), 24.42),
    'flip_cube_cap_tap_tube.stl': ((50, 50, 40), 25.48),
    'flip_cube_cap_plate.stl': ((50, 50, 5), 11.41),
    'flip_cube_cap_tray2.stl': ((43, 43, 19.8), 9.15),
}


def triangles(path):
    """The triangles of a binary STL file as an n x 3 x 3 array."""
    with open(path, 'rb') as f:
        data = f.read()
    n = int(np.frombuffer(data, '<u4', 1, 80)[0])
    assert len(data) == 84 + 50 * n, 'not a binary STL file'
    rec = np.frombuffer(data, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)
    return rec['v'].astype(float)


def test_the_folder_holds_exactly_the_documented_files():
    assert sorted(os.listdir(STL)) == sorted(SIZES)


@pytest.mark.parametrize('name', sorted(SIZES))
def test_stl_is_a_closed_solid_of_the_right_size(name):
    tri = triangles(os.path.join(STL, name))
    size = tri.reshape(-1, 3).max(0) - tri.reshape(-1, 3).min(0)
    box, volume_cad = SIZES[name]
    assert np.allclose(size, box, atol=0.02), size
    # closed: every edge is used once in each direction
    _, index = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0, return_inverse=True)
    f = index.reshape(-1, 3)
    flat = (f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]) | (f[:, 0] == f[:, 2])
    assert flat.sum() <= 4, 'the tessellation leaves a triangle without area at each rounded corner of a plate, no more'
    f = f[~flat]
    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    forward = {(int(a), int(b)) for a, b in edges}
    assert len(forward) == len(edges), 'an edge is used twice in the same direction'
    assert all((b, a) in forward for a, b in forward), 'an open edge'
    # outward normals, and the volume of the CAD solid (the flat facets of round faces change it a little)
    volume = float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6) / 1000
    assert abs(volume - volume_cad) < 0.01 * volume_cad, volume
