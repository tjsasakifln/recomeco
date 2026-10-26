/* Keep the public page self-contained after regenerating brand assets. */
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const htmlPath = path.join(root, 'site', 'index.html');
const assets = path.join(root, 'site', 'assets');
const dataUri = (name, mime) =>
  `data:${mime};base64,${fs.readFileSync(path.join(assets, name)).toString('base64')}`;

let html = fs.readFileSync(htmlPath, 'utf8');
const replacements = [
  ['icon', 'favicon.svg', 'image/svg+xml'],
  ['apple-touch-icon', 'apple-touch-icon.png', 'image/png'],
];
for (const [rel, file, mime] of replacements) {
  const expression = new RegExp(`(<link rel="${rel}"[^>]*href=")[^"]*(")`);
  if (!expression.test(html)) throw new Error(`Missing ${rel} link in site/index.html`);
  html = html.replace(expression, `$1${dataUri(file, mime)}$2`);
}
const logoExpression = /(<span class="brand-mark"[^>]*><img src=")[^"]*(")/;
if (!logoExpression.test(html)) throw new Error('Missing header logo in site/index.html');
html = html.replace(logoExpression, `$1${dataUri('logo-plantinha.svg', 'image/svg+xml')}$2`);
fs.writeFileSync(htmlPath, html);
console.log('Embedded regenerated header logo and icon assets in site/index.html.');
