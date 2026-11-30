# 坐标系

坐标系是这个工具对外的接口。机械臂法兰、TCP、手机和每个相机，都是同一棵树里有名字的坐标系。每种输出都带着它们的位姿，所以机器人程序、仿真和打印出来的零件用的是同一套数。

## 约定

- 每个坐标系有父坐标系、位置和旋转。根坐标系写 `"parent": null`。
- 位姿把子坐标系里的坐标变到父坐标系：`x_parent = R · x_child + p`。
- 位置单位毫米。四元数是 `[w, x, y, z]`，和 MuJoCo 的顺序一样。
- 所有输出里的位姿都写成位置加四元数。

## 坐标系的写法

```json
"R_rod": {"parent": "F_tool", "pos": ["rod_x", 0, 0], "rot": {"axis": [0, 1, 0], "deg": "rod_tilt"},
          "module": "rod", "desc": "Rod axis at the adapter face; +Z along the rod toward the tip."}
```

`module` 把坐标系归到某一组，选项可以整组关掉。`desc` 是说明文字。

### 旋转的写法

| 写法 | 含义 |
| --- | --- |
| `{"axis": [x, y, z], "deg": a}` | 绕某根轴转 `a` 度。角度是参数时用它最方便。 |
| `{"quat": [w, x, y, z]}` | 四元数。 |
| `{"xyaxes": [x0, x1, x2, y0, y1, y2]}` | 子坐标系的 X 轴和 Y 轴在父坐标系里的方向。 |
| `{"mat": [9 个数]}` | 旋转矩阵，按行写。它的各列是子坐标系的轴在父坐标系里的方向。 |
| 上面几种组成的列表 | 按顺序依次旋转，每一步都在上一步得到的坐标系里进行。 |

### 位置取自另一个坐标系

坐标系的原点可以取另一个坐标系里的一个点。这个点还可以沿某个方向滑动，直到碰到一个平面。

```json
"J_foot": {"parent": "F_tool",
           "pos_from": {"frame": "S_mount", "pos": [0, 0, "-plate_t/2"], "dir": [-1, 0, 0],
                        "until": {"frame": "F_tool", "axis": "x", "value": "beam_x"}}}
```

这个坐标系从 `S_mount` 下方的一个点出发，沿 `S_mount` 的 −X 方向移动，直到它在 `F_tool` 里的 X 坐标等于 `beam_x`。写 `"use": "xy"` 时只有这两个坐标取自这个点，其余的取 `pos`。不写 `dir` 和 `until` 时，原点就是这个点本身。默认配置就是这样给出 `J_foot` 的：从 `S_mount` 沿支撑板向下 `spine_L`，即 `"pos_from": {"frame": "S_mount", "pos": ["-spine_L", 0, "-plate_t/2"]}`。

### 朝向取自几个方向

`z_from` 把 Z 轴定为几个方向之和，这些方向各自在别的坐标系里给出。两个方向相加得到的是它们的角平分线。`x_hint` 让 X 轴尽量靠近某个方向。

```json
"J_bend": {"parent": "F_tool", "pos_from": {"frame": "J_foot"},
           "z_from": [{"frame": "F_tool", "dir": [0, 0, 1]}, {"frame": "S_mount", "dir": [1, 0, 0]}],
           "x_hint": {"frame": "F_tool", "dir": [0, 1, 0]}}
```

## 求解坐标系

求解坐标系不写固定位姿，只写设计意图（`solve`）。位姿由求解器算出来，存在配置的 `result` 里。

```json
"P_phone": {"parent": "F_tool",
            "solve": {"type": "coplanar_look_at", "target": "T_tcp", "axis_frame": "R_rod", "camera": "C_main",
                      "plane_angle_from": {"point": {"frame": "S_mount", "pos": ["-spine_L", 0, "-plate_t/2"]},
                                           "on": {"frame": "F_tool", "axis": "x", "value": "beam_x"}},
                      "v_n": "v_n", "distance_mm": "distance", "image_up": "away_from_flange"},
            "result": {"pos": [...], "quat": [...], "solve_hash": "18a43136b678"}}
```

目前只有一种求解器 `coplanar_look_at`。它摆放手机时满足：

- `camera` 的光轴落在法兰轴线和杆轴线所在的平面内；
- 光轴和法兰轴线的夹角是给定的 `plane_angle_deg`，或者由求解器求出（`plane_angle_from`，见下文）；
- `target` 出现在画面水平方向的正中，高度是 `v_n`（−1 是底边，0 是中心，+1 是顶边）；
- 镜头到 `target` 的距离是 `distance_mm`；
- 画面的上方朝向法兰或背向法兰（`image_up`：`toward_flange` 或 `away_from_flange`）。

`camera` 必须是求解坐标系的直接子坐标系。

### 手机角度由支撑条长度求出

默认配置里手机角度不是输入。`plane_angle_from` 给出手机上一个固定的点和一个平面，求解器转动手机，直到这个点落在平面上。默认配置里，这个点是支撑条的下端：从 MagSafe 中心 `S_mount` 沿支撑板向下 `spine_L`；平面是竖梁的竖直中面（`F_tool` 里 `x = beam_x`）。所以：

- **输入：** `rod_L`、`rod_tilt`、`mount_rot`、`v_n`、`distance` 和支撑条长度 `spine_L`。
- **求解得到：** 手机角度（编辑器里显示为“手机安装面角度”），以及随之确定的竖梁高度（`J_foot` 在工具侧端面以上的高度，编辑器里显示为“竖梁高度”）。

不管杆长和倾角怎么改，支撑条长度不变，竖梁始终立在底座上，变的只是支撑板的角度和竖梁的高度。求解器在杆的方向到 90° 之间找角度；在这个范围里，杆越长、倾角越大，角度就越大，所以解是唯一的。默认配置求出的仍然是 55.14°。

如果 90° 以内找不到能让支撑条接上竖梁的角度（杆很长、倾角又大），或者竖梁会低于工具侧端面以上 `plate_t`（杆太短），就有一条检查不通过。提示里会给出：其它参数不变时，`rod_L`、`rod_tilt`、`distance`、`spine_L` 各自可以取的范围。编辑器还会给这几个滑条的轨道上色：绿色可以求解，红色不行。这个颜色只看坐标系和检查，不含干涉规则。

生成时用的始终是存着的 `result`。生成器会把求解器输入的哈希和存着的哈希比一下。两者不同，说明结果已经过期，生成器给出警告，但不会替换结果。

> **结果过期会得到错误的几何。** 这时手机、支架和检查用的是旧位姿，杆用的却是新参数。只要改了求解器用到的参数（杆、末端、相机位置，以及 `spine_L`、`beam_x`、`v_n`、`distance`），就要加 `--resolve`。

`--resolve` 让求解器重新算一遍。不带 `--set` 和 `--option` 时，新结果还会写回配置文件。网页编辑器每次都重新求解。

## 默认工具的坐标系

默认配置 `iphone17pro_default.json` 的坐标系树：

```text
F_robot                 机械臂法兰，按机械臂自己的定义（根）
├── F_adapter           安装转接件机械臂一侧端面的中心（位姿和 F_robot 相同）
│   └── F_adapter_tool  安装转接件工具一侧端面的中心
└── F_mount             推杆底座安装面的中心
    └── F_tool          底座板朝工具一侧的面
        ├── R_rod       杆的轴线，+Z 指向末端
        │   └── T_tip   杆端面的中心
        │       └── T_tcp   末端的顶点，接触参考点
        ├── P_phone     手机（求解）
        │   ├── C_main、C_ultrawide、C_tele、C_front   相机，MuJoCo 约定
        │   ├── C_cv、C_ultrawide_cv、C_tele_cv、C_front_cv   同样的相机，OpenCV 约定
        │   ├── B_back、S_lidar、L_flash   背面玻璃、激光雷达、闪光灯
        │   └── S_mount  支撑板上的 MagSafe 中心
        └── J_foot、J_bend   底座和手机支架之间支撑结构上的点
```

| 坐标系 | 定义 |
| --- | --- |
| `F_robot` | 原点在法兰面上，+Z 指向法兰外。对 reBot Arm B601-RS 来说，它就是 Seeed URDF 里的 `link6`（第 6 关节的转子端面）。 |
| `F_adapter` | 安装转接件机械臂一侧端面的中心，位姿和 `F_robot` 相同。 |
| `F_adapter_tool` | 安装转接件工具一侧端面的中心：在 `F_robot` 上方 `adapter_h` 处（沿 Z），坐标轴和 `F_adapter` 相同。G1 腕部转接件也有这样一对坐标系：`F_g1_adapter` 和 `F_g1_adapter_tool`。不用转接件时，模型里没有这两个坐标系。 |
| `F_mount` | 推杆底座安装面的中心。在 `F_robot` 上方 `adapter_h` 处（沿 Z），再绕 Z 转 `mount_rot`。+X 指向杆倾斜的那一侧。它和转接件工具一侧端面同一个原点。不用转接件时 `adapter_h` 为 0，原点就是机械臂法兰端面的中心。 |
| `R_rod` | 杆的轴线，在底座板朝工具一侧的面上、`rod_x` 处，再绕 Y 转 `rod_tilt`。不管倾角多少，轴线都经过 `F_mount` 的原点（见下文）。 |
| `T_tcp` | 半球形末端的顶点。+Z 是杆的方向。 |
| `P_phone` | 即 [iMuninn](https://imuninn.projects.weijinqi.com/parameter-definition/) 的 `device` 坐标系：显示区的中心，在前玻璃外表面上。+X 指向右边缘，+Y 指向顶部（有相机的那一端），+Z 指向屏幕外。 |
| `C_main` | 主摄，MuJoCo 约定：看向 −Z，+X 是画面右方，+Y 是画面上方。手机是横屏。 |
| `C_cv` | 同一个相机，OpenCV 约定：+Z 向前，+Y 是画面下方。 |

推杆底座上的螺钉孔是在 `F_robot` 里切的。改 `mount_rot` 时，孔始终对着法兰或转接件的孔位，转的是孔上面的推杆。

### 杆轴经过安装面的中心

杆轴始终经过 `F_mount` 的原点，也就是推杆底座安装面的中心。所以 `rod_x` 不是输入，而是 `base_t·tan(rod_tilt)`；改 `rod_tilt` 时，杆绕这个点转。不用转接件时，这个点也是机械臂法兰端面的中心；用转接件时，它是转接件工具一侧端面的中心，比机械臂法兰高 `adapter_h`。

改 `rod_L` 时，末端沿杆移动，求解器随后重新摆放手机，让相机看向新的 TCP。

具体数值用 `asfinger frames <配置>` 或 `Model.root_to('T_tcp')` 得到。默认配置里，`T_tcp` 在 `F_robot` 里的位置是 (−97.97, 0, 178.70) mm。

> **打印出来的推杆不一样。** 2026-11-08 打印的推杆 `rod_x` 是 7.89 mm，杆轴离安装面中心 2.12 mm，`T_tcp` 在 (−100.09, 0, 178.70) mm。机械臂用的工具文件（`calibration/tool_ip17pro_print.yaml`）和[实物坐标系表](robot-calibration.md#推杆实物的坐标系)描述的是这个打印件。

### 手机坐标系的已知局限

- **`C_front` 是估计值。** Apple 只给了灵动岛区域的尺寸，没有给前置镜头的位置。这个坐标系放在该区域右侧圆头的中心。轴的朝向沿用 iMuninn：图像旋转角在 iPhone 17 Pro 上实测过，轴向还没有用标定板核对。要用它，先在自己的手机上量一下。
- **支架落在 MagSafe 圆心上。** 手机靠 MagSafe 吸在支架上，所以 `S_mount` 在 MagSafe 圆心（`magsafe_x`、`magsafe_y`）的正后方，而不是 `P_phone` 的正后方。iPhone 17 Pro 的 MagSafe 圆心在显示区中心下方 2.735 mm。
- **`S_lidar` 和 `L_flash`**：它们高出背面玻璃多少，图纸上没有标，这里假定和镜头玻璃一样高。
- **`back_to_mount` 跟手机壳有关。** 它是手机背面到支撑板的距离，也就是手机壳背面的厚度。3.25 mm 是在一个 iPhone 17 Pro 手机壳上量出来的。请量自己的手机壳并修改这个参数。数值不对，所有相机坐标系都会沿手机法线方向偏移。
- 手机尺寸和镜头位置取自 Apple 提供给配件厂商的尺寸图，经 iMuninn 的手机数据读出。`bump_h` 是镜头玻璃高出背面的高度，即镜头平台加镜头玻璃（iPhone 17 Pro 为 4.43 mm，已在真机上核对）。相机坐标系在镜头的外表面上，不在镜头的光学中心。
- 手机的外形和 iMuninn 的 glb 画法一致：圆角的机身外轮廓，加上每个后置镜头窗口一个圆柱，高到镜头玻璃。圆角半径（`corner_r`，短边的 0.15 倍）是估计值，因为 Apple 的尺寸图没有标注它。镜头平台、LiDAR 窗口、按键和 MagSafe 圆环都没有画。
