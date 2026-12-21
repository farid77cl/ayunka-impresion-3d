#!/usr/bin/env node
// Captura de pantalla de un módulo de navegador, para su README.
//
// Uso: node herramientas/capturas.mjs <modulo> [--raiz DIR]
//   <modulo>  carpeta bajo modulos/ (o bajo --raiz) con su index.html
//   --raiz    carpeta que hace de modulos/ (para probar con páginas de ejemplo)
//
// Abre <modulo>/index.html a 1280x800 con escala 2 (el PNG sale de 2560x1600), con el reloj fijo en
// 2026-12-01T12:00:00 (UTC) y espera que #contenido tenga contenido. Si existe <modulo>/docs/datos-captura.js,
// lo corre antes de cargar la página (siembra el localStorage de ejemplo).
// Escribe <modulo>/docs/captura.png e imprime CAPTURA_OK <modulo> (exit 0) o CAPTURA_FALLA <modulo>: <causa> (exit 1).
// Si la página (o su docs/datos-captura.js) define window.CAPTURA_LISTA (una función que devuelve true cuando la
// pantalla ya muestra lo que se quiere fotografiar, p. ej. un canvas ya dibujado), espera hasta que devuelva true
// (15 s, o window.CAPTURA_TIEMPO_MS) antes de sacar la foto. Sin ella no espera nada más.
// Se niega si existe <modulo>/config.js: una captura nunca se toma con la configuración real.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { servir, cargarPlaywright } from './navegador_comun.mjs';

const aqui = path.dirname(fileURLToPath(import.meta.url));
const FECHA_FIJA = '2026-12-01T12:00:00Z';

const args = process.argv.slice(2);
let raiz = path.join(aqui, '..', 'modulos');
const pos = [];
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--raiz') raiz = path.resolve(args[++i]);
  else pos.push(args[i]);
}
const [modulo] = pos;
if (!modulo) {
  console.error('uso: capturas.mjs <modulo> [--raiz DIR]');
  process.exit(2);
}

function falla(msg) {
  console.log(`CAPTURA_FALLA ${modulo}: ${msg}`);
  process.exit(1);
}

const carpeta = path.join(raiz, modulo);
if (!fs.existsSync(path.join(carpeta, 'index.html'))) falla(`no existe ${path.join(carpeta, 'index.html')}`);
if (fs.existsSync(path.join(carpeta, 'config.js'))) {
  falla(`existe ${path.join(carpeta, 'config.js')}: la captura se toma sin configuración real; muévelo y vuelve a correr`);
}
const datos = path.join(carpeta, 'docs', 'datos-captura.js');

const { chromium } = cargarPlaywright();
const servidor = servir(raiz);
await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
const puerto = servidor.address().port;
const navegador = await chromium.launch();
let error = null;
try {
  const contexto = await navegador.newContext({
    viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2, timezoneId: 'UTC', locale: 'es-CL',
  });
  const pagina = await contexto.newPage();
  await pagina.clock.install({ time: new Date(FECHA_FIJA) });
  if (fs.existsSync(datos)) await pagina.addInitScript({ content: fs.readFileSync(datos, 'utf8') });
  await pagina.goto(`http://127.0.0.1:${puerto}/${modulo}/index.html`, { waitUntil: 'load' });
  try {
    await pagina.waitForFunction(() => (document.querySelector('#contenido')?.innerText || '').trim() !== '',
      null, { timeout: 10000 });
  } catch {
    error = '#contenido sigue vacío tras 10 s';
  }
  if (!error && await pagina.evaluate(() => typeof window.CAPTURA_LISTA === 'function')) {
    const ms = await pagina.evaluate(() => window.CAPTURA_TIEMPO_MS || 15000);
    try {
      await pagina.waitForFunction(() => window.CAPTURA_LISTA(), null, { timeout: ms });
    } catch {
      error = `CAPTURA_LISTA no devolvió true en ${ms} ms`;
    }
  }
  if (!error) {
    await pagina.evaluate(() => document.fonts.ready);
    fs.mkdirSync(path.join(carpeta, 'docs'), { recursive: true });
    await pagina.screenshot({ path: path.join(carpeta, 'docs', 'captura.png') });
  }
} finally {
  await navegador.close();
  servidor.close();
}
if (error) falla(error);
console.log(`CAPTURA_OK ${modulo}`);
