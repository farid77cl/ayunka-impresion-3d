// La página del tablero con Playwright: lo que depende de otro módulo (cámara y tiendas) solo se muestra si ese módulo
// responde. Se salta con el motivo claro si Playwright o el navegador no se pueden cargar.
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');

const MODULO = path.join(__dirname, '..');
const FIJO = { impresoras: [
  { nombre: 'Impresora 1', estado: 'idle', camara: '/camara/frame.jpeg?src=k2', fluidd: 'http://mi-pi.local:4408/', progreso: 0 },
], veredicto: { tipo: 'vacio' }, bobinas_ok: true, timelapses: [], trabajos: [], avisos: [] };

let comun, pw, saltar = null;
async function cargar() {
  comun = await import(path.join(MODULO, '..', '..', 'herramientas', 'navegador_comun.mjs'));
  try { pw = comun.cargarPlaywright(); } catch (e) { saltar = `no se pudo cargar Playwright: ${e.message}`; }
}

// Abre la página con /camara/streams y /tiendas/stock.json respondiendo con esos códigos; devuelve lo que se ve.
async function mirar({ camara, tiendas, asistente = 200 }) {
  const servidor = comun.servir(MODULO);
  await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
  const navegador = await pw.chromium.launch();
  try {
    const pagina = await navegador.newPage();
    const pedidas = [];
    await pagina.route('**/api/tablero', (r) => r.fulfill({ status: asistente, contentType: 'application/json', body: asistente === 200 ? JSON.stringify(FIJO) : '{}' }));
    await pagina.route('**/camara/**', (r) => {
      pedidas.push(new URL(r.request().url()).pathname);
      r.fulfill({ status: camara, contentType: 'application/json', body: '{}' });
    });
    await pagina.route('**/tiendas/stock.json', (r) => r.fulfill({ status: tiendas, contentType: 'application/json', body: '{}' }));
    await pagina.route('**/studio/', (r) => r.fulfill({ status: 200, contentType: 'text/html', body: '<p>studio</p>' }));
    await pagina.goto(`http://127.0.0.1:${servidor.address().port}/index.html`, { waitUntil: 'load' });
    await pagina.waitForSelector('#sec-hub', { timeout: 10000 });
    await pagina.waitForTimeout(600); // deja que terminen las sondas y el repintado
    return {
      camaras: await pagina.locator('.cam').count(),
      tiendas: await pagina.locator('a[href="/tiendas/"]').count(),
      impresoras: await pagina.locator('.card, .row, #sec-filamento, #sec-avisos, #sec-trabajos').count(),
      accesos: await pagina.locator('#sec-hub a').count(),
      texto: await pagina.locator('#vista-taller').innerText(),
      pedidas,
    };
  } finally {
    await navegador.close();
    servidor.close();
  }
}

test('con /camara/ en 404 la cámara no se muestra ni se pide ninguna foto', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 404, tiendas: 200 });
  assert.strictEqual(v.camaras, 0);
  assert.ok(!v.pedidas.some((p) => p.includes('frame.jpeg')), `se pidió una foto: ${v.pedidas}`);
});

test('con /camara/ en 200 la cámara se muestra', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 200 });
  assert.strictEqual(v.camaras, 1);
});

test('con /tiendas/stock.json en 404 no hay acceso a las tiendas', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 404 });
  assert.strictEqual(v.tiendas, 0);
});

test('con /tiendas/stock.json en 200 el acceso a las tiendas se muestra', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 200 });
  assert.ok(v.tiendas >= 1);
});

test('con /api/tablero en 404 (sin asistente) se oculta lo de las impresoras, se dice qué módulo instalar y quedan los accesos', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 200, asistente: 404 });
  assert.strictEqual(v.impresoras, 0);
  assert.strictEqual(v.camaras, 0);
  assert.match(v.texto, /módulo asistente/);
  assert.ok(!/No pude leer el tablero/.test(v.texto));
  assert.ok(v.accesos >= 3, `accesos: ${v.accesos}`);
  assert.ok(v.tiendas >= 1, 'las tiendas siguen si responden');
  assert.strictEqual((await mirar({ camara: 200, tiendas: 404, asistente: 404 })).tiendas, 0);
});
