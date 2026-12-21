/* node --test 'modulos/generadores-3d/tests/*.test.js'  ·  Motor de plantillas, sobre la plantilla de ejemplo del
 * catálogo (plantillas/llavero-ejemplo.json) y sobre una de juguete armada aquí. Una plantilla propia del taller se
 * revisa además si se indica PLANTILLA_PROPIA=<ruta a su .json>. */
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { cargarApp, catalogo, plantillaDeCatalogo, plantillaPropia, RUTA_PROPIA } = require('./cargar');

const PL = plantillaDeCatalogo('llavero-ejemplo');
async function motor() { const c = await cargarApp(); return c; }
async function componer(variante, valores) {
  const c = await motor();
  return c.Plantillas.componer(PL, variante, valores, { cargarBytes: c.cargarBytesLocal });
}
const pieza = (r, id) => r.piezas.find(p => p.id === id);
const plano = x => JSON.parse(JSON.stringify(x));   // los objetos del vm son de otro realm
const paramDe = id => PL.parametros.find(p => p.id === id);

test('LUNA/azul: el nombre sale grande, dentro de su zona con borde, sin tocar el marco fijo', async () => {
  const c = await motor(), G = c.Plantillas.geo;
  const r = await componer('azul', { nombre: 'Luna' });
  const nombre = pieza(r, 'nombre').figs;
  assert.ok(nombre.length >= 4, 'una figura por letra');
  assert.ok(r.info.nombre.cap >= 8 && r.info.nombre.cap <= 11, 'cap ' + r.info.nombre.cap);
  assert.equal(r.info.nombre.texto, 'LUNA');
  const conBorde = G.offset(nombre, 0.8);
  assert.ok(G.area(G.diferencia(conBorde, paramDe('nombre').zona)) < 1e-3, 'nombre + borde dentro de la zona');
  const fijo = PL.piezas.find(p => p.id === 'contorno').figs;
  assert.ok(G.area(G.interseccion(nombre, fijo)) < 1e-6, 'nombre ∩ marco fijo = 0');
  const contorno = pieza(r, 'contorno').figs;
  assert.ok(G.area(contorno) > G.area(fijo) + 10, 'el borde del nombre se sumó al contorno');
  for (const f of nombre) assert.ok(G.perdidaFina([f]) <= 0.08, 'trazo fino en una letra');
});

test('ojos con borde: la A de LUNA queda hueca y la llena el borde oscuro', async () => {
  const c = await motor(), G = c.Plantillas.geo;
  const huecos = figs => figs.reduce((t, f) => t.concat((f.holes || []).map(h => [{ outer: h, holes: [] }])), []);
  const r = await componer('azul', { nombre: 'Luna' });
  const ojos = huecos(pieza(r, 'nombre').figs);
  assert.equal(ojos.length, 1, 'la A tiene ojo');
  const isla = G.interseccion(ojos[0], pieza(r, 'contorno').figs);
  assert.ok(G.area(isla) > 0.5, 'el ojo lo ocupa el borde oscuro');
  assert.ok(G.perdidaFina(isla) <= 0.08, 'isla oscura imprimible: ' + G.perdidaFina(isla));
});

test('un nombre largo cabe con la condensada, más chico', async () => {
  const r = await componer('azul', { nombre: 'Maximiliano' });
  assert.equal(r.info.nombre.fuente, 1, 'condensada');
  assert.ok(r.info.nombre.cap < 7 && r.info.nombre.cap >= 3.8, 'cap ' + r.info.nombre.cap);
  assert.equal(r.info.nombre.texto, 'MAXIMILIANO');
});

test('un nombre que no cabe da un error para la usuaria, no una excepción cruda', async () => {
  await assert.rejects(componer('azul', { nombre: 'WWWWWWWWWWWWWWWW' }), e => e.usuario === true && /no cabe/i.test(e.message));
  await assert.rejects(componer('azul', { nombre: '   ' }), e => e.usuario === true);
});

test('SOFÍA: la tilde queda separada de la I por la rendija mínima', async () => {
  const c = await motor(), G = c.Plantillas.geo;
  const r = await componer('rosa', { nombre: 'Sofía' });
  const figs = pieza(r, 'nombre').figs;
  assert.equal(r.info.nombre.texto, 'SOFÍA');
  let peor = Infinity;
  for (let i = 0; i < figs.length; i++) for (let j = i + 1; j < figs.length; j++) peor = Math.min(peor, G.distancia([figs[i]], [figs[j]]));
  assert.ok(peor >= 0.7 - 1e-3, 'rendija ' + peor);
});

// ------------------------------------------------------------------ teléfono / QR
test('normalizarTelefono acepta espacios y guiones y rechaza lo que no es +569 y 8 dígitos', async () => {
  const P = (await motor()).Plantillas;
  assert.equal(P.normalizarTelefono('+56 9 0000-0000'), '+56900000000');
  assert.equal(P.normalizarTelefono('(+569) 0000.0001'), '+56900000001');
  assert.equal(P.normalizarTelefono('+5621234567'), null);
  assert.equal(P.normalizarTelefono('900000000'), null);
});

test('con teléfono: placa blanca + QR v2-Q de 25 módulos de 1,2 mm dentro de la placa', async () => {
  const c = await motor(), G = c.Plantillas.geo;
  const r = await componer('azul', { nombre: 'Luna', telefono: '+56 9 0000 0000' });
  assert.deepEqual(plano(r.piezas.map(p => p.id)), ['cuerpo', 'acento', 'rev_claro', 'rev_oscuro', 'contorno', 'nombre', 'chip']);
  const q = r.info.telefono;
  assert.equal(q.carga, 'tel:+56900000000');
  assert.equal(q.modulos, 25); assert.equal(q.modulo, 1.2); assert.equal(q.ec, 'Q');
  assert.ok(Math.abs(q.lado - 29 * 1.2) < 1e-9);
  const claro = pieza(r, 'rev_claro').figs, oscuro = pieza(r, 'rev_oscuro').figs;
  assert.ok(G.area(G.diferencia(oscuro, claro)) < 1e-3, 'los módulos quedan sobre la placa blanca');
  assert.ok(G.area(oscuro) > 200 && G.area(oscuro) < 0.75 * G.area(claro), 'área de módulos ' + G.area(oscuro));
  assert.ok(pieza(r, 'rev_oscuro').espejoX && pieza(r, 'rev_claro').espejoX, 'el reverso se espeja al exportar');
});

test('sin teléfono: no hay placa del QR y el reverso lleva su marca; teléfono malo = error en su campo', async () => {
  const r = await componer('azul', { nombre: 'Luna', telefono: '' });
  assert.ok(!pieza(r, 'rev_claro'));
  assert.deepEqual(plano(pieza(r, 'rev_oscuro').figs), PL.piezas.find(p => p.id === 'rev_oscuro').figs);
  await assert.rejects(componer('azul', { nombre: 'Luna', telefono: '+56 2 2345 678' }), e => e.usuario && e.campo === 'telefono');
});

// ------------------------------------------------------------------ colores y carretes
test('extrusores según la paleta: azul 4 carretes, rosa 3 (el nombre comparte el blanco de la barra)', async () => {
  const n = await componer('azul', { nombre: 'Luna' });
  assert.deepEqual(plano(n.filamentos), PL.variantes.find(v => v.id === 'azul').filamentos);
  assert.deepEqual(plano(n.piezas.map(p => p.extrusor)), [1, 3, 2, 2, 4, 0]);
  const a = await componer('rosa', { nombre: 'Ana' });
  assert.equal(a.filamentos.length, 3);
  assert.equal(pieza(a, 'nombre').extrusor, pieza(a, 'acento').extrusor);
  assert.equal(pieza(a, 'cuerpo').nombre, 'cuerpo (fondo ROSADO)');
});

test('paletaCarretes: filamento N -> color, nombre y para qué piezas', async () => {
  const P = (await motor()).Plantillas;
  const r = await componer('azul', { nombre: 'Luna' });
  const pal = P.paletaCarretes(PL, r);
  assert.deepEqual(plano(pal.map(x => [x.n, x.nombre])), [[1, 'AZUL'], [2, 'NEGRO'], [3, 'BLANCO'], [4, 'AMARILLO']]);
  assert.ok(pal[1].usos.includes('relieve marco y borde del nombre'));
});

test('la plantilla trae su ayuda «Después de descargar» con los 3 pasos', () => {
  const ins = PL.instrucciones;
  assert.equal(ins.titulo, 'Después de descargar');
  assert.equal(ins.pasos.length, 3);
  assert.match(ins.pasos[0], /Creality Print/);
  assert.match(ins.pasos[1], /PAUSA/); assert.match(ins.pasos[1], /2,6 mm/); assert.match(ins.pasos[1], /25 mm/);
  assert.match(ins.pasos[2], /Número de teléfono/);
});

test('la plantilla cita su fuente desde la página: ../_comun/fuentes/Fredoka-Bold.ttf', () => {
  assert.equal(paramDe('nombre').fuentes[0], '../_comun/fuentes/Fredoka-Bold.ttf');
});

// ------------------------------------------------------------------ parámetros genéricos (plantilla de juguete)
const JUGUETE = {
  formato: 'plantilla/1', id: 'juguete', nombre: 'Juguete', ordenRoles: ['fondo', 'marca'],
  variantes: [{ id: 'a', nombre: 'A', colores: { fondo: '#111111', marca: '#FFFFFF' }, filamentos: ['#111111', '#FFFFFF'], perfil: {} }],
  nombresColor: { '#111111': 'NEGRO', '#FFFFFF': 'BLANCO', '#FF0000': 'ROJO' },
  piezas: [
    { id: 'base', nombre: 'base ({color})', rol: 'fondo', z: [0, 2], figs: [{ outer: [[-10, -5], [10, -5], [10, 5], [-10, 5]], holes: [] }] },
    { id: 'argolla', nombre: 'argolla ({color})', rol: 'marca', z: [2, 3], soloSi: 'argolla', figs: [{ outer: [[-9, -1], [-7, -1], [-7, 1], [-9, 1]], holes: [] }] }
  ],
  parametros: [
    { id: 'argolla', tipo: 'interruptor', etiqueta: 'Con argolla' },
    { id: 'marca', tipo: 'color', etiqueta: 'Color de la marca', rol: 'marca', opciones: [{ hex: '#FFFFFF' }, { hex: '#FF0000' }, { hex: '#111111' }] }
  ]
};

test('interruptor: apaga y prende una pieza soloSi', async () => {
  const P = (await motor()).Plantillas;
  assert.deepEqual(plano((await P.componer(JUGUETE, 'a', {})).piezas.map(p => p.id)), ['base']);
  assert.deepEqual(plano((await P.componer(JUGUETE, 'a', { argolla: true })).piezas.map(p => p.id)), ['base', 'argolla']);
});

test('color de una lista: cambia el color de un rol; si cambia la cantidad de carretes, error claro', async () => {
  const P = (await motor()).Plantillas;
  const r = await P.componer(JUGUETE, 'a', { argolla: true, marca: '#FF0000' });
  assert.deepEqual(plano(r.filamentos), ['#111111', '#FF0000']);
  assert.equal(r.piezas[1].nombre, 'argolla (ROJO)');
  await assert.rejects(P.componer(JUGUETE, 'a', { argolla: true, marca: '#111111' }), e => e.usuario && /carretes/.test(e.message));
});

// ------------------------------------------------------------------ todas las plantillas del catálogo
function revisarPlantilla(p, nombre) {
  assert.equal(p.formato, 'plantilla/1', nombre);
  const iNeg = p.piezas.findIndex(x => x.subtipo === 'negative_part');
  assert.ok(iNeg === -1 || iNeg === p.piezas.length - 1, nombre + ': negativo último');
  for (const v of p.variantes) {
    assert.ok(v.perfil && Array.isArray(v.perfil.filament_colour), nombre + '/' + v.id + ': perfil');
    assert.deepEqual(plano(v.perfil.filament_colour), v.filamentos, nombre + '/' + v.id + ': carretes del perfil');
  }
  assert.ok(p.instrucciones && p.instrucciones.pasos.length, nombre + ': instrucciones');
  for (const q of p.parametros) assert.ok(['texto', 'telefono-qr', 'interruptor', 'color'].includes(q.tipo), q.tipo);
}


test('el catálogo del repo es válido, no está vacío y cada plantilla que anota cumple el formato (más la propia, si hay)', () => {
  const c = catalogo();
  assert.equal(c.formato, 'catalogo/1');
  assert.ok(c.plantillas.length >= 1, 'el catálogo trae al menos una plantilla de ejemplo');
  for (const it of c.plantillas) revisarPlantilla(plantillaDeCatalogo(it.id), it.id);
  const propia = plantillaPropia();
  if (propia) revisarPlantilla(propia, RUTA_PROPIA);
});

test('borrador: sin nombre todavía, compone solo las piezas fijas (para la vista previa)', async () => {
  const c = await motor();
  const r = await c.Plantillas.componer(PL, 'rosa', { nombre: '' }, { cargarBytes: c.cargarBytesLocal, borrador: true });
  assert.equal(pieza(r, 'nombre').figs.length, 0);
  assert.equal(r.info.nombre, undefined);
  assert.ok(r.faltan.includes('nombre'));
  await assert.rejects(componer('rosa', { nombre: '' }), e => e.usuario && e.campo === 'nombre');
});
