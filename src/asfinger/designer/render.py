"""Pictures of a built tool, drawn with MuJoCo from its `ipush_tool.xml`: the views a person or a vision model looks
at to judge a design. Needs the packages mujoco and pillow, and an off-screen OpenGL (set MUJOCO_GL=egl or osmesa on a
machine without a display).

    from asfinger.designer.render import render_views
    render_views('out/spoon/ipush_tool.xml', 'out/spoon/views')    # use.png, use_side.png, iso.png, wrist.png, sheet.png

`use` and `use_side` show the tool in its working pose (the frame W_use of the config: TCP at the origin, +Z up) over
a table that it rests on. The other views show it standing on its mount face.
"""

import os

# name -> (azimuth, elevation) of a free camera that looks at the middle of the tool; the tool stands on its mount
# face, flange axis up
VIEWS = {'iso': (-55, -22), 'side': (-90, 0), 'top': (-90, -89), 'front': (0, -10)}
# the same for the working pose: the tool points to +X in the frame W_use, and the plane of the rod tilt is its
# X-Z plane, so (90, 0) looks at it square on with the tool pointing to the right
USE_VIEWS = {'use': (125, -18), 'use_side': (90, -4)}


def _spec(xml_path, width, height):
    import mujoco

    spec = mujoco.MjSpec.from_file(xml_path)
    spec.visual.global_.offwidth = max(width, 640)
    spec.visual.global_.offheight = max(height, 480)
    spec.visual.headlight.ambient = [0.42, 0.42, 0.42]
    spec.visual.headlight.diffuse = [0.55, 0.55, 0.55]
    spec.visual.headlight.specular = [0.1, 0.1, 0.1]
    spec.visual.quality.shadowsize = 4096
    spec.visual.map.znear = 0.005
    spec.add_texture(
        name='sky',
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        rgb1=[0.97, 0.97, 0.98],
        rgb2=[0.86, 0.88, 0.91],
        width=256,
        height=1536,
    )
    spec.worldbody.add_light(pos=[0.25, -0.35, 0.6], dir=[-0.35, 0.5, -0.8], diffuse=[0.5, 0.5, 0.5], castshadow=False)
    return spec


def _bounds(model, data, collision):
    """The box around what is drawn, to aim the free camera."""
    import mujoco
    import numpy as np

    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for g in range(model.ngeom):
        if model.geom_group[g] != (3 if collision else 1):
            continue
        c, r = data.geom_xpos[g], model.geom_rbound[g]
        if model.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
            mid = model.geom_dataid[g]
            v = model.mesh_vert[model.mesh_vertadr[mid] : model.mesh_vertadr[mid] + model.mesh_vertnum[mid]]
            w = v @ data.geom_xmat[g].reshape(3, 3).T + c
            lo, hi = np.minimum(lo, w.min(0)), np.maximum(hi, w.max(0))
        else:
            lo, hi = np.minimum(lo, c - r), np.maximum(hi, c + r)
    return lo, hi


def _scene(xml_path, width, height, collision=False, work=False):
    """(model, data, lo, hi) of the tool standing on its mount face, or with `work` in its working pose on a table.
    None when `work` is asked for and the tool has no frame W_use."""
    import mujoco
    import numpy as np

    spec = _spec(os.path.abspath(xml_path), width, height)
    if work:
        site = next((s for s in spec.sites if s.name == 'W_use'), None)
        if site is None:
            return None
        # the root body takes the pose that puts W_use on the world frame
        R = np.zeros(9)
        mujoco.mju_quat2Mat(R, np.array(site.quat, dtype=float))
        R = R.reshape(3, 3).T
        body = spec.bodies[1]
        quat = np.zeros(4)
        mujoco.mju_mat2Quat(quat, R.flatten())
        body.quat, body.pos = quat, -R @ np.array(site.pos, dtype=float)
    model = spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    lo, hi = _bounds(model, data, collision)
    if work:
        # the table: a slab under the lowest point of the tool (the TCP itself is at height 0)
        z = min(float(lo[2]), 0.0)
        spec.worldbody.add_geom(
            name='table',
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=[0.26, 0.2, 0.004],
            pos=[float((lo[0] + hi[0]) / 2), 0, z - 0.004],
            rgba=[0.80, 0.74, 0.64, 1],
            contype=0,
            conaffinity=0,
            group=1,
        )
        model = spec.compile()
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
    return model, data, lo, hi


def render_views(
    xml_path, out_dir, views=('use', 'use_side', 'iso', 'wrist'), width=960, height=720, collision=False, sheet=True
):
    """Write one PNG per view into `out_dir` and return their paths. `use` and `use_side` show the working pose
    over a table, `wrist` is the picture of the main camera of the phone (left out when the tool has no camera).
    `collision=True` draws the collision primitives instead of the printed shape. `sheet` adds sheet.png with all
    views side by side."""
    import mujoco
    from PIL import Image

    opt = mujoco.MjvOption()
    opt.sitegroup[:] = 0
    if collision:
        opt.geomgroup[:] = 0
        opt.geomgroup[3] = 1

    os.makedirs(out_dir, exist_ok=True)
    out, images = {}, []
    for work in (True, False):
        names = [v for v in views if (v in USE_VIEWS) == work]
        scene = _scene(xml_path, width, height, collision, work) if names else None
        if scene is None:
            continue
        model, data, lo, hi = scene
        centre, size = (lo + hi) / 2, float(((hi - lo) ** 2).sum() ** 0.5)
        with mujoco.Renderer(model, height, width) as renderer:
            for name in names:
                if name == 'wrist':
                    cid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_CAMERA, 'C_main')
                    if cid < 0:
                        continue
                    renderer.update_scene(data, camera=cid, scene_option=opt)
                else:
                    cam = mujoco.MjvCamera()
                    cam.type = mujoco.mjtCamera.mjCAMERA_FREE
                    cam.lookat[:] = centre
                    cam.distance = 1.25 * size
                    cam.azimuth, cam.elevation = (USE_VIEWS if work else VIEWS)[name]
                    renderer.update_scene(data, camera=cam, scene_option=opt)
                img = Image.fromarray(renderer.render())
                path = os.path.join(out_dir, f'{name}.png')
                img.save(path)
                out[name] = path
    for name in views:  # the sheet in the order that was asked for
        if name in out:
            images.append(Image.open(out[name]))
    if sheet and images:
        cols = 2 if len(images) > 1 else 1
        rows = (len(images) + cols - 1) // cols
        page = Image.new('RGB', (cols * width, rows * height), (255, 255, 255))
        for i, img in enumerate(images):
            page.paste(img, ((i % cols) * width, (i // cols) * height))
        path = os.path.join(out_dir, 'sheet.png')
        page.save(path)
        out['sheet'] = path
    return out
