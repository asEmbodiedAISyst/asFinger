"""Command line of the designer:

    asfinger design "a soup spoon for the UR5e" -o out/spoon [--image photo.jpg] [--views]
    asfinger design "..." -o out/spoon --llm deepseek --model deepseek-flash      # which model: see designer/llm.py
    asfinger design "..." -o out/spoon --llm manual      # no API key: writes out/spoon/designer/prompt.md and stops
    asfinger design -o out/spoon --reply reply.json      # ... and continues with the reply of the chat window
    asfinger design --brief brief.json -o out/spoon      # build a brief written by hand or by another program
    asfinger design --prompt                             # print the instructions that the model gets

Exit code: 0 = a tool was built, 1 = not built (the reason is printed), 2 = waiting for a reply (--llm manual).
"""

import argparse
import json
import os
import sys

from . import llm as L
from . import loop
from . import prompt as PR


def main(argv=None):
    ap = argparse.ArgumentParser(prog='asfinger design', description='Design a tool from a request in words.')
    ap.add_argument('request', nargs='?', help='what the tool is for, in any language')
    ap.add_argument('-o', '--out', default='out/design')
    ap.add_argument('--image', action='append', default=[], help='a picture of the tool (the model must read images)')
    ap.add_argument('--llm', help='provider: ' + ', '.join(L.PROVIDERS) + ', manual (default: from the environment)')
    ap.add_argument('--model', help='model id of the provider')
    ap.add_argument('--base-url', help='a server with the OpenAI chat protocol, e.g. http://localhost:11434/v1')
    ap.add_argument(
        '--llm-option',
        action='append',
        default=[],
        metavar='NAME=JSON',
        help='extra field of the request body, e.g. temperature=0',
    )
    ap.add_argument('--rounds', type=int, default=4, help='how many replies of the model are checked at most')
    ap.add_argument(
        '--review',
        choices=['warn', 'always', 'never'],
        default='warn',
        help='show the model the built tool once: when it has warnings, always or never',
    )
    ap.add_argument('--config', help='the tool-rod config to start from (default: hardware/configs/tool_rod.json)')
    ap.add_argument('--views', action='store_true', help='also render pictures (needs mujoco and pillow)')
    ap.add_argument(
        '--reply', metavar='FILE', help='continue a run of --llm manual with the reply in FILE (- = standard input)'
    )
    ap.add_argument('--brief', metavar='FILE', help='build this brief, without a model')
    ap.add_argument('--prompt', action='store_true', help='print the instructions for the model and stop')
    a = ap.parse_args(argv)

    if a.prompt:
        with open(loop.find_base(a.config), encoding='utf-8') as f:
            print(PR.system_prompt(json.load(f)['params']))
        return 0
    try:
        if a.brief:
            with open(a.brief, encoding='utf-8') as f:
                result = loop.build_brief(json.load(f), a.out, a.config, a.views)
        else:
            extra = {}
            for s in a.llm_option:
                k, v = s.split('=', 1)
                try:
                    extra[k] = json.loads(v)
                except ValueError:
                    extra[k] = v
            backend = L.from_env(
                a.llm, a.model, a.base_url, manual_path=os.path.join(a.out, 'designer', 'prompt.md'), extra=extra
            )
            if a.reply:
                text = sys.stdin.read() if a.reply == '-' else open(a.reply, encoding='utf-8').read()
                result = loop.resume(text, backend, a.out, a.views)
            elif a.request:
                result = loop.design(a.request, backend, a.out, a.image, a.config, a.rounds, a.review, a.views)
            else:
                ap.error('give a request, --reply or --brief')
    except (L.LLMError, FileNotFoundError, ValueError) as e:
        print(f'[designer] {e}', file=sys.stderr)
        return 1
    report(result)
    return {'ok': 0, 'pending': 2}.get(result['status'], 1)


def report(result, file=None):
    p = lambda *a: print(*a, file=file or sys.stdout)
    st = result['status']
    if st == 'pending':
        p(f'The prompt is in {result["prompt"]}.')
        p('Give it to a model, save the reply to a file, then run:')
        p(f'  asfinger design -o {result["out_dir"]} --llm manual --reply REPLY_FILE')
        return
    p(f'status: {st}  (rounds: {result["rounds"]})')
    for k in ('match', 'summary'):
        if result.get(k):
            p(f'{k}: {result[k]}')
    for s in result.get('assumptions') or []:
        p(f'assumed: {s}')
    for i in result.get('issues') or []:
        p(f'{i["level"]}: [{i["rule"]}] {i["msg"]}')
    if result.get('note'):
        p(f'note: {result["note"]}')
    for k, v in (result.get('facts') or {}).items():
        p(f'{k}: {v}')
    if st == 'ok':
        p(f'config: {os.path.join(result["out_dir"], result["config"])}')
        p(f'print:  {os.path.join(result["out_dir"], "print")}')
    u = result.get('usage')
    if u:
        p(f'model: {u.get("model")}, {u["calls"]} calls, {u["prompt_tokens"]} + {u["completion_tokens"]} tokens')


if __name__ == '__main__':
    sys.exit(main())
