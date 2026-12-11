/* Embute as imagens de design/3d/out nas tags <img data-3d="nome">, com largura e altura. */
const fs = require('fs');
const path = require('path');
const sharp = require('sharp');

const root = path.resolve(__dirname, '..');
const pages = ['index.html', ...['', 'negociar-dividas/', 'organizar-dividas/', 'acordo-cabe-no-orcamento/'].map((p) => `guias/${p}index.html`)];
(async () => {
  for (const name of pages) {
    const file = path.join(root, 'site', name);
    let html = fs.readFileSync(file, 'utf8');
    for (const tag of new Set(html.match(/<img [^>]*data-3d="[a-z-]+"[^>]*>/g) || [])) {
      const base = path.join(root, 'design/3d/out', tag.match(/data-3d="([a-z-]+)"/)[1]);
      const type = fs.existsSync(`${base}.avif`) ? 'avif' : 'webp';
      const source = `${base}.${type}`;
      const { width, height } = await sharp(source).metadata();
      const clean = tag.replace(/ (src|width|height)="[^"]*"/g, '');
      const uri = `data:image/${type};base64,${fs.readFileSync(source).toString('base64')}`;
      html = html.replaceAll(tag, clean.replace('<img ', `<img src="${uri}" width="${width}" height="${height}" `));
    }
    fs.writeFileSync(file, html);
  }
  console.log('Embedded 3D images.');
})();
