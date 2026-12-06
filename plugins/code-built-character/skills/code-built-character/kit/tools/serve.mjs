// Tiny static server for the studio page: node tools/serve.mjs  (PORT=8100 by default, local only)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(fileURLToPath(new URL('..', import.meta.url)));
const port = Number(process.env.PORT) || 8100;
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.css': 'text/css', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png' };
const open = ['web', path.join('node_modules', 'three')].map((d) => path.join(root, d) + path.sep);

// The studio page posts its stills here: POST /shot?name=x writes review/studio/x.png and nothing else.
const shots = path.join(root, 'review', 'studio');
function keep(req, res) {
  const name = new URL(req.url, 'http://x').searchParams.get('name') || '';
  const origin = req.headers.origin;
  if (!/^[a-z0-9_-]{1,60}$/i.test(name) || (origin && origin !== `http://localhost:${port}` && origin !== `http://127.0.0.1:${port}`)) {
    res.writeHead(403); return res.end('refused');
  }
  const parts = [];
  let size = 0;
  req.on('data', (d) => { size += d.length; if (size > 30e6) req.destroy(); else parts.push(d); });
  req.on('end', () => {
    const body = Buffer.concat(parts);
    if (body.readUInt32BE(0) !== 0x89504e47) { res.writeHead(415); return res.end('not a png'); }
    fs.mkdirSync(shots, { recursive: true });
    fs.writeFile(path.join(shots, `${name}.png`), body, (err) => {
      res.writeHead(err ? 500 : 200, { 'Content-Type': 'text/plain' });
      res.end(err ? 'write failed' : `review/studio/${name}.png`);
    });
  });
}

http.createServer((req, res) => {
  if (req.method === 'POST' && req.url.startsWith('/shot?')) return keep(req, res);
  let url;
  try { url = decodeURIComponent(new URL(req.url, 'http://x').pathname); } catch { url = '/bad'; }
  if (url === '/') { res.writeHead(302, { Location: '/web/studio.html' }); return res.end(); }
  const file = path.join(root, url.endsWith('/') ? url + 'index.html' : url);
  if (!open.some((d) => file.startsWith(d))) { res.writeHead(404); return res.end('not found'); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream',
      'Content-Length': data.length, 'Cache-Control': 'no-store' });
    res.end(data);
  });
}).listen(port, '127.0.0.1', () => console.log(`Studio at http://localhost:${port}  (add ?id=<character> for another build)`));
