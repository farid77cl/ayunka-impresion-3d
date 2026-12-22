// La página /tiendas/ con Playwright: los botones «Vigilar» dependen de que responda el servicio /tiendas/api/vigilar.
// Se salta con el motivo claro si Playwright o el navegador no se pueden cargar (en CI sí corre).
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const MODULO = path.join(__dirname, '..');
const fila = (extra) => ({ tienda: 'Tienda Uno', url: 'https://tienda.invalid/p', stock: true, desactualizado: false, precio_clp: 10000, precio_kg: 10000, acabado: '', ...extra });
const STOCK = {
  leido_en: new Date().toISOString(), errores: {},
  filas: [
    fila({ producto: 'eSUN PLA+ Negro 1kg', marca: 'eSUN', tipo: 'PLA+', color: 'Negro' }),
    fila({ producto: 'Creality PETG Rojo 1kg', marca: 'Creality', tipo: 'PETG', color: 'Rojo' }),
    fila({ producto: 'PLA Azul 1kg', marca: '', tipo: 'PLA', color: 'Azul' }),
  ],
};
const REGLA = { nombre: 'eSUN PLA+ Negro', marca: ['eSUN'], tipo: ['PLA+'], color_vigilable: 'negro', origen: 'pagina' };

let comun, pw, saltar = null;
async function cargar() {
  comun = await import(pathToFileURL(path.join(MODULO, '..', '..', 'herramientas', 'navegador_comun.mjs')).href);
  try { pw = comun.cargarPlaywright(); } catch (e) { saltar = `no se pudo cargar Playwright: ${e.message}`; }
}

// Abre /tiendas/ con stock.json y la API respondiendo lo que se pide; `despues` puede hacer clic y mirar.
async function abrir({ stock = 200, api = { status: 200, cuerpo: { vigilar: [] } }, post = null }, despues) {
  const servidor = comun.servir(MODULO);
  await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
  const navegador = await pw.chromium.launch();
  try {
    const pagina = await navegador.newPage();
    const posts = [];
    await pagina.route('**/tiendas/stock.json', (r) => r.fulfill({ status: stock, contentType: 'application/json', body: stock === 200 ? JSON.stringify(STOCK) : '{}' }));
    await pagina.route('**/tiendas/vigilar.json', (r) => r.fulfill({ status: 404, body: '' }));
    await pagina.route('**/tiendas/api/vigilar', (r) => {
      if (r.request().method() === 'POST') {
        posts.push(r.request().postDataJSON());
        const p = post || { status: 200, cuerpo: { vigilar: [REGLA] } };
        return r.fulfill({ status: p.status, contentType: 'application/json', body: JSON.stringify(p.cuerpo) });
      }
      return r.fulfill({ status: api.status, contentType: 'application/json', body: JSON.stringify(api.cuerpo || {}) });
    });
    await pagina.goto(`http://127.0.0.1:${servidor.address().port}/tiendas/index.html`, { waitUntil: 'load' });
    await pagina.waitForTimeout(600);
    return await despues(pagina, posts);
  } finally {
    await navegador.close();
    servidor.close();
  }
}

test('con la API respondiendo hay un botón Vigilar por fila vigilable y una frase en la que no', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await abrir({}, async (p) => {
    assert.strictEqual(await p.locator('button.vigilar', { hasText: '🔔 Vigilar' }).count(), 2);
    assert.strictEqual(await p.locator('.sinvig', { hasText: 'no se puede vigilar' }).count(), 1);
    assert.match(await p.locator('.sinvig').innerText(), /no dice la marca o el color/);
    assert.strictEqual(await p.locator('#sin-api').innerText(), '');
  });
});

test('un clic manda agregar, y con la regla de vuelta el botón pasa a Dejar de vigilar y sale «Lo que vigilas»', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await abrir({}, async (p, posts) => {
    assert.strictEqual(await p.locator('#sec-vig').isHidden(), true);
    await p.locator('button.vigilar[data-marca="eSUN"]').click();
    await p.locator('button.vigilar.activo').first().waitFor();
    assert.deepStrictEqual(posts, [{ accion: 'agregar', marca: 'eSUN', tipo: 'PLA+', color: 'Negro' }]);
    assert.strictEqual(await p.locator('#lista button.vigilar.activo', { hasText: '🔕 Dejar de vigilar' }).count(), 1);
    assert.strictEqual(await p.locator('#sec-vig').isVisible(), true);
    assert.strictEqual(await p.locator('#vig button.vigilar.activo', { hasText: '🔕 Dejar de vigilar' }).count(), 1);
  });
});

test('Dejar de vigilar manda quitar con el nombre de la regla', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await abrir({ api: { status: 200, cuerpo: { vigilar: [REGLA] } }, post: { status: 200, cuerpo: { vigilar: [] } } }, async (p, posts) => {
    await p.locator('#lista button.vigilar.activo').click();
    await p.locator('#lista button.vigilar.activo').waitFor({ state: 'detached' });
    assert.deepStrictEqual(posts, [{ accion: 'quitar', nombre: 'eSUN PLA+ Negro' }]);
    assert.strictEqual(await p.locator('#sec-vig').isHidden(), true);
  });
});

test('una regla escrita a mano se ve en «Lo que vigilas», no cambia los botones de la lista y se puede quitar desde su tarjeta', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const mano = { nombre: 'Negro a mano', color: ['negro'] };
  await abrir({ api: { status: 200, cuerpo: { vigilar: [mano] } }, post: { status: 200, cuerpo: { vigilar: [] } } }, async (p, posts) => {
    assert.strictEqual(await p.locator('#sec-vig').isVisible(), true);
    assert.strictEqual(await p.locator('#lista button.vigilar.activo').count(), 0);
    assert.strictEqual(await p.locator('#lista button.vigilar', { hasText: '🔔 Vigilar' }).count(), 2);
    await p.locator('#vig button.vigilar.activo', { hasText: '🔕 Dejar de vigilar' }).click();
    await p.locator('#sec-vig').waitFor({ state: 'hidden' });
    assert.deepStrictEqual(posts, [{ accion: 'quitar', nombre: 'Negro a mano' }]);
  });
});

test('una regla mal escrita en la lista no rompe la página: los botones siguen y las demás reglas se ven', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const malas = ['no soy una regla', null, 3, { nombre: 'color sin corchetes', color: 'negro', tipo: 'PLA+' }];
  await abrir({ api: { status: 200, cuerpo: { vigilar: [...malas, REGLA] } } }, async (p) => {
    assert.strictEqual(await p.locator('#lista button.vigilar').count(), 2);
    assert.strictEqual(await p.locator('#lista button.vigilar.activo').count(), 1, 'la regla buena sigue marcando su fila');
    assert.strictEqual(await p.locator('#vig .vig').count(), 2, 'se ven las dos reglas que son objetos');
    assert.match(await p.locator('#vig').innerText(), /color sin corchetes[\s\S]*eSUN PLA\+ Negro/);
  });
});

test('si el servicio dice que el archivo tiene una regla mal escrita, el mensaje se ve arriba', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  const error = 'En /etc/ayunka/stock-tiendas/vigilar.json la regla número 1 de "vigilar" no está entre llaves { }.';
  await abrir({ api: { status: 500, cuerpo: { error } } }, async (p) => {
    assert.match(await p.locator('#sin-api').innerText(), /vigilar\.json la regla número 1/);
    assert.strictEqual(await p.locator('button.vigilar').count(), 0);
  });
});

test('con la API en 404 no hay botones y se dice una vez que hay que instalar stock-tiendas', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await abrir({ api: { status: 404, cuerpo: {} } }, async (p) => {
    assert.strictEqual(await p.locator('button.vigilar').count(), 0);
    assert.strictEqual(await p.locator('.sinvig').count(), 0);
    const texto = await p.locator('body').innerText();
    assert.strictEqual(texto.split('Para vigilar desde aquí, instala stock-tiendas en esta Pi').length - 1, 1);
    assert.strictEqual(await p.locator('.prod').count(), 3, 'la lista de siempre sigue');
  });
});

test('si la API responde un error al clic, el mensaje se ve en la página y el botón vuelve a quedar activo', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await abrir({ post: { status: 400, cuerpo: { error: 'x' } } }, async (p) => {
    await p.locator('button.vigilar[data-marca="eSUN"]').click();
    await p.locator('.errvig', { hasText: 'x' }).waitFor();
    assert.strictEqual(await p.locator('button.vigilar:disabled').count(), 0);
    assert.strictEqual(await p.locator('button.vigilar', { hasText: '🔔 Vigilar' }).count(), 2);
  });
});

test('sin stock.json y con la API arriba, sale el mensaje de siempre', async (t) => {
  await cargar();
  if (saltar) return t.skip(saltar);
  await abrir({ stock: 404 }, async (p) => {
    assert.match(await p.locator('#meta').innerText(), /Todavía no hay datos/);
    assert.strictEqual(await p.locator('button.vigilar').count(), 0);
  });
});
