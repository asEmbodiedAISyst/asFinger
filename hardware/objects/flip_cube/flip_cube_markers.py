"""The markers of the flip cube: where each ArUco id sits and which way it points, and tools that use this layout.

Cube frame: origin at the cube centre, Z = tube axis (the two screwed plates are +Z and -Z), right-handed.
Marker frame (the convention of cv2.aruco): x = right, y = up as the marker is printed, z = out of the face.
Corner order of every marker: top-left, top-right, bottom-right, bottom-left.

FACES below is the only place where the layout is written down. The other files are generated from it:

    uv run --group robot python hardware/objects/flip_cube/flip_cube_markers.py write
        flip_cube_markers.yaml, model/ (OBJ + MTL + PNG, GLB, MJCF) and tags/flip_cube_net.png
        (also docs/assets/flip-cube/layout.png, the same picture for the documentation)
    uv run --group robot python hardware/objects/flip_cube/flip_cube_markers.py check PHOTO... --f 1850 --out check.jpg
        draw the cube on photos of a real cube and print the reprojection error (--f: focal length in pixels)

In code (lengths in mm):

    from flip_cube_markers import estimate_pose, up_face
    T_cam_cube, ids, rms = estimate_pose(gray, K, dist)
    top = up_face(R_world_cam @ T_cam_cube[:3, :3])

Needs numpy and opencv (cv2.aruco); `write` also needs pyyaml. All three are in the dependency group `robot`.
"""

import json
import os
import struct
import sys

import cv2
import numpy as np

DICT_NAME = 'DICT_4X4_50'
DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
CUBE = 50.0  # mm, outer size
MARKER = 30.0  # mm, black square of the ArUco marker
STICKER = 34.5  # mm, white paper square
POCKET = 35.0  # mm, pocket in every face
POCKET_DEPTH = 0.4  # mm
PAPER = 0.1  # mm, paper and glue (estimated): the marker plane is 25 - 0.4 + 0.1 = 24.7 mm from the centre
PLANE = CUBE / 2 - POCKET_DEPTH + PAPER

AX = {'+X': (1, 0, 0), '-X': (-1, 0, 0), '+Y': (0, 1, 0), '-Y': (0, -1, 0), '+Z': (0, 0, 1), '-Z': (0, 0, -1)}

# id: (outward normal of its face, direction that the top edge of the marker points to)
FACES = {
    0: ('+Z', '+Y'),  # plate
    1: ('-Z', '+X'),  # plate
    2: ('+X', '+Z'),  # tube side
    3: ('-X', '-Z'),  # tube side
    4: ('+Y', '-Z'),  # tube side
    5: ('-Y', '-Z'),  # tube side
}
PLATES = (0, 1)


def marker_rotation(i):
    """3 x 3 rotation cube <- marker (columns = marker x, y, z in cube coordinates)."""
    n, up = (np.array(AX[a], float) for a in FACES[i])
    return np.stack([np.cross(up, n), up, n], axis=1)


def marker_pose(i):
    """4 x 4 transform cube <- marker, mm."""
    T = np.eye(4)
    T[:3, :3] = marker_rotation(i)
    T[:3, 3] = marker_rotation(i)[:, 2] * PLANE
    return T


def marker_corners(i):
    """4 x 3 corners in the cube frame, mm, in the order of cv2.aruco (TL, TR, BR, BL)."""
    s = MARKER / 2
    loc = np.array([[-s, s, 0], [s, s, 0], [s, -s, 0], [-s, -s, 0]], float)
    T = marker_pose(i)
    return loc @ T[:3, :3].T + T[:3, 3]


def board():
    """The six markers as one cv2.aruco.Board (object points in the cube frame, mm)."""
    ids = sorted(FACES)
    return cv2.aruco.Board([marker_corners(i).astype(np.float32) for i in ids], DICT, np.array(ids))


def _square_to_quad(quad):
    return cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), np.float32(quad))


def _fix_sticker_outline(gray, quad):
    """Return the quad of the real marker when the detector returned the outline of the whole sticker.

    The white margin of a sticker (2.25 mm) is thinner than one cell of the marker (5 mm). The outline of the sticker
    on the dark cube therefore decodes as the same id, and cv2.aruco keeps this larger quad when it finds both (seen
    on rendered images). If the ring just inside the quad is white, the quad is shrunk to the 30 mm marker.
    """
    Hq = _square_to_quad(quad)
    steps = np.linspace(0.1, 0.9, 9)
    ring = np.float32([[a, b] for a in steps for b in (0.02, 0.98)] + [[b, a] for a in steps for b in (0.02, 0.98)])
    mid = np.float32([[a, b] for a in steps for b in (0.12, 0.88)])

    def mean(pts):
        p = cv2.perspectiveTransform(pts[None], Hq)[0]
        p = np.clip(np.round(p).astype(int), 0, [gray.shape[1] - 1, gray.shape[0] - 1])
        return float(gray[p[:, 1], p[:, 0]].mean())

    if mean(ring) <= mean(mid) + 40:  # the ring is the black border of the marker: the quad is the marker itself
        return quad
    m = (STICKER - MARKER) / 2 / STICKER
    inner = np.float32([[m, m], [1 - m, m], [1 - m, 1 - m], [m, 1 - m]])
    return cv2.perspectiveTransform(inner[None], Hq)[0]


def detect(gray):
    """cv2.aruco detection with the sticker-outline fix. Returns corners (a list of 1 x 4 x 2 arrays) and ids (N x 1)."""
    prm = cv2.aruco.DetectorParameters()
    prm.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    corners, ids, _ = cv2.aruco.ArucoDetector(DICT, prm).detectMarkers(gray)
    if ids is not None:
        corners = [_fix_sticker_outline(gray, c[0])[None] for c in corners]
    return corners, ids


def estimate_pose(gray, K, dist=None):
    """Pose of the cube from all markers that are seen in a grey image.

    Returns (T_cam_cube as 4 x 4 in mm, the ids used, the RMS reprojection error in pixels), or None when no marker
    of the cube is seen.
    """
    corners, ids = detect(gray)
    if ids is None:
        return None
    keep = [k for k, i in enumerate(ids.ravel()) if int(i) in FACES]
    if not keep:
        return None
    ids = ids.ravel()[keep]
    obj = np.concatenate([marker_corners(int(i)) for i in ids]).astype(np.float32)
    img = np.concatenate([corners[k][0] for k in keep]).astype(np.float32)
    dist = np.zeros(5) if dist is None else dist
    # every single-marker IPPE solution (two per marker) is a start; refine each on all corners and keep the best
    best = None
    for k, i in enumerate(ids):
        one = marker_corners(int(i)).astype(np.float32)
        _, rvs, tvs, _ = cv2.solvePnPGeneric(one, img[4 * k : 4 * k + 4], K, dist, flags=cv2.SOLVEPNP_IPPE)
        for rv, tv in zip(rvs, tvs):
            if tv[2] <= 0:
                continue
            rv, tv = cv2.solvePnPRefineLM(obj, img, K, dist, rv.copy(), tv.copy())
            proj, _ = cv2.projectPoints(obj, rv, tv, K, dist)
            rms = float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - img) ** 2, axis=1))))
            if best is None or rms < best[0]:
                best = (rms, rv, tv)
    if best is None:
        return None
    rms, rv, tv = best
    T = np.eye(4)
    T[:3, :3] = cv2.Rodrigues(rv)[0]
    T[:3, 3] = tv.ravel()
    return T, [int(i) for i in ids], rms


def up_face(R_world_cube, up=(0, 0, 1)):
    """The id of the face that points up, for the cube orientation in a frame whose `up` is opposite to gravity."""
    up = np.asarray(up, float)
    return max(FACES, key=lambda i: (R_world_cube @ np.array(AX[FACES[i][0]], float)) @ up)


# ---------------------------------------------------------------- generated files
BODY_GREY = 28  # black PLA


def marker_bits(i):
    """6 x 6 array of the marker with its black border: 0 = black cell, 255 = white cell, row 0 = top."""
    return cv2.aruco.generateImageMarker(DICT, i, 6)


def face_texture(i, px=1024):
    """Grey picture of one whole 50 mm face, upright in the marker frame (picture up = marker y)."""
    mm = px / CUBE
    img = np.full((px, px), BODY_GREY, np.uint8)

    def square(size, val):
        a, b = round((CUBE - size) / 2 * mm), round((CUBE + size) / 2 * mm)
        img[a:b, a:b] = val
        return a, b

    square(POCKET, BODY_GREY - 8)  # the pocket floor: a slightly darker rim around the sticker
    square(STICKER, 255)
    a, b = square(MARKER, 0)
    img[a:b, a:b] = cv2.resize(marker_bits(i), (b - a, b - a), interpolation=cv2.INTER_NEAREST)
    return img


MJCF = """<!-- The tagged flip cube: 50 mm, origin at the centre, Z = tube axis. Generated by flip_cube_markers.py. -->
<mujoco model="flip_cube_tagged">
  <asset>
    <!-- type="2d": the vt coordinates of the OBJ place each face on its square of the picture.
         MuJoCo does not read the .mtl file, and type="cube" would ignore the vt coordinates. -->
    <texture name="flip_cube" type="2d" file="flip_cube_tagged.png"/>
    <material name="flip_cube" texture="flip_cube" specular="0" shininess="0" reflectance="0"/>
    <mesh name="flip_cube" file="flip_cube_tagged.obj"/>
  </asset>
  <worldbody>
    <body name="flip_cube" pos="0 0 0.025">
      <freejoint/>
      <!-- collision and mass: a box. Set mass and pos to those of your cube and its filling. -->
      <geom name="flip_cube_col" type="box" size="0.025 0.025 0.025" mass="0.037" pos="0 0 0" rgba="0 0 0 0"/>
      <!-- what the cameras see -->
      <geom name="flip_cube_vis" type="mesh" mesh="flip_cube" material="flip_cube" contype="0" conaffinity="0" mass="0"/>
    </body>
  </worldbody>
</mujoco>
"""


def model_arrays(px=1024):
    """The box with one quad per face: picture (2 px x 3 px, 3 x 2 faces), vertices (m), vt, normals, triangles."""
    atlas = np.zeros((2 * px, 3 * px), np.uint8)
    V, UV, N, F = [], [], [], []
    h = CUBE / 2 / 1000.0
    for k, i in enumerate(sorted(FACES)):
        r, c = divmod(k, 3)
        atlas[r * px : (r + 1) * px, c * px : (c + 1) * px] = face_texture(i, px)
        R = marker_rotation(i)
        x, y, n = R[:, 0], R[:, 1], R[:, 2]
        V += [n * h - x * h + y * h, n * h + x * h + y * h, n * h + x * h - y * h, n * h - x * h - y * h]  # TL TR BR BL
        u0, u1 = c / 3, (c + 1) / 3
        v1, v0 = 1 - r / 2, 1 - (r + 1) / 2  # the origin of vt is the bottom left corner of the picture
        UV += [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        N += [n] * 4
        b = 4 * k
        F += [(b, b + 3, b + 2), (b, b + 2, b + 1)]  # counter-clockwise seen from outside
    return atlas, np.array(V), np.array(UV), np.array(N), np.array(F)


def glb_bytes(V, UV, N, F, png):
    """A binary glTF 2.0 file with one textured mesh (the picture is embedded)."""
    pos = V.astype('<f4').tobytes()
    nrm = N.astype('<f4').tobytes()
    tex = np.column_stack([UV[:, 0], 1 - UV[:, 1]]).astype('<f4').tobytes()  # glTF: origin at the top left corner
    idx = F.astype('<u2').tobytes()
    chunks, views, offset = [], [], 0
    for data, target in ((pos, 34962), (nrm, 34962), (tex, 34962), (idx, 34963), (png, None)):
        view = {'buffer': 0, 'byteOffset': offset, 'byteLength': len(data)}
        if target:
            view['target'] = target
        views.append(view)
        data += b'\x00' * (-len(data) % 4)
        chunks.append(data)
        offset += len(data)
    n = len(V)
    doc = {
        'asset': {'version': '2.0', 'generator': 'flip_cube_markers.py'},
        'scene': 0,
        'scenes': [{'nodes': [0]}],
        'nodes': [{'mesh': 0, 'name': 'flip_cube_tagged'}],
        'meshes': [
            {
                'name': 'flip_cube_tagged',
                'primitives': [
                    {'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}
                ],
            }
        ],
        'materials': [
            {
                'name': 'flip_cube',
                'pbrMetallicRoughness': {
                    'baseColorTexture': {'index': 0},
                    'metallicFactor': 0.0,
                    'roughnessFactor': 0.9,
                },
            }
        ],
        'textures': [{'sampler': 0, 'source': 0}],
        'samplers': [{'magFilter': 9728, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'images': [{'bufferView': 4, 'mimeType': 'image/png'}],
        'accessors': [
            {
                'bufferView': 0,
                'componentType': 5126,
                'count': n,
                'type': 'VEC3',
                'min': [round(float(v), 6) for v in V.min(0)],
                'max': [round(float(v), 6) for v in V.max(0)],
            },
            {'bufferView': 1, 'componentType': 5126, 'count': n, 'type': 'VEC3'},
            {'bufferView': 2, 'componentType': 5126, 'count': n, 'type': 'VEC2'},
            {'bufferView': 3, 'componentType': 5123, 'count': F.size, 'type': 'SCALAR'},
        ],
        'bufferViews': views,
        'buffers': [{'byteLength': offset}],
    }
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    binary = b''.join(chunks)
    total = 12 + 8 + len(js) + 8 + len(binary)
    return b''.join(
        [struct.pack('<4sII', b'glTF', 2, total), struct.pack('<I4s', len(js), b'JSON'), js]
        + [struct.pack('<I4s', len(binary), b'BIN\x00'), binary]
    )


def write_model(out_dir, px=1024):
    """The textured box in metres: OBJ + MTL + PNG, the same as GLB, and a small MJCF file that uses the OBJ."""
    os.makedirs(out_dir, exist_ok=True)
    atlas, V, UV, N, F = model_arrays(px)
    ok, png = cv2.imencode('.png', atlas)
    assert ok
    with open(os.path.join(out_dir, 'flip_cube_tagged.png'), 'wb') as f:
        f.write(png.tobytes())
    with open(os.path.join(out_dir, 'flip_cube_tagged.mtl'), 'w', encoding='utf-8') as f:
        f.write('newmtl flip_cube\nKa 1 1 1\nKd 1 1 1\nKs 0 0 0\nillum 1\nmap_Kd flip_cube_tagged.png\n')
    with open(os.path.join(out_dir, 'flip_cube_tagged.obj'), 'w', encoding='utf-8') as f:
        f.write(
            '# The tagged flip cube. Metres, origin at the centre, Z = tube axis. Generated by flip_cube_markers.py.\n'
        )
        f.write('mtllib flip_cube_tagged.mtl\nusemtl flip_cube\n')
        f.writelines('v {:.6f} {:.6f} {:.6f}\n'.format(*v) for v in V)
        f.writelines('vt {:.6f} {:.6f}\n'.format(*t) for t in UV)
        f.writelines('vn {:.0f} {:.0f} {:.0f}\n'.format(*n) for n in N)
        f.writelines('f {0}/{0}/{0} {1}/{1}/{1} {2}/{2}/{2}\n'.format(*(t + 1)) for t in F)
    with open(os.path.join(out_dir, 'flip_cube_tagged.glb'), 'wb') as f:
        f.write(glb_bytes(V, UV, N, F, png.tobytes()))
    with open(os.path.join(out_dir, 'flip_cube_tagged.xml'), 'w', encoding='utf-8') as f:
        f.write(MJCF)


# face: ((column, row) in the net, the cube direction that is up in the picture of that face)
NET = {
    '+Z': ((1, 1), '+Y'),
    '+Y': ((1, 0), '-Z'),
    '-Y': ((1, 2), '+Z'),
    '+X': ((2, 1), '+Y'),
    '-X': ((0, 1), '+Y'),
    '-Z': ((1, 3), '-Y'),
}


def write_net(path, px=400):
    """The unfolded cube seen from outside, +Z in the middle. Each face is drawn as it looks on the real cube."""
    pad = 20
    img = np.full((4 * px + 2 * pad, 3 * px + 2 * pad, 3), 255, np.uint8)
    by_face = {FACES[i][0]: i for i in FACES}
    font = cv2.FONT_HERSHEY_SIMPLEX
    for face, ((c, r), up) in NET.items():
        i = by_face[face]
        n, u = np.array(AX[face], float), np.array(AX[up], float)
        right = np.cross(u, n)
        my = marker_rotation(i)[:, 1]
        turn = {(0, 1): 0, (1, 0): -1, (-1, 0): 1, (0, -1): 2}[(round(my @ right), round(my @ u))]
        y0, x0 = pad + r * px, pad + c * px
        img[y0 : y0 + px, x0 : x0 + px] = cv2.cvtColor(np.rot90(face_texture(i, px), turn).copy(), cv2.COLOR_GRAY2BGR)
        frame = (0, 160, 255) if i in PLATES else (200, 200, 200)
        cv2.rectangle(img, (x0, y0), (x0 + px - 1, y0 + px - 1), frame, 3)
        text = f'id {i}  {face} {"plate" if i in PLATES else "tube"}'
        cv2.putText(img, text, (x0 + 12, y0 + 30), font, 0.8, (0, 200, 255), 2, cv2.LINE_AA)
        for vec, (dx, dy) in ((u, (0, -1)), (-u, (0, 1)), (-right, (-1, 0)), (right, (1, 0))):  # edge labels
            name = [k for k, v in AX.items() if np.allclose(v, vec)][0]
            cx, cy = x0 + px // 2 + dx * (px // 2 - 22), y0 + px // 2 + dy * (px // 2 - 22)
            cv2.putText(img, name, (cx - 18, cy + 8), font, 0.7, (120, 120, 255), 2, cv2.LINE_AA)
    notes = ['flip cube marker layout,', 'every face seen from outside.', '', 'Z = tube axis,']
    notes += ['orange frame = screwed plate.', '', 'Edge labels: cube direction', 'on that side of the face.']
    for k, t in enumerate(notes):
        cv2.putText(img, t, (pad + 2 * px + 25, pad + 2 * px + 60 + 34 * k), font, 0.7, (60, 60, 60), 1, cv2.LINE_AA)
    cv2.imwrite(path, img)


def write_yaml(path):
    import yaml

    d = dict(
        description='Marker layout of the flip cube. Units: mm. Cube frame: origin at the centre, Z = tube axis (the '
        'screwed plates are +Z and -Z), right-handed. Marker frame as in cv2.aruco: x right, y up as printed, '
        'z out of the face; corners TL, TR, BR, BL. Generated by flip_cube_markers.py; do not edit.',
        dictionary=DICT_NAME,
        cube=CUBE,
        marker=MARKER,
        sticker=STICKER,
        pocket=POCKET,
        pocket_depth=POCKET_DEPTH,
        paper_estimate=PAPER,
        marker_plane_from_centre=round(PLANE, 3),
        markers={
            i: dict(
                face=FACES[i][0],
                marker_up=FACES[i][1],
                part='plate' if i in PLATES else 'tube',
                T_cube_marker=np.round(marker_pose(i), 4).tolist(),
                corners=np.round(marker_corners(i), 4).tolist(),
            )
            for i in sorted(FACES)
        },
    )
    with open(path, 'w', encoding='utf-8') as f:
        yaml.safe_dump(d, f, sort_keys=False, default_flow_style=None, width=120)


def check(paths, f_px, out):
    """Draw the cube edges and the marker outlines on photos. Principal point = picture centre, no distortion."""
    tiles = []
    for p in paths:
        im = cv2.imread(p)
        h, w = im.shape[:2]
        K = np.array([[f_px, 0, w / 2], [0, f_px, h / 2], [0, 0, 1]])
        res = estimate_pose(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), K)
        if res is None:
            print(p, 'no markers')
            continue
        T, ids, rms = res
        rv, tv = cv2.Rodrigues(T[:3, :3])[0], T[:3, 3]
        s = CUBE / 2
        cube = np.array([[x, y, z] for x in (-s, s) for y in (-s, s) for z in (-s, s)], float)
        P = cv2.projectPoints(cube, rv, tv, K, None)[0].reshape(-1, 2)
        for a in range(8):
            for b in range(a + 1, 8):
                if np.sum(cube[a] != cube[b]) == 1:
                    cv2.line(im, tuple(np.int32(P[a])), tuple(np.int32(P[b])), (0, 255, 0), 2, cv2.LINE_AA)
        for i in FACES:
            n = T[:3, :3] @ marker_rotation(i)[:, 2]
            if n @ (T[:3, :3] @ marker_pose(i)[:3, 3] + tv) > 0:
                continue  # this face is turned away
            q = cv2.projectPoints(marker_corners(i), rv, tv, K, None)[0].reshape(-1, 2)
            cv2.polylines(im, [np.int32(q)], True, (0, 0, 255), 2, cv2.LINE_AA)
            cv2.line(im, tuple(np.int32(q[0])), tuple(np.int32(q[1])), (255, 0, 255), 5, cv2.LINE_AA)  # the top edge
            c = q.mean(0)
            label = f'{i} {FACES[i][0]}'
            cv2.putText(im, label, (int(c[0]) - 40, int(c[1]) + 10), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 140, 255), 3)
        print(f'{os.path.basename(p)} ids {ids} rms {rms:.2f} px')
        x0, y0 = np.maximum(P.min(0) - 120, 0).astype(int)
        x1, y1 = np.minimum(P.max(0) + 120, [w, h]).astype(int)
        tiles.append(cv2.resize(im[y0:y1, x0:x1], (500, int(500 * (y1 - y0) / (x1 - x0)))))
    if not tiles:
        return
    hh = max(t.shape[0] for t in tiles)
    white = (255, 255, 255)
    row = [cv2.copyMakeBorder(t, 0, hh - t.shape[0], 0, 8, cv2.BORDER_CONSTANT, value=white) for t in tiles]
    cv2.imwrite(out, np.concatenate(row, axis=1))


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    if sys.argv[1:2] == ['write']:
        write_yaml(os.path.join(here, 'flip_cube_markers.yaml'))
        write_model(os.path.join(here, 'model'))
        write_net(os.path.join(here, 'tags', 'flip_cube_net.png'))
        docs = os.path.join(here, '..', '..', '..', 'docs', 'assets', 'flip-cube')
        if os.path.isdir(docs):  # in the repository: the same picture for the documentation page
            write_net(os.path.join(docs, 'layout.png'))
    elif sys.argv[1:2] == ['check'] and '--f' in sys.argv:
        args = sys.argv[2:]
        f_px = float(args[args.index('--f') + 1])
        out = args[args.index('--out') + 1] if '--out' in args else 'flip_cube_check.jpg'
        check([a for a in args if a.lower().endswith(('.jpg', '.jpeg', '.png')) and a != out], f_px, out)
    else:
        print(__doc__)
