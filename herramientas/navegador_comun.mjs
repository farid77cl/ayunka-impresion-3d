// Piezas comunes de las herramientas de navegador: servidor estático de modulos/ y carga de Playwright.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { execSync } from 'node:child_process';

const require = createRequire(import.meta.url);

const TIPOS = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml',
  '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.woff2': 'font/woff2', '.woff': 'font/woff',
};

export function servir(base) {
  return http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const ruta = path.normalize(path.join(base, rel));
    if (!ruta.startsWith(base)) { res.writeHead(403).end(); return; }
    fs.stat(ruta, (e, st) => {
      const f = !e && st.isDirectory() ? path.join(ruta, 'index.html') : ruta;
      fs.readFile(f, (e2, datos) => {
        if (e2) { res.writeHead(404).end(); return; }
        res.writeHead(200, { 'Content-Type': TIPOS[path.extname(f)] || 'application/octet-stream' }).end(datos);
      });
    });
  });
}

export function cargarPlaywright() {
  try { return require('playwright'); } catch { /* instalado globalmente */ }
  const global = execSync('npm root -g').toString().trim();
  return createRequire(path.join(global, 'x.js'))('playwright');
}
