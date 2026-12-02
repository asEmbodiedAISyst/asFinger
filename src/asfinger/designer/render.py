"""Pictures of a built tool, drawn with MuJoCo from its `ipush_tool.xml`: the views a person or a vision model looks
at to judge a design. Needs the packages mujoco and pillow, and an off-screen OpenGL (set MUJOCO_GL=egl or osmesa on a
machine without a display).

    from asfinger.designer.render import render_views
    render_views('out/spoon/ipush_tool.xml', 'out/spoon/views')    # iso.png, side.png, top.png, wrist.png, sheet.png
"""

import os

# name -> (azimuth, elevation) of a free camera that looks at the middle of the tool; the tool stands on its mount
# face, flange axis up
VIEWS = {'iso': (-55, -22), 'side': (-90, 0), 'top': (-90, -89), 'front': (0, -10)}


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


def render_views(
    xml_path, out_dir, views=('iso', 'side', 'top', 'wrist'), width=960, height=720, collision=False, sheet=True
):
    """Write one PNG per view into `out_dir` and return their paths. `wrist` is the picture of the main camera of the
    phone (left out when the tool has no camera). `collision=True` draws the collision primitives instead of the
    printed shape. `sheet` adds sheet.png with all views side by side."""
    import mujoco
    import numpy as np
    from PIL import Image

    spec = _spec(os.path.abspath(xml_path), width, height)
    model = spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    opt = mujoco.MjvOption()
    opt.sitegroup[:] = 0
    if collision:
        opt.geomgroup[:] = 0
        opt.geomgroup[3] = 1

    # the box around what is drawn, to aim the free camera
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
    centre, size = (lo + hi) / 2, float(np.linalg.norm(hi - lo))

    os.makedirs(out_dir, exist_ok=True)
    out, images = {}, []
    with mujoco.Renderer(model, height, width) as renderer:
        for name in views:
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
                cam.azimuth, cam.elevation = VIEWS[name]
                renderer.update_scene(data, camera=cam, scene_option=opt)
            img = Image.fromarray(renderer.render())
            path = os.path.join(out_dir, f'{name}.png')
            img.save(path)
            out[name] = path
            images.append(img)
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
