// La página «Otro rollo» con Playwright: lista, filtro, elegir y registrar uno nuevo. Se salta con el motivo claro si
// Playwright o el navegador no se pueden cargar.
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');

const MODULO = path.join(__dirname, '..');
const ROLLOS = { ok: true, actual: { id: 10, nombre: 'Rojo' }, rollos: [
  { id: 12, nombre: 'Blanco', marca: 'Marca X', material: 'PLA', color: '#FFFFFF', restante: 500 },
  { id: 13, nombre: 'Gris', marca: 'Marca X', material: 'PLA', color: '#C0C0C0', restante: null },
] };
const CATALOGO = { ok: true, mios: [], aviso: null,
  externos: [{ id: 'marcay_gris', nombre: 'Gris Metal', marca: 'Marca Y', material: 'PLA', color: '9A9A9A', peso: 1000 }] };

let comun, pw, saltar = null;
async function cargar() {
  comun = await import(path.join(MODULO, '..', '..', 'herramientas', 'navegador_comun.mjs'));
  try { pw = comun.cargarPlaywright(); } catch (e) { saltar = `no se pudo cargar Playwright: ${e.message}`; }
}

async function conPagina(hacer, { rollos = ROLLOS, respuesta = null } = {}) {
  const servidor = comun.servir(MODULO);
  await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
  const navegador = await pw.chromium.launch();
  try {
    const pagina = await navegador.newPage({ viewport: { width: 390, height: 800 } });
    const enviados = [], errores = [];
    const json = (r, d) => r.fulfill({ contentType: 'application/json', body: JSON.stringify(d) });
    pagina.on('pageerror', (e) => errores.push(e.message));
    pagina.on('dialog', (d) => { errores.push('diálogo: ' + d.message()); d.dismiss(); });
    await pagina.route('**/api/rollos?*', (r) => json(r, rollos));
    await pagina.route('**/api/catalogo?*', (r) => json(r, CATALOGO));
    await pagina.route(/\/api\/rollo(\?|\/nuevo)/, async (r) => {
      enviados.push([new URL(r.request().url()).pathname + new URL(r.request().url()).search, r.request().postData()]);
      await respuesta;
      await json(r, { ok: true, mensaje: 'quedó en 1A' });
    });
    await pagina.goto(`http://127.0.0.1:${servidor.address().port}/rollo.html?impresora=K2&slot=1A&color=%23FFFFFF`);
    await pagina.waitForSelector('#lista button');
    await hacer(pagina, enviados);
    assert.deepStrictEqual(errores, []);
  } finally {
    await navegador.close();
    servidor.close();
  }
}

test('filtrar y tocar elige el rollo y muestra el mensaje', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await conPagina(async (pagina, enviados) => {
    await pagina.fill('#filtro', 'gris');
    assert.strictEqual(await pagina.locator('#lista button').count(), 1);
    await pagina.click('#lista button');
    await pagina.locator('#final', { hasText: 'quedó en 1A' }).waitFor();
    assert.deepStrictEqual(enviados, [['/api/rollo?impresora=K2&slot=1A&bobina=13', null]]);
  });
});

test('«Es nuevo»: buscar y tocar lo registra en la ranura', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await conPagina(async (pagina, enviados) => {
    await pagina.fill('#buscar', 'gris');
    await pagina.click('#nuevos button');
    await pagina.locator('#final', { hasText: 'quedó en 1A' }).waitFor();
    assert.deepStrictEqual(enviados.map(([ruta, cuerpo]) => [ruta, JSON.parse(cuerpo)]),
      [['/api/rollo/nuevo', { impresora: 'K2', slot: '1A', externo_id: 'marcay_gris' }]]);
  });
});

test('arriba se ve el color y lo que Spoolman tiene, sin códigos', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await conPagina(async (pagina) => {
    const arriba = await pagina.locator('header').innerText();
    assert.match(arriba, /el color que elegiste en la pantalla/);
    assert.match(arriba, /Spoolman tiene aquí: Rojo/);
    assert.doesNotMatch(arriba, /#|FFFFFF/);
    assert.strictEqual(await pagina.locator('header .color').evaluate((c) => c.style.background), 'rgb(255, 255, 255)');
    assert.match(await pagina.locator('#lista').innerText(), /sin peso/);
    assert.doesNotMatch(await pagina.locator('#lista').innerText(), /\? g/);
  });
  await conPagina(async (pagina) => {
    assert.match(await pagina.locator('header').innerText(), /Spoolman no tiene nada en esta ranura/);
  }, { rollos: { ...ROLLOS, actual: null } });
});

test('mientras llega la respuesta la lista queda desactivada, también si se vuelve a pintar', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  let soltar;
  const respuesta = new Promise((ok) => { soltar = ok; });
  await conPagina(async (pagina, enviados) => {
    await pagina.locator('#lista button').first().click();
    await pagina.fill('#filtro', 'gris');
    await pagina.fill('#buscar', 'gris');
    await pagina.waitForSelector('#nuevos button');
    assert.strictEqual(await pagina.locator('button.rollo:enabled').count(), 0);
    soltar();
    await pagina.locator('#final', { hasText: 'quedó en 1A' }).waitFor();
    assert.strictEqual(enviados.length, 1);
  }, { respuesta });
});
