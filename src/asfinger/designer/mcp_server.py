"""The designer as an MCP server: a chat program that already runs a language model (Claude, ChatGPT, a DeepSeek
client, an IDE agent ...) gets two tools and designs the tool itself. No API key is needed here: the model of the chat
program fills in the brief, this server builds and checks it.

    design_guide()                    what a design can be made of, the rules, and the form of the brief
    build_design(brief, pictures)     build one brief; returns what the rules found, numbers of the built tool,
                                      the paths of its files and pictures of it

    pip install "asfinger[mcp]"
    asfinger-mcp                      # stdio, for a chat program on the same computer
    asfinger-mcp --http --port 8765   # streamable HTTP, for a program that connects over the network

Every design is built into <out>/<name of the brief>; <out> is --out, $ASFINGER_DESIGNS or ./asfinger-designs.
"""

import argparse
import json
import os

from . import loop
from . import prompt as PR

INSTRUCTIONS = """asFinger designer: makes a rigid, 3D-printed end effector (a spoon, a fork, a spatula or scoop, a hook, or a simple custom head on a round rod, with a phone as the wrist camera) for a robot arm, ready to print and to simulate.

How to use it: 1. Call design_guide once and read it. 2. Write the brief (one JSON object) for what the person asked. 3. Call build_design with it. 4. If it returns errors, correct the brief and call build_design again (up to about four times); if it returns warnings, remove them if you can. 5. Tell the person what was built, what you assumed, which warnings stay, and where the files are. Never tell the person that a design was built when build_design did not return "status": "ok"."""


def guide():
    """The text of design_guide: the instructions of the designer, written for a model that calls build_design."""
    with open(loop.find_base(), encoding='utf-8') as f:
        text = PR.system_prompt(json.load(f)['params'])
    head, rest = text.split('## Reply', 1)
    return (
        head
        + 'You hand your design to the program by calling the tool `build_design` with the brief as its argument. Its result takes the place of the reply of the program.\n\n## The brief'
        + rest.replace(
            'Reply with one JSON object and nothing else (no Markdown, no comments):', 'The brief is one JSON object:'
        )
    )


def build(brief, out_root, pictures=True):
    """Build one brief into <out_root>/<name> -> (result as a dict, path of a picture or None)."""
    name = brief.get('name') if isinstance(brief, dict) else None
    safe = name if isinstance(name, str) and name.replace('_', '').isalnum() else 'design'
    out_dir = os.path.join(out_root, safe)
    r = loop.build_brief(brief, out_dir)
    levels = {'error': 'errors', 'warn': 'warnings', 'info': 'notes_for_assembly'}
    out = {'status': r['status']}
    for i in r.get('issues', []):
        out.setdefault(levels[i['level']], []).append(f'[{i["rule"]}] {i["msg"]}')
    picture = None
    if r['status'] == 'ok':
        out['measured'] = r.get('facts', {})
        out['files'] = {
            'folder': r['out_dir'],
            'print': os.path.join(r['out_dir'], 'print'),
            'simulation': os.path.join(r['out_dir'], 'ipush_tool.xml'),
            'preview': os.path.join(r['out_dir'], 'preview.html'),
            'config': os.path.join(r['out_dir'], r['config']),
        }
        if pictures:
            try:
                from .render import render_views

                shots = render_views(out['files']['simulation'], os.path.join(out_dir, 'views'), width=640, height=480)
                picture = shots.get('sheet')
                out['files']['pictures'] = os.path.join(out_dir, 'views')
                out['picture'] = (
                    'Attached: the working pose (top left), the same from the side (top right), the tool on its mount face (bottom left), and what the phone camera sees (bottom right; missing without a camera).'
                )
            except Exception as e:  # no MuJoCo, no off-screen OpenGL: the design is still built
                out['picture'] = (
                    f'No picture could be drawn ({type(e).__name__}: {e}). The preview.html shows the tool.'
                )
        out['next'] = (
            'Built. If a warning can be removed, or the measured numbers show that the tool is not what was asked for, correct the brief and call build_design again. Otherwise tell the person what was built, what you assumed, and which warnings stay.'
            if out.get('warnings')
            else 'Built. Tell the person what was built and what you assumed, and name the folder.'
        )
    elif r['status'] == 'unsupported':
        out['next'] = 'Nothing was built. Tell the person why this cannot be made, in the words of your "summary".'
    else:
        out['next'] = (
            'Not built. Correct the brief for every error and call build_design again with the complete brief. If the request cannot be met, set "match" to "approximate" or "unsupported" and say why in "summary".'
        )
    return out, picture


def make_server(out_root=None, host='127.0.0.1', port=8765):
    try:  # mcp 2
        from mcp.server.mcpserver import Image
        from mcp.server.mcpserver import MCPServer as Server

        extra = {}
    except ImportError:  # mcp 1
        from mcp.server.fastmcp import FastMCP as Server
        from mcp.server.fastmcp import Image

        extra = {'host': host, 'port': port}

    from mcp.types import ToolAnnotations

    # A host asks the person before it calls a tool that is not marked read-only (ChatGPT does). The keys are the
    # ones of the protocol; both generations of the package take them.
    reads = ToolAnnotations.model_validate({'readOnlyHint': True, 'openWorldHint': False})
    writes = ToolAnnotations.model_validate(
        {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False}
    )
    out_root = os.path.abspath(out_root or os.environ.get('ASFINGER_DESIGNS') or 'asfinger-designs')
    server = Server('asfinger-designer', instructions=INSTRUCTIONS, **extra)

    @server.tool(structured_output=False, annotations=reads)
    def design_guide() -> str:
        """Read this once before the first build_design. It returns the instructions of the asFinger designer: the robots, adapters, cameras and tool heads to choose from, every parameter with its range, how the working pose and the load shape the tool, the rules a design must pass, and the form of the brief."""
        return guide()

    @server.tool(structured_output=False, annotations=writes)
    def build_design(brief: dict, pictures: bool = True) -> list:
        """Build an end effector from a brief (the JSON object that design_guide describes) and check it against the rules: collisions, the working pose over a table, strength under the load, line of sight of the camera, one printable body, printer size, payload. Returns "status" ("ok", "failed" or "unsupported"), the errors and warnings to correct, numbers measured on the built tool, the paths of the print (STL), the simulation model (MJCF) and the config, and with `pictures` a sheet of four views. Call it again with a corrected brief until the status is "ok"."""
        result, picture = build(brief, out_root, pictures)
        content = [json.dumps(result, indent=1, ensure_ascii=False)]
        if picture:
            content.append(Image(path=picture))
        return content

    return server


def main(argv=None):
    ap = argparse.ArgumentParser(prog='asfinger-mcp', description=__doc__.split('\n\n')[0])
    ap.add_argument('--out', help='folder for the designs (default: $ASFINGER_DESIGNS or ./asfinger-designs)')
    ap.add_argument('--http', action='store_true', help='serve streamable HTTP instead of stdio')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=8765)
    a = ap.parse_args(argv)
    try:
        server = make_server(a.out, a.host, a.port)
    except ImportError:
        raise SystemExit('The MCP server needs the package `mcp`: pip install "asfinger[mcp]"') from None
    if not a.http:
        server.run('stdio')
        return
    try:
        server.run('streamable-http', host=a.host, port=a.port)
    except TypeError:  # mcp 1 takes host and port when the server is made
        server.run('streamable-http')


__all__ = ['INSTRUCTIONS', 'build', 'guide', 'main', 'make_server']
