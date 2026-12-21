/* Ayünka Studio · arranque y navegación unificada (4 Salones).
 * Las vistas de diseño 3D (Personalizados, Plantillas, Perfiles) viven en el módulo hermano
 * generadores-3d: aquí son enlaces a ../generadores-3d/index.html#<vista> y solo se muestran
 * si ese módulo está instalado (un HEAD a su index.html responde 200). */
(function () {
  const RUTA_GENERADORES = '../generadores-3d/index.html';
  const VISTAS_GENERADORES = [
    { id: 'plantillas', label: 'Plantillas 3D', icono: '✨', href: RUTA_GENERADORES + '#plantillas' },
    { id: 'disenos3d', label: 'Personalizados', icono: '📐', href: RUTA_GENERADORES + '#disenos3d' },
    { id: 'perfiles', label: 'Perfiles K2', icono: '🎛️', href: RUTA_GENERADORES + '#perfiles' }
  ];
  let hayGeneradores = false;

  const SALONES = [
    {
      id: 'ventas',
      titulo: 'Ventas',
      icono: '🛍️',
      vistas: [
        { id: 'cotizar', label: 'Cotizador', icono: '🧮' },
        { id: 'pedidos', label: 'Pedidos', icono: '📋' },
        { id: 'pendientes', label: 'Pendientes', icono: '⚡' },
        { id: 'whatsapp', label: 'WhatsApp', icono: '💬' }
      ]
    },
    {
      id: 'catalogo',
      titulo: 'Catálogo & 3D',
      icono: '🎨',
      vistas: [
        { id: 'productos', label: 'Productos', icono: '🏷️' }
      ]
    },
    {
      id: 'taller',
      titulo: 'Taller K2',
      icono: '🖨️',
      vistas: [
        { id: 'impresora', label: 'Historial K2', icono: '⏱️' },
        { id: 'cola', label: 'Cola', icono: '⏳' },
        { id: 'bandejas', label: 'Bandejas mixtas', icono: '🍱' }
      ]
    },
    {
      id: 'gestion',
      titulo: 'Gestión',
      icono: '⚙️',
      vistas: [
        { id: 'clientes', label: 'Clientes', icono: '👥' },
        { id: 'filamentos', label: 'Bobinas & Stock', icono: '🧵' },
        { id: 'finanzas', label: 'Finanzas', icono: '💰' },
        { id: 'ajustes', label: 'Ajustes', icono: '☁️' }
      ]
    }
  ];

  const NAV = SALONES.flatMap(s => s.vistas);

  // Las vistas de un salón; el de catálogo suma los enlaces a generadores-3d cuando existe.
  function vistasDe(salon) {
    return salon.id === 'catalogo' && hayGeneradores ? salon.vistas.concat(VISTAS_GENERADORES) : salon.vistas;
  }

  function salonDeVista(vistaId) {
    return SALONES.find(s => s.vistas.some(v => v.id === vistaId)) || SALONES[0];
  }

  // ¿Está instalado generadores-3d? Con doble clic (file://) o si la consulta falla: no, y sin excepción.
  async function detectarGeneradores(buscar) {
    if (location.protocol === 'file:') return false;
    try {
      const r = await (buscar || fetch)(RUTA_GENERADORES, { method: 'HEAD' });
      return !!r && r.status === 200;
    } catch (e) { return false; }
  }

  function avisoSinServidor() {
    const cont = document.getElementById('contenido');
    if (cont) {
      cont.innerHTML = `<div class="tarjeta aviso"><b>Ábrela con un servidor local</b>
        <p>Esta página no funciona con doble clic (<code>file://</code>). Abre una terminal en la carpeta que contiene
        <code>studio/</code>, <code>_comun/</code> y <code>calculadora/</code>, escribe <code>python3 -m http.server</code>
        y visita <code>http://localhost:8000/studio/</code>.</p></div>`;
    }
  }

  function registrarServiceWorker() {
    if (!('serviceWorker' in navigator) || !/^https?:$/.test(location.protocol)) return;
    navigator.serviceWorker.register('sw.js').catch(() => { /* sin service worker la app sigue igual */ });
  }

  // Ítem de menú: botón para una vista de Studio, enlace para una de generadores-3d.
  function itemNav(v) {
    return v.href
      ? `<a class="nav" href="${v.href}" style="text-decoration:none;line-height:normal;box-sizing:border-box"><span class="nav-ico">${v.icono}</span><span class="nav-txt">${A.esc(v.label)}</span></a>`
      : `<button type="button" class="nav" data-id="${v.id}" onclick="location.hash='#/${v.id}'">
                <span class="nav-ico">${v.icono}</span>
                <span class="nav-txt">${A.esc(v.label)}</span>
              </button>`;
  }

  async function arrancar() {
    if (location.protocol === 'file:') { avisoSinServidor(); return; }
    const inicio = await Datos.iniciar();
    if (inicio.error) setTimeout(() => A.aviso('Datos de ejemplo no cargados: ' + inicio.error.message, 'error'), 600);
    const btnRet = document.getElementById('btn-retorno-suite');
    if (btnRet) {
      btnRet.addEventListener('click', e => {
        if (window.parent && window.parent !== window) {
          e.preventDefault();
          window.parent.postMessage('ir-a-taller', window.location.origin);
        }
      });
    }
    renderNav();
    window.addEventListener('hashchange', render);
    render();
    registrarServiceWorker();
    detectarGeneradores().then(hay => {
      if (hay === hayGeneradores) return;
      hayGeneradores = hay;
      renderNav();
      render();
    });
    if (window.Nube && Nube.configurado()) {
      Nube.conectar(plan => new Promise(resolve => {
        console.warn('Conflicto de sincronización:', plan);
        resolve(null);
      }));
    }
  }

  function renderNav() {
    const nav = document.getElementById('nav');
    if (nav) {
      nav.innerHTML = SALONES.map(s => `
        <div class="nav-grupo">
          <div class="nav-grupo-titulo">${s.icono} ${s.titulo}</div>
          <div class="nav-grupo-items">
            ${vistasDe(s).map(itemNav).join('')}
          </div>
        </div>
      `).join('');
    }

    // Bottom Navigation Bar para móviles
    let bottomNav = document.getElementById('bottom-nav');
    if (!bottomNav) {
      bottomNav = document.createElement('nav');
      bottomNav.id = 'bottom-nav';
      bottomNav.className = 'bottom-nav';
      document.body.appendChild(bottomNav);
    }

    const vistaActual = (location.hash.replace('#/', '') || 'cotizar');
    const salonActual = salonDeVista(vistaActual);

    bottomNav.innerHTML = SALONES.map(s => `
      <button type="button" class="bottom-tab ${s.id === salonActual.id ? 'active' : ''}" onclick="Vistas.app.irASalon('${s.id}')">
        <span class="bt-ico">${s.icono}</span>
        <span class="bt-lbl">${s.titulo}</span>
      </button>
    `).join('');
  }

  function irASalon(salonId) {
    const s = SALONES.find(x => x.id === salonId);
    if (s && s.vistas.length) {
      location.hash = `#/${s.vistas[0].id}`;
    }
  }

  function render() {
    const id = (location.hash.replace('#/', '') || 'cotizar');
    const salon = salonDeVista(id);

    // Actualizar estados activos en sidebar y bottom nav
    document.querySelectorAll('.nav').forEach(b => b.classList.toggle('activo', b.dataset.id === id));
    document.querySelectorAll('.bottom-tab').forEach((b, idx) => {
      b.classList.toggle('active', SALONES[idx] && SALONES[idx].id === salon.id);
    });

    // Renderizar subtabs móviles en la parte superior del contenido
    let subnav = document.getElementById('subnav-movil');
    if (!subnav) {
      subnav = document.createElement('div');
      subnav.id = 'subnav-movil';
      subnav.className = 'subnav-movil';
      const principal = document.querySelector('.principal');
      if (principal) principal.insertBefore(subnav, principal.firstChild);
    }
    if (subnav) {
      subnav.innerHTML = `
        <div class="subtabs-scroll">
          <a href="/" class="subtab subtab-retorno" onclick="if(window.parent&&window.parent!==window){event.preventDefault();window.parent.postMessage('ir-a-taller',window.location.origin);}" style="background:var(--panel2);font-weight:700;color:var(--coral);text-decoration:none">← 🖨️ Taller</a>
          ${vistasDe(salon).map(v => v.href
            ? `<a class="subtab" href="${v.href}" style="text-decoration:none">${v.icono} ${A.esc(v.label)}</a>`
            : `<button type="button" class="subtab ${v.id === id ? 'active' : ''}" onclick="location.hash='#/${v.id}'">
              ${v.icono} ${A.esc(v.label)}
            </button>`).join('')}
        </div>
      `;
    }

    const vista = window.Vistas && window.Vistas[id];
    const cont = document.getElementById('contenido');
    if (!cont) return;
    if (vista && vista.pintar) vista.pintar();
    else cont.innerHTML = '<div class="tarjeta"><div class="vacio"><b>Vista en desarrollo</b></div></div>';
  }

  window.App = { SALONES, NAV, VISTAS_GENERADORES, RUTA_GENERADORES, arrancar, render, detectarGeneradores,
    vistasDe, hayGeneradores: () => hayGeneradores, fijarGeneradores: v => { hayGeneradores = !!v; } };
  window.Vistas = window.Vistas || {};
  window.Vistas.app = { irASalon };
  document.addEventListener('DOMContentLoaded', arrancar);
})();
