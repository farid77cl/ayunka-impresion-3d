// Datos de ejemplo para la captura del README: precios redondos y materiales genéricos.
localStorage.setItem('calculadora-v1', JSON.stringify({
  params: {
    kwh: 200,
    tasaFalla: 0.1,
    precioMaquina: 1000000,
    manoObraHora: 5000,
    margenes: { '3d': 3, bordado: 2.5, costura: 1.5 },
    precioFilamentoGenerico: { PLA: 20000, PETG: 18000, ABS: 17000, TPU: 25000 }
  },
  filamentos: []
}));
