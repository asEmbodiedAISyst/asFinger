# asFinger designer plugin

The asFinger designer as a plugin for chat programs and coding agents that already run a language model. The model of the host writes the brief; this plugin builds and checks the tool. No API key is needed.

It has two parts, and a host uses the one it understands:

- **An MCP server** (`asfinger-mcp`) with two tools: `design_guide` and `build_design`. It runs on your computer and writes the STL, the MuJoCo model and the config into a folder there.
- **A skill** (`skills/asfinger-design/SKILL.md`) that tells an agent how to use those tools, or the command line `asfinger design --brief` when it has a shell and no MCP.

| Host | How to add it |
|---|---|
| Claude Code | `claude plugin install asfinger-designer --marketplace asEmbodiedAISyst/asFinger` |
| Claude Desktop | Open `asfinger-designer-<version>.mcpb` from the [release page](https://github.com/asEmbodiedAISyst/asFinger/releases) |
| Claude, under Customize > Plugins | Add marketplace `asEmbodiedAISyst/asFinger`, or upload `asfinger-designer-plugin-<version>.zip` from the [release page](https://github.com/asEmbodiedAISyst/asFinger/releases) |
| ChatGPT | Start `asfinger-mcp --http --port 8765`, then Plugins > plus > "Add custom MCP server" with the HTTPS address of the server or a tunnel |
| DeepSeek models | Claude Code set to the DeepSeek address, with the plugin; or any MCP client |
| Cursor, Cline, Cherry Studio and other MCP clients | Add the server of `.mcp.json` to the MCP settings of the program |
| An agent with a shell and no MCP | Give it `skills/asfinger-design/SKILL.md` |

The folder `mcpb/` holds what the file for Claude Desktop is made of: `manifest.json`, the `pyproject.toml` that Claude Desktop installs from, and `server.py`. `release/pack.py` adds the package and the tool-rod config.

The full description is in the documentation: [Designer](https://asembodiedaisyst.github.io/asFinger/docs/user/designer/#in-a-chat-program-or-an-agent).
