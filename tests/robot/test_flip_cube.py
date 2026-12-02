"""The markers of the flip cube (hardware/objects/flip_cube): the layout, the generated files, the detection and the
pose from pictures that are made here from the textured model, and the MJCF file in MuJoCo (no GL context).
Run: uv run --group robot pytest tests/robot/test_flip_cube.py"""

import importlib.util
import json
import os
import struct
import sys

import pytest

cv2 = pytest.importorskip('cv2')
mujoco = pytest.importorskip('mujoco')
pytest.importorskip('yaml')
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CUBE = os.path.join(ROOT, 'hardware', 'objects', 'flip_cube')


def module(name):
    sys.path.insert(0, CUBE)  # flip_cube_tags imports flip_cube_markers by its file name
    try:
        spec = importlib.util.spec_from_file_location(name, os.path.join(CUBE, f'{name}.py'))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(CUBE)
    return mod


@pytest.fixture(scope='module')
def M():
    return module('flip_cube_markers')


def read(path, mode='r'):
    with open(path, mode, encoding=None if 'b' in mode else 'utf-8') as f:
        return f.read()


def test_layout_is_a_cube(M):
    normals = {}
    for i in M.FACES:
        R = M.marker_rotation(i)
        assert np.allclose(R @ R.T, np.eye(3)) and np.isclose(np.linalg.det(R), 1), i
        normals[i] = R[:, 2]
        corners = M.marker_corners(i)
        assert np.allclose(corners @ R[:, 2], M.PLANE), 'the corners lie in the marker plane'
        assert np.allclose(corners.mean(0), R[:, 2] * M.PLANE), 'the marker is in the centre of its face'
        assert np.allclose(corners[0] - corners[3], R[:, 1] * M.MARKER), 'corner 0 is above corner 3'
    for a, b in ((0, 1), (2, 3), (4, 5)):
        assert np.allclose(normals[a], -normals[b]), 'opposite faces'
    assert np.allclose(normals[0], [0, 0, 1]) and M.PLATES == (0, 1), 'the plates are +Z and -Z'
    assert np.allclose(np.cross(normals[2], normals[4]), normals[0]), (
        'ids 2, 4, 3, 5 run counter-clockwise seen from id 0'
    )


def test_generated_files_are_up_to_date(M, tmp_path):
    M.write_yaml(str(tmp_path / 'flip_cube_markers.yaml'))
    M.write_model(str(tmp_path / 'model'))
    assert read(tmp_path / 'flip_cube_markers.yaml') == read(os.path.join(CUBE, 'flip_cube_markers.yaml'))
    for name in ('flip_cube_tagged.obj', 'flip_cube_tagged.mtl', 'flip_cube_tagged.xml'):
        assert read(tmp_path / 'model' / name) == read(os.path.join(CUBE, 'model', name)), name
    new = cv2.imread(str(tmp_path / 'model' / 'flip_cube_tagged.png'), cv2.IMREAD_UNCHANGED)
    old = cv2.imread(os.path.join(CUBE, 'model', 'flip_cube_tagged.png'), cv2.IMREAD_UNCHANGED)
    assert new.shape == old.shape and np.array_equal(new, old)
    M.write_net(str(tmp_path / 'net.png'))
    net = cv2.imread(str(tmp_path / 'net.png'))
    for path in (
        os.path.join(CUBE, 'tags', 'flip_cube_net.png'),
        os.path.join(ROOT, 'docs', 'assets', 'flip-cube', 'layout.png'),
    ):
        assert np.array_equal(net, cv2.imread(path)), path


def test_sticker_sheets_are_up_to_date(M):
    tags = module('flip_cube_tags')
    for name, page in (('flip_cube_tags_A4.pdf', tags.spaced()), ('flip_cube_tags_A4_compact.pdf', tags.compact())):
        assert tags.pdf_bytes([page]) == read(os.path.join(CUBE, 'tags', name), 'rb'), name
    assert sum(' re' in op for op in tags.compact().ops) == 40 and sum(' re' in op for op in tags.spaced().ops) == 12


def test_glb_is_a_valid_container(M):
    data = read(os.path.join(CUBE, 'model', 'flip_cube_tagged.glb'), 'rb')
    magic, version, total = struct.unpack('<4sII', data[:12])
    assert (magic, version, total) == (b'glTF', 2, len(data))
    n, kind = struct.unpack('<I4s', data[12:20])
    doc = json.loads(data[20 : 20 + n])
    assert kind == b'JSON' and doc['accessors'][0]['count'] == 24 and doc['accessors'][3]['count'] == 36
    m, kind = struct.unpack('<I4s', data[20 + n : 28 + n])
    assert kind == b'BIN\x00' and m == doc['buffers'][0]['byteLength'] and 28 + n + m == len(data)
    view = doc['bufferViews'][doc['images'][0]['bufferView']]
    png = data[28 + n + view['byteOffset'] :][: view['byteLength']]
    assert png[:8] == b'\x89PNG\r\n\x1a\n'


def test_each_face_picture_decodes_upright(M):
    for i in M.FACES:
        picture = M.face_texture(i, 512)
        corners, ids = M.detect(picture)
        assert ids is not None and ids.ravel().tolist() == [i]
        s = 512 / M.CUBE
        a, b = (M.CUBE - M.MARKER) / 2 * s, (M.CUBE + M.MARKER) / 2 * s
        assert np.allclose(corners[0][0], [[a, a], [b, a], [b, b], [a, b]], atol=1.5), 'TL, TR, BR, BL of the marker'


def test_sticker_outline_is_shrunk_to_the_marker(M):
    picture = M.face_texture(3, 512)
    s = 512 / M.CUBE

    def square(size):
        a, b = (M.CUBE - size) / 2 * s, (M.CUBE + size) / 2 * s
        return np.float32([[a, a], [b, a], [b, b], [a, b]])

    assert np.allclose(M._fix_sticker_outline(picture, square(M.STICKER)), square(M.MARKER), atol=0.5)
    assert np.allclose(M._fix_sticker_outline(picture, square(M.MARKER)), square(M.MARKER))


def picture_of_the_model(M, R, t, K, size):
    """Draw the textured model as a camera sees it: one perspective warp per face that looks at the camera."""
    atlas, V, UV, _, _ = M.model_arrays(512)
    V = V * 1000  # mm
    th, tw = atlas.shape
    w, h = size
    img = np.full((h, w), 128, np.uint8)
    for q in range(6):
        P3, uv = V[4 * q : 4 * q + 4], UV[4 * q : 4 * q + 4]  # TL, TR, BR, BL
        cam = P3 @ R.T + t
        if (R @ np.cross(P3[3] - P3[0], P3[1] - P3[0])) @ cam.mean(0) >= 0:
            continue  # turned away
        p2 = cam @ K.T
        p2 = np.float32(p2[:, :2] / p2[:, 2:])
        H = cv2.getPerspectiveTransform(np.float32([[u * tw, (1 - v) * th] for u, v in uv]), p2)
        warped = cv2.warpPerspective(atlas, H, (w, h), flags=cv2.INTER_LINEAR)
        mask = np.zeros_like(img)
        cv2.fillConvexPoly(mask, np.int32(np.round(p2)), 255)
        img[mask > 0] = warped[mask > 0]
    return img


@pytest.mark.parametrize('direction', [(1, -1, 1), (1, 1, -1), (-1, 1, 1), (-1, -1, -1), (1, 1, 1), (-1, -1, 1)])
def test_pose_from_a_picture_of_the_model(M, direction):
    d = np.array(direction, float) / np.sqrt(3)  # the camera sits on this side of the cube
    z = -d
    x = np.cross([0.3, 0.2, 1.0], z)
    x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z])  # camera <- cube
    t = np.array([5.0, -8.0, 260.0])
    K = np.array([[1400.0, 0, 480], [0, 1400.0, 480], [0, 0, 1]])
    T, ids, rms = M.estimate_pose(picture_of_the_model(M, R, t, K, (960, 960)), K)
    seen = sorted(i for i in M.FACES if np.array(M.AX[M.FACES[i][0]]) @ d > 0)
    assert sorted(ids) == seen and rms < 2.5, (ids, rms)
    angle = np.degrees(np.linalg.norm(cv2.Rodrigues(T[:3, :3] @ R.T)[0]))
    # the picture has the markers on the outer faces (25 mm), the layout 0.3 mm deeper: a few mm along the view
    assert angle < 0.5 and np.linalg.norm(T[:3, 3] - t) < 3.0, (angle, T[:3, 3] - t)
    # "up" = towards the camera: the face that points up is one of the three seen ones
    assert M.up_face(T[:3, :3], up=(0, 0, -1)) in seen
    assert M.up_face(np.eye(3)) == 0 and M.up_face(np.diag([1.0, -1.0, -1.0])) == 1


def test_mjcf_loads_in_mujoco(M):
    model = mujoco.MjModel.from_xml_path(os.path.join(CUBE, 'model', 'flip_cube_tagged.xml'))
    assert (model.nmesh, model.ntex, model.nmat) == (1, 1, 1)
    assert model.mesh_vertnum[0] == 24 and model.mesh_texcoordnum[0] == 24, 'one quad per face keeps its own vt'
    assert model.tex_height[0] * 3 == model.tex_width[0] * 2, 'the picture is 3 x 2 faces'
    assert np.isclose(model.body_mass.sum(), 0.037) and model.nq == 7
    vis = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, 'flip_cube_vis')
    assert model.geom_contype[vis] == 0 and model.geom_conaffinity[vis] == 0 and model.geom_matid[vis] == 0
