# asFinger designer plugin

The asFinger designer as a plugin for chat programs and coding agents that already run a language model. The model of the host writes the brief; this plugin builds and checks the tool. No API key is needed.

It has two parts, and a host uses the one it understands:

- **An MCP server** (`asfinger-mcp`) with two tools: `design_guide` and `build_design`. It runs on your computer and writes the STL, the MuJoCo model and the config into a folder there.
- **A skill** (`skills/asfinger-design/SKILL.md`) that tells an agent how to use those tools, or the command line `asfinger design --brief` when it has a shell and no MCP.

| Host | How to add it |
|---|---|
| Claude Code | `/plugin marketplace add asEmbodiedAISyst/asFinger`, then `/plugin install asfinger-designer@asfinger` |
| Claude Desktop, Cursor, Cline, Cherry Studio and other MCP clients (with any model, DeepSeek included) | Add the server of `.mcp.json` to the MCP settings of the program |
| ChatGPT (connectors, developer mode) | Start `asfinger-mcp --http --port 8765`, make the port reachable over HTTPS, and add that URL as a connector |
| An agent with a shell and no MCP | Give it `skills/asfinger-design/SKILL.md` |

The full description is in the documentation: [Designer](https://asembodiedaisyst.github.io/asFinger/docs/user/designer/).
