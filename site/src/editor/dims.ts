// Dimension indicators of the two basic pusher parameters, drawn like the measures of a CAD drawing:
//   rod_L     linear dimension from the rod root R_rod (where the rod axis leaves the tool face of the base) to the
//             centre of the rod end face T_tip, offset sideways from the rod on the side away from the phone
//   rod_tilt  angle at the F_mount origin between the flange axis (dash-dot centre line) and the rod axis
// Every point comes from the resolved frames, in the config's world (the robot flange frame); the caller places the
// group in the scene. A dimension is left out when the frames do not show the parameter as defined above (another
// config may measure it differently), rather than drawn wrong.
import * as THREE from 'three';
import { CSS2DObject } from 'three/examples/jsm/renderers/CSS2DRenderer.js';
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js';
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js';
import type { Pose, Resolved } from '../engine/types';

export type DimKey = 'rod_L' | 'rod_tilt';
export const DIM_KEYS: DimKey[] = ['rod_L', 'rod_tilt'];
/** What is shown: `pinned` = both (the View toggle), `active` = the one whose parameter row is in use (highlighted). */
export interface DimState { pinned: boolean; active: DimKey | null }

const V = THREE.Vector3;
const TOL_MM = 0.05, TOL_DEG = 0.05;

function axes(p: Pose) {
  const q = new THREE.Quaternion(p.quat[1], p.quat[2], p.quat[3], p.quat[0]).normalize();
  return { o: new V(...p.pos), x: new V(1, 0, 0).applyQuaternion(q), y: new V(0, 1, 0).applyQuaternion(q), z: new V(0, 0, 1).applyQuaternion(q) };
}

interface LengthDim { a: THREE.Vector3; b: THREE.Vector3; u: THREE.Vector3; n: THREE.Vector3; half: number; value: number }
interface TiltDim { o: THREE.Vector3; zf: THREE.Vector3; p: THREE.Vector3; u: THREE.Vector3; value: number; r: number }

/** The two dimensions as the frames define them; a missing one cannot be drawn correctly for this config. */
export function dimGeometry(R: Resolved): { rod_L?: LengthDim; rod_tilt?: TiltDim } {
  const f = R.frames, P = R.params;
  const out: { rod_L?: LengthDim; rod_tilt?: TiltDim } = {};
  if (!f.R_rod || !f.F_mount || !Number.isFinite(P.rod_L)) return out;
  const rod = axes(f.R_rod.world), mount = axes(f.F_mount.world);
  const u = rod.z, zf = mount.z;
  // the plane of the tilt: it holds the flange axis and the rod axis (its normal is the axis the rod is tilted about)
  let w = new V().crossVectors(zf, u);
  w = w.lengthSq() > 1e-10 ? w.normalize() : rod.y.clone();
  const L = P.rod_L;
  if (f.T_tip) {
    const a = rod.o, b = new V(...f.T_tip.world.pos);
    if (b.clone().sub(a).sub(u.clone().multiplyScalar(L)).length() < TOL_MM) {
      // sideways in the plane, away from the phone (the frame axes do not say which side that is for every pusher)
      const n = new V().crossVectors(w, u).normalize();
      const phone = f.P_phone ?? f.S_mount;
      if (phone && new V(...phone.world.pos).sub(a.clone().add(b).multiplyScalar(0.5)).dot(n) > 0) n.negate();
      // half the rod across, in the plane of the tilt (Pad: bar_t; round: rod_D; square: rod_w)
      const half = (P.bar_t ?? P.rod_D ?? P.rod_w ?? 15) / 2;
      out.rod_L = { a, b, u, n, half, value: L };
    }
  }
  if (Number.isFinite(P.rod_tilt)) {
    const o = mount.o;
    const ang = THREE.MathUtils.radToDeg(Math.acos(THREE.MathUtils.clamp(u.dot(zf), -1, 1)));
    // the vertex is the F_mount origin: the rod axis must pass through it
    const off = o.clone().sub(rod.o); off.sub(u.clone().multiplyScalar(off.dot(u)));
    if (Math.abs(ang - P.rod_tilt) < TOL_DEG && off.length() < TOL_MM) {
      const p = new V().crossVectors(w, zf).normalize();
      out.rod_tilt = { o, zf, p, u, value: P.rod_tilt, r: L / 3 };
    }
  }
  return out;
}

export interface DimStyle { ink: string; accent: string; resolution: THREE.Vector2; labels: Record<DimKey, string> }

export interface DimBuild {
  group: THREE.Group;
  /** cones scaled every frame to keep their size on screen (userData.px = length in CSS px) */
  arrows: THREE.Object3D[];
  materials: LineMaterial[];
  /** label elements by key. The inner chip is moved on screen: `from` set = put it beside its anchor, on the side
   *  away from `from` (with `along`: clear of the line through the point and `along`; with `side`: only to the
   *  left / right / above / below; else straight along that direction); and away from the other label when the
   *  two overlap. */
  labels: Partial<Record<DimKey, { outer: HTMLElement; chip: HTMLElement; at: THREE.Object3D; from?: THREE.Object3D; along?: THREE.Object3D; side?: boolean }>>;
}

const fmt = (v: number) => (+v.toFixed(1)).toString();

/** The dimensions to show in `state`, in the config's world. */
export function buildDims(R: Resolved, state: DimState, style: DimStyle): DimBuild {
  const out: DimBuild = { group: new THREE.Group(), arrows: [], materials: [], labels: {} };
  const geo = dimGeometry(R);
  const show = (k: DimKey) => !!geo[k] && (state.pinned || state.active === k);

  const lines = (segs: THREE.Vector3[], color: string, width: number) => {
    const g = new LineSegmentsGeometry().setPositions(segs.flatMap((v) => [v.x, v.y, v.z]));
    const m = new LineMaterial({ color, linewidth: width, depthTest: false, depthWrite: false, transparent: true, toneMapped: false });
    m.resolution.copy(style.resolution);
    out.materials.push(m);
    const l = new LineSegments2(g, m);
    l.renderOrder = 30;
    out.group.add(l);
  };
  const arrow = (tip: THREE.Vector3, dir: THREE.Vector3, color: string) => {
    const g = new THREE.ConeGeometry(0.3, 1, 16).translate(0, -0.5, 0);   // apex at the origin, pointing +Y
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color, depthTest: false, depthWrite: false, transparent: true, toneMapped: false }));
    m.position.copy(tip);
    m.quaternion.setFromUnitVectors(new V(0, 1, 0), dir.clone().normalize());
    m.renderOrder = 31;
    m.userData.px = 13;
    out.arrows.push(m);
    out.group.add(m);
  };
  const label = (k: DimKey, at: THREE.Vector3, value: string, on: boolean, from?: THREE.Vector3, side = false, along?: THREE.Vector3) => {
    const outer = document.createElement('div');
    outer.className = 'dim-label' + (on ? ' on' : '');
    const chip = document.createElement('span');
    chip.className = 'dim-chip';
    const name = document.createElement('span'); name.className = 'dim-name'; name.textContent = style.labels[k];
    const val = document.createElement('span'); val.className = 'dim-val'; val.textContent = value;
    chip.append(name, val);
    outer.appendChild(chip);
    const o = new CSS2DObject(outer);
    o.position.copy(at);
    out.group.add(o);
    let f: THREE.Object3D | undefined;
    if (from) { f = new THREE.Object3D(); f.position.copy(from); out.group.add(f); }
    let g: THREE.Object3D | undefined;
    if (along) { g = new THREE.Object3D(); g.position.copy(along); out.group.add(g); }
    out.labels[k] = { outer, chip, at: o, from: f, along: g, side };
  };
  // a dash-dot line (centre line), as segments: long dash, gap, dot, gap
  const dashDot = (a: THREE.Vector3, b: THREE.Vector3, unit: number) => {
    const d = b.clone().sub(a), len = d.length(); d.normalize();
    const pattern = [8 * unit, 2.5 * unit, 0.8 * unit, 2.5 * unit];
    const segs: THREE.Vector3[] = [];
    for (let s = 0, i = 0; s < len; s += pattern[i % 4], i++) {
      if (i % 2 === 0) segs.push(a.clone().addScaledVector(d, s), a.clone().addScaledVector(d, Math.min(len, s + pattern[i % 4])));
    }
    return segs;
  };

  const L = geo.rod_L;
  if (L && show('rod_L')) {
    const on = state.active === 'rod_L', color = on ? style.accent : style.ink, wd = on ? 2 : 1.5;
    const off = L.half + THREE.MathUtils.clamp(0.08 * L.value, 10, 22), gap = 2, over = 4;
    const at = (p: THREE.Vector3, s: number) => p.clone().addScaledVector(L.n, s);
    lines([
      at(L.a, L.half + gap), at(L.a, off + over),     // extension lines, perpendicular to the rod axis
      at(L.b, L.half + gap), at(L.b, off + over),
      at(L.a, off), at(L.b, off),                     // dimension line, parallel to the rod axis
    ], color, wd);
    arrow(at(L.a, off), L.u.clone().negate(), color);
    arrow(at(L.b, off), L.u, color);
    const mid = L.a.clone().add(L.b).multiplyScalar(0.5);
    label('rod_L', at(mid, off), `${fmt(L.value)} mm`, on, mid, false, at(L.b, off));   // beside the dimension line, away from the rod
  }

  const T = geo.rod_tilt;
  if (T && show('rod_tilt')) {
    const on = state.active === 'rod_tilt', color = on ? style.accent : style.ink, wd = on ? 2 : 1.5;
    const r = T.r, t = THREE.MathUtils.degToRad(T.value);
    const dir = (a: number) => T.zf.clone().multiplyScalar(Math.cos(a)).addScaledVector(T.p, Math.sin(a));
    const pt = (a: number, s = r) => T.o.clone().addScaledVector(dir(a), s);
    // the flange axis as a centre line through the F_mount origin, and the rod axis from the same point
    lines(dashDot(T.o.clone().addScaledVector(T.zf, -0.2 * r), T.o.clone().addScaledVector(T.zf, 1.3 * r), r / 40), color, wd);
    const segs = [T.o.clone(), T.o.clone().addScaledVector(T.u, 1.3 * r)];
    // the arc between them, with arrowheads on the two lines
    const N = Math.max(2, Math.ceil(T.value / 2));
    for (let i = 0; i < N; i++) segs.push(pt((t * i) / N), pt((t * (i + 1)) / N));
    lines(segs, color, wd);
    if (T.value > 0.5) {
      const tangent = (a: number) => T.zf.clone().multiplyScalar(-Math.sin(a)).addScaledVector(T.p, Math.cos(a));
      arrow(pt(0), tangent(0).negate(), color);
      arrow(pt(t), tangent(t), color);
    }
    // beside the end of the arc on the flange axis, on the side away from the rod: a chip on the bisector would cover
    // the arc and the two lines unless the arc is large on screen
    label('rod_tilt', pt(0), `${fmt(T.value)}°`, on, pt(t), true);
  }
  return out;
}

/** Remove a build: its GPU resources and its label elements (CSS2DObject elements stay in the DOM otherwise). */
export function disposeDims(b: DimBuild | null) {
  if (!b) return;
  b.group.traverse((o: any) => {
    o.geometry?.dispose?.();
    o.material?.dispose?.();
    if (o instanceof CSS2DObject) o.element.remove();
  });
  b.group.removeFromParent();
}
