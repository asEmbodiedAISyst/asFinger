// The 3D view of the designer page: the built tool, either in its working pose over a table (the frame W_use of
// the config: TCP at the origin, +Z up, the tool pointing to +X) or standing on the robot flange.
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import type { PartMesh, Pose, Resolved } from '../engine/types';

const css = (name: string, fallback: string) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

function poseMatrix(p: Pose): THREE.Matrix4 {
  const [w, x, y, z] = p.quat;
  return new THREE.Matrix4().compose(new THREE.Vector3(...p.pos), new THREE.Quaternion(x, y, z, w), new THREE.Vector3(1, 1, 1));
}

export type Pose3 = 'work' | 'mount';

/** Frames drawn after the last frame in which the camera moved, before the view stops drawing (see ToolView.tick),
 *  and the number of damping steps of the controls that are then taken at once (0.95 ^ 400 leaves nothing). */
const SETTLE = 30, DAMP_REST = 400;

export class ToolView {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(32, 1, 5, 20000);
  private controls: OrbitControls;
  private tool = new THREE.Group();
  private floor = new THREE.Group();
  private ro: ResizeObserver;
  // The view is drawn on demand (see invalidate): `raf` is the frame that is asked for (0 = none), `quiet` counts
  // the frames drawn since the last one in which the camera still moved.
  private raf = 0;
  private quiet = 0;
  private gone = false;
  private last: { meshes: PartMesh[]; frames: Resolved['frames']; pose: Pose3 } | null = null;

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.toneMapping = THREE.NeutralToneMapping;
    host.appendChild(this.renderer.domElement);
    this.camera.up.set(0, 0, 1);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.addEventListener('change', this.invalidate);
    this.scene.background = new THREE.Color(css('--viewport-bg', '#f0f0ec'));
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.6;
    pmrem.dispose();
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a80, 0.6));
    const sun = new THREE.DirectionalLight(0xffffff, 1.3);
    sun.position.set(300, -400, 800);
    this.scene.add(sun, this.tool, this.floor);
    this.camera.position.set(400, -560, 260);
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
    this.resize();
    this.renderer.domElement.addEventListener('webglcontextrestored', this.invalidate);
    this.invalidate();
  }

  /** Ask for the view to be drawn. Nothing is drawn while nothing changes, so an idle view costs no frames. */
  private invalidate = () => {
    this.quiet = 0;
    if (!this.raf && !this.gone) this.raf = requestAnimationFrame(this.tick);
  };

  /** One frame. Frames go on while the controls are still damping, and for SETTLE frames after that: the damping
   *  ends below the change threshold of the controls, in steps too small to be reported one by one. The last frame
   *  takes what is left of the damping at once (far below a pixel), so the camera ends where an endless loop would
   *  leave it. */
  private tick = () => {
    this.raf = 0;
    const damped = this.controls.update();   // true if the camera moved; also reports it as 'change'
    if (damped) this.quiet = 0; else this.quiet++;
    if (this.quiet >= SETTLE) for (let i = 0; i < DAMP_REST; i++) this.controls.update();
    this.renderer.render(this.scene, this.camera);
    if (this.quiet < SETTLE && !this.raf && !this.gone) this.raf = requestAnimationFrame(this.tick);
  };

  private resize() {
    const w = this.host.clientWidth || 1, h = this.host.clientHeight || 1;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.invalidate();
  }

  private empty(g: THREE.Group) {
    for (const o of [...g.children]) {
      g.remove(o);
      o.traverse((c: any) => { c.geometry?.dispose?.(); c.material?.dispose?.(); });
    }
  }

  /** Draw the parts (root frame, mm). `pose` 'work' turns them into the frame W_use and puts a table under them. */
  show(meshes: PartMesh[], frames: Resolved['frames'], pose: Pose3, reframe = true) {
    this.invalidate();
    this.last = { meshes, frames, pose };
    this.empty(this.tool); this.empty(this.floor);
    for (const m of meshes) {
      let g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(m.positions, 3));
      g.setIndex(new THREE.BufferAttribute(m.indices, 1));
      g = g.toNonIndexed(); g.computeVertexNormals();
      const color = m.role === 'reference' ? css('--part-reference', '#c9c9c2') : m.color || css('--part-printed', '#9aa3b2');
      this.tool.add(new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color, roughness: 0.75, metalness: 0.05, flatShading: true })));
    }
    const work = pose === 'work' && !!frames.W_use;
    this.tool.matrixAutoUpdate = false;
    this.tool.matrix.copy(work ? poseMatrix(frames.W_use.world).invert() : new THREE.Matrix4());
    this.tool.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(this.tool);
    if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
    if (work) {
      // the table: a slab under the lowest point of the tool (the TCP itself is at height 0)
      const z = Math.min(box.min.z, 0);
      const slab = new THREE.Mesh(new THREE.BoxGeometry(3000, 3000, 8),
        new THREE.MeshStandardMaterial({ color: css('--surface-2', '#eeeeea'), roughness: 0.9 }));
      slab.position.set(mid.x, 0, z - 4);
      this.floor.add(slab);
    } else {
      const grid = new THREE.GridHelper(1200, 48, css('--grid', '#d6d6cf'), css('--grid', '#d6d6cf'));
      grid.rotation.x = Math.PI / 2;
      grid.position.z = Math.min(box.min.z, 0);
      this.floor.add(grid);
    }
    if (reframe) {
      // the same directions as the pictures of asfinger.designer.render: in front of the tool, a little above
      const dir = work ? new THREE.Vector3(0.55, -0.78, 0.31) : new THREE.Vector3(-0.53, 0.76, 0.37);
      // far enough that the sphere around the tool fits the narrower side of the picture
      const half = (this.camera.fov * Math.PI) / 360;
      const d = (0.9 * size.length()) / 2 / Math.sin(Math.min(half, Math.atan(Math.tan(half) * this.camera.aspect)));
      this.controls.target.copy(mid);
      this.camera.position.copy(mid).addScaledVector(dir.normalize(), d);
    }
  }

  retheme() {
    (this.scene.background as THREE.Color).set(css('--viewport-bg', '#f0f0ec'));
    if (this.last) this.show(this.last.meshes, this.last.frames, this.last.pose, false);
    this.invalidate();
  }

  clear() { this.last = null; this.empty(this.tool); this.empty(this.floor); this.invalidate(); }

  dispose() {
    this.gone = true;
    cancelAnimationFrame(this.raf); this.raf = 0;
    this.renderer.domElement.removeEventListener('webglcontextrestored', this.invalidate);
    this.ro.disconnect();
    this.clear();
    this.renderer.dispose();
    this.host.innerHTML = '';
  }
}
