// A small, original, product-neutral real-time editor: one enclosure with a rotary control, a toggle, a momentary
// button, an LED and a display, drawn with three.js. It exists to be measured by the graphics skills' checkers.
// VARIANT selects one deliberate fault at a time (variant.js is written by the harness for each run). Every use of
// it is one "site" listed in agent/setup_condition.py, which writes copies with chosen faults built in.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { VARIANT } from './variant.js';

export { THREE, VARIANT };

// The control contract: what a harness must cover. Written by hand, not derived from the scene.
export const CONTRACT = {
  displays: ['value'],
  controls: {
    gain: { param: 'gain', rotary: true, keyboard: true },
    bypass: { param: 'bypass', rotary: false, keyboard: false },
    tap: { param: 'tap', rotary: false, keyboard: false },
  },
  gain: { clockwise_increases: true, sweep_deg: 270 },
};

// Camera presets. "front" is the layout camera: orthographic, straight down on the control face.
export const POSES = {
  front: { type: 'ortho' },
  hero: { type: 'persp', az: 35, el: 50 },
  low: { type: 'persp', az: 0, el: 30 },
};

const TEXTURE_SIZE = 2048;          // three maps of this size: large enough for a footprint to show them
const DISTANCE = 4.6;

// The host stub: the authoritative parameter store and the log a processor's parameter listener would keep.
export function createHost() {
  const host = {
    values: { gain: 0.5, bypass: 0, tap: 0 },
    events: [],
    listeners: new Set(),
    begin(param) { host.events.push({ event: 'begin', param, from: 'ui' }); },
    end(param) { host.events.push({ event: 'end', param, from: 'ui' }); },
    set(param, value, from = 'ui') {
      host.values[param] = value;
      host.events.push({ event: 'set', param, from });
      host.listeners.forEach((f) => f(param));
    },
  };
  return host;
}

function noiseTexture(seed, colour) {
  // Procedural 8-bit RGBA data: no image files in the fixture.
  const n = TEXTURE_SIZE, data = new Uint8Array(n * n * 4);
  let s = seed >>> 0;
  for (let i = 0; i < n * n; i++) {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    const v = (s >>> 24) / 255 * 0.12 + 0.88;
    data[4 * i] = colour[0] * v; data[4 * i + 1] = colour[1] * v; data[4 * i + 2] = colour[2] * v; data[4 * i + 3] = 255;
  }
  const t = new THREE.DataTexture(data, n, n, THREE.RGBAFormat);
  t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true;
  return t;
}

const editors = [];

export function createEditor(container, host, marks = {}) {
  const now = () => performance.now();
  marks.build_start = now();
  const width = container.clientWidth, height = container.clientHeight;
  const canvas = document.createElement('canvas');
  canvas.tabIndex = 0;
  canvas.style.cssText = 'display:block;outline:none;touch-action:none';
  container.appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(window.devicePixelRatio);
  renderer.setSize(width, height);
  const LOOK = VARIANT === 'lighting-off' ? { tone: THREE.NoToneMapping, key: 0.5, from: [-2.5, 1.2, -1], environment: 0.3 } : { tone: THREE.ACESFilmicToneMapping, key: 1.6, from: [1.5, 4, 2.5], environment: 1 };
  renderer.toneMapping = LOOK.tone;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x45484a);
  const key = new THREE.DirectionalLight(0xffffff, LOOK.key);
  key.position.set(...LOOK.from);
  scene.environmentIntensity = LOOK.environment;
  scene.add(key);

  const maps = {
    albedo: noiseTexture(1, [176, 58, 46]), rough: noiseTexture(2, [150, 150, 150]), detail: noiseTexture(3, [128, 128, 255]),
  };
  maps.albedo.colorSpace = THREE.SRGBColorSpace;
  const paint = new THREE.MeshStandardMaterial({ map: maps.albedo, roughnessMap: maps.rough, normalMap: maps.detail,
    normalScale: new THREE.Vector2(0.05, 0.05), metalness: 0.1, roughness: 0.6 });
  const chrome = new THREE.MeshPhysicalMaterial({ color: 0xd8dade, metalness: 1, roughness: 0.18 });
  const black = new THREE.MeshStandardMaterial({ color: 0x18181a, metalness: 0.2, roughness: 0.5 });
  const white = new THREE.MeshStandardMaterial({ color: 0xf2f2ee, roughness: 0.4 });
  const ledMaterial = new THREE.MeshStandardMaterial({ color: 0x220000, emissive: 0xff2010, emissiveIntensity: 0 });

  const parts = {};                   // visible meshes by name
  const add = (name, geometry, material, x, y, z, parent = scene) => {
    const m = new THREE.Mesh(geometry, material);
    m.position.set(x, y, z); m.name = name; parent.add(m); parts[name] = m;
    return m;
  };
  const TOP = 0.5;
  add('enclosure', new THREE.BoxGeometry(1.3, TOP, 2.1), paint, 0, TOP / 2, 0);
  add('bezel', new THREE.BoxGeometry(0.84, 0.03, 0.36), black, 0, TOP + 0.015, -0.72);
  const knob = add('gain', new THREE.CylinderGeometry(0.2, 0.22, 0.3, 48), chrome, 0, TOP + 0.15, -0.18);
  const mark = add('gain_mark', new THREE.BoxGeometry(0.035, 0.01, 0.1), white, 0, 0.155, -0.13, knob);
  add('bypass_base', new THREE.CylinderGeometry(0.09, 0.09, 0.04, 32), chrome, -0.36, TOP + 0.02, 0.32);
  const lever = add('bypass', new THREE.CylinderGeometry(0.03, 0.04, 0.26, 24), chrome, -0.36, TOP + 0.04, 0.32);
  lever.geometry.translate(0, 0.13, 0);
  add('led', new THREE.SphereGeometry(0.05, 24, 16), ledMaterial, 0.36, TOP + 0.03, 0.32);
  const button = add('tap', new THREE.CylinderGeometry(0.15, 0.16, 0.12, 40), chrome, 0, TOP + 0.06, 0.72);

  // The display is a texture on a surface of the model, so that it moves, turns and is covered with it.
  const displayCanvas = document.createElement('canvas');
  displayCanvas.width = 256; displayCanvas.height = 96;
  const displayTexture = new THREE.CanvasTexture(displayCanvas);
  displayTexture.colorSpace = THREE.SRGBColorSpace;
  const display = add('value', new THREE.PlaneGeometry(0.76, 0.285), new THREE.MeshBasicMaterial({ map: displayTexture, toneMapped: false }),
    0, TOP + 0.032, -0.72);
  display.rotation.x = -Math.PI / 2;
  const overlay = VARIANT === 'display-overlay' ? document.createElement('div') : null;
  if (overlay) {
    overlay.style.cssText = 'position:absolute;pointer-events:none;overflow:hidden;display:flex;align-items:center;justify-content:center;' +
      'font:bold 14px monospace;color:#9fe870;background:#000';
    container.appendChild(overlay);
  }

  // Hit proxies: simple shapes a ray is cast against with the camera in use.
  const proxies = new THREE.Group();
  const proxy = (name, geometry, x, y, z) => {
    const m = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ visible: false }));
    m.position.set(x, y, z); m.name = name; proxies.add(m);
  };
  proxy('gain', new THREE.CylinderGeometry(0.24, 0.24, 0.32, 24), 0, TOP + 0.16, -0.18);
  proxy('bypass', new THREE.CylinderGeometry(0.11, 0.11, 0.32, 16), -0.36, TOP + 0.16, 0.32);
  proxy('tap', new THREE.CylinderGeometry(0.18, 0.18, 0.14, 24), 0, TOP + 0.07, 0.72);
  scene.add(proxies);

  // Cameras.
  const aspect = width / height, half = 1.25;
  const ortho = new THREE.OrthographicCamera(-half * aspect, half * aspect, half, -half, 0.1, 20);
  ortho.position.set(0, 6, 0); ortho.up.set(0, 0, -1); ortho.lookAt(0, 0, 0);
  const persp = new THREE.PerspectiveCamera(38, aspect, 0.1, 30);
  const editor = { canvas, renderer, scene, parts, proxies, host, frames: 0, frameTimes: null, shown: {}, pose: { type: 'ortho' }, errors: [] };
  let camera = ortho;
  const target = new THREE.Vector3(0, TOP, 0);
  const applyPose = () => {
    const p = editor.pose;
    if (p.type === 'ortho') { camera = ortho; } else {
      const az = THREE.MathUtils.degToRad(p.az), el = THREE.MathUtils.degToRad(p.el);
      persp.position.set(target.x + DISTANCE * Math.cos(el) * Math.sin(az), target.y + DISTANCE * Math.sin(el), target.z + DISTANCE * Math.cos(el) * Math.cos(az));
      persp.up.set(0, 1, 0); persp.lookAt(target); camera = persp;
    }
    camera.updateMatrixWorld(true);
    editor.camera = camera;
  };

  marks.environment_start = now();
  let pmrem = null, environment = null;
  const buildEnvironment = () => {
    pmrem = new THREE.PMREMGenerator(renderer);
    environment = pmrem.fromScene(new RoomEnvironment(), 0.04);
    scene.environment = environment.texture;
  };
  buildEnvironment();
  marks.environment_end = now();

  // ---- drawing, on demand ------------------------------------------------------------------------------------
  let scheduled = false, disposed = false, displayTest = null, drawn = null, waiters = [];
  const drawDisplay = () => {
    const text = displayTest === 'pattern' ? '#' : displayTest === 'blank' ? '' : 'GAIN ' + String(Math.round(host.values.gain * 100)).padStart(3, '0');
    if (overlay) {
      overlay.textContent = text === '#' ? '' : text;
      overlay.style.background = text === '#' ? '#fff' : '#000';
    }
    const shownOnSurface = overlay ? '' : text;
    if (shownOnSurface === drawn) return;
    drawn = shownOnSurface;
    const c = displayCanvas.getContext('2d');
    c.fillStyle = shownOnSurface === '#' ? '#fff' : '#000';
    c.fillRect(0, 0, 256, 96);
    if (shownOnSurface && shownOnSurface !== '#') {
      c.fillStyle = '#9fe870'; c.font = 'bold 44px monospace'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText(shownOnSurface, 128, 50);
    }
    displayTexture.needsUpdate = true;
  };
  const placeOverlay = () => {
    if (overlay) { const b = boxOf(display); overlay.style.left = b[0] + 'px'; overlay.style.top = b[1] + 'px'; overlay.style.width = b[2] + 'px'; overlay.style.height = b[3] + 'px'; }
    if (focusRing.style.display !== 'none') {
      const b = boxOf(proxies.getObjectByName(editor.focused));
      focusRing.style.left = b[0] - 3 + 'px'; focusRing.style.top = b[1] - 3 + 'px'; focusRing.style.width = b[2] + 'px'; focusRing.style.height = b[3] + 'px';
      const tw = 96, tx = Math.min(Math.max(b[0] + b[2] / 2 - tw / 2, 4), width - tw - 4), ty = Math.min(b[1] + b[3] + 8, height - 26);
      tooltip.style.left = tx + 'px'; tooltip.style.top = ty + 'px';
      tooltip.textContent = 'gain ' + Math.round(host.values.gain * 100);
    }
  };
  const render = () => {
    scheduled = false;
    if (disposed || renderer.getContext().isContextLost()) return;
    const v = host.values;
    knob.rotation.y = -THREE.MathUtils.degToRad(-135 + 270 * v.gain);
    lever.rotation.x = THREE.MathUtils.degToRad(v.bypass ? 22 : -22);
    button.position.y = TOP + 0.06 - (v.tap ? 0.04 : 0);
    ledMaterial.emissiveIntensity = v.bypass ? 0 : (VARIANT === 'regress-led' ? 1.3 : 2.2);
    drawDisplay();
    applyPose();
    placeOverlay();
    renderer.render(scene, camera);
    editor.frames++;
    if (editor.frameTimes) editor.frameTimes.push(now());
    editor.shown = { ...v };
    const done = waiters; waiters = [];
    requestAnimationFrame(() => done.forEach((f) => f()));     // resolved once the frame has been presented
    if (VARIANT === 'continuous-render') invalidate();
  };
  const invalidate = () => { if (!scheduled && !disposed) { scheduled = true; requestAnimationFrame(render); } };
  editor.invalidate = invalidate;
  editor.rendered = () => new Promise((resolve) => { waiters.push(resolve); invalidate(); });
  const onHost = () => invalidate();
  host.listeners.add(onHost);

  // ---- projection and hit testing ----------------------------------------------------------------------------
  const project = (v) => { const p = v.clone().project(camera); return [(p.x + 1) / 2 * width, (1 - p.y) / 2 * height]; };
  function boxOf(object) {
    object.updateMatrixWorld(true);
    object.geometry.computeBoundingBox();
    const b = object.geometry.boundingBox, xs = [], ys = [];
    for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
      const p = project(new THREE.Vector3(x, y, z).applyMatrix4(object.matrixWorld)); xs.push(p[0]); ys.push(p[1]);
    }
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
  }
  const raycaster = new THREE.Raycaster();
  const regions = VARIANT === 'stale-hits' ? {} : null;
  editor.hitAt = (x, y) => {
    if (regions) {
      const hit = Object.entries(regions).find(([, b]) => x >= b[0] && x <= b[0] + b[2] && y >= b[1] && y <= b[1] + b[3]);
      return hit ? hit[0] : null;
    }
    raycaster.setFromCamera(new THREE.Vector2(x / width * 2 - 1, 1 - y / height * 2), camera);
    const hits = raycaster.intersectObjects(proxies.children, false);
    return hits.length ? hits[0].object.name : null;
  };

  // ---- focus indicator and tooltip ---------------------------------------------------------------------------
  const focusRing = document.createElement('div');
  focusRing.style.cssText = 'position:absolute;display:none;border:3px solid #6cf;border-radius:6px;pointer-events:none;box-sizing:content-box';
  const tooltip = document.createElement('div');
  tooltip.style.cssText = 'position:absolute;display:none;width:96px;height:18px;font:12px/18px sans-serif;text-align:center;color:#fff;background:#222;pointer-events:none';
  container.append(focusRing, tooltip);
  editor.focused = null;
  editor.focusRing = focusRing; editor.tooltip = tooltip;
  const setFocus = (name) => {
    editor.focused = name;
    focusRing.style.display = tooltip.style.display = name ? 'block' : 'none';
    invalidate();
  };

  // ---- input -------------------------------------------------------------------------------------------------
  let active = null, orbit = null;
  editor.inputs = null;               // times of orbit inputs, when recording
  const endGesture = (commit) => {
    if (!active) return;
    const g = active; active = null;
    if (g.param === 'tap') host.set('tap', 0);
    if (g.param === 'bypass' && commit) host.set('bypass', host.values.bypass ? 0 : 1);
    host.end(g.param);
    try { canvas.releasePointerCapture(g.pointer); } catch (e) { /* a synthetic pointer holds no capture */ }
  };
  const endHeld = VARIANT === 'unbalanced-gestures' ? () => {} : () => endGesture(false);
  const local = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const on = (targetObject, type, f) => { targetObject.addEventListener(type, f); listeners.push([targetObject, type, f]); };
  const listeners = [];
  on(canvas, 'pointerdown', (e) => {
    const [x, y] = local(e), control = editor.hitAt(x, y);
    canvas.focus();
    if (control) {
      active = { control, param: CONTRACT.controls[control].param, pointer: e.pointerId, y, start: host.values.gain };
      try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* synthetic pointer */ }
      host.begin(active.param);
      if (active.param === 'tap') host.set('tap', 1);
    } else if (editor.pose.type === 'persp') {
      orbit = { x, y, az: editor.pose.az, el: editor.pose.el };
    }
  });
  on(canvas, 'pointermove', (e) => {
    const [x, y] = local(e);
    if (active && active.param === 'gain') host.set('gain', Math.min(1, Math.max(0, active.start + (active.y - y) / 150)));
    if (orbit) {
      if (editor.inputs) editor.inputs.push(now());
      editor.pose = { type: 'persp', az: orbit.az - (x - orbit.x) * 0.4, el: Math.min(80, Math.max(10, orbit.el + (y - orbit.y) * 0.4)) };
      invalidate();
    }
  });
  on(canvas, 'pointerup', () => { orbit = null; endGesture(true); });
  on(canvas, 'pointercancel', () => { orbit = null; endHeld(); });
  on(canvas, 'lostpointercapture', () => endHeld());
  on(window, 'blur', () => { orbit = null; endHeld(); });
  on(canvas, 'keydown', (e) => {
    if (e.key === 'Tab') { setFocus(editor.focused ? null : 'gain'); e.preventDefault(); }
    const step = e.key === 'ArrowUp' ? 0.05 : e.key === 'ArrowDown' ? -0.05 : 0;
    if (step && editor.focused === 'gain') {
      host.begin('gain'); host.set('gain', Math.min(1, Math.max(0, host.values.gain + step))); host.end('gain');
      e.preventDefault();
    }
  });
  editor.setFocus = setFocus;
  editor.setPose = (pose) => {
    endHeld();                                                // a view change ends a held gesture
    orbit = null;
    editor.pose = typeof pose === 'string' ? { ...POSES[pose] } : { ...pose };
    applyPose();
    invalidate();
  };
  editor.setDisplayTest = (mode) => { displayTest = mode; invalidate(); };
  editor.project = project; editor.boxOf = boxOf; editor.size = [width, height];

  // ---- context loss ------------------------------------------------------------------------------------------
  on(canvas, 'webglcontextlost', (e) => { e.preventDefault(); editor.lost = (editor.lost || 0) + 1; });
  if (VARIANT !== 'no-context-recovery') on(canvas, 'webglcontextrestored', () => {
      // three restores its own state; what the application rendered into targets is gone and is built again
      environment.dispose(); pmrem.dispose();
      buildEnvironment();
      drawn = null;
      editor.restored = (editor.restored || 0) + 1;
      invalidate();
  });

  // ---- resources ---------------------------------------------------------------------------------------------
  editor.inventory = () => {
    const mip = 4 / 3, texel = TEXTURE_SIZE * TEXTURE_SIZE * 4, buffer = renderer.getDrawingBufferSize(new THREE.Vector2());
    return {
      // the uploaded maps with their mip chains, and the copies three keeps to upload them again after a context loss
      'model textures': maps.albedo ? 3 * (texel * mip + texel) / 1048576 : 0,
      'environment': environment ? environment.width * environment.height * 8 / 1048576 : 0,      // half-float RGBA
      // colour, 4x multisampled colour and depth of the drawing buffer
      'context and drawing buffers': buffer.x * buffer.y * (4 + 16 + 16) / 1048576,
      counts: { ...renderer.info.memory },
    };
  };
  editor.free = (what) => {
    if (what === 'model textures') {
      paint.map = paint.roughnessMap = paint.normalMap = null; paint.needsUpdate = true;
      Object.keys(maps).forEach((k) => { maps[k].dispose(); maps[k].image.data = null; maps[k] = null; });
    } else if (what === 'environment') {
      scene.environment = null; environment.dispose(); pmrem.dispose(); environment = null;
    } else if (what === 'context and drawing buffers') {
      return editor.dispose();
    }
    return editor.rendered();
  };
  editor.dispose = () => {
    if (disposed) return Promise.resolve();
    endHeld();                                                // teardown ends a held gesture
    disposed = true;
    host.listeners.delete(onHost);
    listeners.forEach(([t, type, f]) => t.removeEventListener(type, f));
    if (VARIANT === 'no-dispose') { editors.push(editor); container.replaceChildren(); return Promise.resolve(); }
    scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
    Object.values(maps).forEach((t) => t && t.dispose());
    displayTexture.dispose();
    if (environment) environment.dispose();
    if (pmrem) pmrem.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    container.replaceChildren();
    return new Promise((resolve) => setTimeout(resolve, 0));
  };

  marks.scene_end = now();
  applyPose();
  if (regions) Object.assign(regions, Object.fromEntries(proxies.children.map((p) => [p.name, boxOf(p)])));
  marks.first_frame_start = now();
  editor.ready = editor.rendered().then(() => { marks.first_frame_end = now(); return editor; });
  return editor;
}
