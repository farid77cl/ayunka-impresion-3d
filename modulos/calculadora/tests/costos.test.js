'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { cargar } = require('../../_comun/tests/cargar.js');

const RAIZ = path.join(__dirname, '..', '..');
const SCRIPTS = ['_comun/ui.js', 'calculadora/almacen.js', 'calculadora/costos.js'];
const cargarCalc = (opc) => cargar(RAIZ, SCRIPTS, opc);

test('3d sin gramos dice que no sabe', () => {
  const { Costos } = cargarCalc();
  assert.equal(Costos.calcular({ oficio: '3d', horas: 1 }).costo, null);
});

test('3d sin horas dice que no sabe', () => {
  const { Costos } = cargarCalc();
  const r = Costos.calcular({ oficio: '3d', gramos: 20 });
  assert.equal(r.costo, null);
  assert.deepEqual(Array.from(r.faltan), ['horas de máquina']);
});

test('filamento genérico del almacén entra al costo', () => {
  const { Costos, Almacen } = cargarCalc();
  Almacen.guardarFilamentos([{ id: 'f1', material: 'PLA', precioKg: 20000 }]);
  const r = Costos.calcular({ oficio: '3d', gramos: 50, horas: 1, material: 'PLA' });
  const fila = r.lineas.find(l => l.concepto === 'Filamento');
  assert.equal(fila.monto, 1000); // 50 g a $20.000/kg
});

test('sin filamentos usa el precio genérico de los parámetros', () => {
  const { Costos, Almacen } = cargarCalc();
  Almacen.guardarParams({ precioFilamentoGenerico: { PETG: 30000 } });
  const r = Costos.calcular({ oficio: '3d', gramos: 100, horas: 1, material: 'PETG' });
  assert.equal(r.lineas.find(l => l.concepto === 'Filamento').monto, 3000);
});

test('el precio sugerido aplica el margen y redondea a 100', () => {
  const { Costos } = cargarCalc();
  const r = Costos.calcular({ oficio: '3d', gramos: 50, horas: 2, material: 'PLA' });
  assert.equal(r.completo, true);
  assert.equal(r.sugerido % 100, 0);
  assert.equal(r.margen, Costos.DEFAULTS.margenes["3d"]);
});

test('el precio por kilo que muestra el formulario es el que usa el cálculo (sin nada guardado)', () => {
  const { Costos } = cargarCalc();
  for (const [material, precioKg] of Object.entries(Costos.DEFAULTS.precioFilamentoGenerico)) {
    const r = Costos.calcular({ oficio: '3d', gramos: 100, horas: 1, material });
    assert.equal(r.lineas.find(l => l.concepto === 'Filamento').monto, precioKg / 10, material);
  }
});

test('los valores de ejemplo son redondos y la nota de fallas no dice histórico', () => {
  const { Costos } = cargarCalc();
  const d = Costos.DEFAULTS;
  assert.deepEqual([d.kwh, d.tasaFalla, d.margenes.bordado, d.precioMaquina], [200, 0.1, 2.5, 1000000]);
  const r = Costos.calcular({ oficio: '3d', gramos: 10, horas: 1 });
  assert.ok(!r.lineas.find(l => l.concepto === 'Fallas').nota.includes('histórico'));
});
