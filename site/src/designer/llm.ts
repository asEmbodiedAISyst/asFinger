// The language model of the designer page, called straight from the browser with the visitor's own key: a server
// with the OpenAI chat protocol (POST <base>/chat/completions). The same list as src/asfinger/designer/llm.py.
// The page has no server of its own, so the key goes nowhere but to the provider.

export interface Provider { id: string; name: string; baseUrl: string; model: string; json?: boolean; keys?: string }

export const PROVIDERS: Provider[] = [
  { id: 'deepseek', name: 'DeepSeek', baseUrl: 'https://api.deepseek.com', model: 'deepseek-flash', json: true, keys: 'https://platform.deepseek.com/api_keys' },
  { id: 'openai', name: 'OpenAI', baseUrl: 'https://api.openai.com/v1', model: '', keys: 'https://platform.openai.com/api-keys' },
  { id: 'openrouter', name: 'OpenRouter', baseUrl: 'https://openrouter.ai/api/v1', model: '', keys: 'https://openrouter.ai/keys' },
  { id: 'gemini', name: 'Gemini', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai', model: '', keys: 'https://aistudio.google.com/apikey' },
  { id: 'custom', name: 'Other', baseUrl: 'http://localhost:11434/v1', model: '' },
];

export interface Message { role: 'system' | 'user' | 'assistant'; content: string }
export interface Settings { baseUrl: string; model: string; key: string; json?: boolean }

export class LLMError extends Error {}

/** One reply of the model. `image` (a data URL) is attached to the first message of the person. */
export async function complete(s: Settings, messages: Message[], image?: string): Promise<string> {
  const first = messages.findIndex((m) => m.role === 'user');
  const body: any = {
    model: s.model,
    messages: messages.map((m, i) => (image && i === first
      ? { role: m.role, content: [{ type: 'text', text: m.content }, { type: 'image_url', image_url: { url: image } }] }
      : m)),
  };
  if (s.json) body.response_format = { type: 'json_object' };
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (s.key) headers.Authorization = `Bearer ${s.key}`;
  let r: Response;
  try {
    r = await fetch(`${s.baseUrl.replace(/\/$/, '')}/chat/completions`, { method: 'POST', headers, body: JSON.stringify(body) });
  } catch (e: any) {
    // a browser gives no reason: the server is down, the address is wrong, or it does not allow calls from a web page
    throw new LLMError(`network: ${e?.message || e}`);
  }
  const text = await r.text();
  if (!r.ok) throw new LLMError(`${r.status}: ${text.slice(0, 300)}`);
  let out: any;
  try { out = JSON.parse(text).choices[0].message.content; } catch { throw new LLMError(`unexpected reply: ${text.slice(0, 300)}`); }
  if (!out) throw new LLMError('the model gave no text');
  return out;
}
