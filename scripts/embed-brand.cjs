/* Keep the public page self-contained after regenerating brand assets. */
const fs = require('fs');
const path = require('path');
const sharp = require('sharp');

const root = path.resolve(__dirname, '..');
const htmlPath = path.join(root, 'site', 'index.html');
const assets = path.join(root, 'site', 'assets');
const dataUri = (name, mime) =>
  `data:${mime};base64,${fs.readFileSync(path.join(assets, name)).toString('base64')}`;

let html = fs.readFileSync(htmlPath, 'utf8');
const replacements = [
  ['icon', 'favicon.svg', 'image/svg+xml'],
];
for (const [rel, file, mime] of replacements) {
  const expression = new RegExp(`(<link rel="${rel}"[^>]*href=")[^"]*(")`);
  if (!expression.test(html)) throw new Error(`Missing ${rel} link in site/index.html`);
  html = html.replace(expression, `$1${dataUri(file, mime)}$2`);
}
const logoExpression = /(<span class="brand-mark"[^>]*><img src=")[^"]*(")/;
if (!logoExpression.test(html)) throw new Error('Missing header logo in site/index.html');
html = html.replace(logoExpression, `$1${dataUri('logo-plantinha.svg', 'image/svg+xml')}$2`);

async function writePage() {
  const cover = html.match(/<img\b[^>]*\bdata-hero-cover(?=[\s>])[^>]*>/)?.[0];
  if (!cover) throw new Error('Missing editorial cover in site/index.html');
  const { data, info } = await sharp(path.join(root, 'design/3d/capa.webp'))
    .resize(560).webp({ quality: 76, effort: 6 }).toBuffer({ resolveWithObject: true });
  const tag = cover.replace(/ (src|width|height)="[^"]*"/g, '');
  const image = `src="data:image/webp;base64,${data.toString('base64')}" width="${info.width}" height="${info.height}"`;
  html = html.replace(cover, tag.replace('<img ', `<img ${image} `));
  fs.writeFileSync(htmlPath, html);
  console.log('Embedded regenerated header logo, icon and editorial cover in site/index.html.');
}

writePage().catch(error => { console.error(error); process.exitCode = 1; });
