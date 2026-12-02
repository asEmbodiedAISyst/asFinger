# 用一句话设计工具

`asfinger design` 把一句话的需求或一张图片变成可以打印的工具：勺子、叉子、铲子、铲斗、钩子，或者一个简单的自定义工具头。语言模型读需求、填一张小表；生成器按这张表建出工具并做检查。这一页说明命令的用法、可以用哪些模型，以及它的局限。

这个功能还是原型。把工具装上机械臂之前，请先看渲染图和打印件。

## 工作方式

模型不画工具。它写一份简表（brief）：一个 JSON 对象，从目录里选载体、安装转接件、相机和工具头，并在允许范围内设参数。

```json
{
  "name": "soup_spoon_ur5e",
  "carrier": "ur5e",
  "camera": "iphone17pro",
  "tool": "spoon",
  "params": {"rod_L": 170, "spoon_w": 50, "spoon_depth": 16},
  "match": "exact",
  "summary": "A deep spoon on a 170 mm rod for a UR5e.",
  "assumptions": ["The request gave no length: 170 mm keeps the bowl clear of the wrist."]
}
```

然后程序做这几步：

1. 把简表和目录对照：各个 id、参数范围、载体能用的转接件。
2. 把简表写进配置 `hardware/configs/tool_rod.json` 的一份副本，求解坐标系。
3. 简表没有设 `distance` 或 `mount_rot` 时，由程序来选：相机距离选到手机支架能建出来，安装转角选到法兰螺钉能拧到。
4. 运行配置里的[检查与干涉规则](checks.md)，生成实体，再测试打印件是不是一个整体、放不放得进打印机（256 × 256 × 256 mm）、对机械臂来说是否太重。
5. 把每条错误发回给模型，由模型修改简表。默认最多四轮。

`match` 是模型自己的判断：`exact`（符合需求）、`approximate`（近似，摘要里说明差在哪里）或 `unsupported`（做不了，不生成任何东西）。

## 运行

```bash
export DEEPSEEK_API_KEY=...          # 或其它服务商，见下文
uv run asfinger design "给 UR5e 做一个舀汤的勺子，大一点深一点" -o out/spoon --views
uv run asfinger design "照这张草图做" --image sketch.png -o out/scoop
```

命令会打印状态、摘要、模型做的假设、还剩下的警告，以及工具的尺寸和质量。输出目录里有：

| 文件 | 内容 |
|---|---|
| `design.json` | 状态、简表、剩下的警告和测得的数值。 |
| `configs/<name>.json`、`assets/` | 这个设计本身，是一份普通的[配置文件](config-file.md)。可以修改，用 `asfinger build` 重新生成，或发给 [Fusion 插件](fusion.md)。 |
| `print/`、`meshes/`、`ipush_tool.xml`、`preview.html`、`report.json`、`resolved.json` | 和 `asfinger build` 写出的文件相同，见[快速上手](quickstart.md#输出文件)。 |
| `views/*.png` | 加 `--views` 时写出四个方向的图片。需要 `mujoco` 和 `pillow` 两个包；没有显示器的电脑上要设 `MUJOCO_GL=egl`。 |
| `designer/state.json` | 和模型的完整对话。 |

生成了工具时退出码是 0，没有生成时是 1，在等回复时是 2。

## 选择模型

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

## 工具头

| `tool` | 形状 | 主要参数 |
|---|---|---|
| `ball` | 圆杆加半球头。 | （无） |
| `spoon` | 圆形勺头，是一个球冠。 | `spoon_w`、`spoon_depth`、`spoon_t`、`spoon_neck` |
| `fork` | 一块平板加 2 到 5 根直齿。 | `fork_n`、`fork_w`、`fork_L`、`fork_tine_w` |
| `spatula` | 前缘带斜面的平铲面。设了 `spat_wall` 就有后壁和两侧壁，成为铲斗。 | `spat_w`、`spat_L`、`spat_wall`、`spat_slots` |
| `hook` | 圆棒弯成的弧形钩，钩尖是球头。 | `hook_R`、`hook_d`、`hook_sweep`、`hook_stem` |
| `custom` | 最多 40 个长方体、圆柱和球，由模型放在工具头坐标系里。 | `custom.shapes`、`custom.tcp` |

每种工具头都可以绕杆轴转（`head_roll`），也可以在杆端弯起（`head_pitch`）。这些工具头是用配置语言写的，在配置 `tool_rod.json` 里：参数 `head` 选其中一种，零件 `tool_head` 装着它们，杆端的坐标系 `H_head` 带着它们。网页编辑器和 Fusion 插件读这份配置的方式和读别的配置一样。

## 局限

- 工具是一个刚性的打印件。不做机构、夹爪、弹簧、软质零件和锋利的刃口。
- 形状都很简单：勺头是球冠，钩子是 14 段直段加圆接头，叉齿是钝的。
- 自定义工具头只检查尺寸、是否为一个整体、是否和手机碰撞，不检查强度，也不检查它能不能完成任务。
- 模型不知道桌面在哪里。它把“向下”“向前”理解成相对于杆的方向。
- 这些测试不能发现所有问题，见[这些测试发现不了什么](checks.md#这些测试发现不了什么)。
- 需求会发给你所选模型的服务商。不要在里面写隐私信息。
