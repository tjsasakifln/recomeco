// Gera as imagens 3D do site em design/3d/out (docs/design/README.md, "Objetos 3D").
// Uso: npm run 3d [nome...]   Depois: npm run brand (embute as imagens no HTML).
// Não faz parte do CI nem do deploy: rode à mão quando uma cena mudar.
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url)), ROOT = join(HERE, '../..'), OUT = join(HERE, 'out');
// Pasta com three instalado (npm i three@0.171.0); fica fora das dependências do site.
const LIB = process.env.LIB_3D || join(process.env.HOME, 'readthenbuy-antares-operacional/estudio');
if (!existsSync(join(LIB, 'node_modules/three'))) throw new Error(`three não encontrado em ${LIB}; defina LIB_3D`);
const require = createRequire(import.meta.url), { chromium } = require('playwright-core'), sharp = require('sharp');
mkdirSync(OUT, { recursive: true });

// nome: largura final em px e qualidade; camadas do herói são animadas por CSS.
// Orçamento: nenhuma página pode ficar mais pesada do que era sem o 3D (docs/design/README.md).
// avif só nas decorativas: em navegador antigo elas somem sem deixar marca. Capa e miniatura são webp.
const JOBS = [
  { out: 'hero', scene: 'hero', w: 600, q: 78, layer: 'sem-planta' }, { out: 'hero-planta', scene: 'hero', w: 600, q: 34, layer: 'planta', crop: true, avif: true },
  { out: 'ferramentas', w: 360, q: 34, avif: true }, { out: 'broto', w: 160, q: 34, avif: true }, { out: 'muda', w: 160, q: 34, avif: true }, { out: 'planta', w: 160, q: 34, avif: true }, { out: 'livro', w: 126, q: 48 },
];
const types = { '.js': 'text/javascript', '.webp': 'image/webp' };
const html = '<!doctype html><canvas id="c"></canvas><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script><script type="module" src="/scenes.js"></script>';
const server = createServer((q, r) => {
  const p = normalize(q.url.split('?')[0]);
  if (p === '/favicon.ico') return r.writeHead(204).end();
  if (p === '/') return r.setHeader('content-type', 'text/html').end(html);
  const f = p.startsWith('/three/') ? join(LIB, 'node_modules', p) : join(HERE, p);
  if (!types[extname(f)] || !existsSync(f)) return r.writeHead(404).end();
  r.setHeader('content-type', types[extname(f)]).end(readFileSync(f));
}).listen(0, '127.0.0.1');
const browser = await chromium.launch({ executablePath: process.env.RECOMECO_CHROME || '/usr/bin/google-chrome', args: ['--use-angle=gl-egl', '--use-gl=angle', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage();
page.on('pageerror', (e) => console.error(e.message)); page.on('console', (m) => m.type() === 'error' && console.error(m.text()));
await page.goto(`http://127.0.0.1:${server.address().port}/`);
await page.waitForFunction('window.ready', null, { timeout: 60000 });
const only = process.argv.slice(2);
for (const j of JOBS.filter((j) => !only.length || only.includes(j.out))) {
  const url = await page.evaluate(([n, w, l]) => window.frame(n, w, l), [j.scene || j.out, j.w, j.layer || null]);
  let img = sharp(Buffer.from(url.split(',')[1], 'base64')).resize(j.w);
  if (j.crop) { // guarda só a planta e informa a posição em % para o CSS
    const full = await img.png().toBuffer(), m = await sharp(full).metadata(), t = await sharp(full).trim({ threshold: 2 }).toBuffer({ resolveWithObject: true });
    const pc = (a, b) => ((a / b) * 100).toFixed(2) + '%';
    console.log(`  ${j.out}: left:${pc(-t.info.trimOffsetLeft, m.width)};top:${pc(-t.info.trimOffsetTop, m.height)};width:${pc(t.info.width, m.width)} (${t.info.width}x${t.info.height})`); img = sharp(t.data);
  }
  const f = await (j.avif ? img.avif({ quality: j.q, effort: 9 }).toFile(join(OUT, `${j.out}.avif`)) : img.webp({ quality: j.q, alphaQuality: 70, effort: 6 }).toFile(join(OUT, `${j.out}.webp`)));
  console.log(j.out, `${f.width}x${f.height}`, f.size);
}
await browser.close(); server.close();
