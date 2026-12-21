/* Calculadora · almacén local.
 *
 * Le da a costos.js lo que él espera encontrar (DB.params y Datos), guardado en el
 * localStorage del navegador bajo la clave 'calculadora-v1'. Solo lo carga la calculadora
 * suelta: Studio trae su propia base y nunca carga este archivo. */
(function () {
  const CLAVE = 'calculadora-v1';

  function leer() {
    try {
      const d = JSON.parse(localStorage.getItem(CLAVE) || 'null');
      if (d && typeof d === 'object') {
        return {
          params: (d.params && typeof d.params === 'object') ? d.params : {},
          filamentos: Array.isArray(d.filamentos) ? d.filamentos : []
        };
      }
    } catch (e) { /* guardado dañado: se arranca de cero */ }
    return { params: {}, filamentos: [] };
  }

  const estado = leer();
  const DB = { params: estado.params };

  function guardar() {
    try {
      localStorage.setItem(CLAVE, JSON.stringify({ params: DB.params, filamentos: estado.filamentos }));
    } catch (e) { /* sin espacio o modo privado: el cálculo sigue en memoria */ }
  }

  const coleccion = col => (col === 'filamentos' ? estado.filamentos : []);

  const Datos = {
    activos: col => coleccion(col).filter(x => !x.archivado),
    obtener: (col, id) => coleccion(col).find(x => x.id === id) || null
  };

  const Almacen = {
    guardarParams(p) { Object.assign(DB.params, p); guardar(); },
    guardarFilamentos(lista) { estado.filamentos = Array.isArray(lista) ? lista.slice() : []; guardar(); }
  };

  window.DB = DB;
  window.Datos = Datos;
  window.Almacen = Almacen;
})();
