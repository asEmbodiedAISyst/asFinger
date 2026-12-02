// The guide (button "Guide" at the bottom left of the View). Two forms of the same seven steps (src/data/guide.ts):
//   GuidePanel  the large panel: every step listed on the left, the chosen one explained on the right with a
//               sketch of the layout; "Start the interactive guide" turns it into the small card below
//   GuideTour   the interactive guide: a small card with the step number and name, at the bottom left above the
//               Guide button and as wide as the Config column, so the middle of the View stays free. It outlines the part
//               of the editor the step is about (GuideRings) and goes on by itself once the step is done, as told by the
//               events the editor sends (`event`). Steps without a `done` have a "Next" button only.
import { Fragment, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { GUIDE, type GuideEvent, type MapArea } from '../data/guide';
import { GROUPS } from '../data/catalog';
import { Ico } from './icons';
import { useStackHeight } from './stack';
import { REPO_URL, makeT, useI18n, type Txt } from '../i18n';

export const ISSUES_URL = `${REPO_URL}/issues`;

/** The latest thing the user did that a step may wait for; `n` counts up so the same kind twice is seen twice. */
export interface GuideSignal { n: number; kind: GuideEvent; detail?: string }

/** `code` in a guide text (between backticks) is set in the code font. */
function Rich({ v }: { v: Txt }) {
  const { tx } = useI18n();
  return <>{tx(v).split('`').map((s, i) => (i % 2 ? <code key={i}>{s}</code> : <Fragment key={i}>{s}</Fragment>))}</>;
}

/** Copy link + report an issue: the last step of both forms. */
function Share({ onEvent }: { onEvent: (k: GuideEvent) => void }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    const url = location.origin + location.pathname;
    try { await navigator.clipboard.writeText(url); } catch {
      const el = Object.assign(document.createElement('textarea'), { value: url });
      document.body.appendChild(el); el.select(); document.execCommand('copy'); el.remove();
    }
    setCopied(true); setTimeout(() => setCopied(false), 2000);
    onEvent('copy');
  };
  return (
    <div className="guide-share">
      <button className="btn" onClick={copy}><Ico name={copied ? 'check' : 'copy'} size={14} />{t(copied ? 'copied' : 'copyLink')}</button>
      <a className="btn" href={ISSUES_URL} target="_blank" rel="noopener" onClick={() => onEvent('issue')}><Ico name="issue" size={14} />{t('reportIssue')}</a>
    </div>
  );
}

/** A small sketch of the editor's layout with the areas of one step highlighted. */
function LayoutSketch({ on, labels }: { on: MapArea[]; labels: boolean }) {
  const { t } = useI18n();
  const c = (a: MapArea) => 'mm-area' + (on.includes(a) ? ' on' : '');
  return (
    <svg className="layout-sketch" viewBox="0 0 360 210" role="img" aria-label={t('guideLayout')}>
      <rect className="mm-frame" x="0.5" y="0.5" width="359" height="209" rx="8" />
      {/* View: the whole background; outlined only when it is the subject */}
      <rect className={'mm-view' + (on.includes('view') ? ' on' : '')} x="108" y="30" width="148" height="154" rx="6" />
      {/* the pusher in the middle */}
      <g className="mm-tool">
        <rect x="164" y="146" width="32" height="9" rx="1.5" />
        <path d="M176 146 192 96M184 146 200 96" />
        <rect x="186" y="62" width="44" height="24" rx="4" transform="rotate(-28 208 74)" />
      </g>
      {/* top strip */}
      <rect className="mm-pill" x="8" y="8" width="56" height="14" rx="4" />
      <rect className={c('bar')} x="118" y="8" width="124" height="14" rx="4" />
      {[0, 1, 2, 3, 4].map((i) => <rect key={i} className="mm-dot" x={124 + i * 20} y="12" width="14" height="6" rx="2" />)}
      <rect className="mm-pill" x="276" y="8" width="76" height="14" rx="4" />
      {/* Config: rail + cards */}
      <rect className={c('config')} x="8" y="30" width="16" height="76" rx="4" />
      {[0, 1, 2, 3, 4].map((i) => <rect key={i} className="mm-dot" x="11" y={35 + i * 14} width="10" height="9" rx="2" />)}
      <rect className={c('config')} x="28" y="30" width="72" height="90" rx="4" />
      {[0, 1, 2].map((r) => [0, 1, 2].map((k) => <rect key={`${r}${k}`} className="mm-dot" x={33 + k * 22} y={46 + r * 22} width="18" height="18" rx="3" />))}
      {/* Inspect: info, parameters, export */}
      <rect className={c('inspect')} x="262" y="30" width="90" height="172" rx="4" />
      {[0, 1, 2].map((i) => <rect key={i} className="mm-dot" x="268" y={52 + i * 9} width={70 - i * 14} height="4" rx="2" />)}
      <rect className={c('params')} x="266" y="86" width="82" height="74" rx="3" />
      {[0, 1, 2, 3].map((i) => <Fragment key={i}><rect className="mm-dot" x="271" y={94 + i * 16} width="40" height="4" rx="2" /><rect className="mm-dot" x="271" y={101 + i * 16} width="72" height="2" rx="1" /></Fragment>)}
      <rect className={c('export')} x="266" y="166" width="82" height="30" rx="3" />
      <rect className="mm-dot" x="271" y="173" width="34" height="8" rx="2" /><rect className="mm-dot" x="309" y="173" width="34" height="8" rx="2" />
      <rect className="mm-dot" x="271" y="185" width="34" height="8" rx="2" />
      {/* bottom line: the guide button and the status */}
      <rect className={c('guide')} x="8" y="190" width="38" height="12" rx="3" />
      <rect className="mm-dot" x="52" y="194" width="50" height="4" rx="2" />
      {labels && (
        <g className="mm-labels">
          <text x="54" y="138">Config</text>
          <text x="182" y="46">View</text>
          <text x="307" y="44">Inspect</text>
        </g>
      )}
    </svg>
  );
}

interface PanelProps {
  step: number;
  onStep: (i: number) => void;
  onClose: () => void;
  onStart: () => void;               // to the interactive guide, from this step
  onEvent: (k: GuideEvent) => void;
}

export function GuidePanel(p: PanelProps) {
  const { t, tx } = useI18n();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); }, []);
  const s = GUIDE[p.step];
  const last = p.step === GUIDE.length - 1;
  const list = (part: 'overview' | 'basics') => (
    <ol>
      {GUIDE.map((g, i) => g.part !== part ? null : (
        <li key={g.id}>
          <button className={'guide-step' + (i === p.step ? ' on' : '')} aria-current={i === p.step ? 'step' : undefined} onClick={() => p.onStep(i)}>
            <span className="guide-n">{i + 1}</span>{tx(g.name)}
          </button>
        </li>
      ))}
    </ol>
  );
  return (
    <dialog ref={ref} className="guide-panel" aria-labelledby="guide-title"
      onCancel={(e) => { e.preventDefault(); p.onClose(); }}
      onClick={(e) => { if (e.target === e.currentTarget) p.onClose(); }}>
      <header className="guide-head">
        <Ico name="guide" size={22} />
        <h2 id="guide-title">{t('guideTitle')}</h2>
        <button className="icon-btn" title={t('closePanel')} aria-label={t('closePanel')} onClick={p.onClose}><Ico name="close" size={18} /></button>
      </header>
      <div className="guide-body">
        <nav className="guide-nav" aria-label={t('guideTitle')}>
          <h3>{t('guideOverview')}</h3>
          {list('overview')}
          <h3>{t('guideBasics')}</h3>
          {list('basics')}
        </nav>
        <article className="guide-page" aria-live="polite">
          <div className="eyebrow">{p.step + 1} / {GUIDE.length}</div>
          <h3>{tx(s.name)}</h3>
          <LayoutSketch on={s.map} labels={s.id === 'areas'} />
          {s.body.map((b, i) => Array.isArray(b)
            ? <ul key={i}>{b.map((x, k) => <li key={k}><Rich v={x} /></li>)}</ul>
            : <p key={i}><Rich v={b} /></p>)}
          {s.id === 'share' && <Share onEvent={p.onEvent} />}
        </article>
      </div>
      <footer className="guide-foot">
        <button className="btn" disabled={p.step === 0} onClick={() => p.onStep(p.step - 1)}>{t('guideBack')}</button>
        <button className="btn" disabled={last} onClick={() => p.onStep(p.step + 1)}>{t('guideNext')}</button>
        <span className="spacer" />
        <span className="mute sm guide-start-hint">{t('guideStartHint')}</span>
        <button className="btn primary" onClick={p.onStart}><Ico name="play" size={14} />{t('guideStart')}</button>
      </footer>
    </dialog>
  );
}

// ---------- interactive guide

type Box = { x: number; y: number; w: number; h: number };
const rectOf = (sel: string): Box | null => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return r.width && r.height ? { x: r.left, y: r.top, w: r.width, h: r.height } : null;
};
const first = (...sels: string[]) => { for (const s of sels) { const b = rectOf(s); if (b) return b; } return null; };
// the free part of the View: between the Config column (its cards, or the guide card below them) and Inspect,
// the top strip and the bottom line
function viewBox(): Box | null {
  const gap = 12;
  const L = first('.left', '.rail'), C = rectOf('.tour'), R = first('.right', '.inspect-tab'), T = rectOf('.topbar'), B = rectOf('.vp-bottom');
  const x = Math.max(L ? L.x + L.w : 0, C ? C.x + C.w : 0) + gap, y = (T ? T.y + T.h : 0) + gap;
  const r = (R ? R.x : innerWidth) - gap, b = (B ? B.y : innerHeight) - gap;
  return r - x > 40 && b - y > 40 ? { x, y, w: r - x, h: b - y } : null;
}

type Target = { key: string; label?: string; box: () => Box | null };
type Ring = { key: string; label?: string; b: Box };
function targetsOf(id: string, t: ReturnType<typeof makeT>): Target[] {
  // Config: the rail, and the open cards beside it as a ring of their own (they are shorter than the rail or longer)
  const rail = () => rectOf('.rail'), cards = () => rectOf('.left');
  const inspect = () => first('.right', '.inspect-tab');
  switch (id) {
    case 'areas': return [
      { key: 'c', label: t('areaConfig'), box: rail }, { key: 'l', box: cards },
      { key: 'v', label: t('areaView'), box: viewBox },
      { key: 'i', label: t('areaInspect'), box: inspect },
    ];
    case 'select': return [{ key: 'c', box: rail }, { key: 'l', box: cards }];
    case 'view': return [{ key: 'v', box: viewBox }, { key: 'b', box: () => rectOf('.summary') }];
    case 'params': return [{ key: 'p', box: () => first('.right .params:not(.empty)', '.right .params.empty .btn', '.inspect-tab') }];
    case 'export': return [{ key: 'e', box: () => first('.right .export', '.right .params.empty .btn', '.inspect-tab') }];
    default: return [];
  }
}

/** Outlines over the parts of the editor that the current step is about; they follow the panels as they open. */
function GuideRings({ id }: { id: string }) {
  const { lang } = useI18n();
  const [boxes, setBoxes] = useState<Ring[]>([]);
  useLayoutEffect(() => {
    const targets = targetsOf(id, makeT(lang));
    let raf = 0, last = '';
    const tick = () => {
      const next: Ring[] = [];
      for (const x of targets) { const b = x.box(); if (b) next.push({ key: x.key, label: x.label, b }); }
      const sig = JSON.stringify(next);
      if (sig !== last) { last = sig; setBoxes(next); }
      raf = requestAnimationFrame(tick);
    };
    tick();
    return () => cancelAnimationFrame(raf);
  }, [id, lang]);
  return (
    <div className="guide-rings" aria-hidden="true">
      {boxes.map(({ key, label, b }) => (
        <div key={key} className={'guide-ring' + (key === 'v' ? ' center' : '')} style={{ left: b.x - 4, top: b.y - 4, width: b.w + 8, height: b.h + 8 }}>
          {label && <span className="guide-ring-label">{label}</span>}
        </div>
      ))}
    </div>
  );
}

interface TourProps {
  step: number;
  onStep: (i: number) => void;
  onExit: () => void;
  onPanel: () => void;               // back to the large panel, at this step
  signal: GuideSignal | null;
  onEvent: (k: GuideEvent) => void;
}

export function GuideTour(p: TourProps) {
  const { t, tx } = useI18n();
  const s = GUIDE[p.step];
  const last = p.step === GUIDE.length - 1;
  const [done, setDone] = useState(false);
  const [opened, setOpened] = useState<string[]>([]);    // step "select": the groups opened so far
  const start = useRef(p.signal?.n ?? 0);                  // only what happens after the step starts counts
  const card = useRef<HTMLElement>(null);
  useStackHeight(card, '--tour-stack', true);              // the alerts and the Config cards make room for the card
  useEffect(() => { setDone(false); setOpened([]); start.current = p.signal?.n ?? 0; }, [p.step]);

  useEffect(() => {
    const e = p.signal;
    if (!e || e.n <= start.current || done || !s.done?.includes(e.kind)) return;
    if (s.id === 'select') {
      if (!e.detail || opened.includes(e.detail)) return;
      const n = [...opened, e.detail];
      setOpened(n);
      if (n.length < GROUPS.length) return;
    }
    setDone(true);
  }, [p.signal]);

  // a finished step goes on by itself after a moment; the last one waits for "Finish"
  useEffect(() => {
    if (!done || last) return;
    const id = setTimeout(() => p.onStep(p.step + 1), 900);
    return () => clearTimeout(id);
  }, [done, last, p.step]);

  // the export buttons are at the end of the parameter list: bring them into sight
  useEffect(() => {
    if (s.id !== 'export') return;
    const id = setInterval(() => document.querySelector('.right .export')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 400);
    const stop = setTimeout(() => clearInterval(id), 4000);
    return () => { clearInterval(id); clearTimeout(stop); };
  }, [s.id]);

  const waits = !!s.done && !done;
  return (
    <>
      <GuideRings id={s.id} />
      <section ref={card} className={'tour float' + (done ? ' done' : '')} role="dialog" aria-label={t('guide')}>
        <div className="tour-progress" aria-hidden="true">
          {GUIDE.map((g, i) => <i key={g.id} className={i < p.step || (i === p.step && done) ? 'past' : i === p.step ? 'now' : ''} />)}
        </div>
        <div className="tour-head">
          <span className="tour-n">{p.step + 1}<small>/{GUIDE.length}</small></span>
          <strong className="tour-name">{tx(s.name)}</strong>
          <button className="icon-btn" title={t('guideFull')} aria-label={t('guideFull')} onClick={p.onPanel}><Ico name="expand" size={16} /></button>
          <button className="icon-btn" title={t('guideExit')} aria-label={t('guideExit')} onClick={p.onExit}><Ico name="close" size={16} /></button>
        </div>
        <p className="tour-task" aria-live="polite">
          {done ? <><Ico name="check" size={14} />{t('guideStepDone')}</> : tx(s.task)}
        </p>
        {s.id === 'select' && (
          <div className="tour-groups">
            {GROUPS.map((g) => {
              const ok = opened.includes(g.id) || done;
              return <span key={g.id} className={ok ? 'ok' : ''}>{ok && <Ico name="check" size={12} />}{tx(g.title)}</span>;
            })}
          </div>
        )}
        {s.id === 'share' && <Share onEvent={p.onEvent} />}
        <div className="tour-foot">
          <button className="btn sm ghost" disabled={p.step === 0} onClick={() => p.onStep(p.step - 1)}>{t('guideBack')}</button>
          <span className="spacer" />
          {last
            ? <button className="btn sm primary" onClick={p.onExit}>{t('guideFinish')}</button>
            : <button className={'btn sm' + (waits ? ' ghost' : ' primary')} onClick={() => p.onStep(p.step + 1)}>{t(waits ? 'guideSkip' : 'guideNext')}</button>}
        </div>
      </section>
    </>
  );
}
