// La normalización de colores de la página de tiendas tiene que dar lo mismo que la de Python:
// los dos leen los mismos casos (modulos/stock-tiendas/tests/casos_color.json).
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const V = require('../tiendas/vigilar.js');

const CASOS = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'stock-tiendas', 'tests', 'casos_color.json'), 'utf8'));

test('los colores que Python da por iguales también lo son aquí', () => {
  for (const [a, b] of CASOS.iguales) assert.strictEqual(V.colorVigilable(a), V.colorVigilable(b), `${a} / ${b}`);
});

test('los colores que Python da por distintos también lo son aquí', () => {
  for (const [a, b] of CASOS.distintos) assert.notStrictEqual(V.colorVigilable(a), V.colorVigilable(b), `${a} / ${b}`);
});

test('un color vacío o solo con espacios queda vacío', () => {
  assert.strictEqual(V.colorVigilable(''), '');
  assert.strictEqual(V.colorVigilable('   '), '');
  assert.strictEqual(V.colorVigilable(null), '');
});

test('claveVigilar ignora mayúsculas, tildes y acabado', () => {
  assert.strictEqual(
    V.claveVigilar({ marca: 'eSUN', tipo: 'PLA+', color: 'Black' }),
    V.claveVigilar({ marca: 'esun', tipo: 'PLA+', color: 'Negro Mate' }));
  assert.strictEqual(V.claveVigilar({ marca: ' Bambú Lab ', tipo: 'PLA', color: 'Rojo' }), 'bambu lab|PLA|rojo');
});

test('claveVigilar distingue el material', () => {
  assert.notStrictEqual(
    V.claveVigilar({ marca: 'eSUN', tipo: 'PLA', color: 'Negro' }),
    V.claveVigilar({ marca: 'eSUN', tipo: 'PLA+', color: 'Negro' }));
});

test('claveVigilar da null si falta marca o color, o si el material es otro', () => {
  assert.strictEqual(V.claveVigilar({ marca: '', tipo: 'PLA', color: 'Rojo' }), null);
  assert.strictEqual(V.claveVigilar({ marca: 'eSUN', tipo: 'PLA', color: '' }), null);
  assert.strictEqual(V.claveVigilar({ marca: 'eSUN', tipo: 'PLA', color: '---' }), null);
  assert.strictEqual(V.claveVigilar({ marca: 'eSUN', tipo: 'otro', color: 'Rojo' }), null);
  assert.strictEqual(V.claveVigilar({ marca: 'eSUN', tipo: '', color: 'Rojo' }), null);
});

test('claveDeRegla da la misma clave que la fila de la que salió, y null para reglas a mano', () => {
  const regla = { nombre: 'eSUN PLA+ Negro', marca: ['eSUN'], tipo: ['PLA+'], color_vigilable: 'negro', origen: 'pagina' };
  assert.strictEqual(V.claveDeRegla(regla), V.claveVigilar({ marca: 'esun', tipo: 'PLA+', color: 'Negro Mate' }));
  assert.strictEqual(V.claveDeRegla({ ...regla, origen: undefined }), null);
  assert.strictEqual(V.claveDeRegla({ nombre: 'x', color: ['rosado'] }), null);
});

test('motivoSinBoton dice qué falta, o nada si se puede vigilar', () => {
  assert.strictEqual(V.motivoSinBoton({ marca: '', tipo: 'PLA', color: 'Rojo' }), 'Esta tienda no dice la marca o el color: no se puede vigilar');
  assert.strictEqual(V.motivoSinBoton({ marca: 'eSUN', tipo: 'PLA', color: '' }), 'Esta tienda no dice la marca o el color: no se puede vigilar');
  assert.strictEqual(V.motivoSinBoton({ marca: 'eSUN', tipo: 'otro', color: 'Rojo' }), 'Esta tienda no dice el material: no se puede vigilar');
  assert.strictEqual(V.motivoSinBoton({ marca: 'eSUN', tipo: 'PLA', color: 'Rojo' }), '');
});

test('claveDeRegla da null, sin romperse, con una regla que no es objeto', () => {
  for (const r of ['texto', 3, null, undefined, true]) assert.strictEqual(V.claveDeRegla(r), null);
});

test('funciona en navegadores sin Object.hasOwn (iOS viejo)', () => {
  const original = Object.hasOwn;
  const ruta = require.resolve('../tiendas/vigilar.js');
  delete Object.hasOwn;
  delete require.cache[ruta];
  try {
    const W = require(ruta);
    assert.strictEqual(W.colorVigilable('Black Matte'), 'negro');
    assert.strictEqual(W.colorVigilable('constructor'), 'constructor');
  } finally {
    Object.hasOwn = original;
    delete require.cache[ruta];
  }
});
