#!/usr/bin/env node
// Prueba de humo de un módulo de navegador, con Playwright y Chromium.
//
// Uso: node herramientas/probar_navegador.mjs <modulo> <vista|-> [--raiz DIR]
//   <modulo>  carpeta bajo modulos/ (o bajo --raiz) con su index.html
//   <vista>   vista a abrir (se agrega como #vista); "-" abre la portada del módulo
//   --raiz    carpeta que hace de modulos/ (para probar con páginas de ejemplo)
//
// Dos pruebas:
//   1. por http, sin config.js: sin errores de consola y con #contenido no vacío;
//   2. por file://: debe mostrar el aviso con "python3 -m http.server".
// Imprime NAVEGADOR_OK <modulo> (exit 0) o NAVEGADOR_FALLA <modulo>: <causa> (exit 1).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { servir, cargarPlaywright } from './navegador_comun.mjs';

const aqui = path.dirname(fileURLToPath(import.meta.url));

const args = process.argv.slice(2);
let raiz = path.join(aqui, '..', 'modulos');
const pos = [];
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--raiz') raiz = path.resolve(args[++i]);
  else pos.push(args[i]);
}
const [modulo, vista = '-'] = pos;
if (!modulo) {
  console.error('uso: probar_navegador.mjs <modulo> <vista|-> [--raiz DIR]');
  process.exit(2);
}

function falla(msg) {
  console.log(`NAVEGADOR_FALLA ${modulo}: ${msg}`);
  process.exit(1);
}

const index = path.join(raiz, modulo, 'index.html');
if (!fs.existsSync(index)) falla(`no existe ${index}`);
const hash = vista === '-' ? '' : `#${vista}`;

const { chromium } = cargarPlaywright();
const servidor = servir(raiz);
await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
const puerto = servidor.address().port;
const navegador = await chromium.launch();
let error = null;
try {
  // 1. por http, sin config.js
  const pagina = await navegador.newPage();
  const problemas = [];
  pagina.on('console', (m) => {
    if (m.type() !== 'error') return;
    // un config.js ausente es normal: el módulo debe arrancar sin él
    if (m.location().url.endsWith('/config.js')) return;
    problemas.push(`error de consola: ${m.text()}`);
  });
  pagina.on('pageerror', (e) => problemas.push(`error de consola (excepción): ${e.message}`));
  pagina.on('response', (r) => {
    if (r.status() >= 400 && !r.url().endsWith('/config.js') && !r.url().endsWith('/favicon.ico')) {
      problemas.push(`error de consola (recurso ${r.status()}): ${r.url()}`);
    }
  });
  await pagina.goto(`http://127.0.0.1:${puerto}/${modulo}/index.html${hash}`, { waitUntil: 'load' });
  await pagina.waitForTimeout(500);
  const texto = await pagina.evaluate(() => (document.querySelector('#contenido')?.innerText || '').trim());
  if (problemas.length) error = problemas.join('; ');
  else if (!texto) error = '#contenido está vacío por http';
  await pagina.close();

  // 2. por file://
  if (!error) {
    const p2 = await navegador.newPage();
    await p2.goto(pathToFileURL(index).href + hash, { waitUntil: 'load' });
    await p2.waitForTimeout(500);
    const cuerpo = await p2.evaluate(() => document.body.innerText);
    if (!cuerpo.includes('python3 -m http.server')) error = 'por file:// falta el aviso con "python3 -m http.server"';
    await p2.close();
  }
} finally {
  await navegador.close();
  servidor.close();
}
if (error) falla(error);
console.log(`NAVEGADOR_OK ${modulo}`);
