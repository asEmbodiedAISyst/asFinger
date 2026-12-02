"""The language model behind the designer, as one small interface: `complete(messages) -> text`.

A message is {"role": "system" | "user" | "assistant", "content": text} with an optional "images": [paths] on a
user message. Four kinds of model are here:

    OpenAICompatible   any server that speaks POST /chat/completions (DeepSeek, Gemini, OpenRouter, Groq, Ollama,
                       LM Studio, vLLM, OpenAI ...). Standard library only.
    Anthropic          Claude through the package `anthropic` (not a dependency: `pip install anthropic`).
    Manual             no model: the prompt is written to a file and the run stops until a reply comes back. This is
                       how to use a chat window, or an agent that already runs a model, as the model.
    Scripted           fixed replies, or a function; for tests.

`from_env()` picks one from the environment:

    ASFINGER_LLM            a name of PROVIDERS (deepseek, gemini, openrouter, groq, openai, ollama, anthropic), or
                            "manual". Without it: the first provider whose API key is set.
    ASFINGER_LLM_MODEL      the model id, instead of the default of the provider
    ASFINGER_LLM_BASE_URL   another server that speaks the OpenAI protocol (with ASFINGER_LLM_KEY if it wants a key)
"""

import base64
import json
import mimetypes
import os

# base_url: where /chat/completions lives; key: the environment variable with the API key (None = no key);
# model: the default model id, None = it must be given (the ids of that provider change too often to pin one here)
PROVIDERS = {
    'deepseek': {
        'base_url': 'https://api.deepseek.com',
        'key': 'DEEPSEEK_API_KEY',
        'model': 'deepseek-flash',
        'json_mode': True,
    },
    'gemini': {
        'base_url': 'https://generativelanguage.googleapis.com/v1beta/openai',
        'key': 'GEMINI_API_KEY',
        'model': None,
    },
    'openrouter': {'base_url': 'https://openrouter.ai/api/v1', 'key': 'OPENROUTER_API_KEY', 'model': None},
    'groq': {'base_url': 'https://api.groq.com/openai/v1', 'key': 'GROQ_API_KEY', 'model': None},
    'openai': {'base_url': 'https://api.openai.com/v1', 'key': 'OPENAI_API_KEY', 'model': None},
    'ollama': {'base_url': 'http://localhost:11434/v1', 'key': None, 'model': None},
    'anthropic': {'key': 'ANTHROPIC_API_KEY', 'model': 'claude-opus-5-5'},
}


class LLMError(RuntimeError):
    """The model could not be reached, or it gave no usable text."""


class Pending(Exception):
    """Raised by `Manual`: the prompt is on disk and the run waits for a reply."""

    def __init__(self, path):
        super().__init__(path)
        self.path = path


def _data_url(path):
    mime = mimetypes.guess_type(path)[0] or 'image/png'
    with open(path, 'rb') as f:
        return mime, base64.b64encode(f.read()).decode()


class OpenAICompatible:
    """A server with the OpenAI chat protocol. `extra` is merged into the request body (e.g. {"temperature": 0})."""

    def __init__(self, base_url, model, api_key=None, json_mode=False, extra=None, timeout=180):
        self.base_url, self.model, self.api_key = base_url.rstrip('/'), model, api_key
        self.json_mode, self.extra, self.timeout = json_mode, dict(extra or {}), timeout
        self.usage = {'calls': 0, 'prompt_tokens': 0, 'completion_tokens': 0}

    def _message(self, m):
        if not m.get('images'):
            return {'role': m['role'], 'content': m['content']}
        parts = [{'type': 'text', 'text': m['content']}]
        for path in m['images']:
            mime, data = _data_url(path)
            parts.append({'type': 'image_url', 'image_url': {'url': f'data:{mime};base64,{data}'}})
        return {'role': m['role'], 'content': parts}

    def complete(self, messages):
        import urllib.error
        import urllib.request

        body = {'model': self.model, 'messages': [self._message(m) for m in messages], **self.extra}
        if self.json_mode:
            body['response_format'] = {'type': 'json_object'}
        headers = {'Content-Type': 'application/json'}
        if self.api_key:
            headers['Authorization'] = f'Bearer {self.api_key}'
        req = urllib.request.Request(f'{self.base_url}/chat/completions', json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise LLMError(f'{self.base_url} answered {e.code}: {e.read().decode(errors="replace")[:400]}') from e
        except OSError as e:
            raise LLMError(f'{self.base_url} is not reachable: {e}') from e
        try:
            text = data['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f'unexpected reply: {json.dumps(data)[:400]}') from e
        if not text:
            raise LLMError(f'the model gave no text (finish_reason: {data["choices"][0].get("finish_reason")})')
        u = data.get('usage') or {}
        self.usage['calls'] += 1
        for k in ('prompt_tokens', 'completion_tokens'):
            self.usage[k] += int(u.get(k) or 0)
        return text


class Anthropic:
    """Claude through the official package. The key is read from ANTHROPIC_API_KEY by the package itself."""

    def __init__(self, model='claude-opus-5-5', max_tokens=16000):
        self.model, self.max_tokens = model, max_tokens
        self.usage = {'calls': 0, 'prompt_tokens': 0, 'completion_tokens': 0}

    def _message(self, m):
        if not m.get('images'):
            return {'role': m['role'], 'content': m['content']}
        parts = []
        for path in m['images']:
            mime, data = _data_url(path)
            parts.append({'type': 'image', 'source': {'type': 'base64', 'media_type': mime, 'data': data}})
        return {'role': m['role'], 'content': parts + [{'type': 'text', 'text': m['content']}]}

    def complete(self, messages):
        try:
            import anthropic
        except ImportError as e:
            raise LLMError('The Anthropic backend needs the package `anthropic`: pip install anthropic') from e

        system = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
        turns = [self._message(m) for m in messages if m['role'] != 'system']
        try:
            r = anthropic.Anthropic().messages.create(
                model=self.model, max_tokens=self.max_tokens, system=system, messages=turns
            )
        except anthropic.APIError as e:
            raise LLMError(f'Anthropic API: {e}') from e
        if r.stop_reason == 'refusal':
            raise LLMError('the model declined the request')
        text = ''.join(b.text for b in r.content if b.type == 'text')
        if not text:
            raise LLMError(f'the model gave no text (stop_reason: {r.stop_reason})')
        self.usage['calls'] += 1
        self.usage['prompt_tokens'] += r.usage.input_tokens
        self.usage['completion_tokens'] += r.usage.output_tokens
        return text


class Manual:
    """No model. `complete` writes the conversation so far to `path` as Markdown and raises Pending; whoever reads
    the file (a person with a chat window, an agent) sends the reply back with `asfinger design -o OUT --reply FILE`."""

    usage = None

    def __init__(self, path):
        self.path = path

    def complete(self, messages):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write(render(messages))
        raise Pending(self.path)


class Scripted:
    """Replies from a list, one per call, or from a function of the messages."""

    usage = None

    def __init__(self, replies):
        self.replies, self.calls = replies, []

    def complete(self, messages):
        self.calls.append([dict(m) for m in messages])
        if callable(self.replies):
            return self.replies(messages)
        if len(self.calls) > len(self.replies):
            raise LLMError('the scripted model has no reply left')
        r = self.replies[len(self.calls) - 1]
        return r if isinstance(r, str) else json.dumps(r)


def render(messages):
    """A conversation as one Markdown text, to paste into a chat window."""
    out = []
    for m in messages:
        title = {'system': 'Instructions', 'user': 'Request', 'assistant': 'Your earlier reply'}[m['role']]
        out.append(f'## {title}\n\n{m["content"]}')
        for path in m.get('images') or []:
            out.append(f'(image attached: {path})')
    out.append('## Now\n\nReply with one JSON object and nothing else.')
    return '\n\n'.join(out) + '\n'


def from_env(provider=None, model=None, base_url=None, env=None, manual_path=None, extra=None):
    """The model that the environment (or the arguments) asks for. See the module text for the variables."""
    env = os.environ if env is None else env
    provider = provider or env.get('ASFINGER_LLM')
    model = model or env.get('ASFINGER_LLM_MODEL')
    base_url = base_url or env.get('ASFINGER_LLM_BASE_URL')
    if provider == 'manual':
        return Manual(manual_path or 'prompt.md')
    if base_url:
        if not model:
            raise LLMError('A base URL needs a model id: --model or ASFINGER_LLM_MODEL.')
        return OpenAICompatible(base_url, model, env.get('ASFINGER_LLM_KEY'), extra=extra)
    if not provider:
        provider = next((p for p, s in PROVIDERS.items() if s['key'] and env.get(s['key'])), None)
    if not provider:
        keys = ', '.join(s['key'] for s in PROVIDERS.values() if s['key'])
        raise LLMError(
            f'No language model is set up. Set an API key ({keys}), or ASFINGER_LLM_BASE_URL for a local server, or use --llm manual to paste the prompt into a chat window yourself.'
        )
    if provider not in PROVIDERS:
        raise LLMError(f'Unknown provider "{provider}". Known: {", ".join(PROVIDERS)}, manual.')
    spec = PROVIDERS[provider]
    model = model or spec['model']
    if not model:
        raise LLMError(f'The provider "{provider}" needs a model id: --model or ASFINGER_LLM_MODEL.')
    key = env.get(spec['key']) if spec['key'] else None
    if spec['key'] and not key:
        raise LLMError(f'The provider "{provider}" needs the API key in {spec["key"]}.')
    if provider == 'anthropic':
        return Anthropic(model)
    return OpenAICompatible(spec['base_url'], model, key, json_mode=spec.get('json_mode', False), extra=extra)
