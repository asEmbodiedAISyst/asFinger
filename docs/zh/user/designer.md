# 用一句话设计工具

asFinger 设计器把一句话的需求或一张图片变成可以打印、可以仿真的工具：勺子、叉子、铲子、铲斗、钩子，或者一个简单的自定义工具头，装在一根杆上，用手机做腕部相机。语言模型读需求，说明用哪些部件、工具怎么用；程序据此给工具定形、生成并检查。这一页说明设计器的三种用法、规则和局限。

这个功能还是原型。把工具装上机械臂之前，请先看图片和打印件。

## 三种用法

| 用法 | 适合 | 模型 | 需要 |
|---|---|---|---|
| [网页](#在网页上) | 不装任何东西，先试一试 | 你自己的聊天模型或智能体：复制提示词，粘贴回复 | 浏览器 |
| [命令 `asfinger design`](#在命令行上) | 脚本、批量设计、MuJoCo 图片 | 你自己的 API 密钥、本地模型或聊天窗口 | `asfinger` 包 |
| [插件](#在聊天程序或智能体里) | Claude、ChatGPT、DeepSeek 客户端、IDE 智能体 | 那个程序自带的模型 | `asfinger[mcp]` 包 |

三种用法运行的是同一个程序、同一套规则，得到的文件也相同。

## 工作方式

模型不画工具。它写一份简表（brief）：一个 JSON 对象，从目录里选载体、安装转接件、相机和工具头，并说明工具怎么用。

```json
{
  "name": "soup_spoon_ur5e",
  "carrier": "ur5e",
  "camera": "iphone17pro",
  "tool": "spoon",
  "params": {"rod_L": 170, "spoon_w": 50, "spoon_depth": 16, "use_flange": 75, "use_attack": 0, "load_N": 2},
  "match": "exact",
  "summary": "A deep spoon on a 170 mm rod for a UR5e. The bowl is level while the arm holds it.",
  "assumptions": ["The request gave no length: 170 mm keeps the bowl clear of the wrist."]
}
```

然后程序做这几步：

1. 把简表和目录对照：各个 id、参数范围、载体能用的转接件。
2. 把简表写进配置 `hardware/configs/tool_rod.json` 的一份副本，求解坐标系。
3. 选定简表没有给出的数值，见[程序推导的数值](#程序推导的数值)。
4. 运行配置里的[检查与干涉规则](checks.md)，其中包括工作姿态和强度的规则。然后生成实体，再测试打印件是不是一个整体、放不放得进打印机（256 × 256 × 256 mm）、对机械臂来说是否太重。
5. 把每条错误发回给模型，由模型修改简表。默认最多四轮。

`match` 是模型自己的判断：`exact`（符合需求）、`approximate`（近似，摘要里说明差在哪里）或 `unsupported`（做不了，不生成任何东西）。

## 工作姿态和载荷

工具不只是杆上的一个头。勺子在机械臂拿着时勺口要水平，铲子要以很小的角度贴着锅底，拉抽屉的钩子要比勺子用更粗的杆。所以简表用三个数说明工具怎么工作：

| 参数 | 含义 | 范围 |
|---|---|---|
| `use_flange` | 工作时法兰轴偏离竖直向下的角度。0 = 法兰正对桌面，90 = 法兰轴水平。 | 0 到 120° |
| `use_attack` | 工具头的前向轴低于水平的角度。0 = 水平（勺子），15 = 铲子，60 到 90 = 刮板或耙子。 | −30 到 90° |
| `load_N` | 作用在工具中心点（TCP）上、垂直于杆的力。1 N 大约托住 100 g。 | 0.5 到 50 N |

每种工具头对这三个数都有默认值。工作姿态指工具位于一个水平面的上方，TCP 落在这个面上。配置里的坐标系 `W_use` 在这个姿态下原点位于 TCP，+Z 向上。

### 程序推导的数值

简表没有给出这些参数时，由程序来定：

| 参数 | 规则 |
|---|---|
| `head_roll` | 工作姿态下工具头的开口面朝上。 |
| `head_pitch` | 颈部弯到工具头低于水平 `use_attack`。颈部是一段半径为 `neck_R` 的圆弧，和杆一样粗。 |
| `rod_D` | 在 10、12、15、18、20、22、25 mm 中取最细的一个，使 TCP 在 `load_N` 下的挠度不超过工具长度的 2 %，应力不超过 15 MPa。 |
| `distance` | 相机到 TCP 的距离，在 130 到 320 mm 之间，选到手机支架能建出来。 |
| `mount_rot` | 绕法兰轴的转角，选到法兰螺钉能拧到。 |

如果简表设了 `distance` 或 `mount_rot`，而用这个值建不出工具，程序会换掉它，并用规则名为 `program_changed` 的警告说明。

### 工作姿态和强度的规则

| 规则 | 测试什么 |
|---|---|
| `table_vs_camera` | 工作姿态下，手机和手机支架高出 TCP 所在的平面至少 10 mm。 |
| `table_vs_wrist` | 工具底座、转接件和机械臂手腕也一样。手腕按一个圆柱计算，每种机械臂的半径是估计值。 |
| 杆 | `load_N` 下 TCP 的挠度和杆根部的弯曲应力。杆按打印塑料的圆截面悬臂梁计算（E = 2500 MPa）。 |
| 叉齿、铲面、钩身 | `load_N` 下叉齿根部、铲面根部和钩身的弯曲应力。 |
| 颈部 | `neck_R` 不小于杆半径加 1 mm，弯处才不会折叠。 |

成品的数值在 `design.json` 的 `facts` 里：打印尺寸、质量、工作姿态、颈部弯角、挠度及其限值，以及由程序选定的数值。

## 在网页上

打开[设计器页面](https://asembodiedaisyst.github.io/asFinger/zh/designer/)。它在你的浏览器里运行同一个程序。页面没有服务器：设计只存在于这个标签页，页面不保存任何东西。

1. 写下工具要做什么。
2. 页面不调用任何模型。它给出一段提示词：把它复制到你自己的聊天模型或智能体（Claude、ChatGPT、DeepSeek、Kimi 等），再把回复粘贴回页面。回复有错误时，页面给出一条短消息，发到同一个对话里即可。不需要密钥，也不需要账号。要用图片时，在聊天窗口里和提示词一起发。
3. 页面列出每一轮和它的错误，然后给出结果：模型的摘要和假设、剩下的警告、成品实测的数值。
4. 在 3D 视图里看工具，可以看桌面上方的工作姿态，也可以看装在法兰上的样子。可以下载 STL、配置文件和简表。

页面里还有两种连到模型的方式，在发布的网站上都是关闭的。

| 构建变量 | 页面上出现什么 |
|---|---|
| `PUBLIC_DESIGNER_KEY=1` | **我的 API key。** 访问者选服务商，填模型和密钥。密钥从浏览器直接发给服务商，不经过别处。有的服务商不接受网页直接调用。 |
| `PUBLIC_DESIGNER_API=<地址>` | **免费体验**，不用密钥。地址是一台服务器，它接受对话协议并保管密钥。静态网站保管不了密钥，所以本仓库里没有这样的服务器。 |

## 在命令行上

```bash
export DEEPSEEK_API_KEY=...          # 或其它服务商，见下文
uv run asfinger design "给 UR5e 做一个舀汤的勺子，大一点深一点" -o out/spoon --views
uv run asfinger design "照这张草图做" --image sketch.png -o out/scoop
```

命令会打印状态、摘要、模型做的假设、还剩下的警告，以及测得的数值。输出目录里有：

| 文件 | 内容 |
|---|---|
| `design.json` | 状态、简表、剩下的警告和测得的数值。 |
| `configs/<name>.json`、`assets/` | 这个设计本身，是一份普通的[配置文件](config-file.md)。可以修改，用 `asfinger build` 重新生成，或发给 [Fusion 插件](fusion.md)。 |
| `print/`、`meshes/`、`ipush_tool.xml`、`preview.html`、`report.json`、`resolved.json` | 和 `asfinger build` 写出的文件相同，见[快速上手](quickstart.md#输出文件)。 |
| `views/*.png` | 加 `--views` 时写出：桌面上方的工作姿态（两个方向）、工具立在安装面上的样子、手机相机看到的画面。需要安装 `asfinger[views]`；没有显示器的电脑上要设 `MUJOCO_GL=egl`。 |
| `designer/state.json` | 和模型的完整对话。 |

生成了工具时退出码是 0，没有生成时是 1，在等回复时是 2。

### 选择模型

支持 OpenAI 对话协议的服务都能用。命令读这些环境变量：

| 变量 | 含义 |
|---|---|
| `DEEPSEEK_API_KEY`、`GEMINI_API_KEY`、`OPENROUTER_API_KEY`、`GROQ_API_KEY`、`OPENAI_API_KEY`、`ANTHROPIC_API_KEY` | 服务商的密钥。设了哪个就用哪个，设了多个时用排在前面的。 |
| `ASFINGER_LLM` | 设了多个密钥时指定服务商：`deepseek`、`gemini`、`openrouter`、`groq`、`openai`、`ollama`、`anthropic` 或 `manual`。 |
| `ASFINGER_LLM_MODEL` | 模型 id。只有 `deepseek` 和 `anthropic` 有默认值。 |
| `ASFINGER_LLM_BASE_URL`、`ASFINGER_LLM_KEY` | 其它服务，比如本地的：`http://localhost:11434/v1`。 |

命令行的 `--llm`、`--model` 和 `--base-url` 作用相同。服务商 `anthropic` 需要安装 `anthropic` 包。带 `--image` 的需求要用能看图的模型。

### 没有 API 密钥

加 `--llm manual` 时，命令把提示词写进文件就停下。把这个文件交给一个聊天助手，存下它的回复，再继续：

```bash
uv run asfinger design "给 G1 做一个海盗钩" -o out/hook --llm manual
# 把 out/hook/designer/prompt.md 贴进聊天窗口，回复存成 reply.json
uv run asfinger design -o out/hook --llm manual --reply reply.json
```

回复有错误时，命令会重新写出提示词，把错误附在末尾，并以退出码 2 结束。

### 不用模型

`asfinger design --brief brief.json -o out/x` 生成你自己写的简表，测试相同。`asfinger design --prompt` 打印模型收到的全部说明，里面有目录和所有参数。

## 在聊天程序或智能体里

已经带语言模型的程序可以把设计器当作工具来用。简表由它自己的模型来写，所以不需要 API 密钥。仓库的 `plugin/` 目录里有两部分：

- **MCP 服务** `asfinger-mcp`，有两个工具。`design_guide` 返回说明：目录、参数、规则和简表的格式。`build_design` 生成一份简表，返回错误和警告、测得的数值、文件路径和一张四视图。
- **skill** `plugin/skills/asfinger-design/SKILL.md`，告诉智能体怎样用这两个工具；智能体只有 shell 没有 MCP 时，则用命令 `asfinger design --brief`。

```bash
pip install "asfinger[mcp]"
asfinger-mcp                       # stdio，给同一台电脑上的程序用
asfinger-mcp --http --port 8765    # streamable HTTP，给通过网络连接的程序用
```

服务把每个设计写进 `<out>/<简表的 name>`。`<out>` 是选项 `--out`、环境变量 `ASFINGER_DESIGNS`，或 `./asfinger-designs`。

| 程序 | 怎样添加 | 需要知道的 |
|---|---|---|
| Claude Code（终端、VS Code、桌面应用的 Code 标签页） | `claude plugin install asfinger-designer --marketplace asEmbodiedAISyst/asFinger`。在会话里：`/plugin marketplace add asEmbodiedAISyst/asFinger`，然后 `/plugin install asfinger-designer@asfinger`。 | 插件用 `uvx` 启动服务，所以电脑上要有 [uv](https://docs.astral.sh/uv/)。 |
| Claude Desktop | 从[发布页](https://github.com/asEmbodiedAISyst/asFinger/releases)下载 `asfinger-designer-<版本>.mcpb` 并打开：双击它，或把它拖到 Claude 窗口上。然后选择存放设计的文件夹。 | Claude Desktop 用 uv 安装所需的 Python 包。 |
| Claude 的 Customize > Plugins | Add > Add marketplace，输入 `asEmbodiedAISyst/asFinger`。或者 Add > Upload plugin，上传[发布页](https://github.com/asEmbodiedAISyst/asFinger/releases)上的 `asfinger-designer-plugin-<版本>.zip`。 | 服务运行在你的电脑上。它在 Claude Code 和桌面应用的 Cowork 会话里可用，在网页聊天里不可用。 |
| ChatGPT | 在你的电脑上启动 `asfinger-mcp --http --port 8765`。在 ChatGPT 里打开 Plugins，点加号，再选“Add custom MCP server”。填入服务的 HTTPS 地址，或者选择 Tunnel。认证方式选无。 | ChatGPT 不能在你的电脑上启动程序，所以聊天期间服务必须一直运行。`build_design` 会写文件，所以 ChatGPT 每次调用前都会询问。 |
| DeepSeek | DeepSeek 的聊天应用没有插件。可以在有插件的程序里用 DeepSeek 模型：把 Claude Code 指向 DeepSeek 的地址（[DeepSeek 的说明](https://api-docs.deepseek.com/guides/coding_agents)），再装第一行的插件；或者用下一行的 MCP 客户端。不想安装任何东西时，用[网页](#在网页上)配合 DeepSeek 聊天。 | |
| Cursor、Cline、Cherry Studio 等 MCP 客户端，模型不限 | 把 `plugin/.mcp.json` 里的服务加进该程序的 MCP 设置。 | |
| 只有 shell、没有 MCP 的智能体 | 把 `plugin/skills/asfinger-design/SKILL.md` 交给它。 | |

给 Claude Desktop 的文件和 ChatGPT 的步骤是按这两个程序的文档做的。文件里的服务按 Claude Desktop 启动它的方式通过协议测试过；在这两个程序里的安装还没有测试。

## 工具头

| `tool` | 形状 | 主要参数 | 默认姿态和载荷 |
|---|---|---|---|
| `ball` | 圆杆加半球头。 | （无） | 法兰朝下，5 N |
| `spoon` | 圆形勺头，是一个球冠。 | `spoon_w`、`spoon_depth`、`spoon_t`、`spoon_neck` | 法兰 75°，工具头水平，2 N |
| `fork` | 一块平板加 2 到 5 根直齿。 | `fork_n`、`fork_w`、`fork_L`、`fork_tine_w` | 法兰 75°，工具头下倾 20°，5 N |
| `spatula` | 前缘带斜面的平铲面。设了 `spat_wall` 就有后壁和两侧壁，成为铲斗。 | `spat_w`、`spat_L`、`spat_wall`、`spat_slots` | 法兰 75°，工具头下倾 15°，5 N |
| `hook` | 圆棒弯成的弧形钩，钩尖是球头。它朝侧面工作。 | `hook_R`、`hook_d`、`hook_sweep`、`hook_stem` | 法兰朝下，10 N |
| `custom` | 最多 40 个长方体、圆柱和球，由模型放在工具头坐标系里。 | `custom.shapes`、`custom.tcp` | 法兰 75°，工具头水平，5 N |

这些工具头是用配置语言写的，在配置 `tool_rod.json` 里：参数 `head` 选其中一种，零件 `tool_head` 装着工具头和颈部，颈部末端的坐标系 `H_head` 带着它们。这个文件是生成的：`python -m asfinger.designer.heads` 从 `iphone17pro_default.json` 写出它。

## 工具的种类

没有活动部件的工具不能抓取。这类工具能做的事可以归为八种，设计器的提示词里列出了这八种和各自该选的工具头。这份清单不是凭印象定的：它依据的是工具可供性数据集标注的功能、日常用手研究统计的动作，以及机器人基准里的任务。

| 种类 | 工具头 | 依据 |
|---|---|---|
| 按、压住 | `ball`；带平头压块的 `custom` | 在一项日常手部动作统计里，按压在 20 种受力方式中排第三（Liu 等）。3D AffordanceNet 的可供性里有 `press`。Meta-World 有按按钮和压把手的任务。 |
| 推、扫 | 立起来用的 `spatula` | 3D AffordanceNet 里有 `push`。Meta-World 有推、扫、滑的任务。推是非抓取操作的一种基元（Ruggiero 等）。 |
| 钩、拉 | `hook` | 拉在受力方式中排第四（Liu 等）。3D AffordanceNet 里有 `pull`。Meta-World 有拉的任务。 |
| 舀 | `spoon`；带侧壁的 `spatula` | `scoop` 是 UMD 数据集五种工具功能之一（勺、铲勺、泥铲）。 |
| 盛、托 | 深的 `spoon`；带侧壁的 `spatula` | UMD 数据集（碗、杯、长柄勺）和 3D AffordanceNet 里都有 `contain`。 |
| 铲入、承托 | 放平用的 `spatula` | UMD 数据集里的 `support`（锅铲、铲子）。 |
| 敲 | `custom` | UMD 数据集里的 `pound`（锤、木槌）。Meta-World 有一个锤的任务。 |
| 擦、刮 | 斜着用的 `spatula` | 擦和抹在受力方式中排第六（Liu 等）。清洁类家务属于人们最希望机器人代做的活动（BEHAVIOR-1K）。 |

切是 UMD 数据集的第五种工具功能。它需要锋利的刃口，所以设计器不做。

末端越简单，人越多地用这些方式干活。在肘下截肢、使用身体驱动假肢的人的居家视频里，假肢所做的操作有 79% 是非抓取的；健侧手是 16% 到 19%（Spiers 等）。

这些来源说明这八种是常见的。没有哪一个来源给机器人的工具排过名，把每一种对应到来源是我们做的。

- Myers、Teo、Fermüller、Aloimonos：Affordance detection of tool parts from geometric features，ICRA 2015。[UMD 工具部件可供性数据集](http://users.umiacs.umd.edu/~fermulcm/affordance/part-affordance-dataset/index.html)
- Deng、Xu、Wu、Chen、Jia：[3D AffordanceNet](https://arxiv.org/abs/2103.16397)，2021
- Liu、Feng、Nakamura、Pollard：[A taxonomy of everyday grasps in action](https://www.cs.cmu.edu/~ynakamur/papers/TaxonomyEverydayGrasps.pdf)，2014
- Yu 等：Meta-World，CoRL 2019。[任务描述](https://metaworld.farama.org/benchmark/task_descriptions/)
- Ruggiero、Lippiello、Siciliano：[Nonprehensile dynamic manipulation: a survey](https://www.iris.unina.it/bitstream/11588/702188/1/J11.pdf)，IEEE Robotics and Automation Letters，2018
- Li 等：[BEHAVIOR-1K](https://arxiv.org/abs/2403.09227)，2024
- Spiers、Cochran、Resnik、Dollar：[Quantifying prosthetic and intact limb use in upper limb amputees via egocentric video](https://www.eng.yale.edu/grablab/pubs/Spiers_TMRB2021.pdf)，IEEE Transactions on Medical Robotics and Bionics

## 局限

- 工具是一个刚性的打印件。不做机构、夹爪、弹簧、软质零件和锋利的刃口。
- 工具一次打印成型，所以最长大约 250 mm。
- 形状都很简单：勺头是球冠，钩子是 14 段直段加圆接头，叉齿是钝的。
- 强度规则只是估算：圆截面悬臂梁，力垂直于杆，打印塑料只用一个许用应力。它不考虑打印方向、填充率、受热，也不适用于超过 50 N 的载荷，更不能说明工具可以接触食品。
- 规则 `table_vs_wrist` 里每种机械臂的手腕半径是估计值，不是从图纸上取的。
- 自定义工具头检查尺寸、是否为一个整体、是否碰撞，以及杆的强度。工具头本身的强度和它能不能完成任务都不检查。
- 粗杆可能挡住小法兰的螺钉。这时错误信息会说明该改什么：减小 `rod_tilt`、把杆做细（减小载荷或缩短杆），或者换一种转接件。
- 这些测试不能发现所有问题，见[这些测试发现不了什么](checks.md#这些测试发现不了什么)。
- 需求会发给你所选模型的服务商。不要在里面写隐私信息。
