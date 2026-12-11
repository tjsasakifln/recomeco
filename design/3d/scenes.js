// Cenas do RECOMEÇO em three.js. Este arquivo roda só no Chrome aberto por render.mjs:
// o visitante recebe a imagem pronta, nunca este código nem a biblioteca.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const C = { forest: 0x183624, soft: 0x2d503a, paper: 0xf4efe3, bright: 0xfffdf7, gold: 0xc9983c, pale: 0xe0c589, clay: 0x9a5233, soil: 0x3b2a1e, leaf: 0x55803a, leafDark: 0x3c6a30, stem: 0x6f8f45, line: 0xcdc9ba };
const mat = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: 0.5, metalness: 0, clearcoat: 0.25, clearcoatRoughness: 0.4, ...o });
const M = {
  forest: mat(C.forest, { roughness: 0.38 }), soft: mat(C.soft), paper: mat(C.paper, { clearcoat: 0, roughness: 0.85 }), bright: mat(C.bright, { clearcoat: 0, roughness: 0.85 }),
  gold: mat(C.gold, { metalness: 0.55, roughness: 0.3 }), pale: mat(C.pale), clay: mat(C.clay, { clearcoat: 0, roughness: 0.8 }), soil: mat(C.soil, { clearcoat: 0, roughness: 1 }),
  stem: mat(C.stem), leaf: mat(C.leaf, { side: THREE.DoubleSide, roughness: 0.42 }), leafDark: mat(C.leafDark, { side: THREE.DoubleSide, roughness: 0.42 }), line: mat(C.line, { clearcoat: 0 }),
};
const at = (m, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) => { m.position.set(x, y, z); m.rotation.set(rx, ry, rz); return m; };
const group = (...k) => { const g = new THREE.Group(); g.add(...k); return g; };
const box = (w, h, d, m, r = 0.1) => new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 6, Math.min(r, w / 2.01, h / 2.01, d / 2.01)), m);
const cyl = (r, h, m, r2 = r) => new THREE.Mesh(new THREE.CylinderGeometry(r, r2, h, 80), m);
const lathe = (pts, m) => new THREE.Mesh(new THREE.LatheGeometry(pts.map((p) => new THREE.Vector2(...p)), 96), m);
const tube = (pts, t, m) => new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p))), 60, t, 16), m);
const coin = () => group(cyl(0.27, 0.07, M.gold), at(new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.014, 12, 60), M.pale), 0, 0.037, 0, Math.PI / 2), at(scaled(cyl(0.11, 0.03, M.pale), 1), 0, 0.035, 0));

// Folha: nasce na origem, cresce em +x, arqueia para baixo e dobra na nervura.
function leaf(len, w, m, lift = 0.5) {
  const U = 40, V = 14, g = new THREE.PlaneGeometry(1, 1, U, V), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i) + 0.5, v = p.getY(i) * 2;
    const half = w * Math.pow(Math.sin(Math.PI * Math.pow(u, 0.8)), 0.85);
    p.setXYZ(i, len * u * (1 - 0.12 * u), len * (lift * u - 0.55 * u * u) + Math.abs(v) * half * 0.32, v * half);
  }
  g.computeVertexNormals(); return new THREE.Mesh(g, m);
}
// Planta de 0 (brotando) a 1 (crescida); a origem é a superfície da terra.
function plant(n) {
  const cfg = { broto: { h: 0.32, l: [[0.31, 0.42, 0.25], [0.31, 0.36, 3.35]] }, muda: { h: 0.78, l: [[0.4, 0.5, 2.8], [0.44, 0.46, -0.3], [0.76, 0.74, 0.35], [0.77, 0.6, 3.5]] }, planta: { h: 1.3, l: [[0.4, 0.62, 0.2], [0.44, 0.6, 3.3], [0.7, 0.72, -0.8], [0.74, 0.7, 2.4], [1.02, 0.66, 0.6], [1.05, 0.62, 3.8], [1.27, 0.6, 5.5], [1.29, 0.52, 2.2]] } }[n];
  const g = group(tube([[0, -0.1, 0], [0.03, cfg.h * 0.4, 0.01], [-0.02, cfg.h * 0.75, 0], [0, cfg.h, 0]], 0.032, M.stem));
  cfg.l.forEach(([y, len, a], i) => g.add(at(leaf(len, len * 0.27, i % 2 ? M.leafDark : M.leaf, 0.95), 0, y, 0, 0, a, 0.22)));
  return g;
}
const soil = () => { const g = group(at(cyl(0.45, 0.06, M.soil), 0, 0.6, 0)); let k = 7; const rnd = () => (k = (k * 16807) % 2147483647) / 2147483647; for (let i = 0; i < 90; i++) { const a = rnd() * 6.283, d = Math.sqrt(rnd()) * 0.4, m = new THREE.Mesh(new THREE.IcosahedronGeometry(0.025 + rnd() * 0.035, 1), M.soil); m.scale.y = 0.6; g.add(at(m, Math.cos(a) * d, 0.632, Math.sin(a) * d)); } return g; };
const pot = () => group(lathe([[0, 0], [0.34, 0], [0.37, 0.03], [0.46, 0.52], [0.46, 0.53]], M.clay), at(lathe([[0.46, 0], [0.52, 0.01], [0.54, 0.04], [0.54, 0.16], [0.52, 0.19], [0.46, 0.19], [0.45, 0.17], [0.44, 0.05]], M.clay), 0, 0.5, 0), soil());
const scaled = (g, k) => { g.scale.setScalar(k); return g; };
const mark = (g) => { g.userData.layer = 'planta'; return g; };
const potted = (n) => group(at(scaled(pot(), 0.86)), mark(at(plant(n), 0, 0.54, 0)));

async function cover() { const i = new Image(); i.src = '/capa.webp'; await i.decode(); return i; }
async function screen() {
  const W = 1000, H = 1900, c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d');
  x.fillStyle = '#fffdf7'; x.fillRect(0, 0, W, H);
  x.drawImage(await cover(), 0, 170, W, 1500);
  x.fillStyle = '#183624'; x.font = '600 46px Manrope, sans-serif'; x.textBaseline = 'middle'; x.fillText('RECOMEÇO', 70, 100);
  x.fillStyle = '#e3decf'; x.beginPath(); x.roundRect(70, 1772, 860, 16, 8); x.fill(); x.fillStyle = '#183624'; x.beginPath(); x.roundRect(70, 1772, 90, 16, 8); x.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t;
}
function roundedPlane(w, h, r) {
  const s = new THREE.Shape(), X = w / 2, Y = h / 2; s.moveTo(-X + r, -Y); s.lineTo(X - r, -Y); s.absarc(X - r, -Y + r, r, -Math.PI / 2, 0); s.lineTo(X, Y - r); s.absarc(X - r, Y - r, r, 0, Math.PI / 2); s.lineTo(-X + r, Y); s.absarc(-X + r, Y - r, r, Math.PI / 2, Math.PI); s.lineTo(-X, -Y + r); s.absarc(-X + r, -Y + r, r, Math.PI, 1.5 * Math.PI);
  const g = new THREE.ShapeGeometry(s, 24), p = g.attributes.position, uv = g.attributes.uv; for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / w + 0.5, p.getY(i) / h + 0.5); return g;
}
// Celular em pé (base em y=0) com a capa do livro na tela.
async function phone(w = 1.9) {
  const h = w * 1.9, d = 0.17, b = 0.055;
  const face = new THREE.Mesh(roundedPlane(w, h, 0.17), new THREE.MeshBasicMaterial({ map: await screen(), toneMapped: false }));
  face.userData.flat = true;
  const s = new THREE.ExtrudeGeometry(shape(w + 2 * b, h + 2 * b, 0.22), { depth: d - 0.08, bevelEnabled: true, bevelSize: 0.035, bevelThickness: 0.04, bevelSegments: 8, curveSegments: 32 });
  s.translate(0, 0, -(d - 0.08) / 2);
  return at(group(new THREE.Mesh(s, M.forest), at(face, 0, 0, d / 2 + 0.003), at(box(0.04, 0.4, 0.06, M.soft, 0.02), w / 2 + b + 0.04, 0.6, 0)), 0, h / 2 + b + 0.035, 0);
}
function shape(w, h, r) { const s = new THREE.Shape(), X = w / 2, Y = h / 2; s.moveTo(-X + r, -Y); s.lineTo(X - r, -Y); s.absarc(X - r, -Y + r, r, -Math.PI / 2, 0); s.lineTo(X, Y - r); s.absarc(X - r, Y - r, r, 0, Math.PI / 2); s.lineTo(-X + r, Y); s.absarc(-X + r, Y - r, r, Math.PI / 2, Math.PI); s.lineTo(-X, -Y + r); s.absarc(-X + r, -Y + r, r, Math.PI, 1.5 * Math.PI); return s; }

const scenes = {
  // Abertura da home: o livro no celular e a muda da capa, crescendo.
  hero: async () => { const p = potted('muda'); p.scale.setScalar(1.15); return group(at(group(await phone(2.05)), 0, 0.02, 0, -0.07, 0.3, 0), at(p, 0.84, 0, 0.95), at(coin(), -0.62, 0.035, 0.75), at(coin(), -0.58, 0.105, 0.77, 0, 1), at(coin(), -0.22, 0.035, 1.02)); },
  // Miniatura do livro no celular (oferta dos guias).
  livro: async () => group(at(group(await phone(2.05)), 0, 0, 0, -0.06, 0.42, 0)),
  broto: () => potted('broto'), muda: () => potted('muda'), planta: () => potted('planta'),
  // Ferramentas: folha do orçamento, calculadora e moedas.
  ferramentas: () => {
    const keys = []; for (let r = 0; r < 4; r++) for (let c = 0; c < 3; c++) keys.push(at(box(0.27, 0.2, 0.12, r === 3 && c === 2 ? M.gold : M.soft, 0.05), -0.36 + c * 0.36, 0.22 - r * 0.28, 0.13));
    const calc = group(box(1.24, 1.8, 0.22, M.forest, 0.11), at(box(1.02, 0.4, 0.06, M.paper, 0.05), 0, 0.6, 0.1), ...keys);
    const bars = [0.35, 0.62, 0.85, 1.1].map((h, i) => at(box(0.2, h, 0.12, [M.soft, M.pale, M.forest, M.gold][i], 0.04), -0.58 + i * 0.33, -0.75 + h / 2, 0.1));
    const sheet = group(box(1.8, 2.2, 0.08, M.bright, 0.04), at(box(0.8, 0.1, 0.04, M.forest, 0.02), -0.3, 0.82, 0.04), at(box(0.5, 0.08, 0.04, M.line, 0.02), -0.45, 0.62, 0.04), ...bars);
    return group(at(sheet, -0.5, 1.12, -0.35, -0.1, 0.25, 0.04), at(calc, 0.62, 0.9, 0.35, -0.1, -0.12, -0.03), at(coin(), -0.75, 0.035, 0.6), at(coin(), -0.72, 0.105, 0.62), at(coin(), -0.74, 0.175, 0.6), at(coin(), -0.28, 0.035, 0.85));
  },
};
// moldura: largura/altura da imagem; alt/giro da câmera; margem em volta do objeto.
const view = { hero: { ar: 2 / 3, y: 0.16, pad: 1.0 }, livro: { ar: 2 / 3, y: 0.1, pad: 1.0 }, broto: { ar: 0.74 }, muda: { ar: 0.74 }, planta: { ar: 0.74 }, ferramentas: { ar: 6 / 5, y: 0.3, pad: 1.04 } };

// A sombra no chão fica no CSS (.o3d): no canal alfa da imagem ela quase dobraria o peso.
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setClearColor(0, 0); renderer.toneMapping = THREE.NeutralToneMapping; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
window.names = Object.keys(scenes);
// layer: null (tudo), 'sem-planta' ou 'planta' (só ela, com oclusão do resto).
window.frame = async (name, width, layer = null) => {
  const { ar = 1, y = 0.28, pad = 1.04 } = view[name] || {}, W = width * 2, H = Math.round(W / ar);
  const s = new THREE.Scene(); s.environment = env; s.environmentIntensity = 0.6;
  const o = await scenes[name](); s.add(o); s.updateMatrixWorld(true);
  const key = new THREE.DirectionalLight(0xfff0d8, 2.4); key.position.set(-3.5, 6, 5); key.castShadow = true; key.shadow.mapSize.set(4096, 4096); key.shadow.radius = 5; key.shadow.normalBias = 0.02; Object.assign(key.shadow.camera, { left: -4, right: 4, top: 5, bottom: -4 }); s.add(key);
  o.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = !m.userData.flat; } });
  const fit = ['broto', 'muda'].includes(name) ? await scenes.planta() : o; fit.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(fit), c = b.getCenter(new THREE.Vector3());
  // câmera: ajusta a distância até todos os vértices caberem na moldura
  const cam = new THREE.PerspectiveCamera(24, W / H, 0.1, 100), v = new THREE.Vector3(), pts = [];
  fit.traverse((m) => { if (!m.isMesh) return; const p = m.geometry.attributes.position; for (let i = 0; i < p.count; i += 2) pts.push(new THREE.Vector3().fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld)); });
  const dir = new THREE.Vector3(0, y, 1).normalize(), target = c.clone(); let dist = 10;
  for (let k = 0; k < 8; k++) {
    cam.position.copy(target).addScaledVector(dir, dist); cam.lookAt(target); cam.updateMatrixWorld(); let l = 9, r = -9, t = -9, d = 9;
    for (const q of pts) { v.copy(q).project(cam); l = Math.min(l, v.x); r = Math.max(r, v.x); t = Math.max(t, v.y); d = Math.min(d, v.y); }
    const vh = dist * Math.tan((12 * Math.PI) / 180); target.add(new THREE.Vector3((l + r) / 2 * vh * cam.aspect, (t + d) / 2 * vh, 0).applyQuaternion(cam.quaternion)); dist *= Math.max((r - l) / 2, (t - d) / 2) * pad;
  }
  cam.position.copy(target).addScaledVector(dir, dist); cam.lookAt(target);
  if (layer) { let inPlant = new Set(); o.traverse((g) => { if (g.userData.layer === 'planta') g.traverse((m) => inPlant.add(m)); });
    o.traverse((m) => { if (!m.isMesh) return; if (layer === 'sem-planta' ? inPlant.has(m) : !inPlant.has(m)) { if (layer === 'sem-planta') { m.visible = false; } else { m.material = m.material.clone(); m.material.colorWrite = false; m.renderOrder = -1; } } }); }
  renderer.setSize(W, H, false); renderer.render(s, cam); return document.getElementById('c').toDataURL('image/png');
};
window.ready = true;
