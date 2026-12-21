/* Generadores 3D: enrutador por hash entre las tres vistas (#disenos3d, #plantillas, #perfiles).
 * Cada vista se registra sola en window.Vistas con su pintar(); esta página solo elige cuál pintar
 * sobre #contenido. Una vista desconocida (o ninguna) abre la primera. */
(function () {
  'use strict';
  window.Vistas = window.Vistas || {};
  const IDS = ['disenos3d', 'plantillas', 'perfiles'];

  function actual() {
    const id = String(location.hash || '').replace(/^#\/?/, '');
    return IDS.includes(id) ? id : IDS[0];
  }

  function marcarMenu(id) {
    document.querySelectorAll('[data-vista]').forEach((a) => {
      a.classList.toggle('primario', a.dataset.vista === id);
    });
  }

  function aviso() {
    document.querySelector('#contenido').innerHTML = `<div class="tarjeta aviso"><b>Ábrela con un servidor local</b>
      <p>Esta página no funciona con doble clic (<code>file://</code>). Abre una terminal en la carpeta que contiene
      <code>generadores-3d/</code> y <code>_comun/</code>, escribe <code>python3 -m http.server</code> y visita
      <code>http://localhost:8000/generadores-3d/</code>.</p></div>`;
  }

  function enrutar() {
    if (location.protocol === 'file:') { aviso(); return; }
    const id = actual();
    marcarMenu(id);
    const vista = window.Vistas[id];
    if (vista && typeof vista.pintar === 'function') vista.pintar();
  }

  window.Pagina = { IDS, enrutar };
  // Los scripts de las vistas se cargan después de este: se pinta cuando la página terminó de cargar.
  window.addEventListener('hashchange', enrutar);
  window.addEventListener('load', enrutar);
})();
