# Design a tool from a request

`asfinger design` turns a request in words, or a picture, into a tool that you can print: a spoon, a fork, a spatula, a scoop, a hook, or a simple head of your own. A language model reads the request and fills in a small form. The generator builds the tool from the form and checks it. This page describes the command, the models it can use, and its limits.

The feature is a prototype. Check the pictures and the printed part before you use the tool on a robot.

## How it works

The model does not draw the tool. It writes a brief: one JSON object that picks a carrier, a mount adapter, a camera and a tool head from a catalog, and sets parameters inside their ranges.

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

The program then does these steps:

1. It compares the brief with the catalog: the ids, the ranges of the parameters, and the adapter of the carrier.
2. It writes the brief into a copy of the config `hardware/configs/tool_rod.json` and solves the frames.
3. If the brief does not set `distance` or `mount_rot`, the program chooses them: the camera distance so that the phone holder can be built, and the mount angle so that the flange screws can be reached.
4. It runs the [checks and interference rules](checks.md) of the config, builds the solids, and tests that the print is one body, fits the printer (256 × 256 × 256 mm) and is not too heavy for the arm.
5. It sends each error back to the model, and the model corrects the brief. The default is four rounds at most.

`match` is the opinion of the model: `exact`, `approximate` (the summary says what differs) or `unsupported` (nothing is built).

## Run it

```bash
export DEEPSEEK_API_KEY=...          # or another provider, see below
uv run asfinger design "a soup spoon for the UR5e, large and deep" -o out/spoon --views
uv run asfinger design "make the tool in this sketch" --image sketch.png -o out/scoop
```

The command prints the status, the summary, the assumptions of the model, the warnings that remain, and the size and mass of the tool. The output folder contains:

| File | Content |
|---|---|
| `design.json` | The status, the brief, the remaining warnings and the measured numbers. |
| `configs/<name>.json`, `assets/` | The design as an ordinary [config file](config-file.md). Edit it, build it again with `asfinger build`, or send it to the [Fusion add-in](fusion.md). |
| `print/`, `meshes/`, `ipush_tool.xml`, `preview.html`, `report.json`, `resolved.json` | The same files as `asfinger build` writes. See [Quick start](quickstart.md#the-output-files). |
| `views/*.png` | Pictures from four sides, with `--views`. This needs the packages `mujoco` and `pillow`, and `MUJOCO_GL=egl` on a computer without a display. |
| `designer/state.json` | The complete conversation with the model. |

The exit code is 0 when a tool was built, 1 when it was not, and 2 when the run waits for a reply.

## Choose a model

Any server with the OpenAI chat protocol works. The command reads these environment variables:

| Variable | Meaning |
|---|---|
| `DEEPSEEK_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | The key of a provider. The first one that is set decides the provider. |
| `ASFINGER_LLM` | The provider, when more than one key is set: `deepseek`, `gemini`, `openrouter`, `groq`, `openai`, `ollama`, `anthropic` or `manual`. |
| `ASFINGER_LLM_MODEL` | The model id. Only `deepseek` and `anthropic` have a default. |
| `ASFINGER_LLM_BASE_URL`, `ASFINGER_LLM_KEY` | Another server, for example a local one: `http://localhost:11434/v1`. |

The options `--llm`, `--model` and `--base-url` do the same on the command line. The provider `anthropic` needs the package `anthropic`. A request with `--image` needs a model that reads images.

### Without an API key

With `--llm manual` the command writes the prompt to a file and stops. Give the file to a chat assistant, save its reply, and continue:

```bash
uv run asfinger design "a pirate hook for the G1" -o out/hook --llm manual
# paste out/hook/designer/prompt.md into a chat window, save the reply as reply.json
uv run asfinger design -o out/hook --llm manual --reply reply.json
```

If the reply has an error, the command writes the prompt again with the error at the end, and exits with code 2.

### Without a model

`asfinger design --brief brief.json -o out/x` builds a brief that you wrote yourself, with the same tests. `asfinger design --prompt` prints the instructions that the model gets, with the catalog and all parameters.

## Tool heads

| `tool` | Shape | Main parameters |
|---|---|---|
| `ball` | The round rod with a hemispherical end. | (none) |
| `spoon` | A round bowl: a spherical cap. | `spoon_w`, `spoon_depth`, `spoon_t`, `spoon_neck` |
| `fork` | A flat plate with 2 to 5 straight tines. | `fork_n`, `fork_w`, `fork_L`, `fork_tine_w` |
| `spatula` | A flat blade with a bevelled front edge. With `spat_wall` it has a back wall and two side walls: a scoop. | `spat_w`, `spat_L`, `spat_wall`, `spat_slots` |
| `hook` | A round bar bent into an arc, with a ball end. | `hook_R`, `hook_d`, `hook_sweep`, `hook_stem` |
| `custom` | Up to 40 boxes, cylinders and spheres that the model places in the head frame. | `custom.shapes`, `custom.tcp` |

Every head can be turned about the rod (`head_roll`) and bent at the rod end (`head_pitch`). The heads are written in the config language, in the config `tool_rod.json`: the parameter `head` picks one, the part `tool_head` holds them, and the frame `H_head` at the rod end carries them. The web editor and the Fusion add-in read this config like any other.

## Limits

- The tool is one rigid printed part. The designer does not make mechanisms, grippers, springs, soft parts or sharp edges.
- The shapes are simple. A spoon bowl is a spherical cap, a hook is 14 straight pieces with round joints, and tines are blunt.
- A custom head is checked for size, for one body and for collisions with the phone. It is not checked for strength or for what it does.
- The model does not know where the table is. It reads "down" and "forward" relative to the rod.
- The tests do not find everything. Read [what the tests do not find](checks.md#what-the-tests-do-not-find).
- A request goes to the provider of the model that you chose. Do not put private data in it.
