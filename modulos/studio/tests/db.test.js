'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const MODULOS = path.join(__dirname, '..', '..');
const STUDIO = path.join(__dirname, '..');
const SEMILLA = JSON.parse(fs.readFileSync(path.join(STUDIO, 'datos', 'semilla.json'), 'utf8'));

/** Un documento mínimo para db.js (guardar() avisa por eventos y la copia previa usa createElement). */
function documento(extra = {}) {
  return Object.assign({
    querySelector: () => null, querySelectorAll: () => [], addEventListener() {},
    dispatchEvent() { return true; }, createElement: () => ({ click() {} }), body: {},
  }, extra);
}
/** fetch que sirve la semilla y cuenta cuántas veces lo llamaron. */
function fetchSemilla() {
  const f = async () => { f.llamadas++; return { ok: true, json: async () => JSON.parse(JSON.stringify(SEMILLA)) }; };
  f.llamadas = 0;
  return f;
}
function cargarDb(almacenamiento, fetchFn) {
  return cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js'], {
    almacenamiento: almacenamiento || new Map(),
    globales: { document: documento(), CustomEvent: class { constructor(t, o) { this.type = t; this.detail = o && o.detail; } }, fetch: fetchFn || fetchSemilla() },
  });
}

test('la semilla de ejemplo pasa la validacion', () => {
  const r = cargarDb().Datos.validarSemilla(SEMILLA);
  assert.equal(r.ok, true, JSON.stringify(r));
});

test('la semilla trae lo prometido: 3 clientes, 5 productos y lo demas vacio', () => {
  assert.equal(SEMILLA.clientes.length, 3);
  assert.equal(SEMILLA.productos.length, 5);
  for (const c of ['filamentos', 'pedidos', 'cotizaciones', 'movimientos']) assert.deepEqual(SEMILLA[c], [], c);
  assert.ok(SEMILLA.clientes.every(c => /^\+56 9 0000 000[0-2]$/.test(c.contacto)), 'solo los telefonos de ejemplo');
});

test('una semilla con un id repetido se rechaza (habria cazado el bug de 3d_001..005)', () => {
  const s = JSON.parse(JSON.stringify(SEMILLA));
  s.productos.push(Object.assign({}, s.productos[0], { nombre: 'Otro' }));
  const r = cargarDb().Datos.validarSemilla(s);
  assert.equal(r.ok, false);
  assert.match(r.errores.join(' '), /repetido/);
  assert.match(r.errores.join(' '), new RegExp(s.productos[0].id));
});

test('rechaza nombre que no es texto y colecciones que no son arreglos', () => {
  const s = JSON.parse(JSON.stringify(SEMILLA));
  s.productos[1].nombre = 5;
  s.clientes = {};
  const r = cargarDb().Datos.validarSemilla(s);
  assert.equal(r.ok, false);
  assert.ok(r.errores.length >= 2);
});

test('copia previa a sincronizar: queda DENTRO de la app, una sola, sin descargar nada', () => {
  const mem = new Map();
  let clics = 0;
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js'], {
    almacenamiento: mem,
    globales: { document: documento({ createElement: () => ({ click() { clics++; } }) }), CustomEvent: class {} },
  });
  const D = c.Datos;
  assert.equal(D.leerCopiaPrevia(), null);
  // lo que hace nube.js: escribir UNA clave con la copia armada
  c.localStorage.setItem(D.CLAVE_COPIA, JSON.stringify(D.armarCopiaPrevia({ productos: [{ id: 'a' }] })));
  c.localStorage.setItem(D.CLAVE_COPIA, JSON.stringify(D.armarCopiaPrevia({ productos: [{ id: 'a' }, { id: 'b' }] })));
  const cp = D.leerCopiaPrevia();
  assert.equal(cp.db.productos.length, 2, 'la segunda reemplaza a la primera');
  assert.ok(cp.fecha);
  assert.equal([...mem.keys()].filter(k => k === 'ayunka-db-antes-de-sincronizar').length, 1);
  assert.equal(clics, 0, 'guardar la copia no descarga ningun archivo');
  assert.equal(D.CLAVE_COPIA, 'ayunka-db-antes-de-sincronizar');
});

test('las claves de localStorage no cambian: un taller con datos sigue viendolos', () => {
  const D = cargarDb().Datos;
  assert.equal(D.CLAVE, 'ayunka-db');
  assert.equal(D.CLAVE_COPIA, 'ayunka-db-antes-de-sincronizar');
});

test('app.js no manda postMessage con destino "*"', () => {
  const src = fs.readFileSync(path.join(STUDIO, 'js', 'app.js'), 'utf8');
  assert.equal(/postMessage\([^)]*['"]\*['"]/.test(src), false);
  assert.ok(/postMessage\('ir-a-taller',\s*window\.location\.origin\)/.test(src));
});

test('studio_conserva_datos', async () => {
  const mem = new Map();
  // lo que dejo la version anterior: un cliente propio, sin productos, guardado por una persona (_semilla false)
  mem.set('ayunka-db', JSON.stringify({
    _v: 1, _actualizado: 1700000000000, _semilla: false, params: { kwh: 250 },
    clientes: [{ id: 'cli_propio', nombre: 'Taller Propio', activo: true }],
  }));
  const f = fetchSemilla();
  const c = cargarDb(mem, f);
  const r = await c.Datos.iniciar();
  assert.equal(r.error, null);
  assert.equal(c.DB.clientes.length, 1, 'el cliente propio sigue y no se suman los de ejemplo');
  assert.equal(c.DB.clientes[0].id, 'cli_propio');
  assert.equal(c.DB.productos.length, 0, 'los productos de ejemplo no se cargan encima');
  assert.equal(c.DB._semilla, false);
  assert.equal(c.DB.params.kwh, 250);
  assert.equal(f.llamadas, 0, 'el fetch de la semilla no se llama');
  const guardado = JSON.parse(mem.get('ayunka-db'));
  assert.equal(guardado.clientes.length, 1);
  assert.equal(guardado.productos.length, 0);
});

test('studio_conserva_datos: una base guardada sin la marca _semilla pero con fichas tambien se respeta', async () => {
  const mem = new Map();
  mem.set('ayunka-db', JSON.stringify({ _v: 1, productos: [], clientes: [{ id: 'c1', nombre: 'Uno' }] }));
  const f = fetchSemilla();
  const c = cargarDb(mem, f);
  await c.Datos.iniciar();
  assert.equal(c.DB.clientes.length, 1);
  assert.equal(f.llamadas, 0);
});

test('primer arranque carga la semilla una vez; al recargar la pagina no se vuelve a cargar', async () => {
  const mem = new Map();
  const f1 = fetchSemilla();
  const a = cargarDb(mem, f1);
  const r1 = await a.Datos.iniciar();
  assert.equal(r1.semilla, true);
  assert.equal(f1.llamadas, 1);
  assert.equal(a.DB.clientes.length, 3);
  assert.equal(a.DB.productos.length, 5);
  assert.equal(a.DB._semilla, false, 'queda guardada como datos de la persona');
  // "recargar la pagina": otro contexto, mismo localStorage
  const f2 = fetchSemilla();
  const b = cargarDb(mem, f2);
  const r2 = await b.Datos.iniciar();
  assert.equal(r2.semilla, false);
  assert.equal(f2.llamadas, 0);
  assert.equal(b.DB.productos.length, 5);
});

test('si la semilla no se puede leer, arranca vacio y avisa del error sin lanzar', async () => {
  const mem = new Map();
  const c = cargarDb(mem, async () => ({ ok: false }));
  const r = await c.Datos.iniciar();
  assert.match(r.error.message, /semilla/);
  assert.equal(c.DB.clientes.length, 0);
});

test('sin config.js la nube queda apagada', async () => {
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js', 'studio/js/nube.js'], {
    globales: { document: documento(), CustomEvent: class { constructor(t, o) { this.detail = o && o.detail; } } },
  });
  assert.equal(c.window.AYUNKA_CFG, undefined);
  assert.equal(c.Nube.activa(), false);
  assert.equal(c.Nube.configurado(), false);
  await c.Nube.conectar(() => Promise.resolve(null));   // sin excepción
  assert.equal(c.Nube.estado(), 'desactivada');
});

test('con config.js pero sin sesion guardada la nube sigue apagada', () => {
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js', 'studio/js/nube.js'], {
    globales: {
      document: documento(), CustomEvent: class {},
      AYUNKA_CFG: { espacio: 'ayunka', supabase: { url: 'https://tu-proyecto.supabase.co', clave: 'tu-llave-publica' } },
    },
  });
  assert.equal(c.Nube.activa(), false);
  assert.equal(c.Nube.configurado(), false, 'falta el correo y la clave que se teclean en Ajustes');
});

test('supabase-js se carga con la misma version y sri que declara modulo.json', () => {
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js', 'studio/js/nube.js'], { globales: { document: documento(), CustomEvent: class {} } });
  const decl = JSON.parse(fs.readFileSync(path.join(STUDIO, 'modulo.json'), 'utf8')).cdn.find(x => x.nombre === 'supabase-js');
  assert.ok(decl, 'supabase-js declarado en cdn');
  assert.equal(c.Nube.SUPABASE_JS.url, decl.url);
  assert.equal(c.Nube.SUPABASE_JS.sri, decl.sri);
});

test('Datos.api: sin config.js no hay servicios; con config devuelve la direccion sin barra final', () => {
  assert.equal(cargarDb().Datos.api('spoolman'), null);
  const c = cargar(MODULOS, ['_comun/ui.js', 'studio/js/db.js'], {
    globales: { document: documento(), CustomEvent: class {}, AYUNKA_CFG: { api: { spoolman: '/api/spoolman/', tablero: null } } },
  });
  assert.equal(c.Datos.api('spoolman'), '/api/spoolman');
  assert.equal(c.Datos.api('tablero'), null);
  assert.equal(c.Datos.api('otro'), null);
});
