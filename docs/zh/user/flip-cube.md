# 翻转方块

翻转方块是一个 3D 打印的 50 mm 方块，用来做推动和翻面的任务。它可以打开，里面放什么决定它的重量和重心。六个面各贴一张 ArUco 标记，相机由此知道哪个面朝上、方块在哪里。目录 `hardware/objects/flip_cube/` 里有打印文件、贴纸、标记布局和位姿估计代码，以及给仿真用的带贴图模型。

![贴好标记的方块，以及它的零件：两块盖板、方筒、两个托盘和八颗螺钉](../../assets/flip-cube/parts.jpg)

## 文件

| `hardware/objects/flip_cube/` 下的路径 | 内容 |
| --- | --- |
| `stl/` | 各个版本的打印件。 |
| `flip_cube_cq.py` | CAD 源文件（CadQuery），`stl/` 里的文件由它生成。 |
| `tags/flip_cube_tags_A4.pdf`、`tags/flip_cube_tags_A4_compact.pdf` | 贴纸。 |
| `tags/flip_cube_net.png` | 方块的展开图，每张标记都画在它的位置上。 |
| `flip_cube_tags.py` | 生成贴纸。 |
| `flip_cube_markers.py` | 标记布局、检测、方块位姿，以及生成下面几个文件的命令。 |
| `flip_cube_markers.yaml` | 数据形式的布局：每张标记所在的面、方向、变换和角点。 |
| `model/flip_cube_tagged.obj`、`.mtl`、`.png` | 把标记做成贴图的方块（一个长方体）。单位是米。 |
| `model/flip_cube_tagged.glb` | 同一个模型，单文件。 |
| `model/flip_cube_tagged.xml` | 使用这个 OBJ 的 MuJoCo 模型。 |

## 方块坐标系

原点在方块中心。Z 轴是方筒的轴线，所以两块盖板是 +Z 面和 -Z 面。右手系。方筒的四个侧面完全一样，两块盖板也一样，哪个侧面是 +X 由标记决定：贴 2 号标记的那个侧面就是 +X。

本页和 `flip_cube_markers.py` 里的长度单位是毫米，`model/` 里的模型文件用米。

## 打印

| 零件 | 数量 | 打印方向 | 说明 |
| --- | --- | --- | --- |
| 方筒 tube | 1 | 立着打，轴线朝上。 | 四个侧面。内腔四角各有一根圆立柱，螺钉拧在立柱里。 |
| 盖板 plate | 2 | 外表面朝上。 | 顶面和底面，各用四颗 M3 螺钉。拆任意一块都能打开方块。 |
| 托盘 tray2 | 0 到 2 | 开口朝上。 | 2 × 2 格的托盘。两个叠起来填满内腔，一共八格。 |
| 托盘 tray3 | 0 到 4 | 开口朝上。 | 3 × 3 个圆孔的托盘，放 10 mm 的球。 |

所有零件都不需要支撑，也没有哪个带贴纸凹槽的面贴着热床。

盖板有两种，方筒有三种，各选一种。方筒和盖板要同一类：文件名要么都带 `_cap`，要么都不带。

| 盖板 | 螺钉 | 盖板厚 | 方筒高 | 内腔 |
| --- | --- | --- | --- | --- |
| `flip_cube_plate.stl` | M3 沉头 | 3 | 44 | 44 × 44 × 44 |
| `flip_cube_cap_plate.stl` | M3 杯头或盘头，头部不超过 Ø6 × 3 | 5 | 40 | 44 × 44 × 40 |

| 方筒 | 螺钉怎么固定 | 还需要 |
| --- | --- | --- |
| `flip_cube_tube.stl`、`flip_cube_cap_tube.stl` | 每根立柱两端各一个 M3 热熔螺母（孔 Ø4.6）。 | 8 个外径 5 的热熔螺母。 |
| `flip_cube_nut_tube.stl`、`flip_cube_cap_nut_tube.stl` | 每根立柱两端各有一个六角螺母槽，螺母从内腔一侧推进去。 | 8 个 M3 六角螺母。 |
| `flip_cube_tap_tube.stl`、`flip_cube_cap_tap_tube.stl` | Ø2.8 的孔，螺钉直接拧进塑料。 | 不需要别的。用尼龙螺钉时，先用一颗钢制 M3 螺钉把每个孔拧一遍。 |

托盘用 `flip_cube_tray2.stl` 或 `flip_cube_cap_tray2.stl`（两者只是高度不同），`flip_cube_tray3.stl` 两种盖板通用。

其他尺寸：外棱圆角 1.5，壁厚 3，螺钉轴线离相邻两个外表面各 5。每个面有一个 35 × 35 × 0.4 的贴纸凹槽，所以方块是靠 7.5 宽的一圈塑料立在桌面上的，纸碰不到桌面。

要改尺寸，改 `flip_cube_cq.py` 开头 `P` 里的参数，再运行脚本：

```bash
pip install cadquery
python hardware/objects/flip_cube/flip_cube_cq.py            # 写出 stl/
python hardware/objects/flip_cube/flip_cube_cq.py --step     # 另外每个版本写一个 STEP 装配体
```

## 往里面放东西

- **tray2：** 每格约 6.7 cm³（杯头盖板版约 6.1 cm³）。有的格子装、有的格子空，重心就偏了。
- **tray3：** 每个孔放一颗 10 mm 的球，这个尺寸的钢球约 4.1 g。内腔能叠四层，杯头盖板版叠三层，三层时顶上还空约 7 mm。
- 托盘和内腔壁之间留了 0.5 mm 间隙。取托盘时把另一块盖板也拆掉，从那一侧顶出来。
- 松动的东西用可重复使用的蓝丁胶固定，免得方块翻面时在里面乱动。

用 PLA 打印、八颗尼龙螺钉的杯头版方块，空的时候重 37 g。两个 tray2 里只在下面一个放 32 颗 8 mm 钢球时重 123 g，重心离中心约 6 mm（按零件算的，没有实测）。

## 贴标记

标记是 ArUco `DICT_4X4_50` 字典的 0 到 5 号，黑色方块边长 30 mm。一张贴纸是 34.5 mm 的白色方块，标记在正中。

1. 把两份贴纸中的一份按 100 % 打印（“实际大小”，不要“适应页面”），用尺子量一下页面上的 100 mm 标尺。
2. 沿灰线裁开。白边要留着，检测靠它。
3. 按下表贴。标记的“上边”就是它在贴纸页面上朝上的那条边。

| 编号 | 面 | 零件 | 标记的上边朝向 |
| --- | --- | --- | --- |
| 0 | +Z | 盖板 | +Y，也就是贴 4 号的侧面 |
| 1 | -Z | 盖板 | +X，也就是贴 2 号的侧面 |
| 2 | +X | 方筒 | +Z，也就是贴 0 号的盖板 |
| 3 | -X | 方筒 | -Z，也就是贴 1 号的盖板 |
| 4 | +Y | 方筒 | -Z，也就是贴 1 号的盖板 |
| 5 | -Y | 方筒 | -Z，也就是贴 1 号的盖板 |

从贴 0 号的盖板往下看，四个侧面按逆时针依次是 2、4、3、5 号。先在一块盖板上贴 0 号，再任选一个侧面贴 2 号，其余的就都定了。下图里每个面都是从外面看的样子，边上的字是那一侧对应的方块方向。

![方块的展开图和六张标记](../../assets/flip-cube/layout.png)

- 用哑光纸。不要在标记上再贴透明胶带或覆膜，反光会影响检测。
- 纸加胶的总厚度要小于凹槽深度（0.4 mm）。这样方块是塑料着地，贴纸不改变摩擦。
- 只判断哪个面朝上时，每个面上的编号对了就够。要算方块位姿时，方向也必须对。
- 每个方块都按同一种贴法贴，这样装了不同东西的方块外观完全一样。

## 在图像里找到方块

`flip_cube_markers.py` 需要 numpy 和 OpenCV，两者都在依赖组 `robot` 里。

```python
import sys

import cv2

sys.path.insert(0, 'hardware/objects/flip_cube')
from flip_cube_markers import estimate_pose, up_face

gray = cv2.imread('picture.jpg', cv2.IMREAD_GRAYSCALE)
found = estimate_pose(gray, K, dist)  # K：3 x 3 相机矩阵；dist：畸变系数，或 None
if found:
    T_cam_cube, ids, rms = found  # 4 x 4 变换（mm）、用到的编号、重投影误差（像素）
    top = up_face(R_world_cam @ T_cam_cube[:3, :3])  # 朝上那个面的编号（世界坐标系 z 朝上）
```

| 名称 | 作用 |
| --- | --- |
| `FACES` | 布局：每个编号所在的面和上边的方向。布局只写在这一处。 |
| `marker_pose(i)`、`marker_corners(i)` | 标记到方块的变换，以及四个角点在方块坐标系里的坐标。 |
| `board()` | 六张标记组成的 `cv2.aruco.Board`。 |
| `detect(gray)` | 角点和编号，带下面说的修正。 |
| `estimate_pose(gray, K, dist)` | 用看得到的所有标记估计方块位姿。 |
| `up_face(R_world_cube)` | 朝上那个面的编号。 |

要核对一个实物方块是不是按布局贴的，给它拍几张照片，然后运行：

```bash
uv run --group robot python hardware/objects/flip_cube/flip_cube_markers.py check photo1.jpg photo2.jpg --f 1850 --out check.jpg
```

`--f` 是以像素为单位的焦距。命令把方块和标记画在照片上，并打印重投影误差。贴错面或者转了方向的标记，误差会有几百像素。

> **贴纸的轮廓也会被读成标记。** 白边只有 2.25 mm，比标记的一个码元（5 mm）窄。所以整张贴纸在深色方块上的轮廓也能解出同一个编号，`cv2.aruco` 有时返回的就是这个大一圈的方框。`detect()` 会检查这一点，返回 30 mm 的标记本身。用自己的检测代码时，要检查方框的大小。

标记平面离中心 24.7 mm：凹槽深 0.4，纸和胶按 0.1 计。

## 在 MuJoCo 里使用

`model/flip_cube_tagged.xml` 是一个完整的小模型。把它的 `asset` 条目和 body 抄到自己的场景里：

```xml
<asset>
  <texture name="flip_cube" type="2d" file="flip_cube_tagged.png"/>
  <material name="flip_cube" texture="flip_cube" specular="0" shininess="0" reflectance="0"/>
  <mesh name="flip_cube" file="flip_cube_tagged.obj"/>
</asset>
<worldbody>
  <body name="flip_cube" pos="0 0 0.025">
    <freejoint/>
    <geom name="flip_cube_col" type="box" size="0.025 0.025 0.025" mass="0.037" pos="0 0 0" rgba="0 0 0 0"/>
    <geom name="flip_cube_vis" type="mesh" mesh="flip_cube" material="flip_cube" contype="0" conaffinity="0" mass="0"/>
  </body>
</worldbody>
```

- 长方体 geom 负责碰撞和质量。把 `mass` 改成你的方块的质量，把 `pos` 改成它的重心。
- 网格 geom 是相机看到的东西，它的坐标系就是方块坐标系。
- 贴图要用 `type="2d"`，这样 MuJoCo 按 OBJ 文件里的 `vt` 坐标把每个面贴到位。`type="cube"` 不看这些坐标，得到的方块是错的。MuJoCo 也不读 `.mtl` 文件。

![MuJoCo 渲染出的模型，从两个相对的角看](../../assets/flip-cube/mujoco.jpg)

这个模型只是一个长方体：没有圆角、凹槽和螺钉，标记画在外表面上，比实物的标记高 0.3 mm。

## 重新生成文件

改了 `FACES` 或者 `flip_cube_markers.py` 里的某个尺寸之后：

```bash
uv run --group robot python hardware/objects/flip_cube/flip_cube_markers.py write   # YAML 文件、model/ 和展开图
uv run --group robot python hardware/objects/flip_cube/flip_cube_tags.py            # 贴纸
uv run --group robot pytest tests/robot/test_flip_cube.py tests/test_flip_cube.py
```

## 局限

- 目前打印并在用的是：杯头盖板、一种杯头版方筒和托盘。其余文件只检查过是尺寸正确的封闭实体，没有打印过。
- 间隙是按一台打印机和 PLA 调的。托盘太紧或太松时，改 `tray_gap` 和 `tray_boss_gap`。
- 用模型生成的图像估计位姿，在 26 cm 的距离上误差在 0.5° 和 3 mm 以内。实物照片上的精度取决于相机标定，没有用基准测量过。
- 标记在画面里很小时，中心位置稳定，但朝向可能翻转。只看到一张标记时，编号和位置比朝向可信。
- 目录里没有这个方块的 Fusion 设计文件。
