// Datos de ejemplo para la captura del README: contesta en lugar del asistente, de la cámara y de las tiendas con un
// taller inventado (una impresora imprimiendo y otra libre). Solo corre en la captura.
(function () {
  var t0 = Date.parse('2026-12-01T12:00:00Z') / 1000;
  var datos = {
    generado: t0,
    impresoras: [
      { nombre: 'Impresora 1', estado: 'printing', camara: '/camara/frame.jpeg?src=k2', fluidd: 'http://mi-pi.local:4408/',
        archivo: 'Organizador de escritorio_PLA_3h50m.gcode', progreso: 0.42, capa: 118, capas: 280, duracion: 6100, eta_s: 8400,
        boquilla: [220, 220], cama: [60, 60], fan2: 0, chip: { estado: 'sin' },
        ranuras: [
          { id: 1, slot: 'T1A', marca: 'Marca Ejemplo', nombre: 'PLA rosa', color: '#E39B96', restante: 640, total: 1000, nivel: 'ok', en_uso: true, familia: 'PLA', material: 'PLA' },
          { id: 2, slot: 'T1B', marca: 'Marca Ejemplo', nombre: 'PLA crema', color: '#ECE6DA', restante: 910, total: 1000, nivel: 'ok', familia: 'PLA', material: 'PLA' },
          { id: 3, slot: 'T1C', marca: 'Marca Ejemplo', nombre: 'PETG niebla', color: '#9FB6C4', restante: 420, total: 1000, nivel: 'ok', familia: 'PETG', material: 'PETG' },
          { id: null, slot: 'T1D' },
        ] },
      { nombre: 'Impresora 2', estado: 'idle', compacta: true, camara: '/camara/frame.jpeg?src=k2b', fluidd: 'http://mi-pi.local:4409/',
        ultimo: { archivo: 'Llavero con nombre_PLA_30m.gcode', fin: t0 - 5400 } },
    ],
    veredicto: { tipo: 'calma', proximo: { que: 'fin', nombre: 'Impresora 1', en_s: 8400 } },
    bobinas_ok: true,
    ntfy: 'https://ntfy.sh/tu-topico-secreto',
    eventos: [
      { ts: t0 - 6100, nivel: 'info', impresora: 'Impresora 1', tipo: 'inicio', titulo: 'Impresora 1 empezó Organizador de escritorio' },
      { ts: t0 - 5400, nivel: 'info', impresora: 'Impresora 2', tipo: 'fin', titulo: 'Impresora 2 terminó Llavero con nombre' },
    ],
    trabajos: [
      { archivo: 'Llavero con nombre_PLA_30m.gcode', impresora: 'Impresora 2', fin: t0 - 5400, estado: 'completed', gramos: 12, duracion: 1800,
        timelapse: { video: '/timelapse/ejemplo-llavero.mp4', fotos: '/timelapse/ejemplo-llavero/', n_fotos: 90, dur_video_s: 9 } },
      { archivo: 'Soporte de celular_PETG_2h35m.gcode', impresora: 'Impresora 1', fin: t0 - 90000, estado: 'completed', gramos: 48, duracion: 9300 },
    ],
  };

  function foto() {
    return new Promise(function (ok) {
      var c = document.createElement('canvas');
      c.width = 640; c.height = 360;
      var g = c.getContext('2d');
      g.fillStyle = '#2F3A40'; g.fillRect(0, 0, 640, 360);
      g.fillStyle = '#5F7C8E'; g.fillRect(80, 240, 480, 90);
      var s = 7;
      var r = function () { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; };
      for (var i = 0; i < 1400; i++) {
        g.fillStyle = 'hsl(' + (4 + r() * 12) + ',60%,' + (52 + r() * 14) + '%)';
        g.fillRect(230 + r() * 180, 160 + r() * 90, 7, 7);
      }
      c.toBlob(function (b) { ok(new Response(b, { status: 200, headers: { 'Content-Type': 'image/png' } })); });
    });
  }
  var original = window.fetch.bind(window);
  var json = function (o) { return new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } }); };
  window.fetch = function (u, o) {
    var s = String(u);
    if (s.indexOf('/api/tablero') === 0) return Promise.resolve(json(datos));
    if (s.indexOf('/camara/streams') === 0) return Promise.resolve(json({}));
    if (s.indexOf('/tiendas/stock.json') === 0) return Promise.resolve(json({}));
    if (s.indexOf('/camara/frame.jpeg') === 0) return foto();
    return original(u, o);
  };
  // la herramienta de capturas espera un #contenido con texto: aquí aparece cuando el tablero ya se pintó
  setInterval(function () {
    if (document.body && document.getElementById('sec-hub') && !document.getElementById('contenido')) {
      var e = document.createElement('span');
      e.id = 'contenido';
      e.style.cssText = 'position:absolute;width:1px;height:1px;overflow:hidden';
      e.textContent = 'listo';
      document.body.appendChild(e);
    }
  }, 100);
  window.CAPTURA_LISTA = function () {
    var i = document.querySelector('.cam img[src^="blob:"]');
    return !!(document.getElementById('contenido') && i && i.complete && i.naturalWidth > 0);
  };
})();
