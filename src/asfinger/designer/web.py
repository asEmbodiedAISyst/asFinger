"""The designer inside a web page: the same loop as on the command line, run by Pyodide in the browser.

Two things differ from a computer with Python. The solids come from the kernel of the page (manifold-3d as
WebAssembly): `BrowserSolids` hands it the resolved trees and gets volumes back. And the page talks to the language
model, or a person carries the text to a chat window: the loop stops at every turn of the model (`llm.Manual`) and
goes on when the page brings the reply. Every function takes and returns JSON text, which is what crosses between
Python and JavaScript without surprises.

    start(request, base_config, kernel)    -> {"status": "pending", "messages": [...], "prompt": "..."}
    reply(text, kernel)                    -> the same, or the result ("status": "ok" | "failed" | "unsupported")
    build(brief, base_config, kernel)      -> the result of one brief, without a model
    guide(base_config)                     -> the instructions for the model

`kernel(resolved, print_sets)` is a function of the page: both arguments and its result are JSON text. The result
is {"overlaps": [[rule id, mm³], ...], "parts": {name: mm³}, "print_sets": {name: {"bodies", "volume", "size"}}}.
"""

import json
import os

from .. import interference as _interf
from . import loop
from . import prompt as PR
from .llm import Manual

HOME = '/designer'
BASE = os.path.join(HOME, 'hardware', 'configs', 'tool_rod.json')
RUN = os.path.join(HOME, 'run')
PROMPT = os.path.join(RUN, 'designer', 'prompt.md')


class BrowserSolids:
    """rules.Solids with the kernel of the page. One call of the kernel answers both questions about a solved
    model, so its result is kept for the build that follows the overlaps."""

    def __init__(self, kernel):
        self.kernel, self._last = kernel, (None, None)

    def _ask(self, model, R):
        if self._last[0] is not R:
            text = self.kernel(json.dumps(model.resolved_json(R)), json.dumps(model.cfg.get('print_sets', {})))
            self._last = (R, json.loads(text))
        return self._last[1]

    def overlaps(self, model, R):
        found = dict(self._ask(model, R)['overlaps'])
        return [(job, found[job['id']]) for job in _interf.jobs(R) if job['id'] in found]

    def build(self, model, R, out_dir):
        k = self._ask(model, R)
        report = {'parts': {}, 'print_sets': {}}
        total = 0.0
        for p in R['parts']:
            vol = k['parts'].get(p['name'], 0.0)
            mass = vol / 1000 * float(p.get('density', 1.0))
            report['parts'][p['name']] = {'volume_cm3': round(vol / 1000, 3), 'mass_g': round(mass, 1)}
            if p.get('mjcf') is not False:
                total += mass
        report['total'] = {'mass_g': round(total, 1)}
        sizes = {}
        for name, ps in k['print_sets'].items():
            report['print_sets'][name] = {'volume_cm3': round(ps['volume'] / 1000, 3), 'bodies': ps['bodies']}
            sizes[name] = ps['size']
        return report, sizes


def _put_base(base_config):
    os.makedirs(os.path.dirname(BASE), exist_ok=True)
    with open(BASE, 'w', encoding='utf-8') as f:
        f.write(base_config)


def _out(result):
    """A result of the loop as JSON text for the page: with the conversation while the model is waited for, with
    the config of the design when one was built."""
    if result['status'] == 'pending':
        with open(PROMPT, encoding='utf-8') as f:
            result['prompt'] = f.read()
        state = loop.load_state(RUN)
        result['messages'] = [{'role': m['role'], 'content': m['content']} for m in state['messages']]
        result['rounds'] = [_round(r) for r in state['rounds']]
    elif result.get('config'):
        with open(os.path.join(RUN, result['config']), encoding='utf-8') as f:
            result['config_json'] = json.load(f)
    return json.dumps(result, ensure_ascii=False)


def _round(r):
    return {'brief': r['brief'], 'issues': r['issues'], 'facts': r['facts']}


def guide(base_config):
    return PR.system_prompt(json.loads(base_config)['params'])


def start(request, base_config, kernel, max_rounds=4):
    import shutil

    _put_base(base_config)
    shutil.rmtree(RUN, ignore_errors=True)
    r = loop.design(request, Manual(PROMPT), RUN, base=BASE, max_rounds=max_rounds, solids=BrowserSolids(kernel))
    return _out(r)


def reply(text, kernel):
    return _out(loop.resume(text, Manual(PROMPT), RUN, solids=BrowserSolids(kernel)))


def build(brief, base_config, kernel):
    import shutil

    _put_base(base_config)
    shutil.rmtree(RUN, ignore_errors=True)
    return _out(loop.build_brief(json.loads(brief), RUN, base=BASE, solids=BrowserSolids(kernel)))
