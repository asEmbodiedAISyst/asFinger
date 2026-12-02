// The bottom-left corner of the View holds, from the bottom up: the bottom line (Guide button, status), the guide
// card and the failed-check alerts; the Config cards hang from the top. Each piece that comes and goes publishes its
// height (plus the gap above it) as a CSS variable on the editor root, so the pieces above it move up and the Config
// cards end above them (editor.css: .tour, .vp-alerts, .left).
import { useLayoutEffect, type RefObject } from 'react';

const GAP = 12;   // --float-gap

export function useStackHeight(ref: RefObject<HTMLElement | null>, name: '--tour-stack' | '--alerts-stack', on: boolean) {
  useLayoutEffect(() => {
    const el = ref.current, root = el?.closest<HTMLElement>('.editor');
    if (!on || !el || !root) return;
    const put = () => root.style.setProperty(name, `${Math.ceil(el.getBoundingClientRect().height) + GAP}px`);
    put();
    const ro = new ResizeObserver(put);
    ro.observe(el);
    return () => { ro.disconnect(); root.style.removeProperty(name); };
  }, [ref, name, on]);
}
