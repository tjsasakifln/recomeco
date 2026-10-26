from pathlib import Path
import argparse
import base64
import hashlib
import re
from zipfile import ZipFile

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description='Generate the RECOMEÇO HTTPS config and CSP hashes.')
parser.add_argument('--html', type=Path, help='HTML file to hash; defaults to the production output.')
parser.add_argument('--output', type=Path, default=root / 'alphamercurymentory-https.conf', help='Generated Nginx configuration path.')
args = parser.parse_args()

legacy_html = root.parent / 'recomeco-publicacao/production/index.html'
if args.html:
    html = args.html.read_text(encoding='utf-8')
elif legacy_html.is_file():
    html = legacy_html.read_text(encoding='utf-8')
else:
    archive = root.parent.parent / 'outputs/RECOMECO_netcup_completo.zip'
    with ZipFile(archive) as package:
        html = package.read('public/index.html').decode('utf-8')
scripts = re.findall(r'<script\b[^>]*>(.*?)</script>', html, re.I | re.S)
assert len(scripts) == 3
hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" for s in scripts]
csp = "default-src 'self'; script-src " + ' '.join(hashes) + "; script-src-attr 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
template = (root / 'alphamercurymentory-https.template').read_text(encoding='utf-8')
template = template.replace('    # CSP_HEADER', '    add_header Content-Security-Policy "' + csp + '" always;')
template = template.replace('    access_log /var/log/nginx/recomeco-access.log combined;', '    access_log off;')
template = template.replace('    server_name alphamercurymentory.com.br www.alphamercurymentory.com.br;', '    server_name alphamercurymentory.com.br www.alphamercurymentory.com.br;\n    access_log off;')
template = template.replace('    server_name alphamercurymentory.com.br;', '    server_name alphamercurymentory.com.br;\n    access_log off;')
(args.output).write_text(template, encoding='utf-8', newline='\n')
print('Generated HTTPS config; 3 script hashes, access logging disabled.')
