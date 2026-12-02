// Right column, bottom: the pusher parameters. Values come from the config; edits are kept separately so
// "Reset" is always exact. Parameters fixed by another group (carrier, adapter, camera, tip) are shown read-only.
import type React from 'react';
import { useEffect, useState } from 'react';
import { SECTIONS, SOLVED, paramMeta as meta, isLocked } from '../data/pusherParams';
import { inFrame } from './InfoPanel';
import { GROUPS } from '../data/catalog';
import { useI18n } from '../i18n';
import type { ParamValue, SolveResult } from '../engine/types';
import { Ico } from './icons';
import { DIM_KEYS, type DimKey } from './dims';


function NumberField({ value, onCommit, step, disabled }: { value: number; onCommit: (v: number) => void; step?: number; disabled?: boolean }) {
  const shown = Number.isFinite(value) ? +value.toFixed(4) + '' : '';
  const [draft, setDraft] = useState<string | null>(null);
  useEffect(() => setDraft(null), [value]);
  const commit = (s: string) => { const v = Number(s); if (s.trim() !== '' && Number.isFinite(v)) onCommit(v); else setDraft(null); };
  return (
    <input className="num" type="text" inputMode="decimal" disabled={disabled} value={draft ?? shown} step={step}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={(e) => commit(e.target.value)}
      onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); if (e.key === 'Escape') setDraft(null); }} />
  );
}

/** Strip under a slider: the solvable ranges in one colour, the rest in another. */
function trackGradient(iv: [number, number][], lo: number, hi: number): string {
  const pc = (x: number) => `${(((x - lo) / (hi - lo)) * 100).toFixed(2)}%`;
  const stops: string[] = [];
  let at = lo;
  for (const [a, b] of iv) {
    stops.push(`var(--track-bad) ${pc(at)} ${pc(a)}`, `var(--track-ok) ${pc(a)} ${pc(b)}`);
    at = b;
  }
  stops.push(`var(--track-bad) ${pc(at)} 100%`);
  return `linear-gradient(to right, ${stops.join(', ')})`;
}

export interface Preset { label: string; sets: Record<string, number> }

export interface Exporter { kind: 'config' | 'set' | 'part'; name: string; label: string; hint: string }

interface Props {
  config: any | null;
  result: SolveResult | null;
  ranges?: Record<string, [number, number][]>;            // where each slider can be solved (frames only)
  edits: Record<string, ParamValue>;
  fixed: Record<string, { value: number; by: string }>;   // params decided by another group
  customFlange: boolean;                                  // the carrier's flange values are editable
  onChange: (k: string, v: number | undefined) => void;
  presets?: Preset[];                                     // starting points for the custom flange
  onApplyPreset?: (p: Preset) => void;
  onResetAll: () => void;
  exporters: Exporter[];
  onExport: (e: Exporter) => void;
  exporting: string | null;
  error: string | null;
  /** the parameter row of a dimension shown in the view is hovered, focused or dragged (null = none) */
  onDim?: (k: DimKey | null) => void;
}

export function ParamsPanel(p: Props) {
  const { t, tx } = useI18n();
  const [advanced, setAdvanced] = useState(false);
  // rows of the dimensioned parameters (rod length, rod tilt): the one in use shows its indicator in the view
  const [hover, setHover] = useState<DimKey | null>(null);
  const [focus, setFocus] = useState<DimKey | null>(null);
  const [drag, setDrag] = useState<DimKey | null>(null);
  const dimOn = drag ?? focus ?? hover;
  useEffect(() => { p.onDim?.(dimOn); }, [dimOn]);
  useEffect(() => () => p.onDim?.(null), []);
  const dimRow = (k: string) => {
    if (!(DIM_KEYS as string[]).includes(k)) return {};
    const d = k as DimKey, off = (x: DimKey | null) => (x === d ? null : x);
    return {
      onPointerEnter: () => setHover(d),
      onPointerLeave: () => setHover(off),
      // keyboard focus only: a slider clicked with the mouse keeps its focus after the pointer has left
      onFocus: (e: React.FocusEvent) => { if ((e.target as HTMLElement).matches(':focus-visible')) setFocus(d); },
      onBlur: () => setFocus(off),
      onPointerDown: (e: React.PointerEvent) => {
        if (!(e.target as HTMLElement).matches('input[type="range"]')) return;
        setDrag(d);
        const up = () => { setDrag(off); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); };
        window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
      },
    };
  };
  if (!p.config) return <section className="params"><p className="mute">{t('loadingConfig')}</p></section>;
  const names = Object.keys(p.config.params);
  const vals = p.result?.resolved.params ?? {};
  const bySection = new Map<string, string[]>();
  for (const k of names) {
    const m = meta(k);
    // carrier-owned values are editable on a custom flange, unless the adapter fixes them
    const locked = isLocked(k, p.fixed, p.customFlange);
    // a derived value stays in its own section, read-only, and is hidden with the other advanced values
    const derived = !!m.derived && !(k in p.fixed);
    const sec = locked && !derived ? 'owned' : m.section;
    if (m.advanced && !advanced && (!locked || derived)) continue;
    bySection.set(sec, [...(bySection.get(sec) ?? []), k]);
  }
  // values the solver finds, shown read-only in their section
  const F = p.result?.resolved.frames;
  const solvedVal: Record<string, number | undefined> = {
    phone_flange_angle: F?.P_phone?.plane_angle_deg,
    beam_h: F?.J_foot && F?.F_tool ? inFrame(F.J_foot.world.pos, F.F_tool.world)[2] : undefined,
  };
  for (const s of SOLVED) {
    if (solvedVal[s.key] === undefined || (s.advanced && !advanced)) continue;
    bySection.set(s.section, [`@${s.key}`, ...(bySection.get(s.section) ?? [])]);
  }
  const nEdits = Object.keys(p.edits).length;
  const checks = p.result?.checks ?? [];
  const blocked = checks.length > 0 || !!p.error;

  return (
    <section className="params">
      <div className="params-head">
        <h2>{t('pusherParams')}</h2>
        <label className="chk"><input type="checkbox" checked={advanced} onChange={(e) => setAdvanced(e.target.checked)} />{t('advanced')}</label>
        <button className="btn ghost sm" disabled={!nEdits} onClick={p.onResetAll} title={t('resetAllHint')}>
          <Ico name="reset" size={14} />{t('resetAll')}{nEdits ? ` (${nEdits})` : ''}
        </button>
      </div>

      {/* failed checks are shown over the 3D view (CenterPanel), so this column never shifts while dragging */}

      {SECTIONS.map(({ id: sec, title }) => {
        const ks = bySection.get(sec);
        if (!ks?.length) return null;
        const ro = sec === 'owned';
        const body = ks.map((k) => {
          const sv = k.startsWith('@') ? SOLVED.find((s) => s.key === k.slice(1)) : undefined;
          if (sv) {
            const x = solvedVal[sv.key];
            return (
              <div key={k} className="param ro solved">
                <div className="param-top">
                  <label title={sv.key}>{tx(sv.label)}<code>{sv.key}</code></label>
                  <span className="ro-val">{x !== undefined && Number.isFinite(x) ? +x.toFixed(2) : '—'} {sv.unit}</span>
                </div>
                <div className="param-hint">{tx(sv.hint)}</div>
              </div>
            );
          }
          const m = meta(k);
          const fixedBy = p.fixed[k];
          const src = p.config.params[k];
          const derived = !!m.derived && !fixedBy;
          const v = fixedBy ? fixedBy.value : (!derived && typeof p.edits[k] === 'number' ? (p.edits[k] as number) : vals[k]);
          const changed = k in p.edits && !derived;
          const expr = !changed && typeof src === 'string';
          const roK = ro || derived;
          return (
            <div key={k} className={'param' + (changed ? ' changed' : '') + (roK ? ' ro' : '') + (dimOn === k ? ' dim-on' : '')} {...(roK ? {} : dimRow(k))}>
              <div className="param-top">
                <label title={k}>{tx(m.label)}<code>{k}</code></label>
                {roK ? <span className="ro-val">{Number.isFinite(v) ? +(+v).toFixed(3) : '—'} {m.unit}</span> : (
                  <span className="param-val">
                    <NumberField value={v} step={m.step} onCommit={(x) => p.onChange(k, x)} />
                    <span className="unit">{m.unit}</span>
                    <button className="icon-btn xs" title={t('resetOne')} disabled={!changed} onClick={() => p.onChange(k, undefined)}><Ico name="reset" size={12} /></button>
                  </span>
                )}
              </div>
              {!roK && m.slider && m.min !== undefined && m.max !== undefined && (
                <input type="range" min={m.min} max={m.max} step={m.step ?? 0.1} value={Number.isFinite(v) ? v : m.min}
                  onChange={(e) => p.onChange(k, Number(e.target.value))} />
              )}
              {!roK && m.slider && m.min !== undefined && m.max !== undefined && p.ranges?.[k] && (
                <div className="feasible" style={{ background: trackGradient(p.ranges[k], m.min, m.max) }}
                  title={t('feasibleHint', { r: p.ranges[k].map(([a, b]) => `${+a.toFixed(1)} … ${+b.toFixed(1)}`).join(', ') || '—' })} />
              )}
              {(m.hint || expr || roK) && (
                <div className="param-hint">
                  {ro && t('decidedBy', { who: fixedBy ? fixedBy.by : tx(GROUPS.find((g) => g.id === m.owner)?.title) || '—' })}
                  {ro && (m.hint || expr) ? ' · ' : ''}
                  {expr && <>= <code>{src}</code>{m.hint ? ' · ' : ''}</>}
                  {tx(m.hint)}
                </div>
              )}
            </div>
          );
        });
        return ro ? (
          <details key={sec} className="section">
            <summary>{tx(title)}<span className="mute"> ({ks.length}, {t('readOnly')})</span></summary>{body}
          </details>
        ) : (
          <div key={sec} className="section"><h3>{tx(title)}</h3>
            {sec === 'flange' && p.presets?.length ? (
              <div className="presets"><span className="mute">{t('startFrom')}</span>
                {p.presets.map((pr) => <button key={pr.label} className="btn sm" onClick={() => p.onApplyPreset?.(pr)}>{pr.label}</button>)}
              </div>
            ) : null}
            {body}</div>
        );
      })}

      <div className="export">
        <h3>{t('export')}</h3>
        <div className="export-btns">
          {p.exporters.map((e) => (
            <button key={e.kind + e.name} className={'btn' + (e.kind === 'set' ? ' primary' : '')} title={e.hint}
              disabled={(blocked && e.kind !== 'config') || !p.result || p.exporting !== null} onClick={() => p.onExport(e)}>
              <Ico name="download" size={14} />{p.exporting === e.kind + e.name ? t('generating') : e.label}
            </button>
          ))}
        </div>
        <p className="note mute">{t('exportNote').split('`').map((x, i) => (i % 2 ? <code key={i}>{x}</code> : x))}</p>
        <p className="note mute">{t('localOnly')}</p>
      </div>
    </section>
  );
}
