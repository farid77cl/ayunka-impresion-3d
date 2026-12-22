// Normalización de colores para el botón «Vigilar» de /tiendas/.
// Espeja modulos/stock-tiendas/stock_tiendas.py (color_vigilable, ACABADOS, ACABADOS_SUELTOS, COLORES_EN, _sin_tildes):
// si cambia uno, cambia el otro. Los dos se prueban con modulos/stock-tiendas/tests/casos_color.json.
(function (raiz) {
  'use strict';

  const ACABADOS = [/\bsilk\b|\bseda\b/, /\bmatte?\b/, /\bglitter|\bsparkle|\bstarlight\b/, /\bwood\b|\bmadera\b/,
    /\bcf\b|fibra/, /multicolor|\brainbow\b|\bduo\b|tricolor/];
  const ACABADOS_SUELTOS = [/^mate$/, /^matte$/, /^brillante$/, /^glossy$/];
  const COLORES_EN = {
    black: 'negro', white: 'blanco', red: 'rojo', blue: 'azul', green: 'verde',
    pink: 'rosado', rosa: 'rosado', grey: 'gris', gray: 'gris', yellow: 'amarillo',
    orange: 'naranjo', naranja: 'naranjo', purple: 'morado', violet: 'violeta',
    silver: 'plata', gold: 'dorado', transparent: 'transparente', clear: 'transparente',
    brown: 'cafe', beige: 'beige', soft: 'suave', light: 'claro', dark: 'oscuro',
    cold: 'frio', cool: 'frio', warm: 'calido', sky: 'cielo', navy: 'marino',
  };

  const sinTildes = (s) => String(s == null ? '' : s).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const esAcabado = (w) => ACABADOS.some((rx) => rx.test(w)) || ACABADOS_SUELTOS.some((rx) => rx.test(w));

  function colorVigilable(color) {
    const todas = sinTildes(color).match(/[a-z0-9]+/g) || [];
    const palabras = todas.filter((w) => !esAcabado(w));
    return (palabras.length ? palabras : todas).map((w) => (Object.prototype.hasOwnProperty.call(COLORES_EN, w) ? COLORES_EN[w] : w)).sort().join(' ');
  }

  // Misma clave que usa la API para no repetir reglas: marca sin tildes y en minúsculas, material y color normalizado.
  function claveVigilar(fila) {
    const marca = sinTildes(fila && fila.marca).trim();
    const tipo = String((fila && fila.tipo) || '');
    const color = colorVigilable(fila && fila.color);
    if (!marca || !color || !tipo || tipo === 'otro') return null;
    return `${marca}|${tipo}|${color}`;
  }

  function motivoSinBoton(fila) {
    const marca = sinTildes(fila && fila.marca).trim();
    if (!marca || !colorVigilable(fila && fila.color)) return 'Esta tienda no dice la marca o el color: no se puede vigilar';
    const tipo = String((fila && fila.tipo) || '');
    if (!tipo || tipo === 'otro') return 'Esta tienda no dice el material: no se puede vigilar';
    return '';
  }

  // La clave de una regla creada desde la página (la que guarda la API); null si no es de la página.
  function claveDeRegla(regla) {
    if (!regla || typeof regla !== 'object' || regla.origen !== 'pagina' || !Array.isArray(regla.marca) || !Array.isArray(regla.tipo)) return null;
    const marca = sinTildes(regla.marca[0]).trim();
    const tipo = String(regla.tipo[0] || '');
    return marca && tipo && regla.color_vigilable ? `${marca}|${tipo}|${regla.color_vigilable}` : null;
  }

  const api = { colorVigilable, claveVigilar, claveDeRegla, motivoSinBoton };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else raiz.Vigilar = api;
})(typeof window !== 'undefined' ? window : this);
