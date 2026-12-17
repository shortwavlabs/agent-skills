// What the harness asks of the running page. The page measures; the shell (a browser driven over its debugging
// protocol, or a WebView in a small native window) takes screenshots and sends real input; Python judges nothing
// here, it hands the evidence to the skills' checkers. Nothing in this file decides a verdict.
import { THREE, CONTRACT, POSES, createHost, createEditor } from './fixture.js';
import { VARIANT } from './variant.js';

const query = new URLSearchParams(location.search);
const SCENARIO = query.get('scenario') || 'view';
const errors = [];
window.addEventListener('error', (e) => errors.push(String(e.message)));
window.addEventListener('unhandledrejection', (e) => errors.push('unhandled: ' + String(e.reason)));
const consoleError = console.error.bind(console);
console.error = (...a) => { errors.push(a.map(String).join(' ')); consoleError(...a); };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const now = () => performance.now();
async function rpc(op, args = {}) {
  const r = await fetch('/rpc', { method: 'POST', body: JSON.stringify({ op, ...args }) });
  if (!r.ok) throw new Error(`shell ${op}: ${r.status}`);
  return r.json();
}
// every record says whether the page was still visible when it was written: a hidden page measures nothing
const evidence = (name, data) => fetch('/evidence?name=' + encodeURIComponent(name),
  { method: 'POST', body: JSON.stringify({ ...data, visible_at_end: document.visibilityState === 'visible' }) });
const container = document.getElementById('editor');
const round = (v) => Math.round(v * 100) / 100;

// ---- an independent reference: a ray from the camera in use, written apart from the editor's own hit testing ----
function reference(editor) {
  const [w, h] = editor.size, caster = new THREE.Raycaster();
  const first = (x, y, objects) => {
    caster.setFromCamera(new THREE.Vector2(x / w * 2 - 1, 1 - y / h * 2), editor.camera);
    const hits = caster.intersectObjects(objects, false);
    return hits.length ? hits[0].object : null;
  };
  return {
    control: (x, y) => { const o = first(x, y, editor.proxies.children); return o ? o.name : null; },
    visible: (x, y) => first(x, y, Object.values(editor.parts)),
  };
}
function offAxis(editor) {
  if (editor.pose.type === 'ortho') return 0;
  const d = new THREE.Vector3(); editor.camera.getWorldDirection(d);
  return round(THREE.MathUtils.radToDeg(d.angleTo(new THREE.Vector3(0, -1, 0))));
}
const poseEntry = (name, editor) => ({ pose: name, perspective: editor.pose.type === 'persp', off_axis_deg: offAxis(editor) });
async function settle(editor) { await editor.rendered(); await sleep(60); }
async function capture(name) { await sleep(40); return rpc('capture', { name }); }
function pointer(type, x, y, id = 7) {
  const r = container.getBoundingClientRect();
  return new PointerEvent(type, { pointerId: id, bubbles: true, cancelable: true, clientX: r.left + x, clientY: r.top + y, isPrimary: true, pointerType: 'mouse', button: 0, buttons: type === 'pointerup' ? 0 : 1 });
}
function centre(editor, control) { const b = editor.boxOf(editor.proxies.getObjectByName(control)); return [b[0] + b[2] / 2, b[1] + b[3] / 2]; }

// ---- interaction: the numbers interaction_check.py judges ------------------------------------------------------
async function interaction() {
  const host = createHost();
  let editor = await createEditor(container, host).ready;
  const report = { expected: { displays: CONTRACT.displays, controls: CONTRACT.controls }, display: [], hits: [], rotation: [], gestures: [], frames: [], focus: [] };
  const display = editor.parts.value;

  // display: surface corners by projection, covered points by reference ray, content from two screenshots
  for (const name of Object.keys(POSES)) {
    editor.setPose(name); await settle(editor);
    const ref = reference(editor);
    display.geometry.computeBoundingBox();
    const b = display.geometry.boundingBox;
    const surface = [[b.min.x, b.max.y], [b.max.x, b.max.y], [b.max.x, b.min.y], [b.min.x, b.min.y]]
      .map(([x, y]) => editor.project(new THREE.Vector3(x, y, 0).applyMatrix4(display.matrixWorld)).map(round));
    const xs = surface.map((p) => p[0]), ys = surface.map((p) => p[1]), centres = new Set();
    for (let y = Math.ceil(Math.min(...ys)); y < Math.max(...ys); y++) {
      for (let x = Math.ceil(Math.min(...xs)); x < Math.max(...xs); x++) {
        // a point counts as covered only when it is on the surface's footprint and another part is nearer
        const onSurface = new THREE.Raycaster();
        onSurface.setFromCamera(new THREE.Vector2((x + 0.5) / editor.size[0] * 2 - 1, 1 - (y + 0.5) / editor.size[1] * 2), editor.camera);
        if (!onSurface.intersectObject(display, false).length) continue;
        const hit = ref.visible(x + 0.5, y + 0.5);
        if (hit && hit !== display) centres.add(x + ',' + y);
      }
    }
    // only pixels wholly inside the covering part: on its antialiased edge a pixel shows some of both
    const covered = [...centres].map((k) => k.split(',').map(Number)).filter(([x, y]) =>
      [-1, 0, 1].every((dy) => [-1, 0, 1].every((dx) => centres.has((x + dx) + ',' + (y + dy)))));
    editor.setDisplayTest('pattern'); await settle(editor);
    const pattern = await capture(`display_${name}_pattern`);
    editor.setDisplayTest('blank'); await settle(editor);
    const blank = await capture(`display_${name}_blank`);
    editor.setDisplayTest(null);
    report.display.push({ display: 'value', ...poseEntry(name, editor), surface_px: surface, covered, pattern: pattern.file, blank: blank.file });
  }

  // hits: the page's own hit testing against the reference ray, on a grid, in every pose
  for (const name of Object.keys(POSES)) {
    editor.setPose(name); await settle(editor);
    const ref = reference(editor), points = [];
    for (let y = 3; y < editor.size[1]; y += 6) for (let x = 3; x < editor.size[0]; x += 6) points.push([editor.hitAt(x, y), ref.control(x, y)]);
    report.hits.push({ ...poseEntry(name, editor), points });
  }

  // rotation: the screen angle of the pointer mark from the layout camera, clockwise from 12 o'clock
  editor.setPose('front');
  const angles = [];
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    host.set('gain', v, 'host'); await settle(editor);
    const c = editor.project(editor.parts.gain.getWorldPosition(new THREE.Vector3()));
    const m = editor.project(editor.parts.gain_mark.getWorldPosition(new THREE.Vector3()));
    angles.push(round((THREE.MathUtils.radToDeg(Math.atan2(m[0] - c[0], -(m[1] - c[1]))) + 360) % 360));
  }
  report.rotation.push({ control: 'gain', clockwise_increases: CONTRACT.gain.clockwise_increases, sweep_deg: CONTRACT.gain.sweep_deg, mark_deg: angles });
  host.set('gain', 0.5, 'host'); await settle(editor);

  // gestures: the host's own log, one scenario at a time
  const scenario = async (name, input, ended_by, expect, run) => {
    const from = host.events.length, trusted = { value: false };
    const seen = (e) => { trusted.value = trusted.value || e.isTrusted; };
    editor.canvas.addEventListener('pointerdown', seen); editor.canvas.addEventListener('keydown', seen);
    await run();
    await sleep(80);
    editor.canvas.removeEventListener('pointerdown', seen); editor.canvas.removeEventListener('keydown', seen);
    const entry = { scenario: name, input, expect, events: host.events.slice(from) };
    if (input !== 'host') entry.trusted = trusted.value;
    if (ended_by) entry.ended_by = ended_by;
    report.gestures.push(entry);
  };
  const press = (control, dy = 0) => {
    const [x, y] = centre(editor, control);
    editor.canvas.dispatchEvent(pointer('pointerdown', x, y));
    if (dy) editor.canvas.dispatchEvent(pointer('pointermove', x, y + dy));
    return [x, y + dy];
  };
  for (const control of Object.keys(CONTRACT.controls)) {
    await scenario(`drag or click ${control}, release`, 'pointer', 'release', { [CONTRACT.controls[control].param]: 1 }, async () => {
      const [x, y] = press(control, control === 'gain' ? -30 : 0);
      editor.canvas.dispatchEvent(pointer('pointerup', x, y));
    });
  }
  await scenario('drag gain with real input, release', 'pointer', 'release', { gain: 1 }, async () => {
    const [x, y] = centre(editor, 'gain');
    await rpc('drag', { from: [x, y], to: [x, y - 24], steps: 8, ms: 240 });
  });
  await scenario('drag gain, cancelled', 'pointer', 'cancel', { gain: 1 }, async () => { const [x, y] = press('gain', -20); editor.canvas.dispatchEvent(pointer('pointercancel', x, y)); });
  await scenario('drag gain, capture lost', 'pointer', 'lost-capture', { gain: 1 }, async () => { const [x, y] = press('gain', -20); editor.canvas.dispatchEvent(pointer('lostpointercapture', x, y)); });
  await scenario('drag gain, window loses focus', 'pointer', 'blur', { gain: 1 }, async () => { press('gain', -20); window.dispatchEvent(new Event('blur')); });
  await scenario('drag gain, view changed', 'pointer', 'view-change', { gain: 1 }, async () => { press('gain', -20); editor.setPose('hero'); await settle(editor); editor.setPose('front'); });
  await scenario('arrow key on gain', 'keyboard', null, { gain: 1 }, async () => {
    editor.setFocus('gain');
    editor.canvas.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowUp', bubbles: true, cancelable: true }));
  });
  await scenario('host automation', 'host', null, {}, async () => { for (let i = 0; i < 5; i++) host.set('gain', i / 10, 'host'); });
  editor.setFocus(null);
  host.set('gain', 0.5, 'host'); await settle(editor);

  // frames: an idle editor draws nothing; a change draws; a burst ends on the host's value
  await sleep(300);
  let f0 = editor.frames; const idleStart = now();
  await sleep(3000);
  report.frames.push({ step: 'idle after the gestures', kind: 'idle', seconds: round((now() - idleStart) / 1000), frames: editor.frames - f0 });
  f0 = editor.frames; editor.setPose('hero'); await settle(editor);
  report.frames.push({ step: 'a view chosen', kind: 'change', frames: editor.frames - f0 });
  f0 = editor.frames;
  const burstStart = now(); let changes = 0;
  while (now() - burstStart < 1000) { for (let i = 0; i < 20; i++) { host.set('gain', (changes % 100) / 100, 'host'); changes++; } await sleep(4); }
  host.set('gain', 0.37, 'host'); changes++;
  await settle(editor);
  report.frames.push({ step: '1 s of host automation', kind: 'burst', changes, frames: editor.frames - f0, final_matches: editor.shown.gain === host.values.gain });
  host.set('gain', 0.5, 'host');

  // focus: the indicator and the tooltip against the control's projected box, in two poses
  for (const name of ['front', 'hero']) {
    editor.setPose(name); editor.setFocus('gain'); await settle(editor);
    const box = (el) => { const r = el.getBoundingClientRect(), c = container.getBoundingClientRect(); return [r.left - c.left, r.top - c.top, r.width, r.height].map(round); };
    const tip = editor.tooltip.getBoundingClientRect();
    report.focus.push({ ...poseEntry(name, editor), control: 'gain', control_px: editor.boxOf(editor.proxies.getObjectByName('gain')).map(round),
      ring_px: box(editor.focusRing), tooltip_px: box(editor.tooltip),
      tooltip_hit_testable: document.elementFromPoint(tip.left + tip.width / 2, tip.top + tip.height / 2) === editor.tooltip,
      window: [window.innerWidth, window.innerHeight] });
  }
  editor.setFocus(null);

  // teardown with a gesture held: last, because it ends this editor
  editor.setPose('front'); await settle(editor);
  await scenario('drag gain, editor closed', 'pointer', 'teardown', { gain: 1 }, async () => { press('gain', -20); await editor.dispose(); });

  await evidence('interaction.json', { report, errors, variant: VARIANT, user_agent: navigator.userAgent, dpr: window.devicePixelRatio });
}

// ---- captures: one run of the oracle's plan --------------------------------------------------------------------
async function captures() {
  const plan = await (await fetch('/plan')).json();
  const host = createHost();
  const editor = await createEditor(container, host).ready;
  const gl = editor.renderer.getContext(), info = gl.getExtension('WEBGL_debug_renderer_info');
  const record = {
    evidence: plan.evidence,
    renderer: { library: 'three.js ' + THREE.REVISION, gl: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) },
    session: { visible: document.visibilityState === 'visible' }, user_agent: navigator.userAgent, captures: [],
  };
  const skip = query.get('skip');
  for (const view of plan.views) {
    if (view.name === skip) continue;                             // the "missing capture" run
    const before = errors.length;
    editor.setPose(view.camera);
    for (const [param, value] of Object.entries(view.controls)) host.set(param, Number(value), 'host');
    await settle(editor);
    const shot = await capture(view.name);
    // what the page says it is showing, read back after the capture, not copied from the plan
    const pose = Object.entries(POSES).find(([, p]) => JSON.stringify(p) === JSON.stringify(editor.pose));
    record.captures.push({ view: view.name, file: shot.file, camera: pose ? pose[0] : editor.pose,
      controls: { gain: editor.shown.gain, bypass: Boolean(editor.shown.bypass), tap: Boolean(editor.shown.tap) },
      editor: [window.innerWidth, window.innerHeight], pixel_ratio: window.devicePixelRatio, errors: errors.slice(before) });
  }
  await evidence('captures.page.json', record);
}

// ---- layout: projected boxes of the parts, for the plan's regions, before anything is captured ----------------
async function layout() {
  const editor = await createEditor(container, createHost()).ready;
  const boxes = {};
  for (const name of Object.keys(POSES)) {
    editor.setPose(name); await settle(editor);
    boxes[name] = Object.fromEntries(['led', 'value', 'gain'].map((p) => [p, editor.boxOf(editor.parts[p]).map(round)]));
  }
  await evidence('layout.json', { boxes, window: [window.innerWidth, window.innerHeight], dpr: window.devicePixelRatio });
}

// ---- renderer: what renderer_check.py judges; footprints are sampled from outside, between the marks ----------
const stagesOf = (m, origin, moduleEnd) => [
  ...(moduleEnd === null ? [] : [{ name: 'module load', start_ms: 0, end_ms: round(moduleEnd - origin) }]),
  { name: 'scene build', start_ms: round(m.build_start - origin), end_ms: round(m.environment_start - origin) },
  { name: 'environment', start_ms: round(m.environment_start - origin), end_ms: round(m.environment_end - origin) },
  { name: 'first frame', start_ms: round(m.environment_end - origin), end_ms: round(m.first_frame_end - origin) }];

async function open(host, startup, cold) {
  const marks = {}, t0 = cold ? 0 : now();
  const editor = await createEditor(container, host, marks).ready;
  startup.push({ cold, total_ms: round(marks.first_frame_end - t0), stages: stagesOf(marks, t0, cold ? MODULE_END : null) });
  return editor;
}
// the waits of renderer-procedure-2.md
const MODULE_END = now(), SETTLE_MS = 15000, IDLE_MS = 20000, CYCLE_SETTLE_MS = 6000, CLASS_HOLD_S = 20;
const mark = (label) => rpc('mark', { label });

async function idle() {                                          // one editor, left alone: several of these pages make "instances"
  const startup = [], editor = await open(createHost(), startup, true);
  await evidence(`idle.${query.get('n') || 0}.json`, { startup, inventory: editor.inventory(), errors });
  await sleep(SETTLE_MS);
  await rpc('ready');                                            // the shell marks when every page is ready, holds, and quits
}

async function memory() {                                        // start-up, idle series, orbit pacing, then free and read
  const host = createHost(), startup = [], out = { startup, errors, user_agent: navigator.userAgent, visible: document.visibilityState === 'visible' };
  const editor = await open(host, startup, true);
  await sleep(SETTLE_MS);                                        // loading is over; the footprint is left to settle
  await mark('idle start');
  await sleep(IDLE_MS);
  await mark('idle end');
  // pacing: an orbit driven by real pointer input from the shell
  editor.setPose('hero'); await settle(editor);
  editor.frameTimes = []; editor.inputs = [];
  await rpc('drag', { from: [40, 300], to: [440, 250], steps: 720, ms: 12000 });
  await sleep(250);
  out.pacing = [{ scenario: 'orbit', input_first_ms: round(editor.inputs[0]), input_last_ms: round(editor.inputs.at(-1)),
    frame_t_ms: editor.frameTimes.filter((t) => t >= editor.inputs[0]).map(round), inputs: editor.inputs.length,
    // the editor draws on demand: a gap between frames is a stall only where input kept arriving
    longest_input_gap_ms: round(Math.max(...editor.inputs.slice(1).map((t, i) => t - editor.inputs[i]))) }];
  editor.frameTimes = editor.inputs = null;
  editor.setPose('front'); await settle(editor);
  // free one class at a time in the living page, hold, and let the footprint show the step
  out.classes = [];
  const HOLD = CLASS_HOLD_S;
  await sleep(10000);
  for (const name of ['model textures', 'environment', 'context and drawing buffers']) {
    const estimated = round(editor.inventory()[name]);
    await mark(`before ${name}`);
    await editor.free(name);
    await sleep(HOLD * 1000);
    await mark(`freed ${name}`);
    out.classes.push({ class: name, estimated_mb: estimated, held_s: HOLD });
  }
  await sleep(60000);                                            // what is released late shows here, and belongs to no class
  await mark('final');
  await evidence('memory.json', out);
}

async function cycles() {                                        // open and close in one living page
  const host = createHost(), startup = [], n = Number(query.get('n') || 10), counts = [];
  for (let i = 0; i < n; i++) {
    const editor = await open(host, startup, i === 0);
    await sleep(300);
    await editor.dispose();
    await sleep(CYCLE_SETTLE_MS);                                // the footprint after a cycle is read once it has settled
    counts.push(editor.renderer.info.memory.textures);
    await mark(`cycle ${i + 1}`);
  }
  await sleep(30000);
  await mark('final');
  await evidence('cycles.json', { completed: n, startup, textures_after: counts, errors });
}

async function contextLoss() {                                   // lose and restore the context; compare what came back
  const host = createHost(), n = Number(query.get('n') || 5), rounds = [], startup = [];
  host.values.gain = 0.8; host.values.bypass = 0;
  const editor = await open(host, startup, true);
  const views = ['front', 'hero', 'low'];
  const shoot = async (tag) => { const files = []; for (const v of views) { editor.setPose(v); await settle(editor); files.push((await capture(`${tag}_${v}`)).file); } return files; };
  const before = await shoot('before'), parameters = JSON.stringify(host.values);
  const gl = editor.renderer.getContext(), ext = gl.getExtension('WEBGL_lose_context');
  // this page's own listeners, not the editor's: a loss counts only when it was observed
  const seen = { lost: 0, restored: 0 };
  editor.canvas.addEventListener('webglcontextlost', () => { seen.lost++; });
  editor.canvas.addEventListener('webglcontextrestored', () => { seen.restored++; });
  const until = async (test, ms) => { const t = now(); while (!test() && now() - t < ms) await sleep(20); };
  for (let i = 0; i < n; i++) {
    const was = { ...seen };
    ext.loseContext(); await until(() => seen.lost > was.lost, 2000);
    const lostBetween = gl.isContextLost(); await sleep(400);
    ext.restoreContext(); await until(() => seen.restored > was.restored, 5000);
    const observed = { lost_events: seen.lost - was.lost, restored_events: seen.restored - was.restored, lost_between: lostBetween, lost_after: gl.isContextLost() };
    await sleep(800);
    // the capture below asks for a frame, as a host showing the editor again would
    const after = await shoot(`after${i + 1}`);
    rounds.push({ after, parameters_compared: Object.keys(host.values).length,
      parameters_matching: Object.keys(host.values).filter((k) => JSON.parse(parameters)[k] === host.values[k] && editor.shown[k] === host.values[k]).length,
      lost: editor.lost || 0, restored: editor.restored || 0, observed });
    await sleep(CYCLE_SETTLE_MS);
    await mark(`loss ${i + 1}`);
  }
  await sleep(60000);
  await mark('final');
  await evidence('context-loss.json', { completed: n, startup, before, rounds, simulated: 'WEBGL_lose_context', errors });
}

const scenarios = { interaction, captures, layout, idle, memory, cycles, 'context-loss': contextLoss, view: async () => { window.editor = await createEditor(container, createHost()).ready; } };
try {
  await scenarios[SCENARIO]();
} catch (e) {
  errors.push('scenario failed: ' + (e && e.stack || e));
  await evidence('failure.json', { scenario: SCENARIO, errors });
}
if (SCENARIO !== 'view' && SCENARIO !== 'idle') await rpc('quit');
