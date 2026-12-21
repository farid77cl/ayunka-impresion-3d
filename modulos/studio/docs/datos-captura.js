// Datos de ejemplo para la captura del README: deja en el localStorage un taller inventado (tres clientes, cinco
// productos, tres pedidos) con la misma clave que usa Studio y abre la vista Pedidos. Solo corre en la captura.
(function () {
  var hoy = Date.parse('2026-12-01T12:00:00Z');
  var clientes = [
    { id: 'cli_ej_1', nombre: 'Panadería La Espiga (ejemplo)', contacto: '+56 9 0000 0000', notas: 'Cliente de ejemplo', activo: true },
    { id: 'cli_ej_2', nombre: 'Estudio Lomas (ejemplo)', contacto: '+56 9 0000 0001', notas: 'Cliente de ejemplo', activo: true },
    { id: 'cli_ej_3', nombre: 'María Ejemplo', contacto: '+56 9 0000 0002', notas: 'Cliente de ejemplo', activo: true }
  ];
  var productos = [
    { id: 'prod_ej_3d_001', sku: 'EJ-IMP-001', nombre: 'Llavero con nombre', categoria: 'personalizados', oficio: '3d', material: 'PLA', gramos: 12, horas: 0.5, horasTrabajo: 0.1, precio: 5000, stock: 0, activo: true },
    { id: 'prod_ej_3d_003', sku: 'EJ-IMP-003', nombre: 'Organizador de escritorio', categoria: 'empresas', oficio: '3d', material: 'PLA', gramos: 120, horas: 4, horasTrabajo: 0.2, precio: 16000, stock: 0, activo: true },
    { id: 'prod_ej_bor_001', sku: 'EJ-BOR-001', nombre: 'Banderín de nombre en tela', categoria: 'bordado-costura', oficio: 'bordado', material: 'PLA', gramos: 0, horas: 0, horasTrabajo: 1.5, precio: 26000, stock: 0, activo: true }
  ];
  var pedidos = [
    { id: 'ped-20261128-000000-aaaa', clienteId: 'cli_ej_1', fecha: '2026-11-28', entrega: '2026-12-12', estado: 'en-produccion', abono: 50000, direccion: '', pesoKg: null, costoEnvio: 0, notas: '',
      lineas: [{ productoId: 'prod_ej_3d_001', descripcion: 'Llavero con nombre', cantidad: 20, precioUnit: 5000 }], activo: true },
    { id: 'ped-20261129-000000-bbbb', clienteId: 'cli_ej_2', fecha: '2026-11-29', entrega: '2026-12-18', estado: 'confirmado', abono: 30000, direccion: '', pesoKg: null, costoEnvio: 0, notas: '',
      lineas: [{ productoId: 'prod_ej_3d_003', descripcion: 'Organizador de escritorio', cantidad: 4, precioUnit: 16000 }], activo: true },
    { id: 'ped-20261130-000000-cccc', clienteId: 'cli_ej_3', fecha: '2026-11-30', entrega: '2026-12-22', estado: 'cotizado', abono: 12500, direccion: '', pesoKg: null, costoEnvio: 0, notas: '',
      lineas: [{ productoId: 'prod_ej_bor_001', descripcion: 'Banderín de nombre en tela', cantidad: 1, precioUnit: 26000 }], activo: true }
  ];
  var db = { _v: 1, _actualizado: hoy, _semilla: false,
    params: { kwh: 200, manoObraHora: 5000, precioMaquina: 1000000, amortizacionAnios: 4, mermaPct: 0.1, tasaFalla: 0.1, capacidadDiaH: 12,
      margenes: { '3d': 3, bordado: 2.5, costura: 1.5 }, abonoPct: 0.4, validezCotizacionDias: 10 },
    productos: productos, filamentos: [], clientes: clientes, pedidos: pedidos, ventas: [], gastos: [], bandejas: [], cotizaciones: [], disenos3d: [], movimientos: [] };
  localStorage.setItem('ayunka-db', JSON.stringify(db));
  location.hash = '#/pedidos';
})();
