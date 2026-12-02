"""Entry point of the Claude Desktop bundle (.mcpb): starts the asFinger designer as an MCP server on stdio.

The bundle carries the package under src/ and the tool-rod config under hardware/, as the repository does, so the
designer finds its files without an installation. The host runs this file with uv, which reads pyproject.toml.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'src'))

from asfinger.designer.mcp_server import main  # noqa: E402

if __name__ == '__main__':
    # ASFINGER_DESIGNS comes from the folder the person chose when the bundle was installed; empty means the default
    out = os.environ.get('ASFINGER_DESIGNS') or os.path.join(os.path.expanduser('~'), 'asfinger-designs')
    main(['--out', out])
