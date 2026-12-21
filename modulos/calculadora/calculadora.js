/* Calculadora de costos: parámetros del taller + una pieza = desglose y precio sugerido.
 * Todo se calcula en el navegador con costos.js; los parámetros se guardan en almacen.js. */
(function () {
  'use strict';
  const { esc, $, plata, campo, selector, aviso } = window.A;
  const cont = $('#contenido');

  if (location.protocol === 'file:') {
    cont.innerHTML = `<div class="tarjeta aviso"><b>Ábrela con un servidor local</b>
      <p>Esta página no funciona con doble clic (<code>file://</code>). Abre una terminal en la carpeta que contiene
      <code>calculadora/</code> y <code>_comun/</code>, escribe <code>python3 -m http.server</code> y visita
      <code>http://localhost:8000/calculadora/</code>.</p></div>`;
    return;
  }

  const MATERIALES = ['PLA', 'PETG', 'ABS', 'TPU'];
  const D = window.Costos.DEFAULTS;
  const OFICIOS = [{ v: '3d', t: 'Impresión 3D' }, { v: 'bordado', t: 'Bordado' }, { v: 'costura', t: 'Costura' }];

  // La pieza vive en memoria: al abrir la página arranca con un ejemplo para ver el desglose.
  const pieza = { oficio: '3d', material: 'PLA', gramos: 45, horas: 2.5, postMin: 15, horasTrabajo: 3, extraCosto: 0, precio: '' };

  const params = () => window.DB.params;
  const margenDe = oficio => window.Costos.margen({ oficio }, params());
  const precioMaterial = m => (params().precioFilamentoGenerico || {})[m] || D.precioFilamentoGenerico[m];

  // Un campo vacío es "no sé", no cero: costos.js responde costo null en vez de inventar un número.
  const leerNum = id => {
    const v = ($('#' + id) || {}).value;
    if (v === undefined || String(v).trim() === '') return undefined;
    const n = parseFloat(String(v).replace(',', '.'));
    return isFinite(n) ? n : undefined;
  };

  function formularioParams() {
    const m = params().margenes || {};
    const kwh = params().kwh ?? D.kwh;
    const mano = params().manoObraHora ?? D.manoObraHora;
    return `<div class="tarjeta"><h2>Parámetros del taller</h2>
      <div class="formulario">
        ${campo('p-kwh', 'Precio del kWh', kwh, { tipo: 'number', signo: '$' })}
        ${campo('p-mano', 'Mano de obra por hora', mano, { tipo: 'number', signo: '$' })}
        ${campo('p-m3d', 'Margen impresión 3D', margenDe('3d'), { tipo: 'number', paso: '0.05', unidad: '×' })}
        ${campo('p-mbor', 'Margen bordado', margenDe('bordado'), { tipo: 'number', paso: '0.05', unidad: '×' })}
        ${campo('p-mcos', 'Margen costura', margenDe('costura'), { tipo: 'number', paso: '0.05', unidad: '×' })}
      </div>
      <h2 style="margin-top:6px">Filamento por kilo</h2>
      <div class="formulario">
        ${MATERIALES.map(mt => campo('p-fil-' + mt, mt, precioMaterial(mt), { tipo: 'number', signo: '$', unidad: '/kg' })).join('')}
      </div></div>`;
  }

  function formularioPieza() {
    const es3d = pieza.oficio === '3d';
    return `<div class="tarjeta"><h2>La pieza</h2>
      <div class="formulario">
        ${selector('z-oficio', 'Oficio', pieza.oficio, OFICIOS)}
        ${es3d ? selector('z-material', 'Material', pieza.material, MATERIALES.map(x => ({ v: x, t: x }))) : ''}
        ${es3d ? campo('z-gramos', 'Gramos de filamento', pieza.gramos, { tipo: 'number', unidad: 'g' }) : ''}
        ${es3d ? campo('z-horas', 'Horas de máquina', pieza.horas, { tipo: 'number', paso: '0.05', unidad: 'h' }) : ''}
        ${es3d ? campo('z-post', 'Preparación y acabado', pieza.postMin, { tipo: 'number', unidad: 'min' })
               : campo('z-trabajo', 'Horas de trabajo a mano', pieza.horasTrabajo, { tipo: 'number', paso: '0.25', unidad: 'h' })}
        ${campo('z-extra', es3d ? 'Costo extra' : 'Materiales', pieza.extraCosto, { tipo: 'number', signo: '$' })}
        ${campo('z-precio', 'Precio de venta', pieza.precio, { tipo: 'number', signo: '$', nota: 'opcional' })}
      </div>
      ${es3d ? `<div class="row"><button class="btn" id="b-3mf" type="button">Leer un 3MF</button>
        <input id="f-3mf" type="file" accept=".3mf" hidden>
        <span class="pl-suave" id="msg-3mf">Llena las horas si el nombre del archivo las trae (…_2h30m).</span></div>` : ''}
      </div>`;
  }

  function leerPieza() {
    pieza.oficio = ($('#z-oficio') || {}).value || pieza.oficio;
    if (pieza.oficio === '3d') {
      pieza.material = ($('#z-material') || {}).value || pieza.material;
      pieza.gramos = leerNum('z-gramos');
      pieza.horas = leerNum('z-horas');
      pieza.postMin = leerNum('z-post');
    } else {
      pieza.horasTrabajo = leerNum('z-trabajo');
    }
    pieza.extraCosto = leerNum('z-extra');
    pieza.precio = leerNum('z-precio');
  }

  function leerParams() {
    const n = (id, def) => { const v = leerNum(id); return v === undefined ? def : v; };
    const filamento = {};
    MATERIALES.forEach(mt => { filamento[mt] = n('p-fil-' + mt, D.precioFilamentoGenerico[mt]); });
    window.Almacen.guardarParams({
      kwh: n('p-kwh', D.kwh), manoObraHora: n('p-mano', D.manoObraHora),
      margenes: { '3d': n('p-m3d', D.margenes['3d']), bordado: n('p-mbor', D.margenes.bordado), costura: n('p-mcos', D.margenes.costura) },
      precioFilamentoGenerico: filamento
    });
  }

  function resultado() {
    const r = window.Costos.calcular({
      oficio: pieza.oficio, material: pieza.material, gramos: pieza.gramos, horas: pieza.horas,
      postMin: pieza.postMin, horasTrabajo: pieza.horasTrabajo, extraCosto: pieza.extraCosto,
      precio: typeof pieza.precio === 'number' ? pieza.precio : undefined
    });
    if (!r.completo) {
      return `<div class="tarjeta aviso"><b>Todavía no se puede calcular</b>
        <p>Falta: ${esc(r.faltan.join(', '))}. Un cálculo incompleto dice que no sabe: no inventa un número.</p></div>`;
    }
    const filas = r.lineas.map(l => `<div class="fila"><div class="c"><span class="punto" style="background:var(--c-${esc(l.color)})"></span>
        <span>${esc(l.concepto)}${l.nota ? `<span class="n">${esc(l.nota)}</span>` : ''}</span></div>
        <span class="m">${plata(l.monto)}</span></div>`).join('');
    const bajo = r.alerta ? `<p><span class="chip bajo">${esc(r.alerta.texto)}</span></p>` : '';
    return `<div class="tarjeta"><h2>Desglose</h2><div class="desglose">${filas}
        <div class="fila total"><div class="c"><span>Costo total</span></div><span class="m">${plata(r.costo)}</span></div></div></div>
      <div class="total-caja"><div class="k">Precio sugerido (×${esc(r.margen)})</div>
        <div class="total-monto">${plata(r.sugerido)}</div>
        <div class="n">Ganancia estimada ${plata(r.sugerido - r.costo)}</div>${bajo}</div>`;
  }

  function pintarResultado() { $('#resultado').innerHTML = resultado(); }

  function pintar() {
    cont.innerHTML = `<div class="cabecera"><h1><span class="marca-nombre">Ayünka</span> · Calculadora de costos</h1>
        <span class="sub">Los parámetros se guardan en este navegador.</span></div>
      <div class="con-panel"><div>${formularioParams()}${formularioPieza()}</div>
        <div class="panel-pegado" id="resultado"></div></div>`;
    pintarResultado();
  }

  cont.addEventListener('input', e => {
    if (e.target.id.startsWith('p-')) leerParams(); else if (e.target.id.startsWith('z-')) leerPieza();
    pintarResultado();
  });
  cont.addEventListener('change', e => {
    if (e.target.id === 'z-oficio') { leerPieza(); pintar(); }
    else if (e.target.id === 'f-3mf' && e.target.files[0]) leer3mf(e.target.files[0]);
  });
  cont.addEventListener('click', e => { if (e.target.id === 'b-3mf') $('#f-3mf').click(); });

  async function leer3mf(archivo) {
    try {
      const r = await window.Lector3MF.leer3mf(archivo);
      if (r.tiempoDeNombre !== null) pieza.horas = Math.round(r.tiempoDeNombre * 100) / 100;
      const partes = [`${r.piezas} pieza${r.piezas === 1 ? '' : 's'}`];
      partes.push(r.tiempoDeNombre !== null ? `${pieza.horas} h tomadas del nombre` : 'el nombre no trae las horas');
      partes.push('los gramos hay que escribirlos');
      pintar();
      $('#msg-3mf').textContent = `${r.nombre}: ${partes.join(' · ')}.`;
    } catch (err) {
      aviso(err.message, 'error');
    }
  }

  pintar();
})();
