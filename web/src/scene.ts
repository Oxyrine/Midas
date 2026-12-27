import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { Load } from "./scale";

/* A shop scale in black iron, with a parrot on top. Every shape is made here, so there are no model files.
   Only the jewels are gold. One unit is about 10 cm. */

const PIVOT = 4.3;
const ARM = 2.55;
const DROP = 2.45;
const PAN = 1.16;
const SWING = THREE.MathUtils.degToRad(17);

type V3 = [number, number, number];
const v = (p: V3) => new THREE.Vector3(...p);

function materials() {
  const std = (color: string, metalness: number, roughness: number) => new THREE.MeshStandardMaterial({ color, metalness, roughness });
  const enamel = (color: string) => new THREE.MeshPhysicalMaterial({ color, roughness: 0.42, clearcoat: 0.7, clearcoatRoughness: 0.2 });
  return {
    iron: std("#1a1e29", 0.55, 0.42),
    weight: std("#3a4152", 0.5, 0.5),
    gold: std("#ffc23d", 1, 0.17),
    goldDeep: std("#f0a01c", 1, 0.26),
    leaf: enamel("#1f9a4b"),
    wing: enamel("#0f6b36"),
    feather: enamel("#168345"),
    beak: enamel("#e0331d"),
    rose: enamel("#f08a9b"),
    black: enamel("#0b1325"),
    white: enamel("#ffffff"),
  };
}
type Mats = ReturnType<typeof materials>;

function mesh(geometry: THREE.BufferGeometry, material: THREE.Material, at: V3 = [0, 0, 0], turn: V3 = [0, 0, 0]) {
  const m = new THREE.Mesh(geometry, material);
  m.position.set(...at);
  m.rotation.set(...turn);
  m.castShadow = m.receiveShadow = true;
  return m;
}
const group = (...parts: THREE.Object3D[]) => {
  const g = new THREE.Group();
  g.add(...parts);
  return g;
};
/** A shape turned on a lathe, with the corners of its outline rounded off. */
function turned(profile: [number, number][], around = 96) {
  const line = new THREE.CatmullRomCurve3(profile.map(([x, y]) => new THREE.Vector3(x, y, 0)), false, "centripetal");
  return new THREE.LatheGeometry(line.getPoints(profile.length * 7).map((p) => new THREE.Vector2(Math.max(0, p.x), p.y)), around);
}

/** A tube that changes thickness along its length. */
function taper(points: V3[], radius: (t: number) => number, sides = 20) {
  const curve = new THREE.CatmullRomCurve3(points.map(v));
  const steps = 40;
  const geometry = new THREE.TubeGeometry(curve, steps, 1, sides, false);
  const at = geometry.attributes.position as THREE.BufferAttribute;
  const p = new THREE.Vector3();
  for (let i = 0; i <= steps; i++) {
    const middle = curve.getPointAt(i / steps);
    for (let j = 0; j <= sides; j++) {
      const k = i * (sides + 1) + j;
      p.fromBufferAttribute(at, k).sub(middle).multiplyScalar(radius(i / steps)).add(middle);
      at.setXYZ(k, p.x, p.y, p.z);
    }
  }
  geometry.computeVertexNormals();
  return geometry;
}

/** Links along a line, each turned a quarter from the one before. */
function links(points: V3[], size: number, material: THREE.Material) {
  const curve = new THREE.CatmullRomCurve3(points.map(v));
  const count = Math.max(2, Math.round(curve.getLength() / (size * 1.45)));
  const link = new THREE.TorusGeometry(size * 0.62, size * 0.17, 10, 20).scale(1, 1.5, 1);
  const all = new THREE.InstancedMesh(link, material, count);
  const o = new THREE.Object3D();
  for (let i = 0; i < count; i++) {
    const t = i / (count - 1);
    o.position.copy(curve.getPointAt(t));
    o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), curve.getTangentAt(t));
    o.rotateY(i % 2 ? Math.PI / 2 : 0);
    o.updateMatrix();
    all.setMatrixAt(i, o.matrix);
  }
  all.castShadow = true;
  return all;
}

/** Beads around a ring in the XY plane. */
function beads(ring: number, size: number, count: number, material: THREE.Material, out = 0) {
  const all = new THREE.InstancedMesh(new THREE.SphereGeometry(size, 14, 10), material, count);
  const o = new THREE.Object3D();
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    o.position.set(Math.cos(a) * ring, Math.sin(a) * ring, out);
    o.updateMatrix();
    all.setMatrixAt(i, o.matrix);
  }
  all.castShadow = true;
  return all;
}

/* ---- the scale ---- */

function stand(m: Mats) {
  // turned like a Tamil temple lamp: a wide foot, then rings up the stem
  const profile: [number, number][] = [
    [0, 0], [1.12, 0], [1.17, 0.06], [1.12, 0.14], [0.94, 0.18], [0.86, 0.3], [0.58, 0.38], [0.36, 0.52], [0.24, 0.72], [0.2, 0.86], [0.34, 0.94],
    [0.36, 1.0], [0.34, 1.06], [0.17, 1.14], [0.13, 1.5], [0.12, 2.0], [0.15, 2.3], [0.27, 2.38], [0.29, 2.45], [0.27, 2.52], [0.14, 2.6],
    [0.11, 3.1], [0.11, 3.7], [0.2, 3.8], [0.22, 3.87], [0.2, 3.94], [0.12, 4.02], [0.12, 4.52], [0.22, 4.6], [0.22, 4.68], [0.1, 4.76], [0, 4.78],
  ];
  return group(mesh(turned(profile), m.iron));
}

function beam(m: Mats) {
  const s = new THREE.Shape();
  s.moveTo(-ARM, -0.04);
  s.bezierCurveTo(-1.7, 0.0, -0.8, -0.2, 0, -0.2);
  s.bezierCurveTo(0.8, -0.2, 1.7, 0.0, ARM, -0.04);
  s.lineTo(ARM, 0.05);
  s.bezierCurveTo(1.6, 0.13, 0.7, 0.13, 0, 0.24);
  s.bezierCurveTo(-0.7, 0.13, -1.6, 0.13, -ARM, 0.05);
  const bar = new THREE.ExtrudeGeometry(s, { depth: 0.1, bevelSize: 0.025, bevelThickness: 0.025, bevelSegments: 3, curveSegments: 32 }).translate(0, 0, 0.13);
  const g = group(
    mesh(bar, m.iron),
    mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.42, 40), m.iron, [0, 0, 0.09], [Math.PI / 2, 0, 0]),
    mesh(new THREE.SphereGeometry(0.1, 24, 16), m.iron, [0, 0, 0.3]),
    mesh(new THREE.ConeGeometry(0.055, 0.95, 20), m.iron, [0, -0.62, 0.2], [Math.PI, 0, 0]), // the pointer
  );
  for (const side of [-1, 1]) g.add(mesh(new THREE.TorusGeometry(0.11, 0.03, 14, 32), m.iron, [side * ARM, -0.08, 0.18]));
  return g;
}

function pan(m: Mats) {
  const dish = turned([[0, 0], [0.4, 0.01], [0.8, 0.07], [1.04, 0.17], [PAN, 0.3], [PAN + 0.035, 0.31], [PAN + 0.03, 0.27], [1.06, 0.12], [0.8, 0.02], [0.4, -0.045], [0, -0.055]]);
  const g = group(mesh(dish, m.iron));
  for (let i = 0; i < 3; i++) {
    const a = Math.PI / 6 + (i * Math.PI * 2) / 3;
    g.add(links([[Math.cos(a) * PAN, 0.32, Math.sin(a) * PAN], [Math.cos(a) * PAN * 0.5, DROP / 2 + 0.1, Math.sin(a) * PAN * 0.5], [0, DROP - 0.1, 0]], 0.055, m.iron));
  }
  return g;
}

/** The six-sided iron weight of an Indian shop, with a lifting ring. */
function weight(size: number, m: Mats) {
  const flat = m.weight.clone();
  flat.flatShading = true;
  const g = group(
    mesh(new THREE.CylinderGeometry(size, size, size * 0.86, 6), flat, [0, size * 0.5, 0]),
    mesh(new THREE.CylinderGeometry(size * 0.86, size, size * 0.12, 6), flat, [0, size * 0.99, 0]),
    mesh(new THREE.CylinderGeometry(size, size * 0.9, size * 0.08, 6), flat, [0, size * 0.04, 0]),
    mesh(new THREE.TorusGeometry(size * 0.3, size * 0.075, 14, 36), m.iron, [0, size * 1.28, 0]),
  );
  g.rotation.y = 0.32;
  return g;
}

/* ---- the gold. Each jewel rests on the pan at y = 0 ---- */

function jewel(name: string, m: Mats): THREE.Group {
  const n = name.toLowerCase();
  if (n.includes("bangle")) {
    const r = 0.56;
    const g = group(
      mesh(new THREE.TorusGeometry(r, 0.062, 24, 120).scale(1, 1, 1.5), m.gold),
      beads(r + 0.052, 0.034, 44, m.gold, 0.055),
      beads(r + 0.052, 0.034, 44, m.gold, -0.055),
      beads(r + 0.066, 0.022, 44, m.goldDeep),
    );
    g.children.forEach((c) => (c.position.y += r + 0.1));
    return g;
  }
  if (n.includes("necklace")) {
    const hang: V3[] = [[-0.7, 0.42, -0.2], [-0.62, 0.36, PAN * 0.8], [-0.4, 0.2, PAN + 0.1], [0, 0.02, PAN + 0.12], [0.4, 0.2, PAN + 0.1], [0.62, 0.36, PAN * 0.8], [0.7, 0.42, -0.2]];
    const pendant = group(
      mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.06, 40), m.gold, [0, 0, 0], [Math.PI / 2, 0, 0]),
      beads(0.2, 0.04, 18, m.gold),
      mesh(new THREE.SphereGeometry(0.085, 24, 16), m.goldDeep, [0, 0, 0.03]),
      mesh(new THREE.SphereGeometry(0.05, 20, 14).scale(1, 1.5, 1), m.gold, [0, -0.3, 0]),
    );
    pendant.position.set(0, -0.2, PAN + 0.13);
    return group(links(hang, 0.085, m.gold), pendant);
  }
  if (n.includes("chain")) {
    const coil: V3[] = [];
    for (let i = 0; i <= 26; i++) {
      const a = i * 0.62;
      const r = 0.2 + i * 0.019;
      coil.push([Math.cos(a) * r, 0.1 + 0.05 * Math.sin(a * 2.3) + (i > 18 ? (i - 18) * 0.03 : 0), Math.sin(a) * r]);
    }
    coil.push([0.25, 0.42, PAN * 0.92], [0.3, 0.12, PAN + 0.12], [0.32, -0.28, PAN + 0.1]);
    return group(links(coil, 0.1, m.gold));
  }
  if (n.includes("ring")) {
    const g = group(
      mesh(new THREE.TorusGeometry(0.3, 0.05, 20, 80), m.gold),
      mesh(new THREE.CylinderGeometry(0.13, 0.08, 0.1, 24), m.gold, [0, 0.35, 0]),
      mesh(new THREE.OctahedronGeometry(0.12), m.goldDeep, [0, 0.45, 0]),
    );
    g.children.forEach((c) => (c.position.y += 0.36));
    return g;
  }
  // anything else is a gold coin standing on its edge
  const coin = group(mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.08, 64), m.gold, [0, 0, 0], [Math.PI / 2, 0, 0]), beads(0.36, 0.022, 40, m.gold, 0.045), mesh(new THREE.SphereGeometry(0.16, 32, 20).scale(1, 1, 0.35), m.goldDeep, [0, 0, 0.04]));
  coin.children.forEach((c) => (c.position.y += 0.46));
  return coin;
}

/** Room for up to nine jewels on one pan. */
function arrange(items: THREE.Group[]) {
  const n = items.length;
  const size = n <= 2 ? 1 : n <= 4 ? 0.8 : 0.62;
  items.forEach((g, i) => {
    g.scale.setScalar(size * 1.12);
    if (n === 1) g.rotation.y = 0.45;
    else {
      const a = Math.PI + (i / n) * Math.PI * 2;
      const r = n === 2 ? 0.34 : 0.55;
      g.position.set(Math.cos(a) * r, 0.05, n === 2 ? (i ? 0.22 : -0.12) : Math.sin(a) * r);
      g.rotation.set(-0.12, i % 2 ? -0.55 : 0.5, i % 2 ? 0.1 : -0.08);
    }
  });
}

/* ---- the parrot, after the brass parrot lamps of Tamil homes ---- */

/** Rows of overlapping feathers over the shoulder of one wing. */
function feathers(side: number, m: Mats) {
  const g = new THREE.Group();
  const one = new THREE.SphereGeometry(1, 18, 12).scale(0.062, 0.088, 0.022);
  for (let row = 0; row < 5; row++) {
    const across = 3 + (row % 2);
    for (let i = 0; i < across; i++) {
      const x = (i - (across - 1) / 2) * 0.1;
      const y = 0.31 - row * 0.115;
      const out = 0.088 * Math.sqrt(Math.max(0, 1 - (x / 0.23) ** 2 - (y / 0.46) ** 2));
      g.add(mesh(one, (row + i) % 2 ? m.leaf : m.feather, [x, y, side * out], [side * 0.22, side * x * 1.6, 0]));
    }
  }
  g.position.set(-0.09, 0.55, side * 0.285);
  g.rotation.set(side * 0.1, 0, -0.12);
  return g;
}

function parrot(m: Mats) {
  const bird = new THREE.Group(); // faces +x, feet at the origin
  const trunk = turned([[0, 0.02], [0.12, 0.04], [0.25, 0.16], [0.335, 0.36], [0.345, 0.52], [0.3, 0.72], [0.235, 0.9], [0.215, 1.0], [0.2, 1.06], [0, 1.1]]);
  const body = group(mesh(trunk, m.leaf));
  for (const s of [-1, 1]) {
    const w = mesh(new THREE.SphereGeometry(1, 36, 24).scale(0.21, 0.44, 0.085), m.wing, [-0.09, 0.55, s * 0.285], [s * 0.1, 0, -0.12]);
    const tip = mesh(taper([[-0.1, 0.42, s * 0.27], [-0.24, 0.1, s * 0.2], [-0.33, -0.26, s * 0.08]], (t) => 0.15 * (1 - t) ** 0.7 + 0.012), m.wing);
    body.add(w, tip, feathers(s, m));
  }
  const feather = (z: number, length: number, mat: THREE.Material) => mesh(taper([[-0.1, 0.16, z * 0.4], [-0.26, -0.3, z * 0.7], [-0.32, -0.3 - length, z]], (t) => 0.1 * (1 - t) ** 0.6 + 0.014), mat);
  body.add(feather(0, 0.95, m.leaf), feather(0.09, 0.7, m.wing), feather(-0.09, 0.7, m.wing));
  body.rotation.z = -0.24;

  const head = new THREE.Group();
  head.position.set(0.26, 1.02, 0);
  head.add(
    mesh(new THREE.TorusGeometry(0.212, 0.034, 16, 48), m.black, [-0.01, 0.0, 0], [Math.PI / 2, -0.2, 0]),
    mesh(new THREE.TorusGeometry(0.222, 0.03, 16, 48), m.rose, [-0.02, -0.055, 0], [Math.PI / 2, -0.2, 0]),
    mesh(new THREE.SphereGeometry(0.285, 40, 28).scale(1.04, 0.98, 0.94), m.leaf, [0.05, 0.22, 0]),
    mesh(taper([[0.24, 0.27, 0], [0.42, 0.27, 0], [0.5, 0.15, 0], [0.45, 0.02, 0]], (t) => 0.125 * (1 - t) ** 0.62 + 0.008), m.beak),
    mesh(taper([[0.24, 0.13, 0], [0.33, 0.1, 0], [0.38, 0.04, 0]], (t) => 0.075 * (1 - t) ** 0.6 + 0.008), m.black),
  );
  for (const s of [-1, 1]) {
    head.add(mesh(new THREE.SphereGeometry(0.068, 24, 16).scale(1, 1, 0.5), m.white, [0.17, 0.28, s * 0.232], [0, -s * 0.32, 0]));
    head.add(mesh(new THREE.SphereGeometry(0.041, 20, 14).scale(1, 1, 0.6), m.black, [0.182, 0.28, s * 0.258], [0, -s * 0.32, 0]));
  }
  for (const s of [-1, 1]) {
    bird.add(mesh(taper([[-0.02, 0.12, s * 0.12], [0, 0.03, s * 0.13], [0.1, -0.03, s * 0.14]], () => 0.035), m.rose));
  }
  bird.add(body, head);
  bird.scale.setScalar(1.18);
  bird.rotation.y = -0.62;
  return { bird, head };
}

/* ---- putting it together ---- */

export type Scene = { dispose: () => void };
/** Where a label goes, in pixels from the canvas's top left corner: under the iron, and under the gold. */
export type Follow = (iron: { x: number; y: number }, gold: { x: number; y: number }) => void;

export function createScene(canvas: HTMLCanvasElement, load: Load, { still, follow }: { still: boolean; follow: Follow }): Scene {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, failIfMajorPerformanceCaveat: true });
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = pmrem.fromScene(new RoomEnvironment(), 0.03);
  scene.environment = room.texture;
  scene.environmentIntensity = 0.75;

  const sun = new THREE.DirectionalLight("#fff3d6", 3.2);
  sun.position.set(-4.5, 10, 7);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 5;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 7, bottom: -4, near: 1, far: 26 });
  scene.add(sun);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.ShadowMaterial({ color: "#0b1325", opacity: 0.26 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const m = materials();
  for (const g of [m.gold, m.goldDeep]) Object.assign(g, { envMap: room.texture, envMapIntensity: 1.5 }); // only the gold catches the full light
  const bar = beam(m);
  bar.position.y = PIVOT;
  const iron = pan(m);
  const gold = pan(m);
  const { bird, head } = parrot(m);
  bird.position.y = 4.82;
  scene.add(stand(m), bar, iron, gold, bird);

  const most = Math.max(1, ...load.weights.map((w) => w.amount));
  const spots: V3[][] = [[], [[0, 0, 0]], [[-0.42, 0, 0], [0.55, 0, 0.12]], [[-0.55, 0, -0.1], [0.5, 0, -0.3], [0.1, 0, 0.6]]];
  load.weights.forEach((w, i) => {
    const block = weight((load.weights.length > 2 ? 0.42 : 0.56) * Math.cbrt(w.amount / most), m);
    block.position.set(...spots[load.weights.length]![i]!);
    block.position.y = 0.05;
    iron.add(block);
  });
  const jewels = load.gold.map((g) => jewel(g.name, m));
  arrange(jewels);
  const under = load.gold.some((g) => /necklace|chain/i.test(g.name)) ? 0.75 : 0.22; // clear of what hangs over the rim
  const rest = jewels.map((j) => j.position.y);
  if (jewels.length) gold.add(...jewels);

  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 60);
  const target = new THREE.Vector3(0, 3.1, 0);
  let distance = 17;
  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    distance = 16.6 * Math.max(1, 1.12 / camera.aspect);
    camera.updateProjectionMatrix();
    if (still) draw(0);
  }

  const pointer = { x: 0, y: 0 };
  const look = { x: 0, y: 0 };
  const onPointer = (e: PointerEvent) => {
    pointer.x = (e.clientX / innerWidth) * 2 - 1;
    pointer.y = (e.clientY / innerHeight) * 2 - 1;
  };

  // The iron is on its pan from the start. The gold falls, and the beam only moves once it lands.
  const fall = jewels.map((_, i) => ({ y: still ? 0 : 6.5, speed: 0, wait: 0.9 + i * 0.28 }));
  let angle = still ? load.together : load.apart;
  let speed = 0;
  let turn = 0;
  let clock = 0;
  const spot = new THREE.Vector3();
  const pin = (g: THREE.Object3D, below: number) => {
    spot.set(g.position.x, g.position.y - below, g.position.z).project(camera);
    return { x: ((spot.x + 1) / 2) * canvas.clientWidth, y: ((1 - spot.y) / 2) * canvas.clientHeight };
  };

  function step(dt: number) {
    clock += dt;
    let landed = 0;
    fall.forEach((f) => {
      if (clock > f.wait && f.y > 0) {
        f.speed += 16 * dt;
        f.y -= f.speed * dt;
        if (f.y <= 0) {
          f.y = 0;
          speed -= 0.5; // the knock
        }
      }
      if (f.y === 0) landed++;
    });
    const part = jewels.length ? landed / jewels.length : 1;
    const aim = load.apart + (load.together - load.apart) * part;
    speed += (-15 * (angle - aim) - 2.1 * speed) * dt;
    angle += speed * dt;
  }

  function draw(dt: number) {
    if (!still) for (let left = dt; left > 0; left -= 1 / 120) step(Math.min(left, 1 / 120));
    const breath = still ? 0 : Math.sin(clock * 0.9) * 0.006;
    const tilt = angle * SWING + breath;
    bar.rotation.z = tilt;
    for (const [g, side] of [[iron, -1], [gold, 1]] as const) {
      g.position.set(side * ARM * Math.cos(tilt), PIVOT + side * ARM * Math.sin(tilt) - DROP - 0.08, 0.18);
      g.rotation.z = -speed * 0.045;
    }
    jewels.forEach((j, i) => (j.position.y = rest[i]! + fall[i]!.y));
    // it watches the heavier side, and now and then the visitor
    const want = clock % 9 > 7 ? -0.55 : THREE.MathUtils.clamp(-angle * 1.1, -0.9, 0.35);
    turn += (want - turn) * Math.min(1, dt * 5);
    head.rotation.y = still ? -0.35 : turn;
    head.rotation.x = still ? 0 : Math.sin(clock * 0.7) * 0.05;
    bird.rotation.z = -speed * 0.03;
    look.x += (pointer.x - look.x) * Math.min(1, dt * 3);
    look.y += (pointer.y - look.y) * Math.min(1, dt * 3);
    camera.position.set(Math.sin(look.x * 0.12) * distance, 4.6 + look.y * 0.5, Math.cos(look.x * 0.12) * distance);
    camera.lookAt(target);
    renderer.render(scene, camera);
    follow(pin(iron, 0.22), pin(gold, under));
  }

  const watch = new ResizeObserver(resize);
  watch.observe(canvas);
  resize();
  if (!still) {
    addEventListener("pointermove", onPointer);
    let last = performance.now();
    renderer.setAnimationLoop((now) => {
      draw(Math.min(0.05, (now - last) / 1000));
      last = now;
    });
  }
  return {
    dispose() {
      renderer.setAnimationLoop(null);
      removeEventListener("pointermove", onPointer);
      watch.disconnect();
      scene.traverse((o) => o instanceof THREE.Mesh && o.geometry.dispose());
      Object.values(m).forEach((x) => x.dispose());
      room.dispose();
      pmrem.dispose();
      renderer.dispose();
    },
  };
}
