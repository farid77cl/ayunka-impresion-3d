// La página del tablero con Playwright: lo que depende de otro módulo (cámara, tiendas, Studio y timelapses) solo se muestra
// si ese módulo responde. Se salta con el motivo claro si Playwright o el navegador no se pueden cargar.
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

// Abre la página con las rutas de cada módulo respondiendo con esos códigos; devuelve lo que se ve.
async function mirar({ camara, tiendas, asistente = 200, studio = 200, timelapse = 200, spoolman = 200, datos = FIJO, caeLaRed = false }) {
  const servidor = comun.servir(MODULO);
  await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
  const navegador = await pw.chromium.launch();
  try {
    const pagina = await navegador.newPage();
    const pedidas = [];
    await pagina.route('**/api/tablero', (r) => r.fulfill({ status: asistente, contentType: 'application/json', body: asistente === 200 ? JSON.stringify(datos) : '{}' }));
    await pagina.route('**/camara/**', (r) => {
      pedidas.push(new URL(r.request().url()).pathname);
      r.fulfill({ status: camara, contentType: 'application/json', body: '{}' });
    });
    await pagina.route('**/tiendas/stock.json', (r) => r.fulfill({ status: tiendas, contentType: 'application/json', body: '{}' }));
    await pagina.route('**/studio/', (r) => r.fulfill({ status: studio, contentType: 'text/html', body: '<p>studio</p>' }));
    await pagina.route('**/timelapse/', (r) => r.fulfill({ status: timelapse, contentType: 'text/html', body: '<p>fotos</p>' }));
    await pagina.route('**/api/spoolman/info', (r) => r.fulfill({ status: spoolman, contentType: 'application/json', body: '{}' }));
    await pagina.goto(`http://127.0.0.1:${servidor.address().port}/index.html`, { waitUntil: 'load' });
    await pagina.waitForSelector('#sec-hub', { timeout: 10000 });
    await pagina.waitForTimeout(600); // deja que terminen las sondas y el repintado
    if (caeLaRed) {
      for (const ruta of ['**/camara/**', '**/tiendas/stock.json', '**/studio/', '**/timelapse/']) await pagina.route(ruta, (r) => r.abort());
      await pagina.evaluate(() => sondas());
      await pagina.evaluate(() => pintar());
    }
    return {
      camaras: await pagina.locator('.cam').count(),
      tiendas: await pagina.locator('a[href="/tiendas/"]').count(),
      impresoras: await pagina.locator('.card, .row, #sec-filamento, #sec-avisos, #sec-trabajos').count(),
      accesos: await pagina.locator('#sec-hub a').count(),
      texto: await pagina.locator('#vista-taller').innerText(),
      pedidas,
      studio: await pagina.locator('.suite-tab[data-vista="studio"]:visible').count(),
      galeria: await pagina.locator('a.suite-tab[href="/timelapse/"]:visible').count(),
      timelapses: await pagina.locator('a[href="/timelapse/"]:visible').count(),
      fluidd: await pagina.locator('#sec-hub a', { hasText: 'Fluidd' }).evaluateAll((a) => a.map((x) => x.getAttribute('href'))),
      alertaSpoolman: await pagina.locator('#sec-filamento .box.bad').count(),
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

test('sin /studio/ ni /timelapse/ no hay pestañas ni acceso a ellos', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  for (const asistente of [200, 404]) {
    const v = await mirar({ camara: 200, tiendas: 200, studio: 404, timelapse: 404, asistente });
    assert.deepStrictEqual([v.studio, v.galeria, v.timelapses], [0, 0, 0], `asistente ${asistente}`);
  }
});

test('con /studio/ y /timelapse/ respondiendo se muestran', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 200 });
  assert.deepStrictEqual([v.studio, v.galeria], [1, 1]);
  assert.ok(v.timelapses >= 2, `enlaces: ${v.timelapses}`);
});

test('el acceso Fluidd usa la dirección de la primera impresora y sin impresoras no aparece', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const fluidd = 'http://impresora.invalid:4408/';
  const datos = { ...FIJO, impresoras: [{ ...FIJO.impresoras[0], fluidd }] };
  assert.deepStrictEqual((await mirar({ camara: 200, tiendas: 200, datos })).fluidd, [fluidd]);
  assert.deepStrictEqual((await mirar({ camara: 200, tiendas: 200, datos: { ...FIJO, impresoras: [] } })).fluidd, []);
  assert.deepStrictEqual((await mirar({ camara: 200, tiendas: 200, asistente: 404 })).fluidd, []);
});

test('Spoolman de fábrica (sin ruta /api/spoolman/) y caído sale en rojo, y dice que es opcional', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 200, spoolman: 404, datos: { ...FIJO, bobinas_ok: false } });
  assert.strictEqual(v.alertaSpoolman, 1);
  assert.match(v.texto, /Spoolman no responde/);
  assert.match(v.texto, /Spoolman es opcional: si no lo usas, puedes ignorar este aviso/);
});

test('si la red falla después de un 200, lo que ya se mostraba sigue visible', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 200, tiendas: 200, caeLaRed: true });
  assert.deepStrictEqual([v.studio, v.galeria, v.camaras], [1, 1, 1]);
  assert.ok(v.tiendas >= 1);
});

test('un error que no es 404 no esconde el módulo', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const v = await mirar({ camara: 502, tiendas: 502, studio: 502, timelapse: 502 });
  assert.deepStrictEqual([v.studio, v.galeria, v.camaras], [1, 1, 1]);
  assert.ok(v.tiendas >= 1);
});
