// The designer page: a request in words -> a brief from a language model -> a built and checked tool.
// The loop is the Python of src/asfinger/designer, run by the engine worker (Pyodide + manifold-3d); this file is
// the conversation with the model and the screen. The page itself calls no model: the prompt is copied into the
// visitor's own chat model or agent, and the reply is pasted back (`chat`). Two more ways exist in the code and are
// off unless the site is built with their variable:
//   key    PUBLIC_DESIGNER_KEY=1: the visitor's own API key, sent from this browser straight to the provider
//   trial  PUBLIC_DESIGNER_API=<address>: an address that takes the same request without a key. That needs a small
//          server, which the static site does not have.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Engine } from '../engine/client';
import type { SolveResult } from '../engine/types';
import { LANGS, LANG_LABEL, PRODUCT, langPath, type Lang } from '../i18n';
import { onThemeChange } from '../theme';
import { ToolView, type Pose3 } from './viewer';
import { PROVIDERS, complete, LLMError, type Message } from './llm';
import logo from '../components/logo.svg?raw';
import './designer.css';

const BASE = import.meta.env.BASE_URL.replace(/\/$/, '');
const TRIAL: string = (import.meta.env.PUBLIC_DESIGNER_API as string | undefined) ?? '';
const OWN_KEY = (import.meta.env.PUBLIC_DESIGNER_KEY as string | undefined) === '1';
const STORE = 'asfinger.designer';

interface Issue { rule: string; level: 'error' | 'warn' | 'info'; msg: string }
interface Round { brief: any; issues: Issue[]; facts: Record<string, any> }
interface Result {
  status: 'pending' | 'ok' | 'failed' | 'unsupported';
  rounds: number | Round[];
  prompt?: string; messages?: Message[];
  brief?: any; match?: string; summary?: string; assumptions?: string[];
  issues?: Issue[]; facts?: Record<string, any>; config_json?: any; note?: string;
}
type Mode = 'chat' | 'key' | 'trial';
const MODES = [...(TRIAL ? ['trial'] : []), 'chat', ...(OWN_KEY ? ['key'] : [])] as Mode[];
type Phase = 'idle' | 'model' | 'build' | 'paste' | 'done';

const S = {
  en: {
    title: 'Designer', editor: 'Editor', docs: 'Docs',
    lead: 'Say what the tool is for. A language model picks the parts and says how the tool is used; the program shapes, builds and checks it.',
    request: 'What should the tool do?', placeholder: 'a soup spoon for the UR5e, about 5 cm wide',
    examples: ['a soup spoon for the UR5e', 'a spatula to flip pancakes, on a Franka', 'a hook to pull open a drawer', 'a small rake to gather Lego bricks on a table'],
    picture: 'Picture (optional)', pictureChat: 'Attach your picture in the chat window, next to the prompt.', remove: 'Remove',
    model: 'Your own model', chat: 'Copy and paste', key: 'My API key', trial: 'Free trial',
    chatHint: 'This page calls no model. It gives you a prompt: copy it into your own chat model or agent (Claude, ChatGPT, DeepSeek, Kimi ...) and paste the reply here. No key, no account.',
    agentHint: 'An agent with tools can do the whole loop itself with the plugin.', agentLink: 'How to install it',
    keyHint: 'The key goes from this browser straight to the provider. This site has no server and never sees it.',
    trialHint: 'A few designs per day on a shared key.',
    provider: 'Provider', baseUrl: 'Address', modelId: 'Model', apiKey: 'API key', remember: 'Keep the key in this browser', getKey: 'Get a key',
    go: 'Design', again: 'New design', stop: 'Stop',
    engine: 'Loading the engine ...', engineFailed: 'The engine did not start: ',
    asking: 'The model is thinking ...', building: 'Building and checking ...',
    step1: '1. Copy this prompt into a chat model', step1b: '1. Copy this message into the same chat', copy: 'Copy', copied: 'Copied',
    step2: '2. Paste the reply of the model here', check: 'Build and check', replyPlaceholder: '{ "name": ... }',
    round: 'Round', built: 'built', notBuilt: 'not built',
    ok: 'Built', failed: 'Not built', unsupported: 'Cannot be made here',
    match: { exact: 'matches the request', approximate: 'approximate', unsupported: 'unsupported' } as Record<string, string>,
    assumed: 'Assumed', warnings: 'Warnings', errors: 'Errors', notes: 'Notes for assembly',
    numbers: 'Measured on the built tool',
    f: { size: 'Print size', mass: 'Mass with camera', rod: 'Rod', load: 'Load', give: 'TCP gives way', cam: 'Camera to TCP', pose: 'Working pose', neck: 'Neck', chosen: 'Chosen by the program' },
    poseText: (a: number, b: number) => `flange ${a}° from straight down, head ${b}° below level`,
    neckText: (a: number, r: number) => `${a}° bend, radius ${r} mm`,
    of: 'of', allowed: 'allowed',
    download: 'Download', stl: 'STL to print', config: 'Config', brief: 'Brief',
    work: 'Working pose', mount: 'On the flange',
    emptyView: 'The tool appears here.',
    llmFailed: 'The model could not be reached: ', llmCors: ' The provider may not allow calls from a web page: use the chat window instead.',
    needKey: 'Enter an API key and a model id.',
    later: 'The page keeps nothing on a server. A design is gone when you close the tab: download what you want to keep.',
  },
  zh: {
    title: '设计器', editor: '编辑器', docs: '文档',
    lead: '说出这个工具要做什么。语言模型负责选部件、说明工具怎么用；程序据此定形、生成并检查。',
    request: '这个工具要做什么？', placeholder: '给 UR5e 做一个喝汤的勺子，勺口大约 5 cm',
    examples: ['给 UR5e 做一个喝汤的勺子', '装在 Franka 上翻煎饼的铲子', '一个能拉开抽屉的钩子', '在桌面上拢乐高积木的小耙子'],
    picture: '图片（可选）', pictureChat: '图片请在聊天窗口里和提示词一起发。', remove: '移除',
    model: '用你自己的模型', chat: '复制粘贴', key: '我的 API key', trial: '免费体验',
    chatHint: '本页面不调用任何模型。它给你一段提示词：复制到你自己的聊天模型或智能体（Claude、ChatGPT、DeepSeek、Kimi 等），再把回复粘贴回来。不需要 key，也不需要账号。',
    agentHint: '带工具的智能体可以装上插件，自己完成整个流程。', agentLink: '安装方法',
    keyHint: 'key 从本浏览器直接发给模型服务商。本站没有服务器，看不到它。',
    trialHint: '共享 key，每天可以生成几次。',
    provider: '服务商', baseUrl: '地址', modelId: '模型', apiKey: 'API key', remember: '把 key 保存在本浏览器', getKey: '获取 key',
    go: '开始设计', again: '重新设计', stop: '停止',
    engine: '正在加载引擎……', engineFailed: '引擎没有启动：',
    asking: '模型正在思考……', building: '正在生成并检查……',
    step1: '1. 把这段提示词复制到聊天模型', step1b: '1. 把这段消息复制到同一个对话', copy: '复制', copied: '已复制',
    step2: '2. 把模型的回复粘贴到这里', check: '生成并检查', replyPlaceholder: '{ "name": ... }',
    round: '第', built: '已生成', notBuilt: '未生成',
    ok: '已生成', failed: '未能生成', unsupported: '这里做不了',
    match: { exact: '符合需求', approximate: '近似', unsupported: '不支持' } as Record<string, string>,
    assumed: '假设', warnings: '警告', errors: '错误', notes: '装配提示',
    numbers: '成品实测',
    f: { size: '打印尺寸', mass: '含相机质量', rod: '杆', load: '载荷', give: 'TCP 挠度', cam: '相机到 TCP', pose: '工作姿态', neck: '颈部', chosen: '由程序选定' },
    poseText: (a: number, b: number) => `法兰偏离竖直向下 ${a}°，工具头低于水平 ${b}°`,
    neckText: (a: number, r: number) => `弯 ${a}°，半径 ${r} mm`,
    of: '/', allowed: '允许',
    download: '下载', stl: '打印用 STL', config: '配置文件', brief: '简表',
    work: '工作姿态', mount: '装在法兰上',
    emptyView: '生成的工具会显示在这里。',
    llmFailed: '连不上模型：', llmCors: ' 这家服务商可能不允许网页直接调用，请改用聊天窗口。',
    needKey: '请填写 API key 和模型名。',
    later: '页面不在服务器上保存任何东西。关闭标签页后设计就没有了，需要的请下载。',
  },
};

function download(name: string, data: BlobPart, type: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

interface Saved { mode?: Mode; provider?: string; baseUrl?: string; model?: string; key?: string; remember?: boolean }
const load = (): Saved => { try { return JSON.parse(localStorage.getItem(STORE) || '{}'); } catch { return {}; } };

function IssueList({ issues, t }: { issues: Issue[]; t: typeof S.en }) {
  const groups: [Issue['level'], string][] = [['error', t.errors], ['warn', t.warnings], ['info', t.notes]];
  return (
    <>
      {groups.map(([level, title]) => {
        const list = issues.filter((i) => i.level === level);
        return list.length ? (
          <div key={level} className={`dz-issues ${level}`}>
            <h4>{title}</h4>
            <ul>{list.map((i, k) => <li key={k}><code>{i.rule}</code> {i.msg}</li>)}</ul>
          </div>
        ) : null;
      })}
    </>
  );
}

function Facts({ facts, t }: { facts: Record<string, any>; t: typeof S.en }) {
  const rows: [string, string][] = [];
  const n = (v: number, d = 0) => v.toFixed(d).replace(/\.0+$/, '');
  if (facts.print_size_mm) rows.push([t.f.size, `${facts.print_size_mm.map((v: number) => n(v)).join(' × ')} mm`]);
  if (facts.mass_g != null) rows.push([t.f.mass, `${n(facts.mass_g)} g`]);
  const st = facts.strength;
  if (st) {
    rows.push([t.f.rod, `Ø ${n(st.rod_D_mm, 1)} mm`]);
    rows.push([t.f.load, `${n(st.load_N, 1)} N`]);
    rows.push([t.f.give, `${n(st.tcp_gives_way_mm, 1)} mm (${t.allowed} ${n(st.allowed_mm, 1)})`]);
  }
  if (facts.camera_to_tcp_mm != null) rows.push([t.f.cam, `${n(facts.camera_to_tcp_mm)} mm`]);
  const wp = facts.working_pose;
  if (wp) rows.push([t.f.pose, t.poseText(Math.round(wp.flange_axis_from_straight_down_deg), Math.round(wp.head_forward_below_horizontal_deg))]);
  if (facts.neck && facts.neck.bend_deg >= 0.5) rows.push([t.f.neck, t.neckText(Math.round(facts.neck.bend_deg), Math.round(facts.neck.radius_mm))]);
  const ch = facts.chosen_by_the_program;
  if (ch && Object.keys(ch).length) rows.push([t.f.chosen, Object.entries(ch).map(([k, v]) => `${k} = ${v}`).join(', ')]);
  return <dl className="dz-facts">{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

export default function Designer({ lang = 'en' }: { lang?: Lang }) {
  const t = S[lang];
  const saved = useMemo(load, []);
  const engine = useRef<Engine | null>(null);
  const base = useRef('');
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<ToolView | null>(null);
  const run = useRef(0);   // a newer run makes the older one stop at its next step

  const [ready, setReady] = useState<'loading' | 'ready' | string>('loading');
  const [request, setRequest] = useState('');
  const [image, setImage] = useState<{ name: string; url: string } | null>(null);
  const [mode, setMode] = useState<Mode>(saved.mode === 'key' && OWN_KEY ? 'key' : TRIAL ? 'trial' : 'chat');
  const [provider, setProvider] = useState(saved.provider || 'deepseek');
  const [baseUrl, setBaseUrl] = useState(saved.baseUrl || PROVIDERS[0].baseUrl);
  const [model, setModel] = useState(saved.model ?? PROVIDERS[0].model);
  const [key, setKey] = useState(saved.key || '');
  const [remember, setRemember] = useState(!!saved.remember);
  const [phase, setPhase] = useState<Phase>('idle');
  const [pending, setPending] = useState<Result | null>(null);
  const [rounds, setRounds] = useState<Round[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [solved, setSolved] = useState<SolveResult | null>(null);
  const [reply, setReply] = useState('');
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [pose, setPose] = useState<Pose3>('work');

  useEffect(() => {
    const e = new Engine();
    engine.current = e;
    Promise.all([e.init(), fetch(`${BASE}/configs/tool_rod.json`).then((r) => r.text())])
      .then(([, txt]) => { base.current = txt; setReady('ready'); })
      .catch((err) => setReady(String(err?.message || err)));
    view.current = new ToolView(host.current!);
    const off = onThemeChange(() => view.current?.retheme());
    return () => { off(); view.current?.dispose(); view.current = null; };
  }, []);

  useEffect(() => {
    const s: Saved = { mode, provider, baseUrl, model, remember, ...(remember ? { key } : {}) };
    try { localStorage.setItem(STORE, JSON.stringify(s)); } catch { /* private mode */ }
  }, [mode, provider, baseUrl, model, key, remember]);

  useEffect(() => {
    if (solved) view.current?.show(solved.meshes, solved.resolved.frames, pose);
  }, [pose]);

  const pickProvider = (id: string) => {
    const p = PROVIDERS.find((q) => q.id === id)!;
    setProvider(id); setBaseUrl(p.baseUrl); setModel(p.model);
  };

  /** Take what the loop returned: ask the model again, wait for a paste, or show the result. */
  async function handle(res: Result, id: number) {
    while (id === run.current) {
      if (res.status !== 'pending') {
        setPending(null); setResult(res); setPhase('done');
        if (res.status === 'ok' && res.config_json) {
          const s = await engine.current!.solve(res.config_json, {}, {}, lang);
          if (s && id === run.current) { setSolved(s); view.current?.show(s.meshes, s.resolved.frames, pose); }
        }
        return;
      }
      setPending(res); setRounds(res.rounds as Round[]);
      if (mode === 'chat') { setReply(''); setCopied(false); setPhase('paste'); return; }
      setPhase('model');
      let text: string;
      try {
        const p = PROVIDERS.find((q) => q.id === provider);
        text = await complete(mode === 'trial' ? { baseUrl: TRIAL, model: '', key: '' } : { baseUrl, model, key, json: p?.json && baseUrl === p.baseUrl },
          res.messages!, image?.url);
      } catch (e: any) {
        if (id !== run.current) return;
        setError(t.llmFailed + (e?.message || e) + (e instanceof LLMError && String(e.message).startsWith('network') ? t.llmCors : ''));
        setPhase('idle');
        return;
      }
      if (id !== run.current) return;
      setPhase('build');
      res = await engine.current!.design<Result>('reply', text);
    }
  }

  async function start() {
    if (!request.trim() || ready !== 'ready') return;
    if (mode === 'key' && (!key.trim() || !model.trim())) { setError(t.needKey); return; }
    const id = ++run.current;
    setError(''); setResult(null); setSolved(null); setRounds([]); setPending(null);
    view.current?.clear();
    setPhase('build');
    try {
      await handle(await engine.current!.design<Result>('start', request, base.current), id);
    } catch (e: any) { if (id === run.current) { setError(String(e?.message || e)); setPhase('idle'); } }
  }

  async function sendReply() {
    if (!reply.trim()) return;
    const id = run.current;
    setPhase('build');
    try {
      await handle(await engine.current!.design<Result>('reply', reply), id);
    } catch (e: any) { if (id === run.current) { setError(String(e?.message || e)); setPhase('paste'); } }
  }

  const stop = () => { run.current++; setPhase('idle'); setPending(null); };

  // chat window: the whole prompt first, afterwards only the new message (the chat keeps the rest)
  const first = !pending || (pending.messages?.length ?? 0) <= 2;
  const toCopy = pending ? (first ? pending.prompt! : pending.messages![pending.messages!.length - 1].content) : '';
  const copy = () => { navigator.clipboard?.writeText(toCopy).then(() => setCopied(true), () => {}); };

  const busy = phase === 'model' || phase === 'build';
  const name = result?.brief?.name || 'tool';
  const onImage = (f: File | undefined) => {
    if (!f) return;
    const r = new FileReader();
    r.onload = () => setImage({ name: f.name, url: String(r.result) });
    r.readAsDataURL(f);
  };

  return (
    <div className="dz">
      <aside className="dz-side">
        <header className="dz-top">
          <a className="dz-brand" href={langPath(lang)}><span dangerouslySetInnerHTML={{ __html: logo }} />{PRODUCT[lang]}</a>
          <span className="dz-crumb">{t.title}</span>
          <nav>
            <a href={langPath(lang, 'editor')}>{t.editor}</a>
            <a href={langPath(lang, 'docs/user/designer/')}>{t.docs}</a>
            {LANGS.filter((l) => l !== lang).map((l) => <a key={l} href={langPath(l, 'designer')} hrefLang={l} lang={l}>{LANG_LABEL[l]}</a>)}
          </nav>
        </header>

        <div className="dz-scroll">
          <p className="dz-lead">{t.lead}</p>

          <label className="dz-label" htmlFor="dz-request">{t.request}</label>
          <textarea id="dz-request" className="dz-input" rows={3} value={request} placeholder={t.placeholder}
            onChange={(e) => setRequest(e.target.value)} disabled={busy || phase === 'paste'} />
          <div className="dz-chips">
            {t.examples.map((x) => <button key={x} className="dz-chip" disabled={busy || phase === 'paste'} onClick={() => setRequest(x)}>{x}</button>)}
          </div>

          <div className="dz-label">{t.model}</div>
          {MODES.length > 1 && (
            <div className="dz-seg" role="radiogroup" aria-label={t.model}>
              {MODES.map((m) => (
                <button key={m} role="radio" aria-checked={mode === m} className={mode === m ? 'on' : ''} disabled={busy || phase === 'paste'} onClick={() => setMode(m)}>{t[m]}</button>
              ))}
            </div>
          )}
          <p className="dz-hint">{mode === 'chat' ? t.chatHint : mode === 'key' ? t.keyHint : t.trialHint}</p>
          {mode === 'chat' && <p className="dz-hint">{t.agentHint} <a href={langPath(lang, 'docs/user/designer/')}>{t.agentLink}</a></p>}
          {mode === 'key' && (
            <div className="dz-key">
              <label>{t.provider}
                <select value={provider} onChange={(e) => pickProvider(e.target.value)}>
                  {PROVIDERS.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </label>
              <label>{t.modelId}<input value={model} onChange={(e) => setModel(e.target.value)} spellCheck={false} /></label>
              <label className="wide">{t.baseUrl}<input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} spellCheck={false} /></label>
              <label className="wide">{t.apiKey}
                <input type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" spellCheck={false} />
              </label>
              <label className="check wide"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />{t.remember}</label>
              {PROVIDERS.find((p) => p.id === provider)?.keys && <a className="wide" href={PROVIDERS.find((p) => p.id === provider)!.keys} target="_blank" rel="noreferrer">{t.getKey} ↗</a>}
            </div>
          )}
          {mode !== 'chat' ? (
            <div className="dz-picture">
              <span className="dz-label">{t.picture}</span>
              {image ? <span className="dz-file">{image.name} <button className="dz-link" onClick={() => setImage(null)}>{t.remove}</button></span>
                : <input type="file" accept="image/*" onChange={(e) => onImage(e.target.files?.[0])} />}
            </div>
          ) : <p className="dz-hint">{t.pictureChat}</p>}

          <div className="dz-actions">
            <button className="dz-btn primary" onClick={start} disabled={busy || phase === 'paste' || ready !== 'ready' || !request.trim()}>
              {phase === 'done' ? t.again : t.go}
            </button>
            {(busy || phase === 'paste') && <button className="dz-btn" onClick={stop}>{t.stop}</button>}
            <span className="dz-status" role="status">
              {ready === 'loading' ? t.engine : ready !== 'ready' ? t.engineFailed + ready : phase === 'model' ? t.asking : phase === 'build' ? t.building : ''}
            </span>
          </div>
          {error && <p className="dz-error" role="alert">{error}</p>}

          {rounds.map((r, i) => (
            <section key={i} className="dz-round">
              <h3>{lang === 'zh' ? `${t.round} ${i + 1} 轮` : `${t.round} ${i + 1}`}
                <span className={r.issues.some((x) => x.level === 'error') ? 'bad' : 'good'}>{r.issues.some((x) => x.level === 'error') ? t.notBuilt : t.built}</span>
              </h3>
              {r.brief && <p className="dz-mono">{[r.brief.tool, r.brief.carrier, r.brief.camera].filter(Boolean).join(' · ')}{r.brief.params ? ' · ' + Object.entries(r.brief.params).map(([k, v]) => `${k} ${v}`).join(', ') : ''}</p>}
              <IssueList issues={r.issues} t={t} />
            </section>
          ))}

          {phase === 'paste' && pending && (
            <section className="dz-paste">
              <h3>{first ? t.step1 : t.step1b}</h3>
              <pre className="dz-prompt" tabIndex={0}>{toCopy}</pre>
              <button className="dz-btn" onClick={copy}>{copied ? t.copied : t.copy}</button>
              <h3><label htmlFor="dz-reply">{t.step2}</label></h3>
              <textarea id="dz-reply" className="dz-input dz-mono" rows={6} value={reply} placeholder={t.replyPlaceholder} onChange={(e) => setReply(e.target.value)} spellCheck={false} />
              <button className="dz-btn primary" onClick={sendReply} disabled={!reply.trim()}>{t.check}</button>
            </section>
          )}

          {result && (
            <section className={`dz-result ${result.status}`}>
              <h2>{t[result.status as 'ok' | 'failed' | 'unsupported']}
                {result.status === 'ok' && result.match && <span className={`dz-match ${result.match}`}>{t.match[result.match] ?? result.match}</span>}
              </h2>
              {result.summary && <p>{result.summary}</p>}
              {!!result.assumptions?.length && <><h4>{t.assumed}</h4><ul>{result.assumptions.map((a, i) => <li key={i}>{a}</li>)}</ul></>}
              {result.issues && <IssueList issues={result.issues} t={t} />}
              {result.status === 'ok' && result.facts && <><h4>{t.numbers}</h4><Facts facts={result.facts} t={t} /></>}
              {result.status === 'ok' && (
                <div className="dz-downloads">
                  <span>{t.download}</span>
                  <button className="dz-btn" disabled={!solved} onClick={async () => { const s = await engine.current!.stl('set', 'ipush_print'); download(`${name}.stl`, s.bytes, 'model/stl'); }}>{t.stl}</button>
                  <button className="dz-btn" onClick={() => download(`${name}.json`, JSON.stringify(result.config_json, null, 1), 'application/json')}>{t.config}</button>
                  <button className="dz-btn" onClick={() => download(`${name}.brief.json`, JSON.stringify({ ...result.brief, params: { ...result.brief?.params, ...result.facts?.chosen_by_the_program } }, null, 1), 'application/json')}>{t.brief}</button>
                </div>
              )}
            </section>
          )}
          <p className="dz-hint dz-foot">{t.later}</p>
        </div>
      </aside>

      <main className="dz-view">
        <div className="dz-canvas" ref={host} />
        {!solved && <p className="dz-empty">{ready === 'loading' ? t.engine : t.emptyView}</p>}
        {solved && (
          <div className="dz-seg dz-pose" role="radiogroup">
            {(['work', 'mount'] as Pose3[]).map((p) => <button key={p} role="radio" aria-checked={pose === p} className={pose === p ? 'on' : ''} onClick={() => setPose(p)}>{t[p]}</button>)}
          </div>
        )}
      </main>
    </div>
  );
}
