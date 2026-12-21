'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const RAIZ = path.join(__dirname, '..', '..');
const SCRIPTS = ['calculadora/almacen.js'];

test('almacen guarda y relee params', () => {
  const a = cargar(RAIZ, SCRIPTS);
  a.Almacen.guardarParams({ kwh: 100 });
  const b = cargar(RAIZ, SCRIPTS, { almacenamiento: a.almacenamiento });
  assert.equal(b.DB.params.kwh, 100);
});

test('almacen guarda y relee filamentos', () => {
  const a = cargar(RAIZ, SCRIPTS);
  a.Almacen.guardarFilamentos([{ id: 'f1', material: 'PLA', precioKg: 20000 }]);
  const b = cargar(RAIZ, SCRIPTS, { almacenamiento: a.almacenamiento });
  assert.equal(b.Datos.obtener('filamentos', 'f1').precioKg, 20000);
  assert.equal(b.Datos.activos('filamentos').length, 1);
});

test('se guarda bajo la clave calculadora-v1', () => {
  const a = cargar(RAIZ, SCRIPTS);
  a.Almacen.guardarParams({ kwh: 100 });
  assert.ok(a.almacenamiento.has('calculadora-v1'));
  assert.equal(a.almacenamiento.has('ayunka-db'), false);
});

test('un guardado dañado no rompe la carga', () => {
  const mem = new Map([['calculadora-v1', '{no es json']]);
  const a = cargar(RAIZ, SCRIPTS, { almacenamiento: mem });
  assert.deepEqual(Object.keys(a.DB.params), []);
});

test('activos deja fuera lo archivado; colecciones desconocidas son vacías', () => {
  const a = cargar(RAIZ, SCRIPTS);
  a.Almacen.guardarFilamentos([{ id: 'a', material: 'PLA' }, { id: 'b', material: 'PLA', archivado: true }]);
  assert.equal(a.Datos.activos('filamentos').length, 1);
  assert.equal(a.Datos.activos('productos').length, 0);
  assert.equal(a.Datos.obtener('productos', 'x'), null);
});
