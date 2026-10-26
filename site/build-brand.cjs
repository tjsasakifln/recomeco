const fs = require('fs');
const path = require('path');
const sharp = require('sharp');
const root = __dirname;
const assets = path.join(root, 'assets');
fs.mkdirSync(assets, { recursive: true });
const logo = fs.readFileSync(path.join(root, 'logo-plantinha.svg'), 'utf8');
fs.copyFileSync(path.join(root, 'logo-plantinha.svg'), path.join(assets, 'logo-plantinha.svg'));
const shapes = logo.match(/  <path[\s\S]*?(?=<\/svg>)/)[0];
const favicon = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><title>RECOMEÇO</title><style>@media(prefers-color-scheme:dark){[fill="#183624"]{fill:#b9d29b}[fill="#3d5e36"]{fill:#a5c582}[fill="#6e803f"]{fill:#d9bd7c}[stroke="#183624"]{stroke:#b9d29b}[stroke="#cad2a6"]{stroke:#3d5e36}}</style><g transform="translate(8 0)" fill="none">${shapes}</g></svg>`;
fs.writeFileSync(path.join(assets,'favicon.svg'), favicon);
(async()=>{
  const svg = Buffer.from(favicon);
  await sharp(svg).resize(180,180).png().toFile(path.join(assets,'apple-touch-icon.png'));
  const sizes=[16,32,48];
  const pngs=await Promise.all(sizes.map(size=>sharp(svg).resize(size,size).png().toBuffer()));
  const header=Buffer.alloc(6+16*sizes.length);
  header.writeUInt16LE(1,2); header.writeUInt16LE(sizes.length,4);
  let offset=header.length;
  pngs.forEach((png,i)=>{
    const p=6+16*i;
    header[p]=sizes[i]; header[p+1]=sizes[i];
    header.writeUInt16LE(1,p+4); header.writeUInt16LE(32,p+6);
    header.writeUInt32LE(png.length,p+8); header.writeUInt32LE(offset,p+12);
    offset+=png.length;
  });
  fs.writeFileSync(path.join(assets,'favicon.ico'),Buffer.concat([header,...pngs]));
  console.log('Rendered transparent logo, SVG favicon, ICO16/32/48 and touch PNG180.');
})();
